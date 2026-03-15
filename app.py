"""
Flask Backend API for OptiSolve
Handles file uploads, optimization requests, and results
"""

from flask import Flask, request, jsonify, send_from_directory, session, g, Response
from flask_cors import CORS
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
import os
import sys
import json
import math
import csv
import io
import re
import html
import urllib.request
import xml.etree.ElementTree as ET
import pandas as pd
from datetime import datetime, timedelta
import traceback
import webbrowser
import threading
from collections import deque

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from data_parser import parse_file, DataProcessor
from optimizer import calculate_abc_analysis
from industry_models import IndustryOptimizerFactory, get_industry_template
from database import InventoryDatabase

# Initialize Flask app
app = Flask(__name__, static_folder='.', static_url_path='')
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'optisolve-dev-change-this-secret')
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['SESSION_COOKIE_SECURE'] = os.getenv('SESSION_COOKIE_SECURE', '0') == '1'
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(days=int(os.getenv('SESSION_DAYS', '7')))
app.config['SESSION_REFRESH_EACH_REQUEST'] = True


def get_db():
    """Get a per-request database connection stored on Flask g."""
    if not hasattr(g, '_db'):
        g._db = InventoryDatabase()
    return g._db


@app.teardown_appcontext
def close_db(error):
    """Close the database connection at the end of each request."""
    db = g.pop('_db', None)
    if db is not None:
        try:
            db.close()
        except Exception:
            pass


def _internal_error_response(exc, message='Internal server error'):
    """Log full exception server-side and return safe error to client."""
    app.logger.exception('Unhandled API exception: %s', str(exc))
    return jsonify({'success': False, 'error': message}), 500


def _tail_log_lines(file_path, max_lines=200):
    """Read the last N lines of a log file efficiently."""
    if not os.path.exists(file_path):
        return []
    with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
        return [line.rstrip('\n') for line in deque(f, maxlen=max_lines)]


# Restrict CORS to configured origins (safer default than wildcard)
cors_origins_env = os.getenv('CORS_ORIGINS')
if cors_origins_env:
    allowed_origins = [origin.strip() for origin in cors_origins_env.split(',') if origin.strip()]
else:
    allowed_origins = ['http://localhost:5000', 'http://127.0.0.1:5000']

CORS(app, resources={r"/api/*": {"origins": allowed_origins}})

# Configuration
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size
app.config['ALLOWED_EXTENSIONS'] = {'xlsx', 'xls', 'csv', 'xml'}

# Ensure upload folder exists
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)


def allowed_file(filename):
    """Check if file extension is allowed"""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']


def _sanitize_upload_id(upload_id):
    """Allow only safe upload IDs to prevent path traversal."""
    value = (upload_id or '').strip()
    if not value:
        return None
    if not re.fullmatch(r'[A-Za-z0-9._-]{1,180}', value):
        return None
    if '..' in value:
        return None
    return value


def _upload_meta_path(upload_id):
    return os.path.join(app.config['UPLOAD_FOLDER'], f"{upload_id}.meta.json")


def _write_upload_metadata(upload_id, user_id, upload_kind):
    payload = {
        'upload_id': upload_id,
        'user_id': int(user_id),
        'kind': upload_kind,
        'created_at': datetime.now().isoformat()
    }
    with open(_upload_meta_path(upload_id), 'w', encoding='utf-8') as meta_file:
        json.dump(payload, meta_file)


def _assert_upload_owner(upload_id, user_id, upload_kind=None):
    """Validate ID format and ensure upload belongs to current user."""
    safe_upload_id = _sanitize_upload_id(upload_id)
    if not safe_upload_id:
        raise ValueError('Invalid upload_id format')

    meta_path = _upload_meta_path(safe_upload_id)
    if not os.path.exists(meta_path):
        raise PermissionError('Upload token is invalid or expired. Please re-upload the file.')

    with open(meta_path, 'r', encoding='utf-8') as meta_file:
        meta = json.load(meta_file)

    owner_user_id = int(meta.get('user_id', -1))
    if owner_user_id != int(user_id):
        raise PermissionError('You do not have access to this uploaded file')

    if upload_kind and meta.get('kind') != upload_kind:
        raise PermissionError('Upload token type mismatch')

    return safe_upload_id


def parse_positive_number(value, field_name):
    """Validate and parse a positive numeric field"""
    try:
        numeric_value = float(value)
    except (TypeError, ValueError):
        raise ValueError(f'{field_name} must be a valid number')

    if numeric_value <= 0:
        raise ValueError(f'{field_name} must be greater than 0')

    return numeric_value


def validate_iso_date(date_value, field_name):
    """Validate date in YYYY-MM-DD format"""
    if date_value in (None, ''):
        return None
    try:
        datetime.strptime(date_value, '%Y-%m-%d')
    except ValueError:
        raise ValueError(f'{field_name} must be in YYYY-MM-DD format')
    return date_value


def get_session_user():
    """Get current authenticated user from session."""
    user_id = session.get('user_id')
    if not user_id:
        return None

    try:
        db = get_db()
        user = db.get_user_by_id(user_id)
    except Exception:
        # DB error — do NOT clear the session; treat as temporary failure
        return None

    if user is None:
        # User genuinely deleted — clear stale cookie
        session.clear()
        return None

    if int(user.get('is_active', 0)) != 1:
        # Account disabled — clear cookie
        session.clear()
        return None

    return user

def require_role(*roles):
    """Return 403 JSON response if current user's role is not in allowed roles"""
    user = get_session_user()
    if not user:
        return jsonify({'success': False, 'error': 'Authentication required'}), 401
    if user.get('role', 'owner') not in roles:
        return jsonify({'success': False, 'error': 'Insufficient permissions'}), 403
    return None

def _user_dict(user):
    """Build a safe user dict (no password hash) including role"""
    return {
        'user_id': user['user_id'],
        'full_name': user['full_name'],
        'email': user['email'],
        'business_name': user.get('business_name'),
        'role': user.get('role', 'owner')
    }


def _user_profile_dict(user):
    """Build extended profile payload (safe fields only)."""
    return {
        'user_id': user['user_id'],
        'full_name': user['full_name'],
        'email': user['email'],
        'business_name': user.get('business_name'),
        'role': user.get('role', 'owner'),
        'is_active': int(user.get('is_active', 0)),
        'created_at': user.get('created_at'),
        'last_login': user.get('last_login'),
        'password_changed_at': user.get('password_changed_at'),
        'notify_email': bool(int(user.get('notify_email', 1) or 1)),
        'notify_whatsapp': bool(int(user.get('notify_whatsapp', 0) or 0)),
        'whatsapp_number': user.get('whatsapp_number')
    }


def _to_bool(value, default=False):
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    text = str(value).strip().lower()
    return text in ('1', 'true', 'yes', 'on')


def _default_medical_news():
    """Fallback medical headlines when live feeds are unavailable."""
    return [
        {
            'title': 'WHO updates on medicine safety and pharmacovigilance',
            'source': 'WHO',
            'published_at': datetime.now().strftime('%Y-%m-%d'),
            'link': 'https://www.who.int/news-room',
            'description': 'Latest global guidance and updates on medicine safety, adverse event monitoring, and pharmacovigilance programs.',
            'image_url': 'https://images.unsplash.com/photo-1582719478250-c89cae4dc85b?auto=format&fit=crop&w=1200&q=60'
        },
        {
            'title': 'US FDA publishes latest drug safety communications',
            'source': 'U.S. FDA',
            'published_at': datetime.now().strftime('%Y-%m-%d'),
            'link': 'https://www.fda.gov/safety/medical-product-safety-information',
            'description': 'Recent FDA communications on medicines, safety signals, labeling changes, and regulatory updates for healthcare stakeholders.',
            'image_url': 'https://images.unsplash.com/photo-1579165466741-7f35e4755660?auto=format&fit=crop&w=1200&q=60'
        },
        {
            'title': 'EMA shares regulatory highlights for medicinal products',
            'source': 'EMA',
            'published_at': datetime.now().strftime('%Y-%m-%d'),
            'link': 'https://www.ema.europa.eu/en/news',
            'description': 'EMA highlights include approvals, pharmacovigilance recommendations, and updates impacting medicinal product governance.',
            'image_url': 'https://images.unsplash.com/photo-1576671081837-49000212a370?auto=format&fit=crop&w=1200&q=60'
        }
    ]


def _strip_html_text(value):
    if not value:
        return ''
    text = re.sub(r'<[^>]+>', ' ', str(value))
    text = html.unescape(text)
    text = re.sub(r'\s+', ' ', text).strip()
    return text


def _extract_first_image(value):
    if not value:
        return None
    match = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', str(value), re.IGNORECASE)
    return match.group(1).strip() if match else None


FALLBACK_NEWS_IMAGES = [
    'https://images.unsplash.com/photo-1576671081837-49000212a370?auto=format&fit=crop&w=800&q=70',
    'https://images.unsplash.com/photo-1584308666744-24d5c474f2ae?auto=format&fit=crop&w=800&q=70',
    'https://images.unsplash.com/photo-1563213126-a4273aed2016?auto=format&fit=crop&w=800&q=70',
    'https://images.unsplash.com/photo-1579165466741-7f35e4755660?auto=format&fit=crop&w=800&q=70',
    'https://images.unsplash.com/photo-1582719478250-c89cae4dc85b?auto=format&fit=crop&w=800&q=70',
    'https://images.unsplash.com/photo-1576091160550-2173dba999ef?auto=format&fit=crop&w=800&q=70',
    'https://images.unsplash.com/photo-1559757175-5700dde675bc?auto=format&fit=crop&w=800&q=70',
    'https://images.unsplash.com/photo-1471864190281-a93a3070b6de?auto=format&fit=crop&w=800&q=70',
    'https://images.unsplash.com/photo-1530026405186-ed1f139313f8?auto=format&fit=crop&w=800&q=70',
    'https://images.unsplash.com/photo-1512678080530-7760d81faba6?auto=format&fit=crop&w=800&q=70',
]

_news_cache = {'items': None, 'fetched_at': None}
NEWS_CACHE_TTL_SECONDS = 900  # 15 minutes


def _extract_image_from_item(item, description_raw, index=0):
    """Try multiple RSS image fields before falling back to a pool image."""
    # 1. media:content or media:thumbnail (namespace-aware)
    ns_media = 'http://search.yahoo.com/mrss/'
    for tag in ('content', 'thumbnail'):
        el = item.find(f'{{{ns_media}}}{tag}')
        if el is not None:
            url = el.get('url', '').strip()
            if url:
                return url

    # 2. enclosure tag (podcasts/images attached to item)
    enclosure = item.find('enclosure')
    if enclosure is not None:
        url = enclosure.get('url', '').strip()
        if url:
            return url

    # 3. <img> tag inside description HTML
    img = _extract_first_image(description_raw)
    if img:
        return img

    # 4. Rotate through fallback pool so every card looks different
    return FALLBACK_NEWS_IMAGES[index % len(FALLBACK_NEWS_IMAGES)]


def _fetch_medical_news(max_items=8):
    """Fetch medical/pharma headlines from public RSS feeds."""
    feed_sources = [
        ('Google News - Pharmaceutical', 'https://news.google.com/rss/search?q=pharmaceutical+industry+medicine&hl=en-IN&gl=IN&ceid=IN:en'),
        ('Google News - Drug Safety', 'https://news.google.com/rss/search?q=drug+safety+regulatory+medicine&hl=en-IN&gl=IN&ceid=IN:en')
    ]

    headlines = []
    seen_links = set()

    for source_name, url in feed_sources:
        try:
            with urllib.request.urlopen(url, timeout=8) as response:
                content = response.read()

            root = ET.fromstring(content)
            channel = root.find('channel')
            if channel is None:
                continue

            for item in channel.findall('item'):
                title = (item.findtext('title') or '').strip()
                link = (item.findtext('link') or '').strip()
                pub_date_raw = (item.findtext('pubDate') or '').strip()
                description_raw = item.findtext('description') or ''

                if not title or not link or link in seen_links:
                    continue

                published_at = pub_date_raw
                try:
                    from email.utils import parsedate_to_datetime
                    published_dt = parsedate_to_datetime(pub_date_raw)
                    published_at = published_dt.strftime('%Y-%m-%d %H:%M')
                except Exception:
                    pass

                description = _strip_html_text(description_raw)
                if len(description) > 220:
                    description = description[:217].rstrip() + '...'

                image_url = _extract_image_from_item(item, description_raw, index=len(headlines))

                headlines.append({
                    'title': title,
                    'source': source_name,
                    'published_at': published_at,
                    'link': link,
                    'description': description,
                    'image_url': image_url
                })
                seen_links.add(link)

                if len(headlines) >= max_items:
                    return headlines
        except Exception:
            continue

    return headlines


@app.before_request
def require_auth_for_api_routes():
    """Protect API routes except auth and health endpoints"""
    if not request.path.startswith('/api/'):
        return None

    open_paths = {
        '/api/health',
        '/api/auth/register',
        '/api/auth/login',
        '/api/auth/logout',
        '/api/auth/me'
    }

    if request.path in open_paths:
        return None

    if not get_session_user():
        return jsonify({
            'success': False,
            'error': 'Authentication required'
        }), 401

    # Staff role cannot access inventory upload or optimization
    user = get_session_user()
    if user and user.get('role') == 'staff':
        staff_blocked = ('/api/upload', '/api/optimize')
        if any(request.path.startswith(p) for p in staff_blocked):
            return jsonify({'success': False, 'error': 'Staff accounts cannot access this feature'}), 403

    return None


@app.route('/')
def index():
    """Serve the main HTML page"""
    return send_from_directory(app.static_folder, 'index.html')


@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.now().isoformat(),
        'version': '1.0.0'
    })


@app.route('/api/auth/register', methods=['POST'])
def register_user():
    """Create a new user account"""
    try:
        data = request.get_json() or {}
        full_name = (data.get('full_name') or '').strip()
        email = (data.get('email') or '').strip().lower()
        password = data.get('password') or ''
        business_name = (data.get('business_name') or '').strip() or None

        if len(full_name) < 2:
            return jsonify({'success': False, 'error': 'Full name must be at least 2 characters'}), 400
        if '@' not in email or '.' not in email:
            return jsonify({'success': False, 'error': 'Please enter a valid email address'}), 400
        if len(password) < 8:
            return jsonify({'success': False, 'error': 'Password must be at least 8 characters'}), 400

        db = get_db()
        password_hash = generate_password_hash(password)
        user_id = db.create_user(full_name, email, password_hash, business_name)

        session.clear()
        session.permanent = True
        session['user_id'] = user_id
        db.update_user_last_login(user_id)

        new_user = db.get_user_by_id(user_id)
        return jsonify({
            'success': True,
            'message': 'Account created successfully',
            'user': _user_dict(new_user)
        })
    except ValueError as ve:
        return jsonify({'success': False, 'error': str(ve)}), 400
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/auth/login', methods=['POST'])
def login_user():
    """Login with email and password"""
    try:
        data = request.get_json() or {}
        email = (data.get('email') or '').strip().lower()
        password = data.get('password') or ''

        if not email or not password:
            return jsonify({'success': False, 'error': 'Email and password are required'}), 400

        db = get_db()
        user = db.get_user_by_email(email)
        if not user or not check_password_hash(user['password_hash'], password):
            return jsonify({'success': False, 'error': 'Invalid email or password'}), 401
        if int(user.get('is_active', 0)) != 1:
            return jsonify({'success': False, 'error': 'This account is disabled'}), 403

        session.clear()
        session.permanent = True
        session['user_id'] = user['user_id']
        db.update_user_last_login(user['user_id'])

        return jsonify({
            'success': True,
            'message': 'Login successful',
            'user': _user_dict(user)
        })
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/auth/logout', methods=['POST'])
def logout_user():
    """Logout current user"""
    session.clear()
    return jsonify({'success': True, 'message': 'Logged out successfully'})


@app.route('/api/auth/me', methods=['GET'])
def get_current_user():
    """Get current session user"""
    user = get_session_user()
    if not user:
        return jsonify({'success': False, 'authenticated': False}), 401

    return jsonify({
        'success': True,
        'authenticated': True,
        'user': _user_dict(user)
    })


@app.route('/api/auth/profile', methods=['GET'])
def get_profile():
    """Get full editable profile details for current user"""
    user = get_session_user()
    if not user:
        return jsonify({'success': False, 'error': 'Authentication required'}), 401

    db = get_db()
    fresh_user = db.get_user_by_id(user['user_id'])
    if not fresh_user:
        return jsonify({'success': False, 'error': 'User not found'}), 404

    return jsonify({
        'success': True,
        'profile': _user_profile_dict(fresh_user)
    })


@app.route('/api/auth/profile', methods=['PUT'])
def update_profile():
    """Update editable profile details for current user"""
    user = get_session_user()
    if not user:
        return jsonify({'success': False, 'error': 'Authentication required'}), 401

    try:
        data = request.get_json() or {}
        full_name = (data.get('full_name') or '').strip()
        email = (data.get('email') or '').strip().lower()
        business_name = (data.get('business_name') or '').strip() or None

        if len(full_name) < 2:
            return jsonify({'success': False, 'error': 'Full name must be at least 2 characters'}), 400
        if '@' not in email or '.' not in email:
            return jsonify({'success': False, 'error': 'Please enter a valid email address'}), 400

        db = get_db()
        updated = db.update_user_profile(user['user_id'], full_name, email, business_name)
        if not updated:
            return jsonify({'success': False, 'error': 'Profile update failed'}), 400

        refreshed_user = db.get_user_by_id(user['user_id'])
        return jsonify({
            'success': True,
            'message': 'Profile updated successfully',
            'profile': _user_profile_dict(refreshed_user)
        })
    except ValueError as ve:
        return jsonify({'success': False, 'error': str(ve)}), 400
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/auth/change-password', methods=['POST'])
def change_password():
    """Change current user's password with current-password verification"""
    user = get_session_user()
    if not user:
        return jsonify({'success': False, 'error': 'Authentication required'}), 401

    try:
        data = request.get_json() or {}
        current_password = data.get('current_password') or ''
        new_password = data.get('new_password') or ''
        confirm_password = data.get('confirm_password') or ''

        if not current_password or not new_password:
            return jsonify({'success': False, 'error': 'current_password and new_password are required'}), 400
        if len(new_password) < 8:
            return jsonify({'success': False, 'error': 'New password must be at least 8 characters'}), 400
        if confirm_password and new_password != confirm_password:
            return jsonify({'success': False, 'error': 'New password and confirm password do not match'}), 400

        db = get_db()
        fresh_user = db.get_user_by_id(user['user_id'])
        if not fresh_user:
            return jsonify({'success': False, 'error': 'User not found'}), 404
        if not check_password_hash(fresh_user['password_hash'], current_password):
            return jsonify({'success': False, 'error': 'Current password is incorrect'}), 400
        if check_password_hash(fresh_user['password_hash'], new_password):
            return jsonify({'success': False, 'error': 'New password must be different from current password'}), 400

        updated = db.update_user_password(user['user_id'], generate_password_hash(new_password))
        if not updated:
            return jsonify({'success': False, 'error': 'Password update failed'}), 400

        refreshed = db.get_user_by_id(user['user_id'])
        return jsonify({
            'success': True,
            'message': 'Password changed successfully',
            'password_changed_at': refreshed.get('password_changed_at')
        })
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/profile/billing', methods=['GET'])
def get_profile_billing():
    """Get current subscription summary and invoice list for profile page"""
    user = get_session_user()
    if not user:
        return jsonify({'success': False, 'error': 'Authentication required'}), 401

    try:
        db = get_db()
        summary = db.get_user_subscription_summary(user['user_id'], user.get('email'))
        invoices = db.get_user_invoices(user['user_id'], user.get('email'), limit=25)
        available_plans = db.get_subscription_plans(active_only=True)

        trial_days = int(os.getenv('TRIAL_DAYS', '14'))
        trial_expires_at = None
        trial_days_left = 0
        trial_expired = False

        try:
            created_text = str(user.get('created_at') or '').replace(' ', 'T')
            created_dt = datetime.fromisoformat(created_text) if created_text else None
            if created_dt:
                expires_dt = created_dt + timedelta(days=trial_days)
                trial_expires_at = expires_dt.strftime('%Y-%m-%d')
                trial_days_left = max((expires_dt.date() - datetime.now().date()).days, 0)
                trial_expired = datetime.now().date() > expires_dt.date()
        except Exception:
            pass

        return jsonify({
            'success': True,
            'subscription': summary,
            'invoices': invoices,
            'available_plans': available_plans,
            'trial': {
                'trial_days': trial_days,
                'expires_at': trial_expires_at,
                'days_left': trial_days_left,
                'is_expired': trial_expired
            }
        })
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/profile/notifications', methods=['PUT'])
def update_profile_notifications():
    """Update user notification preferences"""
    user = get_session_user()
    if not user:
        return jsonify({'success': False, 'error': 'Authentication required'}), 401

    try:
        data = request.get_json() or {}
        notify_email = _to_bool(data.get('notify_email'), default=True)
        notify_whatsapp = _to_bool(data.get('notify_whatsapp'), default=False)
        whatsapp_number = (data.get('whatsapp_number') or '').strip() or None

        if notify_whatsapp and not whatsapp_number:
            return jsonify({'success': False, 'error': 'WhatsApp number is required when WhatsApp alerts are enabled'}), 400

        db = get_db()
        updated = db.update_user_notification_preferences(user['user_id'], notify_email, notify_whatsapp, whatsapp_number)
        if not updated:
            return jsonify({'success': False, 'error': 'Notification preferences update failed'}), 400

        refreshed = db.get_user_by_id(user['user_id'])
        return jsonify({
            'success': True,
            'message': 'Notification preferences updated',
            'profile': _user_profile_dict(refreshed)
        })
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/profile/data-export', methods=['GET'])
def export_profile_data():
    """Export all current user's data as downloadable JSON file"""
    user = get_session_user()
    if not user:
        return jsonify({'success': False, 'error': 'Authentication required'}), 401

    try:
        db = get_db()
        export_data = db.export_user_data(user['user_id'])
        export_data['exported_at'] = datetime.now().isoformat()

        payload = json.dumps(export_data, indent=2, default=str)
        filename = f"optisolve_user_export_{user['user_id']}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        return Response(
            payload,
            mimetype='application/json',
            headers={'Content-Disposition': f'attachment; filename={filename}'}
        )
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/profile/delete-account', methods=['DELETE'])
def delete_profile_account():
    """Delete user account and all associated data"""
    user = get_session_user()
    if not user:
        return jsonify({'success': False, 'error': 'Authentication required'}), 401

    try:
        data = request.get_json() or {}
        password = data.get('password') or ''
        confirm_text = (data.get('confirm_text') or '').strip()

        if not password:
            return jsonify({'success': False, 'error': 'Password is required'}), 400
        if confirm_text != 'DELETE':
            return jsonify({'success': False, 'error': "Type DELETE in confirm_text to proceed"}), 400

        db = get_db()
        fresh_user = db.get_user_by_id(user['user_id'])
        if not fresh_user:
            return jsonify({'success': False, 'error': 'User not found'}), 404
        if not check_password_hash(fresh_user['password_hash'], password):
            return jsonify({'success': False, 'error': 'Password is incorrect'}), 400

        deleted = db.delete_user_account(user['user_id'])
        if not deleted:
            return jsonify({'success': False, 'error': 'Account deletion failed'}), 400

        session.clear()
        return jsonify({'success': True, 'message': 'Account deleted successfully'})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/profile/transactions/latest', methods=['GET'])
def get_profile_latest_transactions():
    """Get recent mixed transactions and current month summary for profile page."""
    user = get_session_user()
    if not user:
        return jsonify({'success': False, 'error': 'Authentication required'}), 401

    try:
        limit = request.args.get('limit', 15, type=int)
        limit = max(1, min(limit, 100))

        db = get_db()
        cursor = db.conn.cursor()
        uid = user['user_id']

        cursor.execute('''
            SELECT 'sale' AS transaction_type,
                   sale_date AS txn_date,
                   item_name,
                   quantity,
                   unit_price AS unit_amount,
                   total_amount,
                   '' AS supplier,
                   created_at
            FROM sales
            WHERE user_id = ?
            UNION ALL
            SELECT 'purchase' AS transaction_type,
                   purchase_date AS txn_date,
                   item_name,
                   quantity,
                   unit_cost AS unit_amount,
                   total_amount,
                   COALESCE(supplier, '') AS supplier,
                   created_at
            FROM purchases
            WHERE user_id = ?
            ORDER BY txn_date DESC, created_at DESC
            LIMIT ?
        ''', (uid, uid, limit))
        transactions = [dict(row) for row in cursor.fetchall()]

        cursor.execute('''
            SELECT
                COUNT(*) AS sales_count,
                ROUND(COALESCE(SUM(total_amount), 0), 2) AS sales_total
            FROM sales
            WHERE user_id = ?
              AND strftime('%Y-%m', sale_date) = strftime('%Y-%m', 'now')
        ''', (uid,))
        sales_summary = dict(cursor.fetchone())

        cursor.execute('''
            SELECT
                COUNT(*) AS purchases_count,
                ROUND(COALESCE(SUM(total_amount), 0), 2) AS purchases_total
            FROM purchases
            WHERE user_id = ?
              AND strftime('%Y-%m', purchase_date) = strftime('%Y-%m', 'now')
        ''', (uid,))
        purchases_summary = dict(cursor.fetchone())

        return jsonify({
            'success': True,
            'transactions': transactions,
            'summary': {
                'sales_count': int(sales_summary.get('sales_count') or 0),
                'sales_total': float(sales_summary.get('sales_total') or 0),
                'purchases_count': int(purchases_summary.get('purchases_count') or 0),
                'purchases_total': float(purchases_summary.get('purchases_total') or 0)
            }
        })
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/profile/transactions/download', methods=['GET'])
def download_profile_monthly_transactions():
    """Download user monthly transactions (sales + purchases) as CSV."""
    user = get_session_user()
    if not user:
        return jsonify({'success': False, 'error': 'Authentication required'}), 401

    try:
        month = (request.args.get('month') or datetime.now().strftime('%Y-%m')).strip()
        try:
            month_start = datetime.strptime(month, '%Y-%m')
        except ValueError:
            return jsonify({'success': False, 'error': 'Invalid month format. Use YYYY-MM'}), 400

        if month_start.month == 12:
            next_month = datetime(month_start.year + 1, 1, 1)
        else:
            next_month = datetime(month_start.year, month_start.month + 1, 1)

        start_date = month_start.strftime('%Y-%m-%d')
        end_date = next_month.strftime('%Y-%m-%d')

        db = get_db()
        cursor = db.conn.cursor()
        uid = user['user_id']

        cursor.execute('''
            SELECT 'sale' AS transaction_type,
                   sale_date AS txn_date,
                   item_name,
                   quantity,
                   unit_price AS unit_amount,
                   total_amount,
                   '' AS supplier,
                   created_at
            FROM sales
            WHERE user_id = ? AND sale_date >= ? AND sale_date < ?
            UNION ALL
            SELECT 'purchase' AS transaction_type,
                   purchase_date AS txn_date,
                   item_name,
                   quantity,
                   unit_cost AS unit_amount,
                   total_amount,
                   COALESCE(supplier, '') AS supplier,
                   created_at
            FROM purchases
            WHERE user_id = ? AND purchase_date >= ? AND purchase_date < ?
            ORDER BY txn_date DESC, created_at DESC
        ''', (uid, start_date, end_date, uid, start_date, end_date))
        rows = [dict(row) for row in cursor.fetchall()]

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(['transaction_type', 'date', 'item_name', 'quantity', 'unit_amount', 'total_amount', 'supplier'])
        for row in rows:
            writer.writerow([
                row.get('transaction_type', ''),
                row.get('txn_date', ''),
                row.get('item_name', ''),
                row.get('quantity', 0),
                row.get('unit_amount', 0),
                row.get('total_amount', 0),
                row.get('supplier', '')
            ])

        csv_content = output.getvalue()
        output.close()

        filename = f"transactions_{month}.csv"
        return Response(
            csv_content,
            mimetype='text/csv',
            headers={
                'Content-Disposition': f'attachment; filename={filename}'
            }
        )
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/insights/medical-news', methods=['GET'])
def get_medical_news_insights():
    """Get latest medicine/pharma headlines for Overview page."""
    user = get_session_user()
    if not user:
        return jsonify({'success': False, 'error': 'Authentication required'}), 401

    try:
        limit = request.args.get('limit', 8, type=int)
        limit = max(3, min(limit, 20))

        # Serve from cache if still fresh
        now = datetime.now()
        cached = _news_cache
        if (cached['items'] is not None and cached['fetched_at'] is not None and
                (now - cached['fetched_at']).total_seconds() < NEWS_CACHE_TTL_SECONDS):
            return jsonify({
                'success': True,
                'items': cached['items'][:limit],
                'fetched_at': cached['fetched_at'].isoformat(),
                'cached': True
            })

        items = _fetch_medical_news(20)  # fetch more than needed so cache is rich
        if not items:
            items = _default_medical_news()

        _news_cache['items'] = items
        _news_cache['fetched_at'] = now

        return jsonify({
            'success': True,
            'items': items[:limit],
            'fetched_at': now.isoformat(),
            'cached': False
        })
    except Exception as e:
        return jsonify({
            'success': True,
            'items': _default_medical_news()[:8],
            'fetched_at': datetime.now().isoformat(),
            'fallback': True,
            'error': 'Internal server error'
        })


@app.route('/api/billing/purchase', methods=['POST'])
def record_app_purchase():
    """Record app subscription purchase (after free trial)"""
    user = get_session_user()
    if not user:
        return jsonify({'success': False, 'error': 'Authentication required'}), 401
    if user.get('role') == 'staff':
        return jsonify({'success': False, 'error': 'Staff accounts cannot purchase plans'}), 403

    try:
        data = request.get_json() or {}
        plan_code = (data.get('plan_code') or '').strip().lower()
        billing_cycle = (data.get('billing_cycle') or 'monthly').strip().lower()
        notes = (data.get('notes') or '').strip() or None

        if billing_cycle not in ('monthly', 'yearly'):
            return jsonify({'success': False, 'error': "billing_cycle must be 'monthly' or 'yearly'"}), 400
        if not plan_code:
            return jsonify({'success': False, 'error': 'plan_code is required'}), 400

        db = get_db()
        plan = db.get_subscription_plan_by_code(plan_code)
        if not plan or int(plan.get('is_active', 0)) != 1:
            return jsonify({'success': False, 'error': 'Selected plan is unavailable'}), 400

        amount = float(plan.get('monthly_amount') or 0) if billing_cycle == 'monthly' else float(plan.get('yearly_amount') or 0)
        if amount <= 0:
            return jsonify({'success': False, 'error': 'Selected plan amount is invalid'}), 400

        plan_name = (plan.get('plan_name') or plan_code).strip()
        currency = (plan.get('currency') or 'INR').strip().upper()

        purchase_id = db.record_app_purchase(
            user_id=user['user_id'],
            user_email=user.get('email'),
            plan_name=plan_name,
            billing_cycle=billing_cycle,
            amount=amount,
            currency=currency,
            status='paid',
            notes=notes
        )

        return jsonify({
            'success': True,
            'message': 'App purchase recorded',
            'app_purchase_id': purchase_id
        })
    except ValueError as ve:
        return jsonify({'success': False, 'error': str(ve)}), 400
    except Exception as e:
        return _internal_error_response(e)


# ─── Admin Endpoints ─────────────────────────────────────────────────────────

@app.route('/api/admin/stats', methods=['GET'])
def admin_get_stats():
    """Summary statistics for the admin panel"""
    err = require_role('admin')
    if err:
        return err
    try:
        db = get_db()
        users = db.get_all_users()
        total = len(users)
        active = sum(1 for u in users if int(u.get('is_active', 0)) == 1)
        by_role = {'admin': 0, 'owner': 0, 'staff': 0}
        for u in users:
            role = u.get('role', 'owner')
            if role in by_role:
                by_role[role] += 1
        return jsonify({'success': True, 'stats': {
            'total_users': total,
            'active_users': active,
            'inactive_users': total - active,
            'by_role': by_role
        }})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/admin/users', methods=['GET'])
def admin_list_users():
    """List all registered users"""
    err = require_role('admin')
    if err:
        return err
    try:
        db = get_db()
        users = db.get_all_users()
        return jsonify({'success': True, 'users': users})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/admin/users/<int:user_id>/status', methods=['POST'])
def admin_set_user_status(user_id):
    """Enable or disable a user account"""
    err = require_role('admin')
    if err:
        return err
    try:
        data = request.get_json() or {}
        is_active = bool(data.get('is_active', True))
        # Prevent admin from disabling themselves
        if session.get('user_id') == user_id and not is_active:
            return jsonify({'success': False, 'error': 'You cannot disable your own account'}), 400
        db = get_db()
        db.set_user_active(user_id, is_active)
        return jsonify({'success': True, 'user_id': user_id, 'is_active': is_active})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/admin/users/<int:user_id>/role', methods=['POST'])
def admin_set_user_role(user_id):
    """Change a user's role"""
    err = require_role('admin')
    if err:
        return err
    try:
        data = request.get_json() or {}
        role = (data.get('role') or '').strip().lower()
        if not role:
            return jsonify({'success': False, 'error': 'Role is required'}), 400
        # Prevent admin from demoting themselves
        if session.get('user_id') == user_id and role != 'admin':
            return jsonify({'success': False, 'error': 'You cannot change your own admin role'}), 400
        db = get_db()
        db.set_user_role(user_id, role)
        return jsonify({'success': True, 'user_id': user_id, 'role': role})
    except ValueError as ve:
        return jsonify({'success': False, 'error': str(ve)}), 400
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/admin/insights', methods=['GET'])
def admin_get_insights():
    """Admin analytics: medicine trends, purchases, finance summary"""
    err = require_role('admin')
    if err:
        return err
    try:
        days = request.args.get('days', default=30, type=int)
        days = max(7, min(days, 120))
        db = get_db()
        insights = db.get_admin_insights(days=days)
        return jsonify({'success': True, 'insights': insights})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/admin/app-finance', methods=['GET'])
def admin_get_app_finance():
    """Admin-only: app subscription purchase finance (post-trial revenue)"""
    err = require_role('admin')
    if err:
        return err
    try:
        days = request.args.get('days', default=30, type=int)
        days = max(7, min(days, 365))
        finance = get_db().get_app_purchase_finance(days=days)
        return jsonify({'success': True, 'finance': finance})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/admin/phase0-blueprint', methods=['GET'])
def admin_get_phase0_blueprint():
    """Admin-only: return foundational setup for business, billing, GST and permissions."""
    err = require_role('admin')
    if err:
        return err
    try:
        blueprint = get_db().get_phase0_blueprint()
        return jsonify({'success': True, 'blueprint': blueprint})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/admin/phase0-blueprint', methods=['PUT'])
def admin_save_phase0_blueprint():
    """Admin-only: update foundational setup for Phase 0 rollout."""
    err = require_role('admin')
    if err:
        return err

    try:
        payload = request.get_json() or {}
        settings = payload.get('settings')
        permissions = payload.get('permissions')

        if settings is not None and not isinstance(settings, dict):
            return jsonify({'success': False, 'error': 'settings must be an object'}), 400
        if permissions is not None and not isinstance(permissions, dict):
            return jsonify({'success': False, 'error': 'permissions must be an object'}), 400

        if isinstance(settings, dict):
            for category, values in settings.items():
                if not isinstance(values, dict):
                    return jsonify({'success': False, 'error': f'settings.{category} must be an object'}), 400

        if isinstance(permissions, dict):
            allowed_roles = {'admin', 'owner', 'staff'}
            for role, perms in permissions.items():
                if str(role).strip().lower() not in allowed_roles:
                    return jsonify({'success': False, 'error': f'Invalid role in permissions: {role}'}), 400
                if not isinstance(perms, dict):
                    return jsonify({'success': False, 'error': f'permissions.{role} must be an object'}), 400

        db = get_db()
        db.save_phase0_blueprint(settings=settings, permissions=permissions)
        updated = db.get_phase0_blueprint()

        return jsonify({
            'success': True,
            'message': 'Phase 0 blueprint saved',
            'blueprint': updated
        })
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/admin/subscription-plans', methods=['GET'])
def admin_get_subscription_plans():
    """Admin-only: list all subscription plans and current pricing."""
    err = require_role('admin')
    if err:
        return err
    try:
        plans = get_db().get_subscription_plans(active_only=False)
        return jsonify({'success': True, 'plans': plans})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/admin/subscription-plans', methods=['PUT'])
def admin_save_subscription_plans():
    """Admin-only: create/update subscription plans and pricing."""
    err = require_role('admin')
    if err:
        return err
    try:
        payload = request.get_json() or {}
        plans = payload.get('plans') or []
        if not isinstance(plans, list) or len(plans) == 0:
            return jsonify({'success': False, 'error': 'plans array is required'}), 400

        db = get_db()
        for idx, plan in enumerate(plans):
            code = (plan.get('plan_code') or '').strip().lower()
            name = (plan.get('plan_name') or '').strip()
            monthly = plan.get('monthly_amount', 0)
            yearly = plan.get('yearly_amount', 0)
            currency = (plan.get('currency') or 'INR').strip().upper()
            is_active = _to_bool(plan.get('is_active'), default=True)
            description = (plan.get('description') or '').strip()
            sort_order = plan.get('sort_order', idx + 1)

            if not code or not name:
                return jsonify({'success': False, 'error': 'Each plan needs plan_code and plan_name'}), 400

            db.upsert_subscription_plan(
                plan_code=code,
                plan_name=name,
                description=description,
                monthly_amount=monthly,
                yearly_amount=yearly,
                currency=currency,
                is_active=is_active,
                sort_order=sort_order
            )

        updated = db.get_subscription_plans(active_only=False)
        return jsonify({'success': True, 'message': 'Subscription plans updated', 'plans': updated})
    except ValueError as ve:
        return jsonify({'success': False, 'error': str(ve)}), 400
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/admin/error-logs', methods=['GET'])
def admin_get_error_logs():
    """Admin-only: read recent backend error logs."""
    err = require_role('admin')
    if err:
        return err

    try:
        lines = request.args.get('lines', default=200, type=int)
        lines = max(20, min(lines, 1000))

        log_type = (request.args.get('type') or 'stderr').strip().lower()
        filename = 'flask_err.log' if log_type != 'stdout' else 'flask_out.log'
        log_path = os.path.join(os.getcwd(), filename)

        logs = _tail_log_lines(log_path, max_lines=lines)
        return jsonify({
            'success': True,
            'type': log_type,
            'file': filename,
            'line_count': len(logs),
            'lines': logs,
            'updated_at': datetime.now().isoformat()
        })
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/industries', methods=['GET'])
def get_industries():
    """Get list of supported industries"""
    industries = ['textile', 'medical', 'restaurant', 'retail', 'general']
    
    industry_info = []
    for industry in industries:
        template = get_industry_template(industry)
        industry_info.append({
            'id': industry,
            'name': template['name'],
            'description': ', '.join(template['key_considerations'][:2])
        })
    
    return jsonify({
        'industries': industry_info
    })


@app.route('/api/industry/<industry_type>', methods=['GET'])
def get_industry_details(industry_type):
    """Get detailed information about an industry"""
    template = get_industry_template(industry_type)
    
    if template:
        return jsonify({
            'success': True,
            'industry': template
        })
    else:
        return jsonify({
            'success': False,
            'error': 'Industry not found'
        }), 404


@app.route('/api/upload', methods=['POST'])
def upload_file():
    """
    Upload and parse inventory data file
    Accepts: Excel, CSV, Tally XML
    """
    try:
        session_user = get_session_user()
        uid = (session_user or {}).get('user_id')
        if not uid:
            return jsonify({
                'success': False,
                'error': 'Authentication required'
            }), 401

        # Check if file is in request
        if 'file' not in request.files:
            return jsonify({
                'success': False,
                'error': 'No file provided'
            }), 400
        
        file = request.files['file']
        
        if file.filename == '':
            return jsonify({
                'success': False,
                'error': 'No file selected'
            }), 400
        
        if not allowed_file(file.filename):
            return jsonify({
                'success': False,
                'error': f'File type not allowed. Allowed types: {", ".join(app.config["ALLOWED_EXTENSIONS"])}'
            }), 400
        
        # Get business type from form
        business_type = request.form.get('business_type', 'general')
        
        # Save file
        filename = secure_filename(file.filename)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        unique_filename = f"{timestamp}_{filename}"
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
        file.save(file_path)
        
        # Parse file
        try:
            # Read raw file first for preview (before processing adds columns)
            if filename.endswith('.csv'):
                df_raw = pd.read_csv(file_path)
            elif filename.endswith(('.xlsx', '.xls')):
                df_raw = pd.read_excel(file_path)
            else:
                df_raw = None
            
            # Parse and process
            df = parse_file(file_path)
            
            # Process data for optimization (adds calculated columns)
            processor = DataProcessor(df)
            df_processed = processor.prepare_for_optimization(business_type)
            
            # Use raw file for preview if available, otherwise use processed
            preview_df = df_raw if df_raw is not None else df_processed
            
            # Convert to JSON-friendly format
            data_summary = {
                'filename': filename,
                'upload_id': unique_filename,
                'business_type': business_type,
                'total_items': len(df_processed),
                'columns': list(df_processed.columns),
                'preview': preview_df.head(10).to_dict('records'),  # Show original file columns only
                'statistics': {
                    'total_demand': float(df_processed['demand'].sum()),
                    'total_inventory_value': float((df_processed['current_stock'] * df_processed['unit_cost']).sum()),
                    'average_unit_cost': float(df_processed['unit_cost'].mean())
                }
            }
            
            # Save processed data
            data_file = os.path.join(app.config['UPLOAD_FOLDER'], f"{unique_filename}.json")
            with open(data_file, 'w') as f:
                json.dump(df_processed.to_dict('records'), f)

            _write_upload_metadata(unique_filename, uid, 'inventory')
            
            return jsonify({
                'success': True,
                'data': data_summary
            })
        
        except Exception as parse_error:
            # Clean up uploaded file on parse error
            if os.path.exists(file_path):
                os.remove(file_path)
            
            return jsonify({
                'success': False,
                'error': f'Error parsing file: {str(parse_error)}'
            }), 400
    
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/upload-sales-history', methods=['POST'])
def upload_sales_history():
    """Upload sales history CSV for demand forecasting"""
    try:
        session_user = get_session_user()
        uid = (session_user or {}).get('user_id')
        if not uid:
            return jsonify({
                'success': False,
                'error': 'Authentication required'
            }), 401

        if 'file' not in request.files:
            return jsonify({
                'success': False,
                'error': 'No file uploaded'
            }), 400
        
        file = request.files['file']
        
        if file.filename == '':
            return jsonify({
                'success': False,
                'error': 'No file selected'
            }), 400
        
        # Generate unique filename
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        unique_filename = f"sales_history_{timestamp}.csv"
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
        
        # Save file
        file.save(file_path)
        
        # Parse CSV
        try:
            df_sales = pd.read_csv(file_path)
            
            # Validate required columns
            required_cols = ['date', 'item_name', 'quantity_sold']
            missing_cols = [col for col in required_cols if col not in df_sales.columns]
            
            if missing_cols:
                os.remove(file_path)
                return jsonify({
                    'success': False,
                    'error': f'Missing required columns: {", ".join(missing_cols)}'
                }), 400
            
            # Parse dates
            df_sales['date'] = pd.to_datetime(df_sales['date'])

            # Clean and normalize sales rows
            df_sales['item_name'] = df_sales['item_name'].astype(str).str.strip()
            df_sales['quantity_sold'] = pd.to_numeric(df_sales['quantity_sold'], errors='coerce')
            df_sales = df_sales.dropna(subset=['date', 'item_name', 'quantity_sold'])
            df_sales = df_sales[df_sales['item_name'] != '']

            # Persist uploaded sales history immediately for this user (dedupe-safe)
            db = get_db()
            cursor = db.conn.cursor()
            sales_saved = 0
            duplicate_rows = 0

            has_unit_price = 'unit_price' in df_sales.columns
            has_total_amount = 'total_amount' in df_sales.columns

            for _, row in df_sales.iterrows():
                item_name = str(row['item_name']).strip()
                sale_date = row['date'].strftime('%Y-%m-%d')
                quantity = float(row['quantity_sold'])
                unit_price = float(row['unit_price']) if has_unit_price and pd.notna(row['unit_price']) else None
                total_amount = float(row['total_amount']) if has_total_amount and pd.notna(row['total_amount']) else None

                cursor.execute('''
                    INSERT INTO sales (user_id, item_name, quantity, unit_price, total_amount, sale_date)
                    SELECT ?, ?, ?, ?, ?, ?
                    WHERE NOT EXISTS (
                        SELECT 1 FROM sales
                        WHERE user_id = ? AND item_name = ? AND sale_date = ? AND quantity = ?
                    )
                ''', (
                    uid, item_name, quantity, unit_price, total_amount, sale_date,
                    uid, item_name, sale_date, quantity
                ))

                if cursor.rowcount == 1:
                    sales_saved += 1
                else:
                    duplicate_rows += 1

            db.conn.commit()
            
            # Run forecasting
            from forecaster import DemandForecaster
            
            forecaster = DemandForecaster(df_sales)
            forecasts_df = forecaster.forecast_all_items(method='simple')
            
            # Convert forecasts to JSON
            forecasts = forecasts_df.to_dict('records')
            
            # Get statistics
            date_range = {
                'start': df_sales['date'].min().strftime('%Y-%m-%d'),
                'end': df_sales['date'].max().strftime('%Y-%m-%d')
            }
            
            total_transactions = len(df_sales)
            items_count = df_sales['item_name'].nunique()
            sales_upload_id = unique_filename.replace('.csv', '')

            _write_upload_metadata(sales_upload_id, uid, 'sales_history')
            
            return jsonify({
                'success': True,
                'filename': file.filename,
                'upload_id': sales_upload_id,
                'date_range': date_range,
                'total_transactions': total_transactions,
                'items_count': items_count,
                'sales_saved': sales_saved,
                'duplicate_rows': duplicate_rows,
                'forecasts': forecasts  # Add forecasting results
            })
            
        except Exception as parse_error:
            if os.path.exists(file_path):
                os.remove(file_path)
            return jsonify({
                'success': False,
                'error': f'Error parsing sales history: {str(parse_error)}'
            }), 400
    
    except Exception as e:
        return _internal_error_response(e)


# ─── Phase 1: Master Data APIs ──────────────────────────────────────────────────

@app.route('/api/masters/units', methods=['GET'])
def get_units():
    """Get all units master for current user"""
    user = get_session_user()
    if not user:
        return jsonify({'success': False, 'error': 'Authentication required'}), 401
    try:
        db = get_db()
        units = db.get_units(user['user_id'], active_only=True)
        return jsonify({'success': True, 'units': units})
    except Exception as e:
        return _internal_error_response(e)

@app.route('/api/masters/units', methods=['POST'])
def add_unit():
    """Add a new unit"""
    user = get_session_user()
    if not user:
        return jsonify({'success': False, 'error': 'Authentication required'}), 401
    try:
        data = request.get_json() or {}
        unit_code = (data.get('unit_code') or '').strip()
        unit_name = (data.get('unit_name') or '').strip()
        if not unit_code or not unit_name:
            return jsonify({'success': False, 'error': 'unit_code and unit_name are required'}), 400
        
        db = get_db()
        unit_id = db.add_unit(user['user_id'], unit_code, unit_name, data.get('short_name'), data.get('decimal_places', 2))
        return jsonify({'success': True, 'unit_id': unit_id, 'message': 'Unit added'})
    except ValueError as ve:
        return jsonify({'success': False, 'error': str(ve)}), 400
    except Exception as e:
        return _internal_error_response(e)

@app.route('/api/masters/packing-types', methods=['GET'])
def get_packing_types():
    """Get all packing types"""
    user = get_session_user()
    if not user:
        return jsonify({'success': False, 'error': 'Authentication required'}), 401
    try:
        db = get_db()
        types = db.get_packing_types(user['user_id'], active_only=True)
        return jsonify({'success': True, 'packing_types': types})
    except Exception as e:
        return _internal_error_response(e)

@app.route('/api/masters/packing-types', methods=['POST'])
def add_packing_type():
    """Add a new packing type"""
    user = get_session_user()
    if not user:
        return jsonify({'success': False, 'error': 'Authentication required'}), 401
    try:
        data = request.get_json() or {}
        packing_name = (data.get('packing_name') or '').strip()
        if not packing_name:
            return jsonify({'success': False, 'error': 'packing_name is required'}), 400
        
        db = get_db()
        packing_id = db.add_packing_type(user['user_id'], packing_name, data.get('packing_short_code'))
        return jsonify({'success': True, 'packing_id': packing_id, 'message': 'Packing type added'})
    except ValueError as ve:
        return jsonify({'success': False, 'error': str(ve)}), 400
    except Exception as e:
        return _internal_error_response(e)

@app.route('/api/masters/items', methods=['GET'])
def get_item_masters():
    """Get all items from item master"""
    user = get_session_user()
    if not user:
        return jsonify({'success': False, 'error': 'Authentication required'}), 401
    try:
        db = get_db()
        items = db.get_item_masters(user['user_id'], active_only=True)
        return jsonify({'success': True, 'items': items})
    except Exception as e:
        return _internal_error_response(e)

@app.route('/api/masters/items', methods=['POST'])
def add_item_master():
    """Add an item to item master"""
    user = get_session_user()
    if not user:
        return jsonify({'success': False, 'error': 'Authentication required'}), 401
    try:
        data = request.get_json() or {}
        item_name = (data.get('item_name') or '').strip()
        if not item_name:
            return jsonify({'success': False, 'error': 'item_name is required'}), 400
        
        db = get_db()
        item_id = db.add_item_master(user['user_id'], item_name, **data)
        return jsonify({'success': True, 'item_master_id': item_id, 'message': 'Item added to master'})
    except ValueError as ve:
        return jsonify({'success': False, 'error': str(ve)}), 400
    except Exception as e:
        return _internal_error_response(e)

@app.route('/api/masters/customers', methods=['GET'])
def get_customers():
    """Get all customers"""
    user = get_session_user()
    if not user:
        return jsonify({'success': False, 'error': 'Authentication required'}), 401
    try:
        db = get_db()
        customers = db.get_customers(user['user_id'], active_only=True)
        return jsonify({'success': True, 'customers': customers})
    except Exception as e:
        return _internal_error_response(e)

@app.route('/api/masters/customers', methods=['POST'])
def add_customer():
    """Add a new customer"""
    user = get_session_user()
    if not user:
        return jsonify({'success': False, 'error': 'Authentication required'}), 401
    try:
        data = request.get_json() or {}
        customer_name = (data.get('customer_name') or '').strip()
        if not customer_name:
            return jsonify({'success': False, 'error': 'customer_name is required'}), 400
        
        db = get_db()
        customer_id = db.add_customer(user['user_id'], customer_name, **data)
        return jsonify({'success': True, 'customer_id': customer_id, 'message': 'Customer added'})
    except ValueError as ve:
        return jsonify({'success': False, 'error': str(ve)}), 400
    except Exception as e:
        return _internal_error_response(e)

@app.route('/api/masters/suppliers', methods=['GET'])
def get_suppliers():
    """Get all suppliers"""
    user = get_session_user()
    if not user:
        return jsonify({'success': False, 'error': 'Authentication required'}), 401
    try:
        db = get_db()
        suppliers = db.get_suppliers(user['user_id'], active_only=True)
        return jsonify({'success': True, 'suppliers': suppliers})
    except Exception as e:
        return _internal_error_response(e)

@app.route('/api/masters/suppliers', methods=['POST'])
def add_supplier():
    """Add a new supplier"""
    user = get_session_user()
    if not user:
        return jsonify({'success': False, 'error': 'Authentication required'}), 401
    try:
        data = request.get_json() or {}
        supplier_name = (data.get('supplier_name') or '').strip()
        if not supplier_name:
            return jsonify({'success': False, 'error': 'supplier_name is required'}), 400
        
        db = get_db()
        supplier_id = db.add_supplier(user['user_id'], supplier_name, **data)
        return jsonify({'success': True, 'supplier_id': supplier_id, 'message': 'Supplier added'})
    except ValueError as ve:
        return jsonify({'success': False, 'error': str(ve)}), 400
    except Exception as e:
        return _internal_error_response(e)

@app.route('/api/masters/payment-modes', methods=['GET'])
def get_payment_modes():
    """Get all payment modes"""
    user = get_session_user()
    if not user:
        return jsonify({'success': False, 'error': 'Authentication required'}), 401
    try:
        db = get_db()
        modes = db.get_payment_modes(user['user_id'], active_only=True)
        return jsonify({'success': True, 'payment_modes': modes})
    except Exception as e:
        return _internal_error_response(e)

@app.route('/api/masters/seed-defaults', methods=['POST'])
def seed_default_masters():
    """Seed default units and payment modes for user's first-time setup"""
    user = get_session_user()
    if not user:
        return jsonify({'success': False, 'error': 'Authentication required'}), 401
    try:
        db = get_db()
        db.seed_default_units_and_modes(user['user_id'])
        return jsonify({'success': True, 'message': 'Default units and payment modes initialized'})
    except Exception as e:
        return _internal_error_response(e)


# ═══════════════════════════════════════════════════════════════════════════
# BILLING ENDPOINTS (Phase 2: Billing Engine)
# ═══════════════════════════════════════════════════════════════════════════

@app.route('/api/billing/create-bill', methods=['POST'])
def create_bill():
    """Create a new bill"""
    user = get_session_user()
    if not user:
        return jsonify({'success': False, 'error': 'Authentication required'}), 401
    try:
        data = request.get_json() or {}
        customer_id = data.get('customer_id')
        bill_date = (data.get('bill_date') or '').strip()
        payment_mode_id = data.get('payment_mode_id')
        bill_number = data.get('bill_number', '')
        notes = data.get('notes', '')
        
        if not bill_date:
            return jsonify({'success': False, 'error': 'bill_date is required'}), 400
        
        db = get_db()
        bill_id = db.create_bill(user['user_id'], customer_id, bill_number, bill_date, payment_mode_id, notes)
        return jsonify({'success': True, 'bill_id': bill_id, 'message': 'Bill created'})
    except ValueError as ve:
        return jsonify({'success': False, 'error': str(ve)}), 400
    except Exception as e:
        return _internal_error_response(e)

@app.route('/api/billing/add-item', methods=['POST'])
def add_bill_item():
    """Add item to bill"""
    user = get_session_user()
    if not user:
        return jsonify({'success': False, 'error': 'Authentication required'}), 401
    try:
        data = request.get_json() or {}
        bill_id = data.get('bill_id')
        item_id = data.get('item_id')
        quantity = data.get('quantity', 1)
        unit_price = data.get('unit_price', 0)
        gst_slab = data.get('gst_slab', 18)
        batch_number = data.get('batch_number')
        expiry_date = data.get('expiry_date')
        
        if not bill_id or not item_id:
            return jsonify({'success': False, 'error': 'bill_id and item_id are required'}), 400
        
        db = get_db()
        item_id = db.add_bill_item(bill_id, item_id, quantity, unit_price, gst_slab, batch_number, expiry_date)
        return jsonify({'success': True, 'bill_item_id': item_id, 'message': 'Item added to bill'})
    except ValueError as ve:
        return jsonify({'success': False, 'error': str(ve)}), 400
    except Exception as e:
        return _internal_error_response(e)

@app.route('/api/billing/remove-item', methods=['POST'])
def remove_bill_item():
    """Remove item from bill"""
    user = get_session_user()
    if not user:
        return jsonify({'success': False, 'error': 'Authentication required'}), 401
    try:
        data = request.get_json() or {}
        bill_item_id = data.get('bill_item_id')
        
        if not bill_item_id:
            return jsonify({'success': False, 'error': 'bill_item_id is required'}), 400
        
        db = get_db()
        db.remove_bill_item(bill_item_id)
        return jsonify({'success': True, 'message': 'Item removed from bill'})
    except ValueError as ve:
        return jsonify({'success': False, 'error': str(ve)}), 400
    except Exception as e:
        return _internal_error_response(e)

@app.route('/api/billing/bill/<int:bill_id>', methods=['GET'])
def get_bill(bill_id):
    """Get complete bill details"""
    user = get_session_user()
    if not user:
        return jsonify({'success': False, 'error': 'Authentication required'}), 401
    try:
        db = get_db()
        bill = db.get_bill(bill_id)
        if not bill:
            return jsonify({'success': False, 'error': 'Bill not found'}), 404
        return jsonify({'success': True, 'bill': bill})
    except Exception as e:
        return _internal_error_response(e)

@app.route('/api/billing/finalize-bill', methods=['POST'])
def finalize_bill():
    """Finalize bill with totals and check customer credit"""
    user = get_session_user()
    if not user:
        return jsonify({'success': False, 'error': 'Authentication required'}), 401
    try:
        data = request.get_json() or {}
        bill_id = data.get('bill_id')
        discount_amount = data.get('discount_amount', 0)
        discount_percent = data.get('discount_percent', 0)
        
        if not bill_id:
            return jsonify({'success': False, 'error': 'bill_id is required'}), 400
        
        db = get_db()
        bill_totals = db.finalize_bill(bill_id, discount_amount, discount_percent)
        return jsonify({'success': True, 'bill': bill_totals, 'message': 'Bill finalized'})
    except ValueError as ve:
        return jsonify({'success': False, 'error': str(ve)}), 400
    except Exception as e:
        return _internal_error_response(e)

@app.route('/api/billing/bills', methods=['GET'])
def get_user_bills():
    """Get bills for current user with pagination"""
    user = get_session_user()
    if not user:
        return jsonify({'success': False, 'error': 'Authentication required'}), 401
    try:
        limit = int(request.args.get('limit', 50))
        offset = int(request.args.get('offset', 0))
        customer_id = request.args.get('customer_id')
        
        db = get_db()
        bills = db.get_user_bills(user['user_id'], limit, offset, customer_id)
        return jsonify({'success': True, 'bills': bills})
    except Exception as e:
        return _internal_error_response(e)

@app.route('/api/billing/check-credit', methods=['POST'])
def check_customer_credit():
    """Check customer credit limit before billing"""
    user = get_session_user()
    if not user:
        return jsonify({'success': False, 'error': 'Authentication required'}), 401
    try:
        data = request.get_json() or {}
        customer_id = data.get('customer_id')
        proposed_amount = data.get('proposed_amount', 0)
        
        if not customer_id or proposed_amount <= 0:
            return jsonify({'success': False, 'error': 'customer_id and proposed_amount are required'}), 400
        
        db = get_db()
        result = db.check_customer_credit(customer_id, proposed_amount)
        return jsonify({'success': True, 'credit_check': result})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/optimize', methods=['POST'])
def optimize_inventory():
    """
    Run optimization on uploaded data or existing database inventory
    Supports two modes:
    - firstTime: Uses upload_id from CSV files
    - reoptimize: Uses current inventory and sales from database
    """
    try:
        data = request.get_json()
        mode = data.get('mode', 'firstTime')
        
        def _safe_num(value, default=0.0, min_value=None):
            try:
                if value is None:
                    return default
                if isinstance(value, str) and value.strip() == '':
                    return default
                number = float(value)
                if not math.isfinite(number):
                    return default
                if min_value is not None and number < min_value:
                    return default
                return number
            except Exception:
                return default

        if mode == 'reoptimize':
            # Re-optimize mode: Pull from database
            print("DEBUG: Re-optimize mode - using database inventory and sales")
            
            db = get_db()
            cursor = db.conn.cursor()
            uid = (get_session_user() or {}).get('user_id', 0)
            
            # Get current inventory from database
            cursor.execute('''
                SELECT item_name, unit_cost, current_stock, eoq, reorder_point, 
                       safety_stock, shelf_life_days, business_type
                FROM items WHERE user_id = ?
            ''', (uid,))
            
            items_data = []
            for row in cursor.fetchall():
                unit_cost = row[1] if row[1] and row[1] > 0 else 10  # Default unit cost if missing
                items_data.append({
                    'item_name': row[0],
                    'unit_cost': unit_cost,
                    'current_stock': row[2] or 0,
                    'demand': 0,  # Will be filled from sales data
                    'ordering_cost': 100,
                    'holding_cost_percent': 0.25,
                    'lead_time': 7,
                    'shelf_life_days': row[6]
                })
                print(f"DEBUG: Loaded from DB - {row[0]}: unit_cost={unit_cost}, stock={row[2]}")
            
            if not items_data:
                return jsonify({
                    'success': False,
                    'error': 'No inventory found in database. Please use First Time Setup to upload data.'
                }), 400
            
            # Get sales data from last 1 year
            cursor.execute('''
                SELECT item_name, sale_date, quantity
                FROM sales
                WHERE sale_date >= date('now', '-1 year') AND user_id = ?
                ORDER BY sale_date
            ''', (uid,))
            
            sales_rows = cursor.fetchall()
            
            if sales_rows:
                # Create DataFrame for forecasting
                import pandas as pd
                df_sales = pd.DataFrame(sales_rows, columns=['item_name', 'date', 'quantity_sold'])
                df_sales['date'] = pd.to_datetime(df_sales['date'])
                
                # Run forecasting
                from forecaster import DemandForecaster
                forecaster = DemandForecaster(df_sales)
                forecasts = forecaster.forecast_all_items(method='simple')
                
                # Map forecasted demand to items
                forecast_dict = {row['item_name']: {
                    'demand': row['annual_demand_forecast'],
                    'demand_std': row.get('demand_std', row['annual_demand_forecast'] * 0.2)
                } for _, row in forecasts.iterrows()}
                
                # Update items with forecasted demand
                for item in items_data:
                    item_name = item.get('item_name', '')
                    if item_name in forecast_dict:
                        forecast_demand = _safe_num(forecast_dict[item_name].get('demand'), default=100, min_value=0)
                        forecast_std = _safe_num(forecast_dict[item_name].get('demand_std'), default=max(forecast_demand * 0.2, 1), min_value=0)
                        item['demand'] = forecast_demand
                        item['demand_std'] = forecast_std
                    else:
                        # Default demand if no sales history
                        item['demand'] = 100
                        item['demand_std'] = 20
            else:
                # No sales history - use default demand
                print("WARNING: No sales history found, using default demand values")
                for item in items_data:
                    item['demand'] = 100
                    item['demand_std'] = 20
            
            business_type = data.get('business_type', 'general')
            budget = data.get('budget')
            ordering_strategy = data.get('ordering_strategy', 'eoq')
            
        else:
            # First time mode: Use uploaded CSV files
            if not data or 'upload_id' not in data:
                return jsonify({
                    'success': False,
                    'error': 'Missing upload_id for first time setup'
                }), 400
            
            session_user = get_session_user()
            uid = (session_user or {}).get('user_id')
            if not uid:
                return jsonify({'success': False, 'error': 'Authentication required'}), 401

            upload_id = _assert_upload_owner(data.get('upload_id'), uid, 'inventory')
            sales_history_id = data.get('sales_history_id')
            business_type = data.get('business_type', 'general')
            budget = data.get('budget')
            ordering_strategy = data.get('ordering_strategy', 'eoq')
            
            # Load processed data
            data_file = os.path.join(app.config['UPLOAD_FOLDER'], f"{upload_id}.json")
            
            if not os.path.exists(data_file):
                return jsonify({
                    'success': False,
                    'error': 'Data not found. Please upload file again.'
                }), 404
            
            with open(data_file, 'r') as f:
                items_data = json.load(f)
            
            # If sales history provided, use forecasting to predict demand (first time mode only)
            if sales_history_id:
                try:
                    import pandas as pd
                    from forecaster import DemandForecaster

                    safe_sales_history_id = _assert_upload_owner(sales_history_id, uid, 'sales_history')
                    
                    sales_file = os.path.join(app.config['UPLOAD_FOLDER'], f"{safe_sales_history_id}.csv")
                    if os.path.exists(sales_file):
                        df_sales = pd.read_csv(sales_file)
                        df_sales['date'] = pd.to_datetime(df_sales['date'])
                        
                        forecaster = DemandForecaster(df_sales)
                        forecasts = forecaster.forecast_all_items(method='simple')
                        
                        # Map forecasted demand to items
                        forecast_dict = {row['item_name']: {
                            'demand': row['annual_demand_forecast'],
                            'demand_std': row.get('demand_std', row['annual_demand_forecast'] * 0.2)
                        } for _, row in forecasts.iterrows()}
                        
                        # Update items with forecasted demand
                        print(f"DEBUG: Total items in inventory: {len(items_data)}")
                        print(f"DEBUG: Items in forecast_dict: {list(forecast_dict.keys())}")
                        
                        for item in items_data:
                            item_name = item.get('item_name', '')
                            demand_before = item.get('demand', 0)
                            
                            if item_name in forecast_dict:
                                item['demand'] = forecast_dict[item_name]['demand']
                                item['demand_std'] = forecast_dict[item_name]['demand_std']
                                print(f"MAPPED {item_name}: demand = {item['demand']}, std = {item.get('demand_std')}")
                            elif item['demand'] == 0:
                                # Use historical average if no specific forecast
                                item['demand'] = 100  # Default fallback
                                item['demand_std'] = 20  # 20% variation
                                print(f"WARNING: No forecast for {item_name}, using default 100")
                            else:
                                print(f"INFO: {item_name}: keeping existing demand = {item['demand']}")
                        
                        print(f"SUCCESS: Forecasting enabled: {len(forecast_dict)} items predicted")
                except Exception as e:
                    print(f"ERROR in forecasting: {str(e)}")
                    import traceback
                    traceback.print_exc()
        
        # Common optimization code for both modes starts here
        # Use medical optimizer if strategy is specified
        if ordering_strategy and ordering_strategy != 'eoq':
            from medical_optimizer import MedicalInventoryOptimizer
            
            results = []
            for item in items_data:
                result = MedicalInventoryOptimizer.optimize_with_strategy(item, ordering_strategy)
                resolved_item_name = (
                    result.get('item_name')
                    or item.get('item_name')
                    or item.get('name')
                    or item.get('generic_name')
                    or item.get('item_id')
                    or 'Unknown'
                )
                # Convert to match standard result format
                results.append({
                    'item_name': resolved_item_name,
                    'unit_cost': item.get('unit_cost', 0),
                    'current_stock': item.get('current_stock', 0),
                    'eoq': result['order_quantity'],
                    'reorder_point': result['reorder_point'],
                    'safety_stock': result['safety_stock'],
                    'total_annual_cost': result['total_annual_cost'],
                    'orders_per_year': result['orders_per_year'],
                    'days_between_orders': round(365 / result['orders_per_year'], 2) if result['orders_per_year'] > 0 else 0,
                    'average_inventory': round(result['order_quantity'] / 2 + result['safety_stock'], 2),
                    'ven_class': result['ven_class'],
                    'service_level': result['service_level'],
                    'recommendation': result['recommendation'],
                    'strategy_used': result['strategy_used']
                })
            
            print(f"Using {ordering_strategy} strategy with VEN classification")
        else:
            # Run standard EOQ optimization
            results = IndustryOptimizerFactory.batch_optimize(
                business_type,
                items_data,
                budget
            )
        
        # Calculate ABC analysis
        abc_results = calculate_abc_analysis(items_data)

        # Preserve critical source fields from uploaded/master data
        source_item_map = {item.get('item_name'): item for item in items_data}
        for result in results:
            source_item = source_item_map.get(result.get('item_name'), {})
            result['item_name'] = (
                result.get('item_name')
                or source_item.get('item_name')
                or source_item.get('name')
                or source_item.get('generic_name')
                or source_item.get('item_id')
                or 'Unknown'
            )
            result['eoq'] = round(_safe_num(result.get('eoq'), default=0, min_value=0), 2)
            result['reorder_point'] = round(_safe_num(result.get('reorder_point'), default=0, min_value=0), 2)
            result['safety_stock'] = round(_safe_num(result.get('safety_stock'), default=0, min_value=0), 2)
            result['orders_per_year'] = round(_safe_num(result.get('orders_per_year'), default=0, min_value=0), 2)
            result['total_annual_cost'] = round(_safe_num(result.get('total_annual_cost'), default=0, min_value=0), 2)
            result['unit_cost'] = round(_safe_num(result.get('unit_cost'), default=0, min_value=0), 2)
            result['current_stock'] = round(_safe_num(result.get('current_stock'), default=0, min_value=0), 2)
            if 'shelf_life_days' not in result or result.get('shelf_life_days') is None:
                result['shelf_life_days'] = source_item.get('shelf_life_days')
            if 'expiry_date' not in result or result.get('expiry_date') is None:
                result['expiry_date'] = source_item.get('expiry_date')
        
        # Calculate summary statistics
        total_eoq_cost = sum(r.get('total_annual_cost', 0) for r in results)
        total_orders = sum(r.get('orders_per_year', 0) for r in results)
        
        # Prepare response
        response = {
            'success': True,
            'optimization_results': results,
            'abc_analysis': abc_results,
            'ordering_strategy': ordering_strategy,
            'summary': {
                'total_items': len(results),
                'total_annual_cost': round(total_eoq_cost, 2),
                'total_orders_per_year': round(total_orders, 2),
                'business_type': business_type,
                'optimized_at': datetime.now().isoformat()
            },
            'recommendations': generate_recommendations(results, business_type)
        }
        
        return jsonify(response)
    
    except Exception as e:
        print(f"Optimization error: {traceback.format_exc()}")
        return _internal_error_response(e)


@app.route('/api/optimize-single', methods=['POST'])
def optimize_single_item():
    """
    Optimize a single item with custom parameters
    For testing or manual entry
    """
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({
                'success': False,
                'error': 'No data provided'
            }), 400
        
        business_type = data.get('business_type', 'general')
        
        # Create optimizer
        optimizer = IndustryOptimizerFactory.create_optimizer(business_type, data)
        result = optimizer.optimize()
        
        return jsonify({
            'success': True,
            'result': result
        })
    
    except Exception as e:
        return _internal_error_response(e)


# ================== NEW: DAILY INVENTORY MANAGEMENT ENDPOINTS ==================

@app.route('/api/dashboard', methods=['GET'])
def get_dashboard():
    """Get dashboard overview data"""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        dashboard_data = db.get_dashboard_data(uid)
        
        return jsonify({
            'success': True,
            'data': dashboard_data
        })
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/inventory', methods=['GET'])
def get_inventory():
    """Get all inventory items with current stock levels"""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        items = db.get_all_items(uid)
        
        return jsonify({
            'success': True,
            'items': items
        })
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/inventory/check', methods=['GET'])
def check_inventory():
    """Check if there's existing inventory in database"""
    try:
        db = get_db()
        cursor = db.conn.cursor()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor.execute('SELECT COUNT(*) as count FROM items WHERE user_id = ?', (uid,))
        result = cursor.fetchone()
        item_count = result[0]
        
        return jsonify({
            'success': True,
            'has_inventory': item_count > 0,
            'item_count': item_count
        })
    
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/inventory/clear', methods=['POST'])
def clear_inventory():
    """Clear all items from the inventory database"""
    try:
        db = get_db()
        cursor = db.conn.cursor()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor.execute('DELETE FROM items WHERE user_id = ?', (uid,))
        db.conn.commit()
        
        return jsonify({
            'success': True,
            'message': 'All inventory items cleared'
        })
    
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/inventory/load-from-optimization', methods=['POST'])
def load_inventory_from_optimization():
    """Load optimized results into active inventory database"""
    try:
        data = request.get_json()
        
        if not data or 'items' not in data:
            return jsonify({
                'success': False,
                'error': 'No items provided'
            }), 400
        
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        items_added = 0
        
        for item in data['items']:
            unit_cost = item.get('unit_cost', 0)
            print(f"DEBUG: Loading to DB - {item.get('item_name')}: unit_cost={unit_cost}")
            db.add_item({
                'item_name': item.get('item_name'),
                'business_type': data.get('business_type', 'general'),
                'unit_cost': unit_cost,
                'eoq': item.get('eoq', 0),
                'reorder_point': item.get('reorder_point', 0),
                'safety_stock': item.get('safety_stock', 0),
                'current_stock': item.get('current_stock', 0),
                'shelf_life_days': item.get('shelf_life_days'),
                'expiry_date': item.get('expiry_date')
            }, uid)
            items_added += 1
        
        # NEW: Also save sales history if this is from first-time setup
        sales_added = 0
        if 'sales_upload_id' in data and data['sales_upload_id']:
            safe_sales_upload_id = _assert_upload_owner(data['sales_upload_id'], uid, 'sales_history')
            sales_file = os.path.join(app.config['UPLOAD_FOLDER'], f"{safe_sales_upload_id}.csv")
            
            if os.path.exists(sales_file):
                try:
                    import pandas as pd
                    df_sales = pd.read_csv(sales_file)
                    
                    # Ensure required columns exist
                    if 'item_name' in df_sales.columns and 'date' in df_sales.columns and 'quantity_sold' in df_sales.columns:
                        cursor = db.conn.cursor()

                        df_sales['date'] = pd.to_datetime(df_sales['date'])
                        df_sales['item_name'] = df_sales['item_name'].astype(str).str.strip()
                        df_sales['quantity_sold'] = pd.to_numeric(df_sales['quantity_sold'], errors='coerce')
                        df_sales = df_sales.dropna(subset=['date', 'item_name', 'quantity_sold'])
                        df_sales = df_sales[df_sales['item_name'] != '']

                        has_unit_price = 'unit_price' in df_sales.columns
                        has_total_amount = 'total_amount' in df_sales.columns
                        
                        for _, row in df_sales.iterrows():
                            item_name = str(row['item_name']).strip()
                            sale_date = row['date'].strftime('%Y-%m-%d')
                            quantity = float(row['quantity_sold'])
                            unit_price = float(row['unit_price']) if has_unit_price and pd.notna(row['unit_price']) else None
                            total_amount = float(row['total_amount']) if has_total_amount and pd.notna(row['total_amount']) else None

                            cursor.execute('''
                                INSERT INTO sales (item_name, sale_date, quantity, unit_price, total_amount, user_id)
                                SELECT ?, ?, ?, ?, ?, ?
                                WHERE NOT EXISTS (
                                    SELECT 1 FROM sales
                                    WHERE user_id = ? AND item_name = ? AND sale_date = ? AND quantity = ?
                                )
                            ''', (item_name, sale_date, quantity, unit_price, total_amount, uid, uid, item_name, sale_date, quantity))

                            if cursor.rowcount == 1:
                                sales_added += 1
                        
                        db.conn.commit()
                        print(f"DEBUG: Saved {sales_added} sales transactions to database")
                    else:
                        print("WARNING: Sales CSV missing required columns")
                except Exception as sales_error:
                    print(f"ERROR saving sales history: {sales_error}")
        
        message = f'{items_added} items loaded into inventory'
        if sales_added > 0:
            message += f' and {sales_added} sales transactions saved'
        
        return jsonify({
            'success': True,
            'message': message,
            'items_added': items_added,
            'sales_added': sales_added
        })
    
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/sales/record', methods=['POST'])
def record_sale():
    """Record a sale transaction"""
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({
                'success': False,
                'error': 'No data provided'
            }), 400
        
        item_name = (data.get('item_name') or '').strip()
        quantity = data.get('quantity')
        unit_price = data.get('unit_price')
        sale_date = validate_iso_date(data.get('sale_date'), 'sale_date')

        if not item_name or quantity is None or unit_price is None:
            return jsonify({
                'success': False,
                'error': 'item_name, quantity, and unit_price are required'
            }), 400

        quantity = parse_positive_number(quantity, 'quantity')
        unit_price = parse_positive_number(unit_price, 'unit_price')
        
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        sale_id = db.record_sale(item_name, quantity, unit_price, sale_date, uid)
        
        # Get updated item
        item = db.get_item_by_name(item_name, uid)
        
        return jsonify({
            'success': True,
            'sale_id': sale_id,
            'message': f'Sale recorded. Current stock: {item["current_stock"]}',
            'current_stock': item['current_stock']
        })
    
    except ValueError as ve:
        return jsonify({
            'success': False,
            'error': str(ve)
        }), 400
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/purchases/record', methods=['POST'])
def record_purchase():
    """Record a purchase/stock receipt"""
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({
                'success': False,
                'error': 'No data provided'
            }), 400
        
        item_name = (data.get('item_name') or '').strip()
        quantity = data.get('quantity')
        unit_cost = data.get('unit_cost')
        supplier = (data.get('supplier') or '').strip() or None
        purchase_date = validate_iso_date(data.get('purchase_date'), 'purchase_date')
        expiry_date = validate_iso_date(data.get('expiry_date'), 'expiry_date')

        if not item_name or quantity is None or unit_cost is None:
            return jsonify({
                'success': False,
                'error': 'item_name, quantity, and unit_cost are required'
            }), 400

        quantity = parse_positive_number(quantity, 'quantity')
        unit_cost = parse_positive_number(unit_cost, 'unit_cost')

        if purchase_date and expiry_date and expiry_date < purchase_date:
            return jsonify({
                'success': False,
                'error': 'expiry_date cannot be earlier than purchase_date'
            }), 400
        
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        purchase_id = db.record_purchase(
            item_name, quantity, unit_cost, 
            supplier, purchase_date, expiry_date, uid
        )
        
        # Get updated item
        item = db.get_item_by_name(item_name, uid)
        
        return jsonify({
            'success': True,
            'purchase_id': purchase_id,
            'message': f'Purchase recorded. Current stock: {item["current_stock"]}',
            'current_stock': item['current_stock']
        })
    
    except ValueError as ve:
        return jsonify({
            'success': False,
            'error': str(ve)
        }), 400
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/reorder-items', methods=['GET'])
def get_reorder_items():
    """Get items that need reordering"""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        items = db.get_items_below_reorder_point(uid)
        
        return jsonify({
            'success': True,
            'items': items,
            'count': len(items)
        })
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/smart-order', methods=['POST'])
def smart_order_recommendations():
    """
    Generate smart ordering recommendations for items that need reordering
    Considers current stock levels, forecasts, budget constraints, and ordering strategy
    Works like a real-time shopkeeper assistant
    """
    try:
        data = request.get_json()
        budget = data.get('budget', 0)
        ordering_strategy = data.get('ordering_strategy', 'eoq')
        business_type = data.get('business_type', 'general')
        
        db = get_db()
        
        # Get items that need reordering (below reorder point)
        uid = (get_session_user() or {}).get('user_id', 0)
        reorder_items = db.get_items_below_reorder_point(uid)
        
        if not reorder_items:
            return jsonify({
                'success': True,
                'message': 'No items need reordering at this time',
                'recommendations': [],
                'total_cost': 0,
                'items_to_order': 0
            })
        
        recommendations = []
        total_estimated_cost = 0
        
        # Get recent sales data for forecasting (last 90 days)
        cursor = db.conn.cursor()
        cursor.execute('''
            SELECT item_name, sale_date, quantity
            FROM sales
            WHERE sale_date >= date('now', '-90 days') AND user_id = ?
            ORDER BY sale_date
        ''', (uid,))
        
        sales_rows = cursor.fetchall()
        
        # Create forecast data if we have sales history
        forecast_dict = {}
        if sales_rows:
            import pandas as pd
            df_sales = pd.DataFrame(sales_rows, columns=['item_name', 'date', 'quantity_sold'])
            df_sales['date'] = pd.to_datetime(df_sales['date'])
            
            from forecaster import DemandForecaster
            forecaster = DemandForecaster(df_sales)
            forecasts = forecaster.forecast_all_items(method='simple')
            
            # Create forecast lookup
            forecast_dict = {row['item_name']: {
                'forecasted_demand': row['annual_demand_forecast'],
                'daily_average': row['daily_average'],
                'demand_std': row.get('demand_std', row['annual_demand_forecast'] * 0.2)
            } for _, row in forecasts.iterrows()}
        
        for item in reorder_items:
            item_name = item['item_name']
            current_stock = item['current_stock'] or 0
            unit_cost = item['unit_cost'] or 0
            reorder_point = item['reorder_point'] or 0
            eoq = item['eoq'] or 0
            safety_stock = item['safety_stock'] or 0
            
            # Get forecasted demand or use historical average
            if item_name in forecast_dict:
                forecasted_demand = forecast_dict[item_name]['forecasted_demand']
                daily_demand = forecast_dict[item_name]['daily_average']
                demand_std = forecast_dict[item_name]['demand_std']
            else:
                # Fallback: use recent sales average or default
                cursor.execute('''
                    SELECT AVG(quantity) as avg_daily
                    FROM sales 
                    WHERE item_name = ? AND sale_date >= date('now', '-30 days') AND user_id = ?
                ''', (item_name, uid))
                avg_result = cursor.fetchone()
                daily_demand = avg_result['avg_daily'] if avg_result and avg_result['avg_daily'] else 10
                forecasted_demand = daily_demand * 365
                demand_std = forecasted_demand * 0.2
            
            # Calculate how much to order based on strategy
            if ordering_strategy == 'eoq':
                # Use pre-calculated EOQ
                order_quantity = eoq
            elif ordering_strategy in ['periodic_monthly', 'periodic_quarterly', 'periodic_biannual', 'min_max', 'ven_critical']:
                # Use forecasted demand with strategy
                from medical_optimizer import MedicalInventoryOptimizer
                item_data = {
                    'item_name': item_name,
                    'demand': forecasted_demand,
                    'demand_std': demand_std,
                    'unit_cost': unit_cost,
                    'current_stock': current_stock,
                    'ordering_cost': 100,
                    'holding_cost': unit_cost * 0.2,
                    'lead_time': 7
                }
                result = MedicalInventoryOptimizer.optimize_with_strategy(item_data, ordering_strategy)
                order_quantity = result['order_quantity']
            else:
                # Default: order up to EOQ level
                order_quantity = eoq
            
            # Adjust for current stock level
            # Order enough to reach target level (EOQ + safety stock)
            target_stock = order_quantity + safety_stock
            shortage = max(0, target_stock - current_stock)
            
            # If budget constrained, adjust order quantity
            if budget > 0:
                max_affordable = budget // unit_cost if unit_cost > 0 else 0
                order_quantity = min(order_quantity, max_affordable, shortage)
            
            # Calculate estimated cost
            estimated_cost = order_quantity * unit_cost
            
            # Only recommend if we can order something
            if order_quantity > 0 and estimated_cost > 0:
                recommendation = {
                    'item_name': item_name,
                    'current_stock': current_stock,
                    'reorder_point': reorder_point,
                    'recommended_order_quantity': round(order_quantity, 2),
                    'unit_cost': unit_cost,
                    'estimated_cost': round(estimated_cost, 2),
                    'forecasted_daily_demand': round(daily_demand, 2),
                    'forecasted_annual_demand': round(forecasted_demand, 2),
                    'target_stock_level': round(target_stock, 2),
                    'urgency': 'CRITICAL' if current_stock == 0 else 'HIGH' if current_stock <= safety_stock else 'MEDIUM',
                    'reason': f"Stock below reorder point. Forecasted demand: {round(daily_demand, 1)} units/day",
                    'ordering_strategy': ordering_strategy
                }
                
                recommendations.append(recommendation)
                total_estimated_cost += estimated_cost
        
        # Sort by urgency and cost
        urgency_order = {'CRITICAL': 0, 'HIGH': 1, 'MEDIUM': 2}
        recommendations.sort(key=lambda x: (urgency_order.get(x['urgency'], 3), -x['estimated_cost']))
        
        # Apply budget constraint if specified
        if budget > 0 and total_estimated_cost > budget:
            # Prioritize critical items first, then scale down others
            prioritized_recs = []
            remaining_budget = budget
            
            for rec in recommendations:
                if rec['urgency'] == 'CRITICAL' and rec['estimated_cost'] <= remaining_budget:
                    prioritized_recs.append(rec)
                    remaining_budget -= rec['estimated_cost']
                elif rec['urgency'] == 'CRITICAL':
                    # Scale down critical items if needed
                    affordable_qty = remaining_budget // rec['unit_cost']
                    if affordable_qty > 0:
                        scaled_rec = rec.copy()
                        scaled_rec['recommended_order_quantity'] = affordable_qty
                        scaled_rec['estimated_cost'] = affordable_qty * rec['unit_cost']
                        prioritized_recs.append(scaled_rec)
                        remaining_budget = 0
                        break
            
            # Add high priority items if budget remains
            for rec in recommendations:
                if rec['urgency'] == 'HIGH' and rec['estimated_cost'] <= remaining_budget and rec not in prioritized_recs:
                    prioritized_recs.append(rec)
                    remaining_budget -= rec['estimated_cost']
            
            recommendations = prioritized_recs
            total_estimated_cost = sum(r['estimated_cost'] for r in recommendations)
        
        return jsonify({
            'success': True,
            'recommendations': recommendations,
            'summary': {
                'items_to_order': len(recommendations),
                'total_estimated_cost': round(total_estimated_cost, 2),
                'budget_constraint': budget,
                'budget_utilized_percent': round((total_estimated_cost / budget * 100), 2) if budget > 0 else 0,
                'ordering_strategy': ordering_strategy,
                'generated_at': datetime.now().isoformat()
            }
        })
    
    except Exception as e:
        print(f"Smart order error: {traceback.format_exc()}")
        return _internal_error_response(e)


@app.route('/api/alerts', methods=['GET'])
def get_alerts():
    """Get active alerts"""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        alerts = db.get_active_alerts(uid)
        
        return jsonify({
            'success': True,
            'alerts': alerts,
            'count': len(alerts)
        })
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/alerts/<int:alert_id>/read', methods=['POST'])
def mark_alert_read(alert_id):
    """Mark an alert as read"""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        db.mark_alert_read(alert_id, uid)
        
        return jsonify({
            'success': True,
            'message': 'Alert marked as read'
        })
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/sales/recent', methods=['GET'])
def get_recent_sales():
    """Get recent sales transactions"""
    try:
        days = request.args.get('days', 7, type=int)
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        sales = db.get_recent_sales(days, uid)
        
        return jsonify({
            'success': True,
            'sales': sales,
            'count': len(sales)
        })
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/purchases/recent', methods=['GET'])
def get_recent_purchases():
    """Get recent purchase transactions"""
    try:
        days = request.args.get('days', 7, type=int)
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        purchases = db.get_recent_purchases(days, uid)
        
        return jsonify({
            'success': True,
            'purchases': purchases,
            'count': len(purchases)
        })
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/inventory/<path:item_name>/details', methods=['GET'])
def get_item_details(item_name):
    """Get detailed information for a specific inventory item"""
    try:
        db = get_db()
        cursor = db.conn.cursor()
        uid = (get_session_user() or {}).get('user_id', 0)

        # Get item with expiry data
        cursor.execute('''
            SELECT i.*,
                COALESCE(
                    p.next_expiry_date,
                    i.expiry_date,
                    CASE WHEN i.shelf_life_days IS NOT NULL
                         THEN date(i.created_at, '+' || i.shelf_life_days || ' days')
                         ELSE NULL END
                ) AS next_expiry_date,
                CASE
                    WHEN COALESCE(
                        p.next_expiry_date, i.expiry_date,
                        CASE WHEN i.shelf_life_days IS NOT NULL
                             THEN date(i.created_at, '+' || i.shelf_life_days || ' days')
                             ELSE NULL END
                    ) IS NOT NULL
                    THEN CAST(julianday(COALESCE(
                        p.next_expiry_date, i.expiry_date,
                        CASE WHEN i.shelf_life_days IS NOT NULL
                             THEN date(i.created_at, '+' || i.shelf_life_days || ' days')
                             ELSE NULL END
                    )) - julianday('now') AS INTEGER)
                    ELSE NULL
                END AS days_to_expiry
            FROM items i
            LEFT JOIN (
                SELECT item_name, MIN(expiry_date) AS next_expiry_date
                FROM purchases
                WHERE expiry_date IS NOT NULL AND TRIM(expiry_date) != ''
                GROUP BY item_name
            ) p ON p.item_name = i.item_name
            WHERE i.item_name = ? AND i.user_id = ?
        ''', (item_name, uid))
        row = cursor.fetchone()
        if not row:
            return jsonify({'success': False, 'error': 'Item not found'}), 404
        item = dict(row)

        # Sales trend last 90 days
        sales_trend = db.get_sales_trend(item_name, 90, uid)

        # Recent individual sales (last 20 transactions) — join items for unit_cost fallback
        cursor.execute('''
            SELECT s.sale_id, s.item_name, s.quantity,
                COALESCE(NULLIF(s.unit_price, 0), i.unit_cost) AS unit_price,
                CASE
                    WHEN COALESCE(NULLIF(s.total_amount, 0), 0) > 0 THEN s.total_amount
                    ELSE s.quantity * COALESCE(NULLIF(s.unit_price, 0), i.unit_cost, 0)
                END AS total_amount,
                s.sale_date
            FROM sales s
            LEFT JOIN items i ON i.item_name = s.item_name
            WHERE s.item_name = ? AND s.user_id = ?
            ORDER BY s.sale_date DESC, s.created_at DESC LIMIT 20
        ''', (item_name, uid))
        recent_sales = [dict(r) for r in cursor.fetchall()]

        # Recent purchases (last 15 transactions) — join items for unit_cost fallback
        cursor.execute('''
            SELECT p.purchase_id, p.item_name, p.quantity,
                COALESCE(NULLIF(p.unit_cost, 0), i.unit_cost) AS unit_cost,
                CASE
                    WHEN COALESCE(NULLIF(p.total_amount, 0), 0) > 0 THEN p.total_amount
                    ELSE p.quantity * COALESCE(NULLIF(p.unit_cost, 0), i.unit_cost, 0)
                END AS total_amount,
                p.purchase_date, p.supplier
            FROM purchases p
            LEFT JOIN items i ON i.item_name = p.item_name
            WHERE p.item_name = ? AND p.user_id = ?
            ORDER BY p.purchase_date DESC, p.created_at DESC LIMIT 15
        ''', (item_name, uid))
        recent_purchases = [dict(r) for r in cursor.fetchall()]

        # Stats
        total_qty_90d = sum(s['total_quantity'] for s in sales_trend)
        days_with_sales = len([s for s in sales_trend if s['total_quantity'] > 0])
        avg_daily = round(total_qty_90d / max(days_with_sales, 1), 2) if days_with_sales > 0 else 0
        days_of_stock = round(item['current_stock'] / avg_daily, 1) if avg_daily > 0 else None
        inventory_value = round((item['current_stock'] or 0) * (item['unit_cost'] or 0), 2)

        return jsonify({
            'success': True,
            'item': item,
            'sales_trend': sales_trend,
            'recent_sales': recent_sales,
            'recent_purchases': recent_purchases,
            'stats': {
                'avg_daily_sales': avg_daily,
                'days_of_stock': days_of_stock,
                'total_sales_90d': round(total_qty_90d, 2),
                'inventory_value': inventory_value
            }
        })
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/item/<string:item_name>/trend', methods=['GET'])
def get_item_trend(item_name):
    """Get sales trend for an item"""
    try:
        days = request.args.get('days', 30, type=int)
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        trend = db.get_sales_trend(item_name, days, uid)
        
        return jsonify({
            'success': True,
            'item_name': item_name,
            'trend': trend
        })
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/item/<string:item_name>/history', methods=['GET'])
def get_item_history(item_name):
    """Get stock movement history for an item"""
    try:
        limit = request.args.get('limit', 50, type=int)
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        history = db.get_stock_movement_history(item_name, limit, uid)
        
        return jsonify({
            'success': True,
            'item_name': item_name,
            'history': history
        })
    except Exception as e:
        return _internal_error_response(e)


# ================== END: DAILY INVENTORY MANAGEMENT ENDPOINTS ==================


def generate_recommendations(results, business_type):
    """Generate actionable recommendations based on results"""
    recommendations = []
    
    # Get industry template
    template = get_industry_template(business_type)
    recommendations.extend(template.get('recommendations', []))
    
    # Analyze results for specific recommendations
    high_cost_items = [r for r in results if r.get('total_annual_cost', 0) > 10000]
    if high_cost_items:
        recommendations.append(
            f"Focus on {len(high_cost_items)} high-cost items - they represent significant savings potential"
        )
    
    # Check for items with high order frequency
    frequent_orders = [r for r in results if r.get('orders_per_year', 0) > 50]
    if frequent_orders:
        recommendations.append(
            f"{len(frequent_orders)} items require very frequent ordering - consider negotiating better terms with suppliers"
        )
    
    # Check safety stock levels
    high_safety_stock = [r for r in results if r.get('safety_stock', 0) > r.get('eoq', 1) * 0.5]
    if high_safety_stock:
        recommendations.append(
            f"{len(high_safety_stock)} items have high safety stock requirements - review demand variability"
        )
    
    return recommendations


@app.route('/api/export/<upload_id>', methods=['GET'])
def export_results(upload_id):
    """Export optimization results"""
    try:
        data_file = os.path.join(app.config['UPLOAD_FOLDER'], f"{upload_id}_results.json")
        
        if os.path.exists(data_file):
            with open(data_file, 'r') as f:
                results = json.load(f)
            return jsonify({
                'success': True,
                'results': results
            })
        else:
            return jsonify({
                'success': False,
                'error': 'Results not found'
            }), 404
    
    except Exception as e:
        return _internal_error_response(e)


@app.errorhandler(413)
def too_large(e):
    """Handle file too large error"""
    return jsonify({
        'success': False,
        'error': 'File too large. Maximum size is 16MB.'
    }), 413


@app.errorhandler(404)
def not_found(e):
    """Handle 404 errors"""
    return jsonify({
        'success': False,
        'error': 'Endpoint not found'
    }), 404


@app.errorhandler(500)
def internal_error(e):
    """Handle 500 errors"""
    return jsonify({
        'success': False,
        'error': 'Internal server error'
    }), 500


if __name__ == '__main__':
    host = os.getenv('HOST', '0.0.0.0')
    port = int(os.getenv('PORT', '5000'))
    debug_mode = os.getenv('FLASK_DEBUG', '0') == '1'
    access_url = f'http://localhost:{port}'

    print("=" * 60)
    print("OptiSolve - Inventory Optimization Platform")
    print("=" * 60)
    print("\nServer starting...")
    print(f"Access the application at: {access_url}")
    print("\nPress Ctrl+C to stop the server")
    print("=" * 60)
    
    # Initialize database and seed admin if configured
    _startup_db = InventoryDatabase()
    admin_email = os.getenv('ADMIN_EMAIL', '').strip()
    admin_password = os.getenv('ADMIN_PASSWORD', '').strip()
    admin_name = os.getenv('ADMIN_NAME', 'Admin').strip()
    if admin_email and admin_password:
        try:
            _startup_db.seed_admin_user(admin_email, generate_password_hash(admin_password), admin_name)
            print(f"Admin account ready: {admin_email}")
        except Exception as seed_err:
            print(f"Warning: Could not seed admin account: {seed_err}")
    _startup_db.close()
    
    # Open browser automatically only on first run (not on reloads)
    import os
    if os.environ.get('WERKZEUG_RUN_MAIN') == 'true':
        # This means we're in the reloader, don't open browser
        pass
    else:
        # First run only - open browser
        def open_browser():
            threading.Timer(1.5, lambda: webbrowser.open(access_url)).start()
        open_browser()
    
    app.run(debug=debug_mode, host=host, port=port)
