"""
Flask Backend API for OptiSolve
Handles file uploads, optimization requests, and results
"""

from flask import Flask, request, jsonify, send_from_directory, session, g, Response, redirect, send_file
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
import time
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
app.config['SEND_FILE_MAX_AGE_DEFAULT'] = 0  # Never cache static files in dev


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
    import traceback as _tb
    tb_str = _tb.format_exc()
    app.logger.exception('Unhandled API exception: %s', str(exc))
    # In debug mode, include traceback in response so we can diagnose errors
    if app.debug:
        return jsonify({'success': False, 'error': message, 'debug_traceback': tb_str, 'exception': str(exc)}), 500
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


def parse_non_negative_number(value, field_name):
    """Validate and parse a non-negative numeric field"""
    try:
        numeric_value = float(value)
    except (TypeError, ValueError):
        raise ValueError(f'{field_name} must be a valid number')

    if numeric_value < 0:
        raise ValueError(f'{field_name} cannot be negative')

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
        conn = db.conn
        cursor = conn.cursor()
        # Get from system_users (where signup users are stored)
        cursor.execute('SELECT * FROM system_users WHERE user_id = ?', (user_id,))
        user_row = cursor.fetchone()
        user = dict(user_row) if user_row else None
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


def _dashboard_route_for_user(user):
    """Return dashboard route based on user role."""
    role = (user or {}).get('role', 'owner')
    if role in ('Admin', 'admin', 'super-admin', 'founder'):
        return '/system-dashboard'
    return '/shop-dashboard'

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
        '/api/auth/me',
        '/api/auth/signup'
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
    """Serve the active landing page and redirect authenticated users to dashboard"""
    user = get_session_user()
    if user:
        return redirect(_dashboard_route_for_user(user))
    return send_from_directory(app.static_folder, 'homepage.html')


@app.route('/homepage')
def homepage():
    """Serve the Phase 1 homepage with role selection"""
    user = get_session_user()
    if user:
        return redirect(_dashboard_route_for_user(user))
    return send_from_directory(app.static_folder, 'homepage.html')


@app.route('/signup-success')
def signup_success():
    """Show signup success page before redirect to dashboard"""
    return send_from_directory(app.static_folder, 'signup-success.html')


# Phase 0 System Pages
@app.route('/system-dashboard')
def system_dashboard():
    """Serve Phase 0 dashboard"""
    return send_from_directory(app.static_folder, 'system-dashboard.html')


@app.route('/system-company')
def system_company():
    """Serve Phase 0 company profile page"""
    return send_from_directory(app.static_folder, 'system-company.html')


@app.route('/system-shops')
def system_shops():
    """Serve Phase 0 shops management page"""
    return send_from_directory(app.static_folder, 'system-shops.html')


@app.route('/system-users')
def system_users():
    """Serve Phase 0 users management page"""
    return send_from_directory(app.static_folder, 'system-users.html')


@app.route('/system-roles')
def system_roles():
    """Serve Phase 0 roles management page"""
    return send_from_directory(app.static_folder, 'system-roles.html')


@app.route('/system-config')
def system_config():
    """Serve Phase 0 configuration page"""
    return send_from_directory(app.static_folder, 'system-config.html')


# Phase 1 Shop Pages
@app.route('/shop-dashboard')
def shop_dashboard():
    """Serve Phase 1 shop dashboard page"""
    return send_from_directory(app.static_folder, 'shop-dashboard.html')


@app.route('/system-analytics')
def system_analytics():
    """Serve admin analytics dashboard (founder/super-admin only)"""
    return send_from_directory(app.static_folder, 'system-analytics.html')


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

        # Get user from system_users table (where we create signup users)
        db = get_db()
        conn = db.conn
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM system_users WHERE email = ?', (email,))
        user_row = cursor.fetchone()
        
        if not user_row:
            return jsonify({'success': False, 'error': 'Invalid email or password'}), 401
        
        user = dict(user_row)
        
        # Check password
        if not check_password_hash(user.get('password_hash', ''), password):
            return jsonify({'success': False, 'error': 'Invalid email or password'}), 401
        
        # Check if user is active
        if int(user.get('is_active', 0)) != 1:
            return jsonify({'success': False, 'error': 'This account is disabled'}), 403

        # Login successful
        session.clear()
        session.permanent = True
        session['user_id'] = user['user_id']
        
        # Update last login
        cursor.execute('UPDATE system_users SET last_login = CURRENT_TIMESTAMP WHERE user_id = ?', (user['user_id'],))
        conn.commit()

        return jsonify({
            'success': True,
            'message': 'Login successful',
            'user': {
                'user_id': user['user_id'],
                'full_name': user['full_name'],
                'email': user['email'],
                'phone': user.get('phone'),
                'role': user['role'],
                'shop_id': user['shop_id']
            }
        })
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/auth/signup', methods=['POST'])
def signup_user():
    """Signup new shop owner"""
    try:
        data = request.get_json() or {}
        name = (data.get('name') or '').strip()
        email = (data.get('email') or '').strip().lower()
        phone = (data.get('phone') or '').strip()
        password = data.get('password') or ''
        shop_name = (data.get('shop_name') or '').strip()

        # Validation
        if not name or len(name) < 3:
            return jsonify({'success': False, 'message': 'Name must be at least 3 characters'}), 400
        
        if not email or '@' not in email:
            return jsonify({'success': False, 'message': 'Please provide a valid email'}), 400
        
        if not phone or len(phone) < 10:
            return jsonify({'success': False, 'message': 'Phone number must be at least 10 digits'}), 400
        
        if not password or len(password) < 6:
            return jsonify({'success': False, 'message': 'Password must be at least 6 characters'}), 400
        
        if not shop_name or len(shop_name) < 2:
            return jsonify({'success': False, 'message': 'Shop name is required'}), 400

        db = get_db()
        
        # Check if email already exists
        existing_user = db.get_user_by_email(email)
        if existing_user:
            return jsonify({'success': False, 'message': 'Email already registered'}), 409
        
        # Get or create shop (scoped to owner email)
        conn = db.conn
        cursor = conn.cursor()
        
        # Each owner gets their own shop instance
        # Even if multiple owners have shop with same name, they're separate
        # Shop will be created fresh for this owner
        cursor.execute(
            '''INSERT INTO shops (user_id, shop_name, location, is_active, created_at, updated_at)
               VALUES (?, ?, ?, 1, datetime('now'), datetime('now'))''',
            (1, shop_name, 'Not specified')  # Always create new shop for this owner
        )
        shop_id = cursor.lastrowid
        conn.commit()

        # Create new user (always as owner role)
        password_hash = generate_password_hash(password)
        cursor.execute(
            '''INSERT INTO system_users 
               (company_id, shop_id, full_name, email, phone, password_hash, role, is_active, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, 1, datetime('now'), datetime('now'))''',
            (1, shop_id, name, email, phone, password_hash, 'owner')  # company_id=1 for default company
        )
        new_user_id = cursor.lastrowid
        conn.commit()

        # Auto-login the new user
        session.clear()
        session.permanent = True
        session['user_id'] = new_user_id

        return jsonify({
            'success': True,
            'message': 'Account created successfully',
            'user': {
                'user_id': new_user_id,
                'full_name': name,
                'email': email,
                'phone': phone,
                'role': 'owner',
                'shop_id': shop_id
            }
        }), 201

    except Exception as e:
        return _internal_error_response(e, 'Signup failed')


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


# ==================== PHASE 0: SYSTEM ADMINISTRATION ENDPOINTS ====================

@app.route('/api/v1/company', methods=['GET'])
def get_company():
    """Get company information"""
    user = get_session_user()
    if not user:
        return jsonify({'success': False, 'error': 'Authentication required'}), 401
    
    try:
        db = get_db()
        cursor = db.conn.cursor()
        cursor.execute('''
            SELECT * FROM companies WHERE user_id = ?
        ''', (user['user_id'],))
        company = cursor.fetchone()
        
        if company:
            return jsonify({'success': True, 'data': dict(company)})
        else:
            return jsonify({'success': False, 'error': 'Company not found'}), 404
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/v1/company', methods=['PUT'])
def update_company():
    """Create or update company information"""
    user = get_session_user()
    if not user:
        return jsonify({'success': False, 'error': 'Authentication required'}), 401
    
    try:
        data = request.get_json()
        db = get_db()
        cursor = db.conn.cursor()
        
        # Check if company exists
        cursor.execute('SELECT company_id FROM companies WHERE user_id = ?', (user['user_id'],))
        existing = cursor.fetchone()
        
        if existing:
            # Update
            cursor.execute('''
                UPDATE companies SET 
                business_name=?, owner_name=?, email=?, phone=?, business_type=?,
                gst_number=?, pan_number=?, address=?, city=?, state=?, pincode=?,
                drug_license_number=?, license_validity_date=?, bank_name=?, 
                account_number=?, ifsc_code=?, account_holder=?, updated_at=CURRENT_TIMESTAMP
                WHERE user_id = ?
            ''', (
                data.get('business_name'), data.get('owner_name'), data.get('email'), 
                data.get('phone'), data.get('business_type'), data.get('gst_number'),
                data.get('pan_number'), data.get('address'), data.get('city'), 
                data.get('state'), data.get('pincode'), data.get('drug_license_number'),
                data.get('license_validity_date'), data.get('bank_name'), 
                data.get('account_number'), data.get('ifsc_code'), data.get('account_holder'),
                user['user_id']
            ))
        else:
            # Create
            cursor.execute('''
                INSERT INTO companies 
                (user_id, business_name, owner_name, email, phone, business_type,
                 gst_number, pan_number, address, city, state, pincode,
                 drug_license_number, license_validity_date, bank_name, 
                 account_number, ifsc_code, account_holder) 
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                user['user_id'], data.get('business_name'), data.get('owner_name'), 
                data.get('email'), data.get('phone'), data.get('business_type'),
                data.get('gst_number'), data.get('pan_number'), data.get('address'),
                data.get('city'), data.get('state'), data.get('pincode'),
                data.get('drug_license_number'), data.get('license_validity_date'), 
                data.get('bank_name'), data.get('account_number'), 
                data.get('ifsc_code'), data.get('account_holder')
            ))
        
        db.conn.commit()
        return jsonify({'success': True, 'message': 'Company updated successfully'})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/v1/shops', methods=['GET'])
def get_shops():
    """Get all shops for user"""
    user = get_session_user()
    if not user:
        return jsonify({'success': False, 'error': 'Authentication required'}), 401
    
    try:
        db = get_db()
        cursor = db.conn.cursor()
        include_inactive = request.args.get('include_inactive', '0') == '1'
        
        query = 'SELECT * FROM shops WHERE user_id = ?'
        params = [user['user_id']]
        
        if not include_inactive:
            query += ' AND is_active = 1'
        
        cursor.execute(query + ' ORDER BY shop_name', params)
        shops = [dict(row) for row in cursor.fetchall()]
        
        return jsonify({'success': True, 'data': shops})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/v1/shops', methods=['POST'])
def create_shop():
    """Create a new shop"""
    user = get_session_user()
    if not user:
        return jsonify({'success': False, 'error': 'Authentication required'}), 401
    
    try:
        data = request.get_json()
        db = get_db()
        cursor = db.conn.cursor()
        
        cursor.execute('''
            INSERT INTO shops 
            (user_id, shop_name, location, manager_name, phone, address,
             city, state, pincode, drug_license_number, license_validity_date, is_active)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            user['user_id'], data.get('shop_name'), data.get('location'),
            data.get('manager_name'), data.get('phone'), data.get('address'),
            data.get('city'), data.get('state'), data.get('pincode'),
            data.get('drug_license_number'), data.get('license_validity_date'), 1
        ))
        
        db.conn.commit()
        shop_id = cursor.lastrowid
        
        return jsonify({'success': True, 'shop_id': shop_id, 'message': 'Shop created'}), 201
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/v1/users', methods=['GET'])
def get_users():
    """Get system users"""
    user = get_session_user()
    if not user:
        return jsonify({'success': False, 'error': 'Authentication required'}), 401
    
    try:
        db = get_db()
        cursor = db.conn.cursor()
        
        cursor.execute('''SELECT company_id FROM companies WHERE user_id = ?''', (user['user_id'],))
        company = cursor.fetchone()
        if not company:
            return jsonify({'success': True, 'data': []})
        
        cursor.execute('''
            SELECT * FROM system_users WHERE company_id = ? ORDER BY full_name
        ''', (company['company_id'],))
        
        users = [dict(row) for row in cursor.fetchall()]
        return jsonify({'success': True, 'data': users})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/v1/users', methods=['POST'])
def create_user():
    """Create a new system user (staff)"""
    user = get_session_user()
    if not user:
        return jsonify({'success': False, 'error': 'Authentication required'}), 401
    
    try:
        data = request.get_json()
        db = get_db()
        cursor = db.conn.cursor()
        
        # Get company_id
        cursor.execute('SELECT company_id FROM companies WHERE user_id = ?', (user['user_id'],))
        company = cursor.fetchone()
        if not company:
            return jsonify({'success': False, 'error': 'Company not found'}), 404
        
        # Generate temporary password
        import secrets
        temp_password = secrets.token_urlsafe(12)
        
        cursor.execute('''
            INSERT INTO system_users 
            (company_id, full_name, email, phone, password_hash, role, shop_id, is_active)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            company['company_id'], data.get('full_name'), data.get('email'),
            data.get('phone'), generate_password_hash(temp_password), 
            data.get('role', 'pharmacist'), data.get('shop_id'), 1
        ))
        
        db.conn.commit()
        user_id = cursor.lastrowid
        
        return jsonify({
            'success': True, 
            'user_id': user_id,
            'temporary_password': temp_password,
            'message': 'User created with temporary password'
        }), 201
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/v1/config', methods=['GET'])
def get_config():
    """Get system configuration"""
    user = get_session_user()
    if not user:
        return jsonify({'success': False, 'error': 'Authentication required'}), 401
    
    try:
        db = get_db()
        cursor = db.conn.cursor()
        
        cursor.execute('SELECT * FROM system_settings WHERE category = ?', ('general',))
        settings = {row['setting_key']: row['setting_value'] for row in cursor.fetchall()}
        
        return jsonify({'success': True, 'data': settings})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/v1/config/gst-slabs', methods=['GET'])
def get_gst_slabs():
    """Get GST slab configuration"""
    user = get_session_user()
    if not user:
        return jsonify({'success': False, 'error': 'Authentication required'}), 401
    
    try:
        db = get_db()
        cursor = db.conn.cursor()
        
        cursor.execute('''
            SELECT slab_id, gst_percent, category, description, is_active 
            FROM gst_slabs WHERE user_id = ? AND is_active = 1 
            ORDER BY gst_percent
        ''', (user['user_id'],))
        
        slabs = [dict(row) for row in cursor.fetchall()]
        return jsonify({'success': True, 'data': slabs})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/v1/dashboard/metrics', methods=['GET'])
def get_dashboard_metrics():
    """Get system dashboard metrics"""
    user = get_session_user()
    if not user:
        return jsonify({'success': False, 'error': 'Authentication required'}), 401
    
    try:
        db = get_db()
        cursor = db.conn.cursor()
        
        # Get company
        cursor.execute('SELECT company_id FROM companies WHERE user_id = ?', (user['user_id'],))
        company = cursor.fetchone()
        
        if not company:
            return jsonify({'success': True, 'data': {
                'total_users': 0,
                'active_shops': 0,
                'total_items': 0,
                'total_sales': 0
            }})
        
        # Count users
        cursor.execute('SELECT COUNT(*) as cnt FROM system_users WHERE company_id = ?', 
                      (company['company_id'],))
        user_count = cursor.fetchone()['cnt']
        
        # Count shops
        cursor.execute('SELECT COUNT(*) as cnt FROM shops WHERE user_id = ? AND is_active = 1',
                      (user['user_id'],))
        shop_count = cursor.fetchone()['cnt']
        
        # Count items
        cursor.execute('SELECT COUNT(*) as cnt FROM items WHERE user_id = ?',
                      (user['user_id'],))
        item_count = cursor.fetchone()['cnt']
        
        # Sum sales
        cursor.execute('SELECT COALESCE(SUM(total_amount), 0) as total FROM sales WHERE user_id = ?',
                      (user['user_id'],))
        sales_total = cursor.fetchone()['total']
        
        return jsonify({'success': True, 'data': {
            'total_users': user_count,
            'active_shops': shop_count,
            'total_items': item_count,
            'total_sales': round(sales_total, 2)
        }})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/v1/dashboard/alerts', methods=['GET'])
def get_dashboard_alerts():
    """Get system alerts"""
    user = get_session_user()
    if not user:
        return jsonify({'success': False, 'error': 'Authentication required'}), 401
    
    try:
        db = get_db()
        cursor = db.conn.cursor()
        
        alerts = []
        
        # Check license expiry
        cursor.execute('''
            SELECT business_name, license_validity_date FROM companies 
            WHERE user_id = ?
        ''', (user['user_id'],))
        company = cursor.fetchone()
        
        if company and company['license_validity_date']:
            from datetime import date
            license_date = datetime.strptime(company['license_validity_date'], '%Y-%m-%d').date()
            days_left = (license_date - date.today()).days
            
            if days_left < 30 and days_left >= 0:
                alerts.append({
                    'type': 'warning',
                    'message': f'License expires in {days_left} days',
                    'severity': 'high'
                })
            elif days_left < 0:
                alerts.append({
                    'type': 'error',
                    'message': 'License has expired',
                    'severity': 'critical'
                })
        
        return jsonify({'success': True, 'data': alerts})
    except Exception as e:
        return _internal_error_response(e)


# ==================== END PHASE 0 ENDPOINTS ====================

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

            # Pre-insert items into DB so they appear in inventory tab immediately
            if uid:
                try:
                    _db = get_db()
                    _cur = _db.conn.cursor()
                    # Also read the raw CSV for extra pharmacy columns that df_processed may not carry
                    _raw_lookup = {}
                    if filename.endswith('.csv'):
                        try:
                            import csv as _csv
                            with open(file_path, newline='', encoding='utf-8') as _cf:
                                for _row in _csv.DictReader(_cf):
                                    _raw_lookup[str(_row.get('item_name', '')).strip()] = _row
                        except Exception:
                            pass

                    for _rec in df_processed.to_dict('records'):
                        _name = str(_rec.get('item_name', '')).strip()
                        if not _name:
                            continue
                        # Pull pharmacy-specific cols from raw CSV row if available
                        _raw = _raw_lookup.get(_name, {})
                        _unit_type  = str(_raw.get('unit_type')  or _rec.get('unit_type')  or 'unit').strip()
                        _pack_size  = int(float(_raw.get('pack_size')  or _rec.get('pack_size')  or 1))
                        _sell_price = _raw.get('selling_price_per_unit') or _rec.get('selling_price_per_unit')
                        _sell_price = float(_sell_price) if _sell_price else None

                        _cur.execute('''
                            INSERT INTO items
                                (user_id, item_name, business_type, unit_cost, current_stock,
                                 ordering_cost, holding_cost, category, supplier,
                                 shelf_life_days, expiry_date, unit_type, pack_size,
                                 created_at, updated_at)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                            ON CONFLICT(item_name, user_id) DO UPDATE SET
                                unit_cost      = excluded.unit_cost,
                                current_stock  = excluded.current_stock,
                                ordering_cost  = excluded.ordering_cost,
                                holding_cost   = excluded.holding_cost,
                                category       = excluded.category,
                                supplier       = excluded.supplier,
                                shelf_life_days= excluded.shelf_life_days,
                                expiry_date    = excluded.expiry_date,
                                business_type  = excluded.business_type,
                                unit_type      = excluded.unit_type,
                                pack_size      = excluded.pack_size,
                                updated_at     = CURRENT_TIMESTAMP
                        ''', (
                            uid,
                            _name,
                            business_type,
                            float(_rec.get('unit_cost', 0) or 0),
                            float(_rec.get('current_stock', 0) or 0),
                            float(_rec.get('ordering_cost', 50) or 50),
                            float(_rec.get('holding_cost', 0.2) or 0.2),
                            str(_rec.get('category', '') or ''),
                            str(_rec.get('supplier', '') or ''),
                            int(_rec.get('shelf_life_days', 0) or 0) if _rec.get('shelf_life_days') else None,
                            str(_rec.get('expiry_date', '') or '') or None,
                            _unit_type,
                            _pack_size,
                        ))
                        item_id_inserted = _cur.lastrowid

                        # If the CSV has a batch_number, seed an initial batch_ledger entry
                        _batch_num = str(_raw.get('batch_number') or '').strip()
                        _expiry    = str(_rec.get('expiry_date', '') or '') or None
                        _mfd_date  = str(_raw.get('mfd_date') or '').strip() or None
                        _qty       = float(_rec.get('current_stock', 0) or 0)
                        if _batch_num and _expiry:
                            try:
                                # resolve actual item_id (may differ if ON CONFLICT updated)
                                _cur.execute('SELECT item_id FROM items WHERE item_name=? AND user_id=?', (_name, uid))
                                _irow = _cur.fetchone()
                                _iid = _irow['item_id'] if _irow else item_id_inserted
                                _db.upsert_batch_from_grn(
                                    user_id=uid,
                                    item_id=_iid,
                                    batch_number=_batch_num,
                                    mfd_date=_mfd_date,
                                    expiry_date=_expiry,
                                    quantity_received=_qty if _unit_type == 'tablet' and _pack_size > 1
                                                      else _qty,
                                    selling_price_per_unit=_sell_price,
                                    pack_size=1,   # stock is already in individual units in the CSV
                                    purchase_price_per_pack=float(_rec.get('unit_cost', 0) or 0),
                                )
                            except Exception as _be:
                                pass  # batch seed failure is non-fatal

                    _db.conn.commit()
                    # Generate expiry alerts after bulk import
                    try:
                        _db.refresh_expiry_alerts(uid)
                    except Exception:
                        pass
                except Exception as _pre_err:
                    print(f"Warning: Could not pre-insert inventory items: {_pre_err}")
            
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
            
            # Validate/normalize required columns with aliases
            date_col = 'date' if 'date' in df_sales.columns else ('sale_date' if 'sale_date' in df_sales.columns else None)
            qty_col = 'quantity_sold' if 'quantity_sold' in df_sales.columns else ('quantity' if 'quantity' in df_sales.columns else None)

            missing_cols = []
            if not date_col:
                missing_cols.append('date (or sale_date)')
            if 'item_name' not in df_sales.columns:
                missing_cols.append('item_name')
            if not qty_col:
                missing_cols.append('quantity_sold (or quantity)')

            if missing_cols:
                os.remove(file_path)
                return jsonify({
                    'success': False,
                    'error': f'Missing required columns: {", ".join(missing_cols)}'
                }), 400

            # Normalize to standard column names used below
            if date_col != 'date':
                df_sales = df_sales.rename(columns={date_col: 'date'})
            if qty_col != 'quantity_sold':
                df_sales = df_sales.rename(columns={qty_col: 'quantity_sold'})
            
            # Parse dates
            df_sales['date'] = pd.to_datetime(df_sales['date'])

            # Clean and normalize sales rows
            df_sales['item_name'] = df_sales['item_name'].astype(str).str.strip()
            df_sales['quantity_sold'] = pd.to_numeric(df_sales['quantity_sold'], errors='coerce')
            df_sales = df_sales.dropna(subset=['date', 'item_name', 'quantity_sold'])
            df_sales = df_sales[df_sales['item_name'] != '']

            if df_sales.empty:
                if os.path.exists(file_path):
                    os.remove(file_path)
                return jsonify({
                    'success': False,
                    'error': 'No valid sales rows found after parsing. Please verify date/item_name/quantity values.'
                }), 400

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





@app.route('/api/optimize', methods=['POST'])
def optimize_inventory():
    """
    Run optimization on uploaded data or existing database inventory
    Supports two modes:
    - firstTime: Uses upload_id from CSV files
    - reoptimize: Uses current inventory and sales from database
    """
    import traceback
    
    try:
        # Accept both JSON and form data
        if request.is_json:
            data = request.get_json()
        else:
            data = request.form.to_dict() if request.form else {}
        
        mode = data.get('mode', 'firstTime')
        business_type = data.get('business_type', 'general')
        budget = data.get('budget')
        ordering_strategy = data.get('ordering_strategy', 'eoq')
        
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
        
        def _estimate_demand(item, business_type='general'):
            """
            Intelligently estimate demand based on available data and business type.
            Uses current stock as proxy if no forecast available.
            """
            # Stock turnover assumptions by business type (times per year)
            turnover_rates = {
                'textile': 4,           # 3-4 times/year
                'medical': 8,           # 6-10 times/year (faster turnover for medicines)
                'restaurant': 24,       # 2 times/month (very fast)
                'retail': 12,           # ~1 time/month
                'general': 6            # Default assumption
            }
            
            current_stock = _safe_num(item.get('current_stock', 0), default=0, min_value=0)
            turnover = turnover_rates.get(business_type, 6)
            
            # If current stock exists, estimate annual demand
            if current_stock > 0:
                estimated_demand = current_stock * turnover
                return max(estimated_demand, 10)  # Minimum 10 units
            
            # Fallback: use a business-type-specific default
            defaults = {
                'textile': 300,
                'medical': 150,
                'restaurant': 400,
                'retail': 200,
                'general': 100
            }
            return defaults.get(business_type, 100)

        if mode == 'reoptimize':
            # Re-optimize mode: Pull from database
            print("DEBUG: Re-optimize mode - using database inventory and sales")
            
            db = get_db()
            cursor = db.conn.cursor()
            uid = (get_session_user() or {}).get('user_id', 0)
            
            # Get current inventory from database (including persisted economics)
            cursor.execute('''
                SELECT item_name, unit_cost, current_stock, eoq, reorder_point,
                       safety_stock, shelf_life_days, business_type,
                       COALESCE(ordering_cost, 50) AS ordering_cost,
                       COALESCE(holding_cost, 0.2)  AS holding_cost
                FROM items WHERE user_id = ?
            ''', (uid,))
            
            items_data = []
            for row in cursor.fetchall():
                unit_cost = row['unit_cost'] if row['unit_cost'] and row['unit_cost'] > 0 else 10
                items_data.append({
                    'item_name': row['item_name'],
                    'unit_cost': unit_cost,
                    'current_stock': row['current_stock'] or 0,
                    'demand': 0,  # Will be filled from sales data
                    'ordering_cost': row['ordering_cost'],
                    'holding_cost':  row['holding_cost'],
                    'lead_time': 7,
                    'shelf_life_days': row['shelf_life_days'],
                    'demand_source': 'estimated'
                })
                print(f"DEBUG: Loaded from DB - {row['item_name']}: unit_cost={unit_cost}, ordering_cost={row['ordering_cost']}, holding_cost={row['holding_cost']}")
            
            if not items_data:
                return jsonify({
                    'success': False,
                    'error': 'No inventory found in database. Please use First Time Setup to upload data.'
                }), 400
            
            # Anchor the forecasting window to the most recent recorded sale.
            # Using the current system date incorrectly drops historical uploaded datasets.
            cursor.execute('''
                SELECT MAX(sale_date) AS latest_sale_date
                FROM sales
                WHERE user_id = ?
            ''', (uid,))
            latest_sale_row = cursor.fetchone()
            latest_sale_date = latest_sale_row['latest_sale_date'] if latest_sale_row else None

            if latest_sale_date:
                cursor.execute('''
                    SELECT item_name, sale_date, quantity
                    FROM sales
                    WHERE user_id = ?
                      AND sale_date >= date(?, '-1 year')
                      AND sale_date <= ?
                    ORDER BY sale_date
                ''', (uid, latest_sale_date, latest_sale_date))
            else:
                cursor.execute('''
                    SELECT item_name, sale_date, quantity
                    FROM sales
                    WHERE user_id = ?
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
                        forecast_demand = _safe_num(forecast_dict[item_name].get('demand'), default=None, min_value=0)
                        if forecast_demand is None:
                            forecast_demand = _estimate_demand(item, business_type)
                        forecast_std = _safe_num(forecast_dict[item_name].get('demand_std'), default=max(forecast_demand * 0.2, 1), min_value=0)
                        item['demand'] = forecast_demand
                        item['demand_std'] = forecast_std
                        item['demand_source'] = 'forecast'
                    else:
                        # Use intelligent estimate if no forecast available
                        item['demand'] = _estimate_demand(item, business_type)
                        item['demand_std'] = max(item['demand'] * 0.2, 1)
                        item['demand_source'] = 'estimated'
            else:
                # No sales history - use intelligent demand estimation
                print("WARNING: No sales history found, using intelligent demand estimation")
                for item in items_data:
                    item['demand'] = _estimate_demand(item, business_type)
                    item['demand_std'] = max(item['demand'] * 0.2, 1)
                    item['demand_source'] = 'estimated'
            
            business_type = data.get('business_type', business_type)
            budget = data.get('budget', budget)
            ordering_strategy = data.get('ordering_strategy', ordering_strategy)
            
        elif 'csv_content' in data:
            # Direct CSV content mode: for testing/API use
            print("DEBUG: Using direct CSV content mode")
            csv_content_str = data.get('csv_content', '')
            if not csv_content_str:
                return jsonify({'success': False, 'error': 'No CSV content provided'}), 400
            
            business_type = data.get('business_type', business_type)
            budget = data.get('budget', budget)
            ordering_strategy = data.get('ordering_strategy', ordering_strategy)
            
            # Parse CSV content directly
            from io import StringIO
            import csv
            csv_reader = csv.DictReader(StringIO(csv_content_str))
            items_data = list(csv_reader)
            
            # Ensure numeric fields are properly typed
            for item in items_data:
                item['current_stock'] = _safe_num(item.get('current_stock', 0), default=0, min_value=0)
                item['unit_cost'] = _safe_num(item.get('unit_cost', 0), default=0, min_value=0)
                item['ordering_cost'] = _safe_num(item.get('ordering_cost', 50), default=50, min_value=0)
                item['holding_cost'] = _safe_num(item.get('holding_cost', 0.2), default=0.2, min_value=0)
                # Use intelligent demand estimation if not provided
                if 'demand' not in item or _safe_num(item.get('demand', 0), default=0, min_value=0) == 0:
                    item['demand'] = _estimate_demand(item, business_type)
                else:
                    item['demand'] = _safe_num(item.get('demand', 0), default=0, min_value=0)
                item['demand_std'] = _safe_num(item.get('demand_std', item['demand'] * 0.2), default=20, min_value=0)
                item['demand_source'] = 'estimated'
            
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
            business_type = data.get('business_type', business_type)
            budget = data.get('budget', budget)
            ordering_strategy = data.get('ordering_strategy', ordering_strategy)
            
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
                                item['demand_source'] = 'forecast'
                                print(f"MAPPED {item_name}: demand = {item['demand']}, std = {item.get('demand_std')}")
                            elif item['demand'] == 0:
                                # Use intelligent estimate if no specific forecast
                                item['demand'] = _estimate_demand(item, business_type)
                                item['demand_std'] = max(item['demand'] * 0.2, 1)
                                item['demand_source'] = 'estimated'
                                print(f"ESTIMATED {item_name}: demand = {item['demand']}, std = {item.get('demand_std')}")
                            else:
                                item['demand_source'] = item.get('demand_source', 'estimated')
                                print(f"INFO: {item_name}: keeping existing demand = {item['demand']}")
                        
                        print(f"SUCCESS: Forecasting enabled: {len(forecast_dict)} items predicted")
                except Exception as e:
                    print(f"ERROR in forecasting: {str(e)}")
                    import traceback
                    traceback.print_exc()
        
        # Common optimization code for both modes starts here
        # Use medical optimizer for ALL strategies including EOQ
        print(f"DEBUG: Starting optimization with business_type={business_type}, strategy={ordering_strategy}")
        
        from medical_optimizer import MedicalInventoryOptimizer
        
        results = []
        for item in items_data:
            # Use medical optimizer for all strategies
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
                'unit_cost': result.get('unit_cost', item.get('unit_cost', 0)),
                'current_stock': item.get('current_stock', 0),
                'eoq': result['order_quantity'],
                'order_quantity': result['order_quantity'],
                'reorder_point': result['reorder_point'],
                'safety_stock': result['safety_stock'],
                'expiry_date': item.get('expiry_date', '-'),
                'optimization_cost': result.get('optimization_cost', 0),  # Ordering + holding only
                'purchase_cost': result.get('purchase_cost', 0),
                'total_annual_cost': result['total_annual_cost'],
                'orders_per_year': result['orders_per_year'],
                'days_between_orders': round(365 / result['orders_per_year'], 2) if result['orders_per_year'] > 0 else 0,
                'average_inventory': round(result['order_quantity'] / 2 + result['safety_stock'], 2),
                'ven_class': result.get('ven_class', '-'),
                'service_level': result.get('service_level', 0.95),
                'recommendation': result.get('recommendation', ''),
                'strategy_used': result.get('strategy_used', ordering_strategy),
                'demand': result.get('annual_demand', item.get('demand', 0)),  # Include demand in result
                'demand_source': item.get('demand_source', 'estimated'),
                'ordering_cost': item.get('ordering_cost', 0),
                'holding_cost': item.get('holding_cost', 0),
                'category': item.get('category', ''),
                'supplier': item.get('supplier', ''),
            })
        
        print(f"Using {ordering_strategy} strategy with medical optimizer")
        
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
            if not result.get('ordering_cost'):
                result['ordering_cost'] = source_item.get('ordering_cost', 50)
            if not result.get('holding_cost'):
                result['holding_cost'] = source_item.get('holding_cost', 0.2)
            if not result.get('category'):
                result['category'] = source_item.get('category', '')
            if not result.get('supplier'):
                result['supplier'] = source_item.get('supplier', '')
        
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
            'recommendations': ['Order at EOQ to minimize holding and ordering costs', 'Monitor and adjust based on actual demand patterns']
        }
        
        return jsonify(response)
    
    except Exception as e:
        print(f"Optimization error: {traceback.format_exc()}")
        return _internal_error_response(e)


@app.route('/api/optimize/calc-report', methods=['GET'])
def download_calc_report():
    """Generate and download a PDF audit report of optimization calculations."""
    try:
        import subprocess, sys, os
        session_user = get_session_user()
        if not session_user:
            return jsonify({'success': False, 'error': 'Authentication required'}), 401

        script = os.path.join(os.path.dirname(__file__), 'generate_calc_report.py')
        env = os.environ.copy()
        env['PYTHONIOENCODING'] = 'utf-8'
        result = subprocess.run(
            [sys.executable, '-W', 'ignore', script],
            capture_output=True, text=True, timeout=60,
            cwd=os.path.dirname(__file__), env=env
        )
        if result.returncode != 0:
            return jsonify({'success': False, 'error': result.stderr[-500:]}), 500

        pdf_path = os.path.join(os.path.dirname(__file__), 'OptiSolve_Calculation_Audit_Report.pdf')
        if not os.path.exists(pdf_path):
            return jsonify({'success': False, 'error': 'PDF generation failed'}), 500

        return send_file(
            pdf_path,
            mimetype='application/pdf',
            as_attachment=True,
            download_name='OptiSolve_Calculation_Audit_Report.pdf'
        )
    except Exception as e:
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


@app.route('/api/sales-history/status', methods=['GET'])
def sales_history_status():
    """Return whether current user has usable sales history for forecasting."""
    try:
        session_user = get_session_user()
        uid = (session_user or {}).get('user_id')
        if not uid:
            return jsonify({'success': False, 'error': 'Authentication required'}), 401

        db = get_db()
        cursor = db.conn.cursor()

        cursor.execute('''
            SELECT COUNT(*) as total_rows,
                   MIN(sale_date) as first_sale_date,
                   MAX(sale_date) as last_sale_date
            FROM sales
            WHERE user_id = ?
        ''', (uid,))
        total_rows, first_sale_date, last_sale_date = cursor.fetchone()

        cursor.execute('''
            SELECT COUNT(*)
            FROM sales
            WHERE user_id = ? AND sale_date >= date('now', '-1 year')
        ''', (uid,))
        rows_last_year = cursor.fetchone()[0]

        return jsonify({
            'success': True,
            'has_sales_history': rows_last_year > 0,
            'total_rows': int(total_rows or 0),
            'rows_last_year': int(rows_last_year or 0),
            'first_sale_date': first_sale_date,
            'last_sale_date': last_sale_date
        })
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/inventory/update-optimization', methods=['POST'])
def update_optimization():
    """Update a single item with optimization results"""
    try:
        data = request.get_json()
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor = db.conn.cursor()
        
        item_name = data.get('item_name')
        eoq = data.get('eoq', 0)
        reorder_point = data.get('reorder_point', 0)
        safety_stock = data.get('safety_stock', 0)
        
        if not item_name:
            return jsonify({'success': False, 'error': 'item_name required'}), 400
        
        # Update item with optimization parameters
        cursor.execute('''
            UPDATE items 
            SET eoq = ?, reorder_point = ?, safety_stock = ?, updated_at = CURRENT_TIMESTAMP
            WHERE item_name = ? AND user_id = ?
        ''', (eoq, reorder_point, safety_stock, item_name, uid))
        
        db.conn.commit()
        
        return jsonify({
            'success': True,
            'message': f'Updated optimization for {item_name}',
            'rows_affected': cursor.rowcount
        })
        
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/inventory/apply-optimization-bulk', methods=['POST'])
def apply_optimization_bulk():
    """Apply optimization results to all items in a single batch update"""
    try:
        data = request.get_json()
        items = data.get('items', [])
        if not items:
            return jsonify({'success': False, 'error': 'No items provided'}), 400

        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor = db.conn.cursor()

        updated = 0
        inserted = 0
        skipped = 0
        for item in items:
            item_name = (item.get('item_name') or '').strip()
            if not item_name:
                print(f"WARNING: apply-optimization-bulk skipping item with empty name: {item}")
                skipped += 1
                continue
            eoq           = float(item.get('eoq', 0) or 0)
            reorder_point = float(item.get('reorder_point', 0) or 0)
            safety_stock  = float(item.get('safety_stock', 0) or 0)
            unit_cost     = float(item.get('unit_cost', 0) or 0)
            current_stock = float(item.get('current_stock', 0) or 0)
            demand        = float(item.get('demand', 0) or 0)
            demand_source = str(item.get('demand_source', '') or '')
            strategy_used = str(item.get('strategy_used', '') or '')
            orders_per_year   = float(item.get('orders_per_year', 0) or 0)
            total_annual_cost = float(item.get('total_annual_cost', 0) or 0)
            ordering_cost = float(item.get('ordering_cost', 0) or 0) or None
            holding_cost  = float(item.get('holding_cost', 0) or 0) or None
            category = str(item.get('category', '') or '') or None
            supplier = str(item.get('supplier', '') or '') or None

            # First try to update existing item
            cursor.execute('''
                UPDATE items
                SET eoq = ?, reorder_point = ?, safety_stock = ?,
                    unit_cost = ?, current_stock = ?,
                    demand = ?, demand_source = ?, strategy_used = ?,
                    orders_per_year = ?, total_annual_cost = ?,
                    ordering_cost = COALESCE(?, ordering_cost),
                    holding_cost  = COALESCE(?, holding_cost),
                    category      = COALESCE(?, category),
                    supplier      = COALESCE(?, supplier),
                    updated_at = CURRENT_TIMESTAMP
                WHERE item_name = ? AND user_id = ?
            ''', (eoq, reorder_point, safety_stock,
                  unit_cost, current_stock,
                  demand, demand_source, strategy_used,
                  orders_per_year, total_annual_cost,
                  ordering_cost, holding_cost, category, supplier,
                  item_name, uid))

            if cursor.rowcount == 0:
                # If item doesn't exist, insert it
                try:
                    cursor.execute('''
                        INSERT INTO items (item_name, user_id, unit_cost, eoq, reorder_point, safety_stock,
                                           current_stock, demand, demand_source, strategy_used,
                                           orders_per_year, total_annual_cost, ordering_cost, holding_cost,
                                           category, supplier, created_at, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                    ''', (item_name, uid, unit_cost, eoq, reorder_point, safety_stock,
                          current_stock, demand, demand_source, strategy_used,
                          orders_per_year, total_annual_cost, ordering_cost, holding_cost,
                          category, supplier))
                    inserted += 1
                except Exception as insert_err:
                    print(f"DEBUG: Could not insert {item_name}: {insert_err}")
            else:
                updated += 1

        db.conn.commit()
        return jsonify({
            'success': True,
            'updated': updated,
            'inserted': inserted,
            'skipped': skipped,
            'total': len(items)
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


# ==================== SYSTEM ADMIN ENDPOINTS ====================
# These endpoints are for admin analytics dashboard

@app.route('/api/system/users', methods=['GET'])
def get_system_users():
    """Get all users in the system (admin only)"""
    user = get_session_user()
    if not user or user.get('role') != 'Admin':
        return jsonify({'success': False, 'error': 'Admin access required'}), 403
    
    try:
        db = get_db()
        cursor = db.conn.cursor()
        cursor.execute('''
            SELECT user_id, full_name as name, email, phone, role, shop_id, is_active, created_at
            FROM system_users
            ORDER BY created_at DESC
        ''')
        rows = cursor.fetchall()
        
        users = []
        for row in rows:
            user_dict = dict(row)
            # Get shop name if they have a shop
            if user_dict.get('shop_id'):
                cursor.execute('SELECT shop_name FROM shops WHERE shop_id = ?', (user_dict['shop_id'],))
                shop_row = cursor.fetchone()
                if shop_row:
                    user_dict['shop_name'] = dict(shop_row)['shop_name']
            users.append(user_dict)
        
        return jsonify(users)
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/system/shops', methods=['GET'])
def get_system_shops():
    """Get all shops in the system (admin only)"""
    user = get_session_user()
    if not user or user.get('role') != 'Admin':
        return jsonify({'success': False, 'error': 'Admin access required'}), 403
    
    try:
        db = get_db()
        cursor = db.conn.cursor()
        cursor.execute('''
            SELECT s.shop_id as id, s.shop_name, s.location, s.is_active, s.created_at, s.updated_at,
                   u.full_name as owner_name, u.email as owner_email
            FROM shops s
            LEFT JOIN system_users u ON s.user_id = u.user_id
            ORDER BY s.created_at DESC
        ''')
        rows = cursor.fetchall()
        
        shops = [dict(row) for row in rows]
        
        return jsonify(shops)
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
        unit_price = parse_non_negative_number(unit_price, 'unit_price')
        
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
        return jsonify({'success': True, 'alerts': alerts})
    except Exception as e:
        return _internal_error_response(e)


# ==================== SALES ENDPOINTS ====================
@app.route('/api/sales', methods=['GET'])
def get_sales():
    """Get sales/transactions for current user"""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor = db.conn.cursor()
        
        date_from = request.args.get('date_from')
        date_to = request.args.get('date_to')
        item_name = request.args.get('item_name', '').strip()
        
        query = 'SELECT sale_id, sale_date, item_name, quantity, unit_price, total_amount FROM sales WHERE user_id = ?'
        params = [uid]
        
        if date_from:
            query += ' AND sale_date >= ?'
            params.append(date_from)
        if date_to:
            query += ' AND sale_date <= ?'
            params.append(date_to)
        if item_name:
            query += ' AND item_name LIKE ?'
            params.append(f'%{item_name}%')
        
        query += ' ORDER BY sale_date DESC'
        cursor.execute(query, params)
        rows = cursor.fetchall()
        
        sales = [dict(row) for row in rows]
        return jsonify({'success': True, 'sales': sales})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/sales/<int:sale_id>', methods=['PUT'])
def update_sale(sale_id):
    """Update an existing sales/transaction record for current user"""
    try:
        data = request.get_json() or {}

        item_name = (data.get('item_name') or '').strip()
        quantity = data.get('quantity')
        unit_price = data.get('unit_price')
        sale_date = validate_iso_date(data.get('sale_date'), 'sale_date')

        if not item_name or quantity is None or unit_price is None or not sale_date:
            return jsonify({
                'success': False,
                'error': 'item_name, quantity, unit_price, and sale_date are required'
            }), 400

        quantity = parse_positive_number(quantity, 'quantity')
        unit_price = parse_positive_number(unit_price, 'unit_price')
        total_amount = quantity * unit_price

        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor = db.conn.cursor()

        cursor.execute('''
            UPDATE sales
            SET item_name = ?, quantity = ?, unit_price = ?, total_amount = ?, sale_date = ?
            WHERE sale_id = ? AND user_id = ?
        ''', (item_name, quantity, unit_price, total_amount, sale_date, sale_id, uid))

        db.conn.commit()

        if cursor.rowcount == 0:
            return jsonify({'success': False, 'error': 'Sale record not found'}), 404

        return jsonify({
            'success': True,
            'message': 'Sale record updated successfully',
            'sale': {
                'sale_id': sale_id,
                'item_name': item_name,
                'quantity': quantity,
                'unit_price': unit_price,
                'total_amount': total_amount,
                'sale_date': sale_date
            }
        })
    except ValueError as ve:
        return jsonify({'success': False, 'error': str(ve)}), 400
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/sales/<int:sale_id>', methods=['DELETE'])
def delete_sale(sale_id):
    """Delete a sales/transaction record for current user"""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor = db.conn.cursor()

        cursor.execute('DELETE FROM sales WHERE sale_id = ? AND user_id = ?', (sale_id, uid))
        db.conn.commit()

        if cursor.rowcount == 0:
            return jsonify({'success': False, 'error': 'Sale record not found'}), 404

        return jsonify({'success': True, 'message': 'Sale record deleted successfully'})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/sales/update-by-match', methods=['PUT'])
def update_sale_by_match():
    """Fallback update for a sales row when sale_id is not available in client payload"""
    try:
        data = request.get_json() or {}
        uid = (get_session_user() or {}).get('user_id', 0)

        original_sale_date = validate_iso_date(data.get('original_sale_date'), 'original_sale_date')
        original_item_name = (data.get('original_item_name') or '').strip()
        original_quantity = parse_positive_number(data.get('original_quantity'), 'original_quantity')
        original_unit_price = parse_non_negative_number(data.get('original_unit_price'), 'original_unit_price')

        sale_date = validate_iso_date(data.get('sale_date'), 'sale_date')
        item_name = (data.get('item_name') or '').strip()
        quantity = parse_positive_number(data.get('quantity'), 'quantity')
        unit_price = parse_non_negative_number(data.get('unit_price'), 'unit_price')

        if not original_item_name or not item_name:
            return jsonify({'success': False, 'error': 'Item name is required'}), 400

        db = get_db()
        cursor = db.conn.cursor()
        total_amount = quantity * unit_price

        cursor.execute('''
            UPDATE sales
            SET item_name = ?, quantity = ?, unit_price = ?, total_amount = ?, sale_date = ?
            WHERE sale_id = (
                SELECT sale_id FROM sales
                WHERE user_id = ?
                  AND sale_date = ?
                  AND item_name = ?
                  AND ABS(COALESCE(quantity, 0) - ?) < 0.000001
                  AND ABS(COALESCE(unit_price, 0) - ?) < 0.000001
                ORDER BY sale_id DESC
                LIMIT 1
            )
        ''', (
            item_name, quantity, unit_price, total_amount, sale_date,
            uid, original_sale_date, original_item_name, original_quantity, original_unit_price
        ))

        db.conn.commit()

        if cursor.rowcount == 0:
            return jsonify({'success': False, 'error': 'Sale record not found for update'}), 404

        return jsonify({'success': True, 'message': 'Sale record updated successfully'})
    except ValueError as ve:
        return jsonify({'success': False, 'error': str(ve)}), 400
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/sales/delete-by-match', methods=['DELETE'])
def delete_sale_by_match():
    """Fallback delete for a sales row when sale_id is not available in client payload"""
    try:
        data = request.get_json() or {}
        uid = (get_session_user() or {}).get('user_id', 0)

        original_sale_date = validate_iso_date(data.get('original_sale_date'), 'original_sale_date')
        original_item_name = (data.get('original_item_name') or '').strip()
        original_quantity = parse_positive_number(data.get('original_quantity'), 'original_quantity')
        original_unit_price = parse_non_negative_number(data.get('original_unit_price'), 'original_unit_price')

        if not original_item_name:
            return jsonify({'success': False, 'error': 'original_item_name is required'}), 400

        db = get_db()
        cursor = db.conn.cursor()

        cursor.execute('''
            DELETE FROM sales
            WHERE sale_id = (
                SELECT sale_id FROM sales
                WHERE user_id = ?
                  AND sale_date = ?
                  AND item_name = ?
                  AND ABS(COALESCE(quantity, 0) - ?) < 0.000001
                  AND ABS(COALESCE(unit_price, 0) - ?) < 0.000001
                ORDER BY sale_id DESC
                LIMIT 1
            )
        ''', (uid, original_sale_date, original_item_name, original_quantity, original_unit_price))

        db.conn.commit()

        if cursor.rowcount == 0:
            return jsonify({'success': False, 'error': 'Sale record not found for delete'}), 404

        return jsonify({'success': True, 'message': 'Sale record deleted successfully'})
    except ValueError as ve:
        return jsonify({'success': False, 'error': str(ve)}), 400
    except Exception as e:
        return _internal_error_response(e)


# ==================== STAFF ENDPOINTS ====================
@app.route('/api/staff', methods=['GET'])
def get_staff():
    """Get staff members for current user's shop"""
    try:
        db = get_db()
        user = get_session_user() or {}
        uid = user.get('user_id', 0)
        cursor = db.conn.cursor()
        
        # Get staff members (assuming staff_id field links to user IDs or similar)
        cursor.execute('''
            SELECT user_id, full_name, email, role
            FROM system_users
            WHERE user_id != ? AND role = ?
            ORDER BY full_name
        ''', (uid, 'staff'))
        rows = cursor.fetchall()
        
        staff = [dict(row) for row in rows]
        return jsonify({'success': True, 'staff': staff})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/staff/add', methods=['POST'])
def add_staff():
    """Add a new staff member by email"""
    try:
        data = request.get_json()
        email = data.get('email', '').strip()
        role = data.get('role', 'staff')
        
        if not email:
            return jsonify({'success': False, 'error': 'Email required'}), 400
        
        db = get_db()
        cursor = db.conn.cursor()
        
        # Check if user exists with this email
        cursor.execute('SELECT user_id FROM system_users WHERE email = ?', (email,))
        row = cursor.fetchone()
        
        if not row:
            return jsonify({'success': False, 'error': 'User with this email not found'}), 404
        
        user_id = dict(row)['user_id']
        
        # Update user role to staff (or create staff association)
        cursor.execute('UPDATE system_users SET role = ? WHERE user_id = ?', (role, user_id))
        db.conn.commit()
        
        return jsonify({'success': True, 'message': f'Staff member added: {email}'})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/staff/<int:staff_id>', methods=['DELETE'])
def remove_staff(staff_id):
    """Remove a staff member"""
    try:
        db = get_db()
        cursor = db.conn.cursor()
        
        # Reset staff member role (or delete from staff list)
        cursor.execute('UPDATE system_users SET role = ? WHERE user_id = ?', ('user', staff_id))
        db.conn.commit()
        
        return jsonify({'success': True, 'message': 'Staff member removed'})
    except Exception as e:
        return _internal_error_response(e)


# ==================== SHOP SETTINGS ENDPOINTS ====================
@app.route('/api/settings/shop', methods=['POST'])
def save_shop_settings():
    """Save shop information"""
    try:
        data = request.get_json()
        uid = (get_session_user() or {}).get('user_id', 0)
        
        shop_name = data.get('shop_name', '').strip()
        location = data.get('location', '').strip()
        phone = data.get('phone', '').strip()
        email = data.get('email', '').strip()
        
        db = get_db()
        cursor = db.conn.cursor()
        
        # Update user profile with shop settings
        cursor.execute('''
            UPDATE system_users
            SET full_name = ?, phone = ?, email = ?
            WHERE user_id = ?
        ''', (shop_name or email, phone, email, uid))
        
        db.conn.commit()
        
        return jsonify({'success': True, 'message': 'Shop settings saved'})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/settings/shop', methods=['GET'])
def get_shop_settings():
    """Get current shop information"""
    try:
        user = get_session_user()
        if not user:
            return jsonify({'success': False, 'error': 'Not authenticated'}), 401
        
        return jsonify({
            'success': True,
            'shop_name': user.get('full_name', ''),
            'email': user.get('email', ''),
            'phone': user.get('phone', '')
        })
    except Exception as e:
        return _internal_error_response(e)



# ==================== BILLS ENDPOINTS ====================

def _deduct_stock_fefo(cursor, user_id, item_id, quantity_to_deduct, bill_id):
    """Deduct stock from batch_ledger using FEFO (First Expired First Out),
    then reduce items.current_stock by the amount actually deducted."""
    remaining = float(quantity_to_deduct)

    cursor.execute('''
        SELECT batch_id, batch_number, expiry_date, quantity_available
        FROM batch_ledger
        WHERE user_id = ? AND item_id = ? AND quantity_available > 0 AND status != 'EXPIRED'
        ORDER BY
            CASE WHEN expiry_date IS NULL THEN 1 ELSE 0 END,
            expiry_date ASC
    ''', (user_id, item_id))
    batches = cursor.fetchall()

    total_deducted = 0.0
    for batch in batches:
        if remaining <= 0:
            break
        batch_id  = batch['batch_id']
        available = float(batch['quantity_available'])
        deduct    = min(available, remaining)
        new_qty   = available - deduct
        remaining -= deduct
        total_deducted += deduct

        cursor.execute('''
            UPDATE batch_ledger
            SET quantity_available = ?,
                status = CASE WHEN ? <= 0 THEN 'EXHAUSTED' ELSE status END,
                updated_at = CURRENT_TIMESTAMP
            WHERE batch_id = ?
        ''', (new_qty, new_qty, batch_id))

        cursor.execute('''
            INSERT INTO batch_movements
                (user_id, batch_id, movement_type, quantity, reference_type, reference_id, notes)
            VALUES (?, ?, 'OUT', ?, 'BILL', ?, ?)
        ''', (user_id, batch_id, deduct, bill_id,
              f'Bill sale from batch {batch["batch_number"]}'))

    # Update items.current_stock (by total actually deducted, min 0)
    if total_deducted > 0:
        cursor.execute('''
            UPDATE items
            SET current_stock = MAX(0, current_stock - ?),
                updated_at = CURRENT_TIMESTAMP
            WHERE item_id = ? AND user_id = ?
        ''', (total_deducted, item_id, user_id))

@app.route('/api/bills', methods=['POST'])
def create_bill_simple():
    """Create a new bill, save batch info, and deduct stock via FEFO"""
    try:
        data = request.get_json()
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor = db.conn.cursor()
        
        # Generate a guaranteed-unique bill number
        requested_num = data.get('bill_number', '').strip()
        date_prefix = datetime.now().strftime('%Y%m%d')
        if requested_num:
            # Check if the requested number is already taken (global, not per-user)
            clash = cursor.execute(
                'SELECT 1 FROM bills WHERE bill_number=?', (requested_num,)
            ).fetchone()
            if clash:
                requested_num = ''  # fall through to auto-generate
        if not requested_num:
            # Find the highest sequence used today (globally) to avoid cross-user collisions
            row = cursor.execute(
                """SELECT bill_number FROM bills
                   WHERE bill_number LIKE ?
                   ORDER BY bill_number DESC LIMIT 1""",
                (f'BILL-{date_prefix}-%',)
            ).fetchone()
            if row:
                try:
                    seq = int(row['bill_number'].rsplit('-', 1)[-1]) + 1
                except ValueError:
                    seq = 1
            else:
                seq = 1
            requested_num = f'BILL-{date_prefix}-{str(seq).zfill(3)}'
        bill_number = requested_num
        customer_id = data.get('customer_id')
        customer_name_text = (data.get('customer_name') or '').strip()
        customer_phone_text = (data.get('customer_phone') or '').strip()

        # Auto-lookup or create customer record when free-text name is given
        if not customer_id and customer_name_text and customer_name_text.lower() not in ('walk-in', 'walkin', ''):
            if customer_phone_text:
                row = cursor.execute(
                    'SELECT customer_id FROM customer_master WHERE user_id=? AND phone=? AND is_active=1',
                    (uid, customer_phone_text)).fetchone()
                if row:
                    customer_id = row['customer_id']
            if not customer_id:
                row = cursor.execute(
                    'SELECT customer_id FROM customer_master WHERE user_id=? AND customer_name=? AND is_active=1',
                    (uid, customer_name_text)).fetchone()
                if row:
                    customer_id = row['customer_id']
            if not customer_id:
                cursor.execute(
                    '''INSERT INTO customer_master (user_id, customer_name, phone, is_active, created_at, updated_at)
                       VALUES (?, ?, ?, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)''',
                    (uid, customer_name_text, customer_phone_text or None))
                customer_id = cursor.lastrowid

        items = data.get('items', [])
        subtotal = float(data.get('subtotal', 0))
        total_gst = float(data.get('total_gst', 0))
        discount_amount = float(data.get('discount_amount', 0))
        discount_percent = float(data.get('discount_percent', 0))
        total_amount = float(data.get('total_amount', 0))
        payment_mode = data.get('payment_mode', 'cash')
        
        cursor.execute('''
            INSERT INTO bills (user_id, customer_id, bill_number, bill_date, bill_time, 
                             subtotal, total_gst, discount_amount, discount_percent, 
                             total_amount, payment_status, created_at)
            VALUES (?, ?, ?, DATE('now'), TIME('now'), ?, ?, ?, ?, ?, 'completed', CURRENT_TIMESTAMP)
        ''', (uid, customer_id, bill_number, subtotal, total_gst, discount_amount, 
              discount_percent, total_amount))
        
        bill_id = cursor.lastrowid
        bill_total = 0
        
        # Save bill items with batch info, then deduct stock via FEFO
        for item in items:
            item_id     = item.get('item_id')
            quantity    = float(item.get('quantity', 0))
            unit_price  = float(item.get('unit_price', 0))
            gst_slab    = float(item.get('gst_slab', 5))
            batch_number = (item.get('batch_number') or '').strip() or None
            expiry_date  = item.get('expiry_date') or None
            gst_amount   = (unit_price * quantity * gst_slab) / 100
            item_total   = (unit_price * quantity) + gst_amount
            bill_total  += item_total

            # Resolve item_id by name if not provided
            if not item_id:
                item_name = (item.get('item_name') or '').strip()
                if item_name:
                    cursor.execute(
                        'SELECT item_id FROM items WHERE item_name = ? AND user_id = ?',
                        (item_name, uid))
                    row = cursor.fetchone()
                    if row:
                        item_id = row['item_id']
                    else:
                        app.logger.warning(
                            'create_bill_simple: item_id unresolved for name=%r (uid=%s) — skipping line item',
                            item_name, uid)
                        continue  # Skip unresolvable items rather than crashing

            cursor.execute('''
                INSERT INTO bill_items
                    (bill_id, item_id, quantity, unit_price, gst_slab, gst_amount,
                     item_total, batch_number, expiry_date, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            ''', (bill_id, item_id, quantity, unit_price, gst_slab, gst_amount,
                  item_total, batch_number, expiry_date))

            # FEFO deduction: decrement batch_ledger and items.current_stock
            if item_id:
                _deduct_stock_fefo(cursor, uid, item_id, quantity, bill_id)
        
        db.conn.commit()
        return jsonify({'success': True, 'bill_id': bill_id, 'bill_total': bill_total,
                        'message': 'Bill created successfully'})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/bills/next-number', methods=['GET'])
def get_next_bill_number():
    """Return the next available sequential bill number for today"""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor = db.conn.cursor()
        date_prefix = datetime.now().strftime('%Y%m%d')
        row = cursor.execute(
            """SELECT bill_number FROM bills
               WHERE bill_number LIKE ?
               ORDER BY bill_number DESC LIMIT 1""",
            (f'BILL-{date_prefix}-%',)
        ).fetchone()
        if row:
            try:
                seq = int(row['bill_number'].rsplit('-', 1)[-1]) + 1
            except ValueError:
                seq = 1
        else:
            seq = 1
        return jsonify({'success': True, 'bill_number': f'BILL-{date_prefix}-{str(seq).zfill(3)}', 'seq': seq})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/bills', methods=['GET'])
def get_bills():
    """Get all bills for user"""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor = db.conn.cursor()
        
        cursor.execute('''
            SELECT b.bill_id, b.bill_number, b.customer_id, 
                   COALESCE(c.customer_name, 'Walk-in') as customer_name, 
                   b.total_amount, b.payment_status, b.created_at
            FROM bills b
            LEFT JOIN customer_master c ON b.customer_id = c.customer_id
            WHERE b.user_id = ? 
            ORDER BY b.created_at DESC LIMIT 100
        ''', (uid,))
        rows = cursor.fetchall()
        bills = [dict(row) for row in rows]
        
        return jsonify({'success': True, 'bills': bills})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/bills/<int:bill_id>', methods=['GET'])
def get_bill_detail(bill_id):
    """Get full bill details including items for receipt/print"""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        bill = db.get_bill(bill_id)
        if not bill or bill.get('user_id') != uid:
            return jsonify({'success': False, 'error': 'Bill not found'}), 404
        return jsonify({'success': True, 'bill': bill})
    except Exception as e:
        return _internal_error_response(e)


# ==================== CUSTOMERS ENDPOINTS ====================
@app.route('/api/customers', methods=['GET'])
def get_customers():
    """Get all customers for user"""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor = db.conn.cursor()
        
        cursor.execute('SELECT customer_id, customer_name AS name, phone, email FROM customer_master WHERE user_id = ? AND is_active = 1 ORDER BY customer_name', (uid,))
        rows = cursor.fetchall()
        customers = [dict(row) for row in rows]
        
        return jsonify({'success': True, 'customers': customers})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/customers', methods=['POST'])
def add_customer():
    """Add a new customer"""
    try:
        data = request.get_json()
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor = db.conn.cursor()
        
        name = data.get('name', '').strip()
        phone = data.get('phone', '').strip()
        email = data.get('email', '').strip()
        
        if not name:
            return jsonify({'success': False, 'error': 'Customer name required'}), 400
        
        cursor.execute('''
            INSERT INTO customer_master (user_id, customer_name, phone, email, is_active, created_at)
            VALUES (?, ?, ?, ?, 1, CURRENT_TIMESTAMP)
        ''', (uid, name, phone, email))
        
        db.conn.commit()
        return jsonify({'success': True, 'customer_id': cursor.lastrowid, 'message': 'Customer added'})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/customers/<int:customer_id>', methods=['DELETE'])
def delete_customer(customer_id):
    """Delete a customer"""
    try:
        db = get_db()
        cursor = db.conn.cursor()
        uid = (get_session_user() or {}).get('user_id', 0)
        
        cursor.execute('DELETE FROM customer_master WHERE customer_id = ? AND user_id = ?', (customer_id, uid))
        db.conn.commit()
        
        return jsonify({'success': True, 'message': 'Customer deleted'})
    except Exception as e:
        return _internal_error_response(e)


# ==================== MASTERS ITEMS ENDPOINTS ====================
@app.route('/api/masters/items', methods=['GET'])
def get_masters_items():
    """Get all items from inventory"""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor = db.conn.cursor()
        
        cursor.execute('''
            SELECT item_id, item_name, unit_cost, current_stock, eoq, reorder_point, created_at
            FROM items WHERE user_id = ? ORDER BY item_name
        ''', (uid,))
        rows = cursor.fetchall()
        items = [dict(row) for row in rows]
        
        return jsonify({'success': True, 'items': items})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/masters/items', methods=['POST'])
def add_masters_item():
    """Add or update an item in master"""
    try:
        data = request.get_json()
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor = db.conn.cursor()
        
        item_name = data.get('item_name', '').strip()
        unit_cost = float(data.get('unit_cost', 0) or 0)
        
        if not item_name:
            return jsonify({'success': False, 'error': 'Item name required'}), 400
        
        # Check if exists
        cursor.execute('SELECT item_id FROM items WHERE item_name = ? AND user_id = ?', (item_name, uid))
        existing = cursor.fetchone()
        
        if existing:
            cursor.execute('''
                UPDATE items SET unit_cost = ?, updated_at = CURRENT_TIMESTAMP 
                WHERE item_name = ? AND user_id = ?
            ''', (unit_cost, item_name, uid))
            message = 'Item updated'
        else:
            cursor.execute('''
                INSERT INTO items (item_name, user_id, unit_cost, current_stock, created_at, updated_at)
                VALUES (?, ?, ?, 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            ''', (item_name, uid, unit_cost))
            message = 'Item added'
        
        db.conn.commit()
        return jsonify({'success': True, 'message': message})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/masters/items/<int:item_id>', methods=['DELETE'])
def delete_masters_item(item_id):
    """Delete an item"""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor = db.conn.cursor()
        
        cursor.execute('DELETE FROM items WHERE item_id = ? AND user_id = ?', (item_id, uid))
        db.conn.commit()
        
        return jsonify({'success': True, 'message': 'Item deleted'})
    except Exception as e:
        return _internal_error_response(e)


# ==================== SUPPLIERS ENDPOINTS ====================
@app.route('/api/suppliers', methods=['GET'])
def get_suppliers():
    """Get all suppliers for user"""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor = db.conn.cursor()
        
        cursor.execute('SELECT supplier_id, supplier_name AS name, phone, email FROM supplier_master WHERE user_id = ? AND is_active = 1 ORDER BY supplier_name', (uid,))
        rows = cursor.fetchall()
        suppliers = [dict(row) for row in rows]
        
        return jsonify({'success': True, 'suppliers': suppliers})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/suppliers', methods=['POST'])
def add_supplier():
    """Add a new supplier"""
    try:
        data = request.get_json()
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor = db.conn.cursor()
        
        name = data.get('name', '').strip()
        phone = data.get('phone', '').strip()
        email = data.get('email', '').strip()
        
        if not name:
            return jsonify({'success': False, 'error': 'Supplier name required'}), 400
        
        cursor.execute('''
            INSERT INTO supplier_master (user_id, supplier_name, phone, email, is_active, created_at)
            VALUES (?, ?, ?, ?, 1, CURRENT_TIMESTAMP)
        ''', (uid, name, phone, email))
        
        db.conn.commit()
        return jsonify({'success': True, 'supplier_id': cursor.lastrowid, 'message': 'Supplier added'})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/suppliers/<int:supplier_id>', methods=['DELETE'])
def delete_supplier(supplier_id):
    """Delete a supplier"""
    try:
        db = get_db()
        cursor = db.conn.cursor()
        uid = (get_session_user() or {}).get('user_id', 0)
        
        cursor.execute('DELETE FROM supplier_master WHERE supplier_id = ? AND user_id = ?', (supplier_id, uid))
        db.conn.commit()
        
        return jsonify({'success': True, 'message': 'Supplier deleted'})
    except Exception as e:
        return _internal_error_response(e)


# ==================== ALERTS ENDPOINTS ====================
@app.route('/api/alerts/low-stock', methods=['GET'])
def get_low_stock_alerts():
    """Get low stock items and alerts"""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor = db.conn.cursor()
        
        cursor.execute('''
            SELECT item_name, current_stock, safety_stock, reorder_point, eoq
            FROM items 
            WHERE user_id = ? AND current_stock <= reorder_point
            ORDER BY current_stock ASC
        ''', (uid,))
        rows = cursor.fetchall()
        alerts = [dict(row) for row in rows]
        
        return jsonify({'success': True, 'alerts': alerts, 'count': len(alerts)})
    except Exception as e:
        return _internal_error_response(e)


# ==================== PHASE 3: PURCHASE & GRN ENDPOINTS ====================

@app.route('/api/purchase/po-list', methods=['GET'])
def get_purchase_orders():
    """Get all purchase orders for current user"""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor = db.conn.cursor()
        
        status = request.args.get('status', '')
        query = '''
            SELECT po.po_id, po.po_number, po.supplier_id, s.supplier_name,
                   po.po_date, po.expected_delivery_date, po.total_amount, 
                   po.status, po.created_at
            FROM purchase_orders po
            LEFT JOIN supplier_master s ON po.supplier_id = s.supplier_id
            WHERE po.user_id = ?
        '''
        params = [uid]
        
        if status:
            query += ' AND po.status = ?'
            params.append(status)
        
        query += ' ORDER BY po.created_at DESC'
        cursor.execute(query, params)
        rows = cursor.fetchall()
        
        pos = [dict(row) for row in rows]
        return jsonify({'success': True, 'purchase_orders': pos})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/purchase/po', methods=['POST'])
def create_purchase_order():
    """Create a new purchase order"""
    try:
        data = request.get_json()
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        user = get_session_user()
        cursor = db.conn.cursor()
        
        supplier_id = data.get('supplier_id')
        po_date = validate_iso_date(data.get('po_date'), 'po_date') or datetime.now().strftime('%Y-%m-%d')
        expected_delivery_date = validate_iso_date(data.get('expected_delivery_date'), 'expected_delivery_date')
        items = data.get('items', [])
        notes = (data.get('notes') or '').strip() or None
        
        if not supplier_id or not items:
            return jsonify({'success': False, 'error': 'supplier_id and items are required'}), 400
        
        # Generate PO number
        po_number = f"PO-{datetime.now().strftime('%Y%m%d')}-{int(time.time() % 10000)}"
        
        # Calculate totals
        subtotal = 0
        total_gst = 0
        
        for item in items:
            qty = float(item.get('quantity_ordered', item.get('quantity', 0)))
            cost = float(item.get('unit_cost', 0))
            gst = float(item.get('gst_slab', 18))
            item_subtotal = qty * cost
            item_gst = (item_subtotal * gst) / 100
            subtotal += item_subtotal
            total_gst += item_gst
        
        discount = float(data.get('discount_amount', 0))
        total_amount = subtotal + total_gst - discount
        
        # Create PO
        cursor.execute('''
            INSERT INTO purchase_orders 
            (user_id, supplier_id, po_number, po_date, expected_delivery_date, 
             subtotal, total_gst, discount_amount, total_amount, status, notes, created_by, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'draft', ?, ?, CURRENT_TIMESTAMP)
        ''', (uid, supplier_id, po_number, po_date, expected_delivery_date, 
              subtotal, total_gst, discount, total_amount, notes, uid))
        
        po_id = cursor.lastrowid
        
        # Add PO items
        for item in items:
            item_id = item.get('item_id')
            qty = float(item.get('quantity_ordered', item.get('quantity', 0)))
            cost = float(item.get('unit_cost', 0))
            gst_slab = float(item.get('gst_slab', 18))
            gst_amount = (qty * cost * gst_slab) / 100
            item_total = (qty * cost) + gst_amount
            
            cursor.execute('''
                INSERT INTO po_items (po_id, item_id, quantity_ordered, unit_cost, gst_slab, gst_amount, item_total)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (po_id, item_id, qty, cost, gst_slab, gst_amount, item_total))
        
        db.conn.commit()
        
        return jsonify({
            'success': True,
            'po_id': po_id,
            'po_number': po_number,
            'total_amount': round(total_amount, 2),
            'message': 'Purchase order created successfully'
        }), 201
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/purchase/po/<int:po_id>', methods=['GET'])
def get_purchase_order(po_id):
    """Get details of a specific purchase order"""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor = db.conn.cursor()
        
        cursor.execute('''
            SELECT * FROM purchase_orders WHERE po_id = ? AND user_id = ?
        ''', (po_id, uid))
        po_row = cursor.fetchone()
        
        if not po_row:
            return jsonify({'success': False, 'error': 'PO not found'}), 404
        
        po = dict(po_row)
        
        # Get items
        cursor.execute('''
            SELECT poi.po_item_id, poi.item_id, poi.quantity_ordered, poi.unit_cost,
                   poi.gst_slab, poi.gst_amount, poi.item_total, i.item_name
            FROM po_items poi
            LEFT JOIN items i ON poi.item_id = i.item_id
            WHERE poi.po_id = ?
        ''', (po_id,))
        
        items = [dict(row) for row in cursor.fetchall()]
        po['items'] = items
        
        return jsonify({'success': True, 'purchase_order': po})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/purchase/po/<int:po_id>/approve', methods=['PUT'])
def approve_purchase_order(po_id):
    """Approve and send a purchase order"""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor = db.conn.cursor()
        
        cursor.execute('''
            UPDATE purchase_orders SET status = 'approved', updated_at = CURRENT_TIMESTAMP
            WHERE po_id = ? AND user_id = ?
        ''', (po_id, uid))
        
        if cursor.rowcount == 0:
            return jsonify({'success': False, 'error': 'PO not found'}), 404
        
        db.conn.commit()
        
        return jsonify({'success': True, 'message': 'Purchase order approved'})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/purchase/grn-list', methods=['GET'])
def get_grn_list():
    """Get all GRNs for current user"""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor = db.conn.cursor()
        
        status = request.args.get('status', '')
        query = '''
            SELECT g.grn_id, g.grn_number, g.supplier_id, s.supplier_name,
                   g.grn_date, g.total_amount, g.status, g.created_at
            FROM grn g
            LEFT JOIN supplier_master s ON g.supplier_id = s.supplier_id
            WHERE g.user_id = ?
        '''
        params = [uid]
        
        if status:
            query += ' AND g.status = ?'
            params.append(status)
        
        query += ' ORDER BY g.created_at DESC'
        cursor.execute(query, params)
        rows = cursor.fetchall()
        
        grns = [dict(row) for row in rows]
        return jsonify({'success': True, 'grns': grns})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/purchase/grn', methods=['POST'])
def create_grn():
    """Create a new GRN (Goods Receipt Note)"""
    try:
        data = request.get_json()
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        user = get_session_user()
        cursor = db.conn.cursor()
        
        supplier_id = data.get('supplier_id')
        po_id = data.get('po_id')
        grn_date = validate_iso_date(data.get('grn_date'), 'grn_date') or datetime.now().strftime('%Y-%m-%d')
        items = data.get('items', [])
        notes = (data.get('notes') or '').strip() or None
        
        if not supplier_id or not items:
            return jsonify({'success': False, 'error': 'supplier_id and items are required'}), 400
        
        # Generate GRN number
        grn_number = f"GRN-{datetime.now().strftime('%Y%m%d')}-{int(time.time() % 10000)}"
        
        # Calculate totals
        subtotal = 0
        total_gst = 0
        
        for item in items:
            qty = float(item.get('quantity_received', 0))
            cost = float(item.get('unit_cost', 0))
            gst = float(item.get('gst_slab', 18))
            item_subtotal = qty * cost
            item_gst = (item_subtotal * gst) / 100
            subtotal += item_subtotal
            total_gst += item_gst
        
        total_amount = subtotal + total_gst
        
        # Create GRN
        cursor.execute('''
            INSERT INTO grn 
            (user_id, supplier_id, po_id, grn_number, grn_date, 
             subtotal, total_gst, total_amount, status, notes, received_by, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'draft', ?, ?, CURRENT_TIMESTAMP)
        ''', (uid, supplier_id, po_id, grn_number, grn_date, 
              subtotal, total_gst, total_amount, notes, user['user_id']))
        
        grn_id = cursor.lastrowid
        
        # Add GRN items with batch details
        for item in items:
            item_id = item.get('item_id')
            po_item_id = item.get('po_item_id')
            qty_ordered = item.get('quantity_ordered')
            qty_received = float(item.get('quantity_received', 0))
            batch_number = (item.get('batch_number') or '').strip()
            mfd_date = validate_iso_date(item.get('mfd_date'), 'mfd_date')
            expiry_date = validate_iso_date(item.get('expiry_date'), 'expiry_date')
            cost = float(item.get('unit_cost', 0))
            gst_slab = float(item.get('gst_slab', 18))
            gst_amount = (qty_received * cost * gst_slab) / 100
            item_total = (qty_received * cost) + gst_amount
            selling_price_per_unit = item.get('selling_price_per_unit')
            pack_size_val = int(item.get('pack_size') or 1)
            
            # Check for variance
            variance = abs(float(qty_ordered or 0) - qty_received) if qty_ordered else 0
            variance_flag = 1 if variance > 0 else 0
            
            cursor.execute('''
                INSERT INTO grn_items 
                (grn_id, item_id, po_item_id, quantity_ordered, quantity_received,
                 batch_number, mfd_date, expiry_date, unit_cost, gst_slab, gst_amount,
                 item_total, variance_flag, selling_price_per_unit, pack_size)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (grn_id, item_id, po_item_id, qty_ordered, qty_received, batch_number,
                  mfd_date, expiry_date, cost, gst_slab, gst_amount, item_total,
                  variance_flag, selling_price_per_unit, pack_size_val))
        
        db.conn.commit()
        
        return jsonify({
            'success': True,
            'grn_id': grn_id,
            'grn_number': grn_number,
            'total_amount': round(total_amount, 2),
            'message': 'GRN created successfully'
        }), 201
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/purchase/grn/<int:grn_id>', methods=['GET'])
def get_grn(grn_id):
    """Get details of a specific GRN"""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor = db.conn.cursor()
        
        cursor.execute('''
            SELECT * FROM grn WHERE grn_id = ? AND user_id = ?
        ''', (grn_id, uid))
        grn_row = cursor.fetchone()
        
        if not grn_row:
            return jsonify({'success': False, 'error': 'GRN not found'}), 404
        
        grn = dict(grn_row)
        
        # Get items
        cursor.execute('''
            SELECT gi.grn_item_id, gi.item_id, gi.quantity_ordered, gi.quantity_received,
                   gi.batch_number, gi.mfd_date, gi.expiry_date, gi.unit_cost,
                   gi.gst_slab, gi.gst_amount, gi.item_total, gi.variance_flag, i.item_name
            FROM grn_items gi
            LEFT JOIN items i ON gi.item_id = i.item_id
            WHERE gi.grn_id = ?
        ''', (grn_id,))
        
        items = [dict(row) for row in cursor.fetchall()]
        grn['items'] = items
        
        return jsonify({'success': True, 'grn': grn})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/purchase/grn/<int:grn_id>/finalize', methods=['PUT'])
def finalize_grn(grn_id):
    """Finalize GRN and update inventory"""
    try:
        data = request.get_json(silent=True, force=True) or {}
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        user = get_session_user()
        cursor = db.conn.cursor()
        
        # Get GRN
        cursor.execute('''
            SELECT * FROM grn WHERE grn_id = ? AND user_id = ?
        ''', (grn_id, uid))
        grn_row = cursor.fetchone()
        
        if not grn_row:
            return jsonify({'success': False, 'error': 'GRN not found'}), 404
        
        grn = dict(grn_row)
        
        # Get GRN items
        cursor.execute('SELECT * FROM grn_items WHERE grn_id = ?', (grn_id,))
        items = [dict(row) for row in cursor.fetchall()]
        
        # Check for expired items
        expired_items = []
        today = datetime.now().strftime('%Y-%m-%d')
        for item in items:
            if item['expiry_date'] and item['expiry_date'] < today:
                expired_items.append(item)
        
        if expired_items and not data.get('force_finalize'):
            return jsonify({
                'success': False,
                'error': 'GRN contains expired items. Use force_finalize to override.',
                'expired_items': len(expired_items)
            }), 400
        
        # Update inventory for each item
        total_qty_added = 0
        batch_entries_upserted = 0
        for item in items:
            if not (item['expiry_date'] and item['expiry_date'] < today):  # Skip expired if not forced
                item_qty = float(item['quantity_received']) or 0
                pack_sz = int(item.get('pack_size') or 1)
                qty_in_units = item_qty * pack_sz  # Convert strips→tablets (or 1×btl for liquids)
                cursor.execute('''
                    UPDATE items SET current_stock = current_stock + ?, updated_at = CURRENT_TIMESTAMP
                    WHERE item_id = ? AND user_id = ?
                ''', (qty_in_units, item['item_id'], uid))
                total_qty_added += qty_in_units

                # Phase 4 foundation: sync GRN batch into batch ledger
                batch_id = db.upsert_batch_from_grn(
                    user_id=uid,
                    item_id=item['item_id'],
                    batch_number=(item.get('batch_number') or '').strip(),
                    mfd_date=item.get('mfd_date'),
                    expiry_date=item.get('expiry_date'),
                    quantity_received=item_qty,
                    grn_id=grn_id,
                    selling_price_per_unit=item.get('selling_price_per_unit'),
                    pack_size=int(item.get('pack_size') or 1),
                    purchase_price_per_pack=item.get('unit_cost')
                )
                if batch_id:
                    batch_entries_upserted += 1
        
        # Mark GRN as finalized
        cursor.execute('''
            UPDATE grn SET status = 'finalized', finalized_at = CURRENT_TIMESTAMP, finalized_by = ?
            WHERE grn_id = ?
        ''', (uid, grn_id))
        
        db.conn.commit()

        # Rebuild expiry alerts based on latest batch ledger state
        generated_alerts = db.refresh_expiry_alerts(uid)
        
        return jsonify({
            'success': True,
            'message': f'GRN finalized. Inventory updated with {total_qty_added} units',
            'items_added': len(items),
            'total_quantity': total_qty_added,
            'expired_items_skipped': len([i for i in items if i['expiry_date'] and i['expiry_date'] < today]),
            'batch_entries_upserted': batch_entries_upserted,
            'expiry_alerts_generated': generated_alerts
        })
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/purchase/supplier-rates/<int:supplier_id>', methods=['GET'])
def get_supplier_rates(supplier_id):
    """Get supplier rates for all items"""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor = db.conn.cursor()
        
        cursor.execute('''
            SELECT sr.rate_id, sr.item_id, i.item_name, sr.unit_cost, 
                   sr.min_order_qty, sr.discount_pct, sr.effective_from, sr.effective_to
            FROM supplier_rates sr
            LEFT JOIN items i ON sr.item_id = i.item_id
            WHERE sr.supplier_id = ? AND sr.is_active = 1
            ORDER BY sr.effective_from DESC
        ''', (supplier_id,))
        
        rates = [dict(row) for row in cursor.fetchall()]
        return jsonify({'success': True, 'rates': rates})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/purchase/supplier-rates', methods=['POST'])
def add_supplier_rate():
    """Add or update a supplier rate"""
    try:
        data = request.get_json()
        db = get_db()
        cursor = db.conn.cursor()
        
        supplier_id = data.get('supplier_id')
        item_id = data.get('item_id')
        unit_cost = float(data.get('unit_cost', 0))
        min_order_qty = float(data.get('min_order_qty', 0))
        discount_pct = float(data.get('discount_pct', 0))
        effective_from = validate_iso_date(data.get('effective_from'), 'effective_from') or datetime.now().strftime('%Y-%m-%d')
        effective_to = validate_iso_date(data.get('effective_to'), 'effective_to')
        
        if not supplier_id or not item_id or unit_cost <= 0:
            return jsonify({'success': False, 'error': 'supplier_id, item_id, and unit_cost are required'}), 400
        
        cursor.execute('''
            INSERT OR REPLACE INTO supplier_rates 
            (supplier_id, item_id, unit_cost, min_order_qty, discount_pct, effective_from, effective_to, is_active)
            VALUES (?, ?, ?, ?, ?, ?, ?, 1)
        ''', (supplier_id, item_id, unit_cost, min_order_qty, discount_pct, effective_from, effective_to))
        
        db.conn.commit()
        
        return jsonify({
            'success': True,
            'rate_id': cursor.lastrowid,
            'message': 'Supplier rate saved'
        }), 201
    except Exception as e:
        return _internal_error_response(e)


# Phase 4: Batch & Expiry APIs
@app.route('/api/phase4/batch-ledger', methods=['GET'])
def get_phase4_batch_ledger():
    """Get batch ledger with quantity and expiry details."""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)

        item_id_raw = request.args.get('item_id')
        include_empty = request.args.get('include_empty', 'false').lower() in ('1', 'true', 'yes')
        item_id = int(item_id_raw) if item_id_raw else None

        rows = db.get_batch_ledger(user_id=uid, item_id=item_id, include_empty=include_empty)
        return jsonify({'success': True, 'data': rows, 'count': len(rows)})
    except ValueError:
        return jsonify({'success': False, 'error': 'item_id must be a valid integer'}), 400
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/phase4/expiry-alerts/refresh', methods=['POST'])
def refresh_phase4_expiry_alerts():
    """Rebuild expiry alerts from current batch ledger state."""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        payload = request.get_json(silent=True) or {}

        red = int(payload.get('red_days', 30))
        orange = int(payload.get('orange_days', 60))
        yellow = int(payload.get('yellow_days', 90))

        generated = db.refresh_expiry_alerts(user_id=uid, red_days=red, orange_days=orange, yellow_days=yellow)
        return jsonify({'success': True, 'generated_alerts': generated})
    except ValueError:
        return jsonify({'success': False, 'error': 'Alert day thresholds must be integers'}), 400
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/phase4/expiry-alerts', methods=['GET'])
def get_phase4_expiry_alerts():
    """Get expiry alerts for current user."""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        include_ack = request.args.get('include_acknowledged', 'false').lower() in ('1', 'true', 'yes')

        rows = db.get_expiry_alerts(user_id=uid, include_acknowledged=include_ack)
        return jsonify({'success': True, 'data': rows, 'count': len(rows)})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/phase4/expiry-alerts/<int:alert_id>/acknowledge', methods=['PUT'])
def acknowledge_phase4_expiry_alert(alert_id):
    """Acknowledge one expiry alert."""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        updated = db.acknowledge_expiry_alert(user_id=uid, alert_id=alert_id)

        if not updated:
            return jsonify({'success': False, 'error': 'Expiry alert not found'}), 404
        return jsonify({'success': True, 'message': 'Expiry alert acknowledged'})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/phase4/batch/<int:batch_id>/write-off', methods=['POST'])
def write_off_batch(batch_id):
    """Write off an expired/damaged batch — zeroes qty, records audit movement, updates stock."""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        payload = request.get_json(silent=True) or {}
        reason = (payload.get('reason') or 'Manual write-off').strip()[:255]

        cursor = db.conn.cursor()
        cursor.execute(
            'SELECT batch_id, item_id, quantity_available FROM batch_ledger WHERE batch_id = ? AND user_id = ?',
            (batch_id, uid))
        batch = cursor.fetchone()
        if not batch:
            return jsonify({'success': False, 'error': 'Batch not found'}), 404

        qty = float(batch['quantity_available'])
        item_id = batch['item_id']

        # Zero out the batch
        cursor.execute(
            "UPDATE batch_ledger SET quantity_available = 0, status = 'WRITTEN_OFF', updated_at = CURRENT_TIMESTAMP "
            "WHERE batch_id = ? AND user_id = ?",
            (batch_id, uid))

        if qty > 0:
            # Audit trail
            cursor.execute(
                "INSERT INTO batch_movements (user_id, batch_id, movement_type, quantity, reference_type, notes) "
                "VALUES (?, ?, 'WRITE_OFF', ?, 'MANUAL', ?)",
                (uid, batch_id, qty, reason))
            # Reduce items.current_stock (floor at 0)
            cursor.execute(
                "UPDATE items SET current_stock = MAX(0, current_stock - ?), updated_at = CURRENT_TIMESTAMP "
                "WHERE item_id = ? AND user_id = ?",
                (qty, item_id, uid))

        # Resolve any open expiry alerts for this batch
        cursor.execute(
            "UPDATE expiry_alerts SET is_resolved = 1, acknowledged = 1, updated_at = CURRENT_TIMESTAMP "
            "WHERE batch_id = ? AND user_id = ?",
            (batch_id, uid))

        db.conn.commit()
        return jsonify({'success': True, 'written_off_qty': qty,
                        'message': f'Batch written off ({qty} units)'})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/phase4/bootstrap-inventory', methods=['POST'])
def bootstrap_phase4_from_inventory():
    """Create batch_ledger rows for items that have no batch yet.

    Assigns auto-generated batch numbers (INV-XXXX-001) so expiry alerts
    can fire for inventory that was loaded via optimization upload rather
    than a GRN.  Safe to call multiple times — skips items already batched.
    After bootstrapping, rebuilds expiry alerts with the supplied thresholds
    (defaults: red ≤ 30 days, orange ≤ 60 days, yellow ≤ 90 days).
    """
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        payload = request.get_json(silent=True) or {}

        created = db.bootstrap_batches_from_inventory(user_id=uid)

        red    = int(payload.get('red_days',    30))
        orange = int(payload.get('orange_days', 60))
        yellow = int(payload.get('yellow_days', 90))
        alerts = db.refresh_expiry_alerts(user_id=uid, red_days=red, orange_days=orange, yellow_days=yellow)

        return jsonify({
            'success': True,
            'batches_created': created,
            'alerts_generated': alerts,
            'message': f'{created} batch record(s) bootstrapped, {alerts} expiry alert(s) generated.'
        })
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/phase4/fifo/<int:item_id>', methods=['GET'])
def get_phase4_fifo_batches(item_id):
    """Return active batches for an item ordered oldest-expiry-first (FIFO)."""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        batches = db.get_fifo_batches(user_id=uid, item_id=item_id)
        return jsonify({'success': True, 'batches': batches})
    except Exception as e:
        return _internal_error_response(e)


# ─────────────────── Phase 5: Returns & Adjustments ───────────────────

@app.route('/api/returns', methods=['GET'])
def get_returns():
    """List all sales returns for the logged-in user."""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor = db.conn.cursor()
        cursor.execute('''
            SELECT r.*, b.bill_number,
                   COALESCE(c.customer_name, 'Walk-in') AS customer_name
            FROM sales_returns r
            LEFT JOIN bills b ON r.bill_id = b.bill_id
            LEFT JOIN customer_master c ON r.customer_id = c.customer_id
            WHERE r.user_id = ?
            ORDER BY r.created_at DESC
        ''', (uid,))
        rows = [dict(r) for r in cursor.fetchall()]
        return jsonify({'success': True, 'returns': rows})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/returns', methods=['POST'])
def create_return():
    """Create a sales return, restock items (if flagged), update stock."""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        payload = request.get_json(silent=True) or {}
        cursor = db.conn.cursor()

        bill_id      = payload.get('bill_id') or None
        customer_id  = payload.get('customer_id') or None
        reason       = (payload.get('reason') or '').strip()[:500]
        refund_mode  = payload.get('refund_mode', 'cash')
        notes        = (payload.get('notes') or '').strip()[:500]
        items        = payload.get('items', [])

        if not items:
            return jsonify({'success': False, 'error': 'No items provided'}), 400

        import datetime as _dt
        return_date   = _dt.date.today().isoformat()
        return_number = 'RET-' + _dt.datetime.now().strftime('%Y%m%d%H%M%S')

        refund_amount = sum(
            float(i.get('quantity', 0)) * float(i.get('unit_price', 0)) *
            (1 + float(i.get('gst_slab', 0)) / 100)
            for i in items
        )

        cursor.execute('''
            INSERT INTO sales_returns
                (user_id, bill_id, customer_id, return_date, return_number,
                 reason, return_status, refund_amount, refund_mode, notes)
            VALUES (?, ?, ?, ?, ?, ?, 'approved', ?, ?, ?)
        ''', (uid, bill_id, customer_id, return_date, return_number,
              reason, refund_amount, refund_mode, notes))
        return_id = cursor.lastrowid

        for item in items:
            item_id      = item.get('item_id') or None
            item_name    = (item.get('item_name') or '').strip()
            quantity     = float(item.get('quantity', 0))
            unit_price   = float(item.get('unit_price', 0))
            gst_slab     = float(item.get('gst_slab', 0))
            batch_number = (item.get('batch_number') or '').strip() or None
            expiry_date  = item.get('expiry_date') or None
            item_reason  = (item.get('reason') or reason).strip()[:255]
            restock      = int(bool(item.get('restock', True)))

            # Resolve item_id by name if not supplied
            if not item_id and item_name:
                cursor.execute(
                    'SELECT item_id FROM items WHERE item_name = ? AND user_id = ?',
                    (item_name, uid))
                row = cursor.fetchone()
                if row:
                    item_id = row['item_id']

            cursor.execute('''
                INSERT INTO return_items
                    (return_id, item_id, item_name, quantity, unit_price,
                     gst_slab, batch_number, expiry_date, reason, restock)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (return_id, item_id, item_name, quantity, unit_price,
                  gst_slab, batch_number, expiry_date, item_reason, restock))

            # Restock: increase items.current_stock
            if restock and item_id:
                cursor.execute(
                    'UPDATE items SET current_stock = current_stock + ?, updated_at = CURRENT_TIMESTAMP '
                    'WHERE item_id = ? AND user_id = ?',
                    (quantity, item_id, uid))

        db.conn.commit()
        return jsonify({'success': True, 'return_id': return_id,
                        'return_number': return_number,
                        'refund_amount': refund_amount,
                        'message': 'Return processed successfully'})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/returns/<int:return_id>', methods=['GET'])
def get_return_detail(return_id):
    """Get a single return with its line items."""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor = db.conn.cursor()
        cursor.execute(
            'SELECT * FROM sales_returns WHERE return_id = ? AND user_id = ?',
            (return_id, uid))
        ret = cursor.fetchone()
        if not ret:
            return jsonify({'success': False, 'error': 'Return not found'}), 404
        cursor.execute(
            'SELECT * FROM return_items WHERE return_id = ?', (return_id,))
        items = [dict(r) for r in cursor.fetchall()]
        return jsonify({'success': True, 'data': dict(ret), 'items': items})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/returns/<int:return_id>/cancel', methods=['PUT'])
def cancel_return(return_id):
    """Cancel a return — reverse any restock that was applied."""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor = db.conn.cursor()
        cursor.execute(
            'SELECT return_status FROM sales_returns WHERE return_id = ? AND user_id = ?',
            (return_id, uid))
        row = cursor.fetchone()
        if not row:
            return jsonify({'success': False, 'error': 'Return not found'}), 404
        if row['return_status'] == 'cancelled':
            return jsonify({'success': False, 'error': 'Already cancelled'}), 400

        # Reverse restock
        cursor.execute('SELECT * FROM return_items WHERE return_id = ?', (return_id,))
        for item in cursor.fetchall():
            if item['restock'] and item['item_id']:
                cursor.execute(
                    'UPDATE items SET current_stock = MAX(0, current_stock - ?), '
                    'updated_at = CURRENT_TIMESTAMP WHERE item_id = ? AND user_id = ?',
                    (float(item['quantity']), item['item_id'], uid))

        cursor.execute(
            "UPDATE sales_returns SET return_status = 'cancelled', "
            "updated_at = CURRENT_TIMESTAMP WHERE return_id = ? AND user_id = ?",
            (return_id, uid))
        db.conn.commit()
        return jsonify({'success': True, 'message': 'Return cancelled'})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/adjustments', methods=['GET'])
def get_adjustments():
    """List all stock adjustments."""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor = db.conn.cursor()
        cursor.execute(
            'SELECT * FROM adjustments WHERE user_id = ? ORDER BY created_at DESC',
            (uid,))
        rows = [dict(r) for r in cursor.fetchall()]
        return jsonify({'success': True, 'adjustments': rows})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/adjustments', methods=['POST'])
def create_adjustment():
    """Create a stock adjustment (add or remove qty with reason)."""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        payload = request.get_json(silent=True) or {}
        cursor = db.conn.cursor()

        item_id         = payload.get('item_id') or None
        item_name       = (payload.get('item_name') or '').strip()
        adjustment_type = (payload.get('adjustment_type') or '').strip()
        quantity_change = float(payload.get('quantity_change', 0))
        reason          = (payload.get('reason') or '').strip()[:500]
        batch_number    = (payload.get('batch_number') or '').strip() or None
        notes           = (payload.get('notes') or '').strip()[:500]

        if not adjustment_type or quantity_change == 0:
            return jsonify({'success': False,
                            'error': 'adjustment_type and quantity_change are required'}), 400

        # Resolve item_id
        if not item_id and item_name:
            cursor.execute(
                'SELECT item_id FROM items WHERE item_name = ? AND user_id = ?',
                (item_name, uid))
            row = cursor.fetchone()
            if row:
                item_id = row['item_id']

        cursor.execute('''
            INSERT INTO adjustments
                (user_id, item_id, item_name, adjustment_type, quantity_change,
                 reason, batch_number, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (uid, item_id, item_name, adjustment_type, quantity_change,
              reason, batch_number, notes))

        # Apply adjustment to items.current_stock
        if item_id:
            cursor.execute(
                'UPDATE items SET current_stock = MAX(0, current_stock + ?), '
                'updated_at = CURRENT_TIMESTAMP WHERE item_id = ? AND user_id = ?',
                (quantity_change, item_id, uid))

        db.conn.commit()
        return jsonify({'success': True, 'adjustment_id': cursor.lastrowid,
                        'message': 'Adjustment saved'})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/returns/bill/<int:bill_id>', methods=['GET'])
def get_bill_items_for_return(bill_id):
    """Return items of a specific bill to prefill the return form."""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor = db.conn.cursor()
        cursor.execute(
            'SELECT bill_id FROM bills WHERE bill_id = ? AND user_id = ?',
            (bill_id, uid))
        if not cursor.fetchone():
            return jsonify({'success': False, 'error': 'Bill not found'}), 404
        cursor.execute('''
            SELECT bi.*, COALESCE(i.item_name, bi.batch_number, 'Unknown') AS resolved_name
            FROM bill_items bi
            LEFT JOIN items i ON bi.item_id = i.item_id
            WHERE bi.bill_id = ?
        ''', (bill_id,))
        items = [dict(r) for r in cursor.fetchall()]
        return jsonify({'success': True, 'items': items})
    except Exception as e:
        return _internal_error_response(e)


# ════════════════════════
#  PHASE 6 — ACCOUNTS & RECEIVABLES
# ════════════════════════

@app.route('/api/accounts/customers', methods=['GET'])
def accounts_get_customers():
    """List customers with total billed, paid and outstanding amounts."""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor = db.conn.cursor()
        cursor.execute('''
            SELECT cm.customer_id,
                   cm.customer_name,
                   COALESCE(cm.phone, '') AS phone,
                   COALESCE(cm.email, '') AS email,
                   COALESCE(bt.total_billed, 0)  AS total_billed,
                   COALESCE(bt.bill_count, 0)    AS bill_count,
                   COALESCE(bt.last_bill_date, '') AS last_bill_date,
                   COALESCE(pt.total_paid, 0)    AS total_paid,
                   COALESCE(bt.total_billed, 0) - COALESCE(pt.total_paid, 0) AS outstanding
            FROM customer_master cm
            LEFT JOIN (
                SELECT customer_id,
                       SUM(total_amount)  AS total_billed,
                       COUNT(*)           AS bill_count,
                       MAX(bill_date)     AS last_bill_date
                FROM bills
                WHERE user_id = ?
                GROUP BY customer_id
            ) bt ON cm.customer_id = bt.customer_id
            LEFT JOIN (
                SELECT customer_id, SUM(amount) AS total_paid
                FROM payments
                WHERE user_id = ?
                GROUP BY customer_id
            ) pt ON cm.customer_id = pt.customer_id
            WHERE cm.user_id = ?
            ORDER BY outstanding DESC
        ''', (uid, uid, uid))
        rows = [dict(r) for r in cursor.fetchall()]
        return jsonify({'success': True, 'customers': rows})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/accounts/customer-ledger/<int:customer_id>', methods=['GET'])
def accounts_customer_ledger(customer_id):
    """Return bills + payments merged as a running ledger for a customer."""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor = db.conn.cursor()
        cursor.execute(
            'SELECT customer_name FROM customer_master WHERE customer_id=? AND user_id=?',
            (customer_id, uid))
        cust = cursor.fetchone()
        if not cust:
            return jsonify({'success': False, 'error': 'Customer not found'}), 404
        cursor.execute('''
            SELECT bill_date AS txn_date, 'BILL' AS txn_type,
                   bill_number AS reference_number,
                   total_amount AS debit, 0 AS credit,
                   payment_status, bill_id AS ref_id
            FROM bills
            WHERE customer_id=? AND user_id=?
            ORDER BY bill_date ASC, created_at ASC
        ''', (customer_id, uid))
        bills = [dict(r) for r in cursor.fetchall()]
        cursor.execute('''
            SELECT payment_date AS txn_date, 'PAYMENT' AS txn_type,
                   COALESCE(reference_number, 'Manual Payment') AS reference_number,
                   0 AS debit, amount AS credit,
                   'paid' AS payment_status, payment_id AS ref_id
            FROM payments
            WHERE customer_id=? AND user_id=?
            ORDER BY payment_date ASC, created_at ASC
        ''', (customer_id, uid))
        payments_rows = [dict(r) for r in cursor.fetchall()]
        entries = sorted(bills + payments_rows, key=lambda x: x['txn_date'])
        balance = 0.0
        for e in entries:
            balance += (e['debit'] or 0) - (e['credit'] or 0)
            e['balance'] = round(balance, 2)
        return jsonify({'success': True, 'customer_name': cust['customer_name'],
                        'entries': entries, 'balance': round(balance, 2)})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/accounts/aging-report', methods=['GET'])
def accounts_aging_report():
    """AR aging: outstanding bills grouped into day buckets."""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor = db.conn.cursor()
        cursor.execute('''
            SELECT b.bill_id, b.bill_number, b.bill_date, b.total_amount,
                   b.customer_id,
                   COALESCE(c.customer_name, 'Walk-in') AS customer_name,
                   COALESCE(c.phone, '') AS phone,
                   CAST(julianday('now') - julianday(b.bill_date) AS INTEGER) AS days_outstanding
            FROM bills b
            LEFT JOIN customer_master c ON b.customer_id = c.customer_id
            WHERE b.user_id = ?
              AND b.payment_status IN ('pending', 'credit', 'partial')
              AND b.customer_id IS NOT NULL
            ORDER BY days_outstanding DESC
        ''', (uid,))
        rows = [dict(r) for r in cursor.fetchall()]
        buckets = {'current': 0.0, 'days31_60': 0.0, 'days61_90': 0.0, 'over90': 0.0}
        for r in rows:
            d = r.get('days_outstanding') or 0
            amt = r.get('total_amount') or 0
            if d <= 30:   buckets['current']   += amt
            elif d <= 60: buckets['days31_60'] += amt
            elif d <= 90: buckets['days61_90'] += amt
            else:         buckets['over90']    += amt
        return jsonify({'success': True, 'bills': rows, 'buckets': buckets,
                        'total': sum(buckets.values())})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/accounts/record-payment', methods=['POST'])
def accounts_record_payment():
    """Record a customer payment."""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        data = request.get_json() or {}
        customer_id  = data.get('customer_id')
        amount       = float(data.get('amount', 0))
        payment_mode = data.get('payment_mode', 'cash')
        ref_num      = data.get('reference_number', '')
        notes        = data.get('notes', '')
        pay_date     = data.get('payment_date') or datetime.now().strftime('%Y-%m-%d')
        if not customer_id or amount <= 0:
            return jsonify({'success': False, 'error': 'customer_id and positive amount required'}), 400
        cursor = db.conn.cursor()
        cursor.execute('''
            INSERT INTO payments (user_id, customer_id, payment_date, amount,
                                  payment_mode, reference_number, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (uid, customer_id, pay_date, amount, payment_mode, ref_num, notes))
        payment_id = cursor.lastrowid
        db.conn.commit()
        cursor.execute('SELECT COALESCE(SUM(total_amount),0) FROM bills WHERE customer_id=? AND user_id=?',
                       (customer_id, uid))
        total_billed = cursor.fetchone()[0]
        cursor.execute('SELECT COALESCE(SUM(amount),0) FROM payments WHERE customer_id=? AND user_id=?',
                       (customer_id, uid))
        total_paid = cursor.fetchone()[0]
        return jsonify({'success': True, 'payment_id': payment_id,
                        'outstanding': round(total_billed - total_paid, 2)})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/accounts/payments', methods=['GET'])
def accounts_get_payments():
    """List all customer payments."""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor = db.conn.cursor()
        cursor.execute('''
            SELECT p.*, COALESCE(c.customer_name, 'Unknown') AS customer_name
            FROM payments p
            LEFT JOIN customer_master c ON p.customer_id = c.customer_id
            WHERE p.user_id = ?
            ORDER BY p.payment_date DESC, p.created_at DESC
        ''', (uid,))
        rows = [dict(r) for r in cursor.fetchall()]
        return jsonify({'success': True, 'payments': rows})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/accounts/generate-invoice/<int:bill_id>', methods=['POST'])
def accounts_generate_invoice(bill_id):
    """Generate an invoice record from a bill."""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor = db.conn.cursor()
        cursor.execute('SELECT * FROM bills WHERE bill_id=? AND user_id=?', (bill_id, uid))
        bill = cursor.fetchone()
        if not bill:
            return jsonify({'success': False, 'error': 'Bill not found'}), 404
        bill = dict(bill)
        cursor.execute('SELECT invoice_id, invoice_number FROM invoices WHERE bill_id=?', (bill_id,))
        existing = cursor.fetchone()
        if existing:
            return jsonify({'success': True, 'invoice_id': existing[0],
                            'invoice_number': existing[1], 'already_existed': True})
        invoice_number = 'INV-' + datetime.now().strftime('%Y%m%d-%H%M%S')
        invoice_date   = bill.get('bill_date') or datetime.now().strftime('%Y-%m-%d')
        cursor.execute('''
            INSERT INTO invoices (user_id, bill_id, customer_id, invoice_number,
                                  invoice_date, subtotal, tax_amount, total_amount, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'sent')
        ''', (uid, bill_id, bill.get('customer_id'), invoice_number, invoice_date,
              bill.get('subtotal', 0), bill.get('total_gst', 0), bill.get('total_amount', 0)))
        invoice_id = cursor.lastrowid
        db.conn.commit()
        return jsonify({'success': True, 'invoice_id': invoice_id, 'invoice_number': invoice_number})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/accounts/invoices', methods=['GET'])
def accounts_get_invoices():
    """List all invoices."""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor = db.conn.cursor()
        cursor.execute('''
            SELECT inv.*, b.bill_number,
                   COALESCE(c.customer_name, 'Walk-in') AS customer_name
            FROM invoices inv
            LEFT JOIN bills b        ON inv.bill_id    = b.bill_id
            LEFT JOIN customer_master c ON inv.customer_id = c.customer_id
            WHERE inv.user_id = ?
            ORDER BY inv.invoice_date DESC, inv.created_at DESC
        ''', (uid,))
        rows = [dict(r) for r in cursor.fetchall()]
        return jsonify({'success': True, 'invoices': rows})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/accounts/suppliers', methods=['GET'])
def accounts_get_suppliers():
    """List suppliers with GRN totals and payable amounts."""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor = db.conn.cursor()
        cursor.execute('''
            SELECT sm.supplier_id,
                   sm.supplier_name,
                   COALESCE(sm.phone, '') AS phone,
                   COALESCE(gt.total_received, 0) AS total_received,
                   COALESCE(gt.grn_count, 0)      AS grn_count,
                   COALESCE(gt.last_grn_date, '') AS last_grn_date,
                   COALESCE(slt.total_paid, 0)    AS total_paid,
                   COALESCE(gt.total_received, 0) - COALESCE(slt.total_paid, 0) AS payable
            FROM supplier_master sm
            LEFT JOIN (
                SELECT supplier_id,
                       SUM(total_amount) AS total_received,
                       COUNT(*)          AS grn_count,
                       MAX(grn_date)     AS last_grn_date
                FROM grn
                WHERE user_id = ?
                GROUP BY supplier_id
            ) gt ON sm.supplier_id = gt.supplier_id
            LEFT JOIN (
                SELECT supplier_id, SUM(amount) AS total_paid
                FROM supplier_ledger
                WHERE user_id = ? AND transaction_type = 'PAYMENT'
                GROUP BY supplier_id
            ) slt ON sm.supplier_id = slt.supplier_id
            WHERE sm.user_id = ?
            ORDER BY payable DESC
        ''', (uid, uid, uid))
        rows = [dict(r) for r in cursor.fetchall()]
        return jsonify({'success': True, 'suppliers': rows})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/accounts/supplier-ledger/<int:supplier_id>', methods=['GET'])
def accounts_supplier_ledger(supplier_id):
    """GRN-based supplier ledger merged with any manual payments."""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor = db.conn.cursor()
        cursor.execute(
            'SELECT supplier_name FROM supplier_master WHERE supplier_id=? AND user_id=?',
            (supplier_id, uid))
        sup = cursor.fetchone()
        if not sup:
            return jsonify({'success': False, 'error': 'Supplier not found'}), 404
        cursor.execute('''
            SELECT grn_date AS txn_date, 'GRN' AS txn_type,
                   grn_number AS reference_number,
                   COALESCE(total_amount, 0) AS debit, 0 AS credit, grn_id AS ref_id
            FROM grn
            WHERE supplier_id=? AND user_id=?
            ORDER BY grn_date ASC
        ''', (supplier_id, uid))
        grns = [dict(r) for r in cursor.fetchall()]
        cursor.execute('''
            SELECT transaction_date AS txn_date, transaction_type AS txn_type,
                   reference_number, 0 AS debit, amount AS credit, ledger_id AS ref_id
            FROM supplier_ledger
            WHERE supplier_id=? AND user_id=?
            ORDER BY transaction_date ASC
        ''', (supplier_id, uid))
        ledger_rows = [dict(r) for r in cursor.fetchall()]
        entries = sorted(grns + ledger_rows, key=lambda x: x['txn_date'])
        balance = 0.0
        for e in entries:
            balance += (e['debit'] or 0) - (e['credit'] or 0)
            e['balance'] = round(balance, 2)
        return jsonify({'success': True, 'supplier_name': sup['supplier_name'],
                        'entries': entries, 'balance': round(balance, 2)})
    except Exception as e:
        return _internal_error_response(e)


# ══════════════════════════════════════════════════════════════════
#  PHASE 7 — REPORTS & ANALYTICS
# ══════════════════════════════════════════════════════════════════

@app.route('/api/reports/sales-summary', methods=['GET'])
def reports_sales_summary():
    """Sales KPIs + daily breakdown for a date range."""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        date_from = request.args.get('date_from', '')
        date_to   = request.args.get('date_to', '')
        cursor = db.conn.cursor()

        # Default: current month
        if not date_from:
            date_from = datetime.now().strftime('%Y-%m-01')
        if not date_to:
            date_to = datetime.now().strftime('%Y-%m-%d')

        cursor.execute('''
            SELECT COUNT(*) AS bill_count,
                   ROUND(COALESCE(SUM(total_amount),0),2) AS revenue,
                   ROUND(COALESCE(SUM(total_gst),0),2)    AS gst_collected,
                   ROUND(COALESCE(SUM(subtotal),0),2)     AS subtotal,
                   ROUND(COALESCE(SUM(discount_amount),0),2) AS discounts
            FROM bills
            WHERE user_id=? AND bill_date BETWEEN ? AND ?
        ''', (uid, date_from, date_to))
        kpi = dict(cursor.fetchone())
        kpi['avg_bill'] = round(kpi['revenue'] / kpi['bill_count'], 2) if kpi['bill_count'] else 0

        # Daily breakdown
        cursor.execute('''
            SELECT bill_date AS day,
                   COUNT(*) AS bills,
                   ROUND(SUM(total_amount),2) AS revenue,
                   ROUND(SUM(total_gst),2)    AS gst
            FROM bills
            WHERE user_id=? AND bill_date BETWEEN ? AND ?
            GROUP BY bill_date ORDER BY bill_date DESC
        ''', (uid, date_from, date_to))
        daily = [dict(r) for r in cursor.fetchall()]

        # Payment mode breakdown
        cursor.execute('''
            SELECT COALESCE(pm.payment_mode_name, 'Unknown') AS mode,
                   COUNT(*) AS count,
                   ROUND(SUM(b.total_amount),2) AS amount
            FROM bills b
            LEFT JOIN payment_modes_master pm ON b.payment_mode_id = pm.payment_mode_id
            WHERE b.user_id=? AND b.bill_date BETWEEN ? AND ?
            GROUP BY pm.payment_mode_name
            ORDER BY amount DESC
        ''', (uid, date_from, date_to))
        payment_modes = [dict(r) for r in cursor.fetchall()]

        return jsonify({'success': True, 'kpi': kpi, 'daily': daily,
                        'payment_modes': payment_modes,
                        'date_from': date_from, 'date_to': date_to})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/reports/top-items', methods=['GET'])
def reports_top_items():
    """Top selling items by qty and revenue for a date range."""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        date_from = request.args.get('date_from', datetime.now().strftime('%Y-%m-01'))
        date_to   = request.args.get('date_to',   datetime.now().strftime('%Y-%m-%d'))
        limit     = int(request.args.get('limit', 20))
        cursor = db.conn.cursor()
        cursor.execute('''
            SELECT i.item_name,
                   ROUND(SUM(bi.quantity),2)    AS qty_sold,
                   ROUND(SUM(bi.item_total),2)  AS revenue,
                   ROUND(SUM(bi.gst_amount),2)  AS gst_amount,
                   COUNT(DISTINCT bi.bill_id)    AS bill_count
            FROM bill_items bi
            JOIN bills b ON bi.bill_id = b.bill_id
            LEFT JOIN items i ON bi.item_id = i.item_id
            WHERE b.user_id=? AND b.bill_date BETWEEN ? AND ?
            GROUP BY bi.item_id
            ORDER BY revenue DESC
            LIMIT ?
        ''', (uid, date_from, date_to, limit))
        rows = [dict(r) for r in cursor.fetchall()]
        total_rev = sum(r['revenue'] for r in rows)
        for r in rows:
            r['pct'] = round(r['revenue'] / total_rev * 100, 1) if total_rev else 0
        return jsonify({'success': True, 'items': rows, 'date_from': date_from, 'date_to': date_to})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/reports/purchase-summary', methods=['GET'])
def reports_purchase_summary():
    """Purchase orders + GRN summary for a date range."""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        date_from = request.args.get('date_from', datetime.now().strftime('%Y-%m-01'))
        date_to   = request.args.get('date_to',   datetime.now().strftime('%Y-%m-%d'))
        cursor = db.conn.cursor()

        cursor.execute('''
            SELECT COUNT(*) AS po_count,
                   ROUND(COALESCE(SUM(total_amount),0),2) AS po_total,
                   SUM(CASE WHEN status='pending' THEN 1 ELSE 0 END) AS pending_count,
                   SUM(CASE WHEN status='approved' THEN 1 ELSE 0 END) AS approved_count
            FROM purchase_orders
            WHERE user_id=? AND po_date BETWEEN ? AND ?
        ''', (uid, date_from, date_to))
        po_kpi = dict(cursor.fetchone())

        cursor.execute('''
            SELECT COUNT(*) AS grn_count,
                   ROUND(COALESCE(SUM(total_amount),0),2) AS grn_total
            FROM grn
            WHERE user_id=? AND grn_date BETWEEN ? AND ?
        ''', (uid, date_from, date_to))
        grn_kpi = dict(cursor.fetchone())

        # PO list
        cursor.execute('''
            SELECT po.po_number, s.supplier_name,
                   po.po_date, po.total_amount, po.status
            FROM purchase_orders po
            LEFT JOIN supplier_master s ON po.supplier_id = s.supplier_id
            WHERE po.user_id=? AND po.po_date BETWEEN ? AND ?
            ORDER BY po.po_date DESC LIMIT 50
        ''', (uid, date_from, date_to))
        po_list = [dict(r) for r in cursor.fetchall()]

        # Top suppliers by spend (GRN)
        cursor.execute('''
            SELECT s.supplier_name,
                   COUNT(*) AS grn_count,
                   ROUND(SUM(g.total_amount),2) AS spend
            FROM grn g
            LEFT JOIN supplier_master s ON g.supplier_id = s.supplier_id
            WHERE g.user_id=? AND g.grn_date BETWEEN ? AND ?
            GROUP BY g.supplier_id ORDER BY spend DESC LIMIT 10
        ''', (uid, date_from, date_to))
        top_suppliers = [dict(r) for r in cursor.fetchall()]

        return jsonify({'success': True, 'po_kpi': po_kpi, 'grn_kpi': grn_kpi,
                        'po_list': po_list, 'top_suppliers': top_suppliers,
                        'date_from': date_from, 'date_to': date_to})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/reports/gst-report', methods=['GET'])
def reports_gst():
    """GST slab-wise breakdown from bill_items."""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        date_from = request.args.get('date_from', datetime.now().strftime('%Y-%m-01'))
        date_to   = request.args.get('date_to',   datetime.now().strftime('%Y-%m-%d'))
        cursor = db.conn.cursor()

        cursor.execute('''
            SELECT bi.gst_slab,
                   ROUND(SUM(bi.item_total - bi.gst_amount), 2) AS taxable_amount,
                   ROUND(SUM(bi.gst_amount), 2)                 AS gst_amount,
                   ROUND(SUM(bi.item_total), 2)                 AS gross_amount,
                   COUNT(DISTINCT b.bill_id)                    AS bill_count
            FROM bill_items bi
            JOIN bills b ON bi.bill_id = b.bill_id
            WHERE b.user_id=? AND b.bill_date BETWEEN ? AND ?
            GROUP BY bi.gst_slab
            ORDER BY bi.gst_slab
        ''', (uid, date_from, date_to))
        slabs = [dict(r) for r in cursor.fetchall()]

        total_taxable = sum(r['taxable_amount'] for r in slabs)
        total_gst     = sum(r['gst_amount'] for r in slabs)
        total_gross   = sum(r['gross_amount'] for r in slabs)

        return jsonify({'success': True, 'slabs': slabs,
                        'totals': {'taxable_amount': round(total_taxable, 2),
                                   'gst_amount': round(total_gst, 2),
                                   'gross_amount': round(total_gross, 2)},
                        'date_from': date_from, 'date_to': date_to})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/reports/pl-summary', methods=['GET'])
def reports_pl_summary():
    """Profit & Loss: Revenue from bills minus cost from bill_items × unit_cost."""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        date_from = request.args.get('date_from', datetime.now().strftime('%Y-%m-01'))
        date_to   = request.args.get('date_to',   datetime.now().strftime('%Y-%m-%d'))
        cursor = db.conn.cursor()

        # Revenue
        cursor.execute('''
            SELECT ROUND(COALESCE(SUM(total_amount),0),2) AS revenue,
                   ROUND(COALESCE(SUM(total_gst),0),2)    AS gst_out,
                   ROUND(COALESCE(SUM(subtotal),0),2)     AS net_revenue,
                   ROUND(COALESCE(SUM(discount_amount),0),2) AS discounts,
                   COUNT(*) AS bill_count
            FROM bills
            WHERE user_id=? AND bill_date BETWEEN ? AND ?
        ''', (uid, date_from, date_to))
        rev = dict(cursor.fetchone())

        # COGS via bill_items × unit_cost from items
        cursor.execute('''
            SELECT ROUND(COALESCE(SUM(bi.quantity * COALESCE(i.unit_cost, bi.unit_price * 0.7)), 0), 2) AS cogs
            FROM bill_items bi
            JOIN bills b ON bi.bill_id = b.bill_id
            LEFT JOIN items i ON bi.item_id = i.item_id
            WHERE b.user_id=? AND b.bill_date BETWEEN ? AND ?
        ''', (uid, date_from, date_to))
        cogs_row = cursor.fetchone()
        cogs = cogs_row['cogs'] if cogs_row else 0

        # Purchase spend (GRN finalized)
        cursor.execute('''
            SELECT ROUND(COALESCE(SUM(total_amount),0),2) AS purchase_spend
            FROM grn WHERE user_id=? AND grn_date BETWEEN ? AND ? AND status='finalized'
        ''', (uid, date_from, date_to))
        pur = cursor.fetchone()
        purchase_spend = pur['purchase_spend'] if pur else 0

        gross_profit = round(rev['net_revenue'] - cogs, 2)
        gross_margin = round(gross_profit / rev['net_revenue'] * 100, 1) if rev['net_revenue'] else 0

        return jsonify({'success': True,
                        'revenue': rev['revenue'], 'net_revenue': rev['net_revenue'],
                        'gst_out': rev['gst_out'], 'discounts': rev['discounts'],
                        'bill_count': rev['bill_count'],
                        'cogs': cogs, 'gross_profit': gross_profit,
                        'gross_margin_pct': gross_margin,
                        'purchase_spend': purchase_spend,
                        'date_from': date_from, 'date_to': date_to})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/reports/inventory-valuation', methods=['GET'])
def reports_inventory_valuation():
    """Current stock valuation and low-stock/expiry summary."""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor = db.conn.cursor()

        cursor.execute('''
            SELECT item_id, item_name,
                   ROUND(COALESCE(current_stock,0),2) AS current_stock,
                   ROUND(COALESCE(unit_cost,0),2)     AS unit_cost,
                   ROUND(COALESCE(current_stock,0) * COALESCE(unit_cost,0), 2) AS value,
                   COALESCE(min_stock, reorder_point, 0) AS reorder_point,
                   expiry_date
            FROM items
            WHERE user_id=?
            ORDER BY value DESC
        ''', (uid,))
        items_rows = [dict(r) for r in cursor.fetchall()]

        total_items     = len(items_rows)
        total_value     = round(sum(r['value'] for r in items_rows), 2)
        low_stock       = [r for r in items_rows if r['current_stock'] <= r['reorder_point'] and r['reorder_point'] > 0]
        out_of_stock    = [r for r in items_rows if r['current_stock'] <= 0]
        today_str       = datetime.now().strftime('%Y-%m-%d')
        expiring_soon   = [r for r in items_rows if r['expiry_date'] and r['expiry_date'] <= (datetime.now() + timedelta(days=90)).strftime('%Y-%m-%d') and r['expiry_date'] >= today_str]

        return jsonify({'success': True,
                        'kpi': {'total_items': total_items, 'total_value': total_value,
                                'low_stock_count': len(low_stock),
                                'out_of_stock_count': len(out_of_stock),
                                'expiring_soon_count': len(expiring_soon)},
                        'items': items_rows,
                        'low_stock': low_stock[:50],
                        'expiring_soon': sorted(expiring_soon, key=lambda x: x['expiry_date'])[:50]})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/reports/download/sales-csv', methods=['GET'])
def reports_download_sales_csv():
    """Download bill-level sales CSV for a date range."""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        date_from = request.args.get('date_from', datetime.now().strftime('%Y-%m-01'))
        date_to   = request.args.get('date_to',   datetime.now().strftime('%Y-%m-%d'))
        cursor = db.conn.cursor()
        cursor.execute('''
            SELECT b.bill_number, b.bill_date,
                   COALESCE(cm.customer_name,'Walk-in') AS customer,
                   b.subtotal, b.total_gst, b.discount_amount, b.total_amount,
                   COALESCE(pm.payment_mode_name,'—') AS payment_mode, b.payment_status
            FROM bills b
            LEFT JOIN customer_master cm ON b.customer_id = cm.customer_id
            LEFT JOIN payment_modes_master pm ON b.payment_mode_id = pm.payment_mode_id
            WHERE b.user_id=? AND b.bill_date BETWEEN ? AND ?
            ORDER BY b.bill_date DESC, b.bill_id DESC
        ''', (uid, date_from, date_to))
        rows = cursor.fetchall()
        import io, csv as _csv
        buf = io.StringIO()
        w = _csv.writer(buf)
        w.writerow(['Bill No', 'Date', 'Customer', 'Subtotal', 'GST', 'Discount', 'Total', 'Payment Mode', 'Status'])
        for r in rows:
            w.writerow([r['bill_number'], r['bill_date'], r['customer'],
                        r['subtotal'], r['total_gst'], r['discount_amount'],
                        r['total_amount'], r['payment_mode'], r['payment_status']])
        buf.seek(0)
        from flask import Response
        return Response(buf.getvalue(), mimetype='text/csv',
                        headers={'Content-Disposition': f'attachment; filename=sales_{date_from}_to_{date_to}.csv'})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/reports/download/items-csv', methods=['GET'])
def reports_download_items_csv():
    """Download top-items CSV for a date range."""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        date_from = request.args.get('date_from', datetime.now().strftime('%Y-%m-01'))
        date_to   = request.args.get('date_to',   datetime.now().strftime('%Y-%m-%d'))
        cursor = db.conn.cursor()
        cursor.execute('''
            SELECT i.item_name,
                   ROUND(SUM(bi.quantity),2)   AS qty_sold,
                   ROUND(SUM(bi.item_total),2) AS revenue,
                   ROUND(SUM(bi.gst_amount),2) AS gst_amount
            FROM bill_items bi
            JOIN bills b ON bi.bill_id = b.bill_id
            LEFT JOIN items i ON bi.item_id = i.item_id
            WHERE b.user_id=? AND b.bill_date BETWEEN ? AND ?
            GROUP BY bi.item_id ORDER BY revenue DESC
        ''', (uid, date_from, date_to))
        rows = cursor.fetchall()
        import io, csv as _csv
        buf = io.StringIO()
        w = _csv.writer(buf)
        w.writerow(['Item Name', 'Qty Sold', 'Revenue', 'GST Amount'])
        for r in rows:
            w.writerow([r['item_name'], r['qty_sold'], r['revenue'], r['gst_amount']])
        buf.seek(0)
        from flask import Response
        return Response(buf.getvalue(), mimetype='text/csv',
                        headers={'Content-Disposition': f'attachment; filename=items_sold_{date_from}_to_{date_to}.csv'})
    except Exception as e:
        return _internal_error_response(e)


# ══════════════════════════════════════════════════════════════════
#  PHASE 8 — TAX & COMPLIANCE
# ══════════════════════════════════════════════════════════════════

@app.route('/api/compliance/gst-slabs', methods=['GET'])
def compliance_gst_slabs():
    """Return all unique GST slabs from gst_slabs table + from bill_items."""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor = db.conn.cursor()
        # Existing configured slabs
        cursor.execute('SELECT * FROM gst_slabs WHERE user_id=? ORDER BY rate', (uid,))
        slabs = [dict(r) for r in cursor.fetchall()]
        # Also collect distinct slabs seen in bill_items (auto-discovered)
        cursor.execute('''
            SELECT DISTINCT bi.gst_slab AS rate
            FROM bill_items bi JOIN bills b ON bi.bill_id=b.bill_id
            WHERE b.user_id=?
            ORDER BY bi.gst_slab
        ''', (uid,))
        seen = {r['rate'] for r in cursor.fetchall()}
        configured = {s['rate'] for s in slabs}
        extra = [{'gst_slab_id': None, 'rate': r, 'description': f'{r}% GST', 'user_id': uid}
                 for r in seen if r not in configured]
        return jsonify({'success': True, 'slabs': slabs + extra})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/compliance/hsn-mapping', methods=['GET'])
def compliance_hsn_mapping_get():
    """List all HSN mappings for this user's items."""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor = db.conn.cursor()
        cursor.execute('''
            SELECT h.hsn_id, h.item_id, i.item_name,
                   h.hsn_code, h.gst_slab, h.description,
                   COALESCE(ime.gst_slab, h.gst_slab) AS effective_slab
            FROM hsn_mapping h
            JOIN items i ON h.item_id = i.item_id
            LEFT JOIN item_master_extended ime ON h.item_id = ime.item_master_id
            WHERE h.user_id=?
            ORDER BY i.item_name
        ''', (uid,))
        rows = [dict(r) for r in cursor.fetchall()]
        # Also return items without mapping
        cursor.execute('''
            SELECT i.item_id, i.item_name,
                   COALESCE(ime.gst_slab, ime.gst_percentage, 0) AS gst_slab,
                   ime.hsn_code
            FROM items i
            LEFT JOIN item_master_extended ime ON i.item_id = ime.item_master_id
            LEFT JOIN hsn_mapping h ON i.item_id = h.item_id AND h.user_id=?
            WHERE i.user_id=? AND h.hsn_id IS NULL
            ORDER BY i.item_name
        ''', (uid, uid))
        unmapped = [dict(r) for r in cursor.fetchall()]
        return jsonify({'success': True, 'mappings': rows, 'unmapped': unmapped})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/compliance/hsn-mapping', methods=['POST'])
def compliance_hsn_mapping_post():
    """Create or update HSN mapping for an item (upsert)."""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        data = request.get_json() or {}
        item_id  = int(data.get('item_id', 0))
        hsn_code = str(data.get('hsn_code', '')).strip()
        gst_slab = float(data.get('gst_slab', 0))
        desc     = str(data.get('description', '')).strip()
        if not item_id or not hsn_code:
            return jsonify({'success': False, 'error': 'item_id and hsn_code are required'}), 400
        cursor = db.conn.cursor()
        cursor.execute('''
            INSERT INTO hsn_mapping (user_id, item_id, hsn_code, gst_slab, description, updated_at)
            VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(user_id, item_id) DO UPDATE SET
                hsn_code    = excluded.hsn_code,
                gst_slab    = excluded.gst_slab,
                description = excluded.description,
                updated_at  = CURRENT_TIMESTAMP
        ''', (uid, item_id, hsn_code, gst_slab, desc))
        db.conn.commit()
        return jsonify({'success': True, 'message': 'HSN mapping saved'})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/compliance/hsn-mapping/<int:hsn_id>', methods=['DELETE'])
def compliance_hsn_mapping_delete(hsn_id):
    """Delete an HSN mapping."""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor = db.conn.cursor()
        cursor.execute('DELETE FROM hsn_mapping WHERE hsn_id=? AND user_id=?', (hsn_id, uid))
        db.conn.commit()
        return jsonify({'success': True})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/compliance/gst-ledger', methods=['GET'])
def compliance_gst_ledger():
    """Combined input (purchases) + output (bills) GST ledger for a period."""
    try:
        db = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        date_from = request.args.get('date_from', datetime.now().strftime('%Y-%m-01'))
        date_to   = request.args.get('date_to',   datetime.now().strftime('%Y-%m-%d'))
        cursor = db.conn.cursor()

        # Output GST (bills)
        cursor.execute('''
            SELECT b.bill_number AS ref_number, b.bill_date AS txn_date,
                   COALESCE(c.customer_name, 'Walk-in') AS party,
                   bi.gst_slab,
                   ROUND(SUM(bi.item_total - bi.gst_amount), 2) AS taxable,
                   ROUND(SUM(bi.gst_amount), 2) AS gst_amount,
                   ROUND(SUM(bi.gst_amount)/2, 2) AS cgst,
                   ROUND(SUM(bi.gst_amount)/2, 2) AS sgst,
                   0 AS igst
            FROM bill_items bi
            JOIN bills b ON bi.bill_id = b.bill_id
            LEFT JOIN customer_master c ON b.customer_id = c.customer_id
            WHERE b.user_id=? AND b.bill_date BETWEEN ? AND ?
            GROUP BY b.bill_id, bi.gst_slab
            ORDER BY b.bill_date DESC
        ''', (uid, date_from, date_to))
        output_rows = [dict(r) | {'type': 'OUTPUT'} for r in cursor.fetchall()]

        # Input GST (GRN)
        cursor.execute('''
            SELECT g.grn_number AS ref_number, g.grn_date AS txn_date,
                   COALESCE(s.supplier_name, '—') AS party,
                   COALESCE(ime.gst_slab, ime.gst_percentage, 0) AS gst_slab,
                   ROUND(SUM(gi.quantity * gi.unit_cost), 2)  AS taxable,
                   ROUND(SUM(gi.quantity * gi.unit_cost *
                         COALESCE(ime.gst_slab, ime.gst_percentage, 0) / 100.0), 2) AS gst_amount,
                   ROUND(SUM(gi.quantity * gi.unit_cost *
                         COALESCE(ime.gst_slab, ime.gst_percentage, 0) / 200.0), 2) AS cgst,
                   ROUND(SUM(gi.quantity * gi.unit_cost *
                         COALESCE(ime.gst_slab, ime.gst_percentage, 0) / 200.0), 2) AS sgst,
                   0 AS igst
            FROM grn_items gi
            JOIN grn g ON gi.grn_id = g.grn_id
            LEFT JOIN supplier_master s ON g.supplier_id = s.supplier_id
            LEFT JOIN item_master_extended ime ON gi.item_id = ime.item_master_id
            WHERE g.user_id=? AND g.grn_date BETWEEN ? AND ?
            GROUP BY g.grn_id, COALESCE(ime.gst_slab, 0)
            ORDER BY g.grn_date DESC
        ''', (uid, date_from, date_to))
        input_rows = [dict(r) | {'type': 'INPUT'} for r in cursor.fetchall()]

        total_output = sum(r['gst_amount'] for r in output_rows)
        total_input  = sum(r['gst_amount'] for r in input_rows)

        return jsonify({'success': True,
                        'output_rows': output_rows,
                        'input_rows': input_rows,
                        'summary': {
                            'output_gst': round(total_output, 2),
                            'input_gst':  round(total_input, 2),
                            'net_payable': round(total_output - total_input, 2)
                        },
                        'date_from': date_from, 'date_to': date_to})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/compliance/gstr1', methods=['GET'])
def compliance_gstr1():
    """GSTR-1: Outward supply summary grouped by GST slab for a month."""
    try:
        db = get_db()
        uid  = (get_session_user() or {}).get('user_id', 0)
        month = int(request.args.get('month', datetime.now().month))
        year  = int(request.args.get('year',  datetime.now().year))
        date_from = f'{year}-{month:02d}-01'
        import calendar
        last_day  = calendar.monthrange(year, month)[1]
        date_to   = f'{year}-{month:02d}-{last_day}'
        cursor = db.conn.cursor()
        cursor.execute('''
            SELECT bi.gst_slab,
                   COALESCE(h.hsn_code, '—') AS hsn_code,
                   ROUND(SUM(bi.item_total - bi.gst_amount), 2) AS taxable,
                   ROUND(SUM(bi.gst_amount)/2, 2) AS cgst,
                   ROUND(SUM(bi.gst_amount)/2, 2) AS sgst,
                   0 AS igst,
                   ROUND(SUM(bi.gst_amount), 2) AS total_gst,
                   COUNT(DISTINCT b.bill_id) AS invoice_count,
                   SUM(bi.quantity) AS total_qty
            FROM bill_items bi
            JOIN bills b ON bi.bill_id = b.bill_id
            LEFT JOIN hsn_mapping h ON bi.item_id = h.item_id AND h.user_id = b.user_id
            WHERE b.user_id=? AND b.bill_date BETWEEN ? AND ?
            GROUP BY bi.gst_slab, h.hsn_code
            ORDER BY bi.gst_slab
        ''', (uid, date_from, date_to))
        rows = [dict(r) for r in cursor.fetchall()]
        # Bill-level list for GSTR-1 B2C
        cursor.execute('''
            SELECT b.bill_number, b.bill_date,
                   COALESCE(c.customer_name,'Walk-in') AS customer,
                   COALESCE(c.gstin,'') AS gstin,
                   b.subtotal, b.total_gst, b.total_amount
            FROM bills b
            LEFT JOIN customer_master c ON b.customer_id=c.customer_id
            WHERE b.user_id=? AND b.bill_date BETWEEN ? AND ?
            ORDER BY b.bill_date
        ''', (uid, date_from, date_to))
        invoices = [dict(r) for r in cursor.fetchall()]
        return jsonify({'success': True, 'period': f'{month:02d}/{year}',
                        'slab_summary': rows, 'invoices': invoices,
                        'date_from': date_from, 'date_to': date_to})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/compliance/gstr2', methods=['GET'])
def compliance_gstr2():
    """GSTR-2: Inward supply summary (purchases/GRN) for a month."""
    try:
        db = get_db()
        uid  = (get_session_user() or {}).get('user_id', 0)
        month = int(request.args.get('month', datetime.now().month))
        year  = int(request.args.get('year',  datetime.now().year))
        date_from = f'{year}-{month:02d}-01'
        import calendar
        last_day  = calendar.monthrange(year, month)[1]
        date_to   = f'{year}-{month:02d}-{last_day}'
        cursor = db.conn.cursor()
        cursor.execute('''
            SELECT g.grn_number, g.grn_date,
                   COALESCE(s.supplier_name,'—') AS supplier,
                   COALESCE(s.gstin,'') AS gstin,
                   g.total_amount,
                   ROUND(g.total_amount * 0.12, 2) AS est_gst
            FROM grn g
            LEFT JOIN supplier_master s ON g.supplier_id = s.supplier_id
            WHERE g.user_id=? AND g.grn_date BETWEEN ? AND ?
            ORDER BY g.grn_date
        ''', (uid, date_from, date_to))
        purchases = [dict(r) for r in cursor.fetchall()]
        total_inward  = sum(r['total_amount'] for r in purchases)
        total_est_gst = sum(r['est_gst'] for r in purchases)
        return jsonify({'success': True, 'period': f'{month:02d}/{year}',
                        'purchases': purchases,
                        'summary': {'total_inward': round(total_inward, 2),
                                    'total_est_gst': round(total_est_gst, 2)},
                        'date_from': date_from, 'date_to': date_to})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/compliance/download/gstr1-csv', methods=['GET'])
def compliance_download_gstr1():
    """Download GSTR-1 invoice-level CSV."""
    try:
        db = get_db()
        uid  = (get_session_user() or {}).get('user_id', 0)
        month = int(request.args.get('month', datetime.now().month))
        year  = int(request.args.get('year',  datetime.now().year))
        date_from = f'{year}-{month:02d}-01'
        import calendar
        date_to = f'{year}-{month:02d}-{calendar.monthrange(year, month)[1]}'
        cursor = db.conn.cursor()
        cursor.execute('''
            SELECT b.bill_number, b.bill_date,
                   COALESCE(c.customer_name,'Walk-in') AS customer,
                   COALESCE(c.gstin,'') AS gstin,
                   bi.gst_slab,
                   COALESCE(h.hsn_code,'') AS hsn_code,
                   ROUND(SUM(bi.item_total-bi.gst_amount),2) AS taxable,
                   ROUND(SUM(bi.gst_amount)/2,2) AS cgst,
                   ROUND(SUM(bi.gst_amount)/2,2) AS sgst,
                   ROUND(SUM(bi.gst_amount),2) AS total_gst
            FROM bill_items bi
            JOIN bills b ON bi.bill_id=b.bill_id
            LEFT JOIN customer_master c ON b.customer_id=c.customer_id
            LEFT JOIN hsn_mapping h ON bi.item_id=h.item_id AND h.user_id=b.user_id
            WHERE b.user_id=? AND b.bill_date BETWEEN ? AND ?
            GROUP BY b.bill_id, bi.gst_slab
            ORDER BY b.bill_date, b.bill_number
        ''', (uid, date_from, date_to))
        rows = cursor.fetchall()
        import io, csv as _csv
        buf = io.StringIO()
        w = _csv.writer(buf)
        w.writerow(['Invoice No', 'Date', 'Customer', 'GSTIN', 'GST Slab', 'HSN Code',
                    'Taxable Value', 'CGST', 'SGST', 'Total GST'])
        for r in rows:
            w.writerow([r['bill_number'], r['bill_date'], r['customer'], r['gstin'],
                        str(r['gst_slab'])+'%', r['hsn_code'],
                        r['taxable'], r['cgst'], r['sgst'], r['total_gst']])
        buf.seek(0)
        from flask import Response
        return Response(buf.getvalue(), mimetype='text/csv',
                        headers={'Content-Disposition': f'attachment; filename=GSTR1_{month:02d}_{year}.csv'})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/compliance/download/gstr2-csv', methods=['GET'])
def compliance_download_gstr2():
    """Download GSTR-2 purchase CSV."""
    try:
        db = get_db()
        uid  = (get_session_user() or {}).get('user_id', 0)
        month = int(request.args.get('month', datetime.now().month))
        year  = int(request.args.get('year',  datetime.now().year))
        date_from = f'{year}-{month:02d}-01'
        import calendar
        date_to = f'{year}-{month:02d}-{calendar.monthrange(year, month)[1]}'
        cursor = db.conn.cursor()
        cursor.execute('''
            SELECT g.grn_number, g.grn_date,
                   COALESCE(s.supplier_name,'—') AS supplier,
                   COALESCE(s.gstin,'') AS gstin,
                   g.total_amount
            FROM grn g
            LEFT JOIN supplier_master s ON g.supplier_id=s.supplier_id
            WHERE g.user_id=? AND g.grn_date BETWEEN ? AND ?
            ORDER BY g.grn_date
        ''', (uid, date_from, date_to))
        rows = cursor.fetchall()
        import io, csv as _csv
        buf = io.StringIO()
        w = _csv.writer(buf)
        w.writerow(['GRN No', 'Date', 'Supplier', 'GSTIN', 'Total Amount'])
        for r in rows:
            w.writerow([r['grn_number'], r['grn_date'], r['supplier'], r['gstin'], r['total_amount']])
        buf.seek(0)
        from flask import Response
        return Response(buf.getvalue(), mimetype='text/csv',
                        headers={'Content-Disposition': f'attachment; filename=GSTR2_{month:02d}_{year}.csv'})
    except Exception as e:
        return _internal_error_response(e)


# ─────────────────────────────────────────────────────────────────────────────
# PHASE 9 — MULTI-LOCATION MANAGEMENT
# ─────────────────────────────────────────────────────────────────────────────

@app.route('/api/shops', methods=['GET'])
def shops_get():
    try:
        db  = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor = db.conn.cursor()
        cursor.execute('''
            SELECT shop_id, shop_name, location, address, city, state, pincode,
                   phone, drug_license_number, license_validity_date,
                   gst_number, manager_name, is_active, created_at
            FROM shops WHERE user_id=? ORDER BY shop_name
        ''', (uid,))
        rows = [dict(r) for r in cursor.fetchall()]
        return jsonify({'success': True, 'shops': rows})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/shops', methods=['POST'])
def shops_post():
    try:
        db  = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        d   = request.get_json(force=True)
        if not (d.get('shop_name') or '').strip():
            return jsonify({'success': False, 'error': 'Shop name is required'}), 400
        cursor = db.conn.cursor()
        cursor.execute('''
            INSERT INTO shops (user_id, shop_name, location, address, city, state,
                               pincode, phone, drug_license_number, license_validity_date,
                               gst_number, manager_name, is_active)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,1)
        ''', (uid, d['shop_name'].strip(), d.get('location',''), d.get('address',''),
              d.get('city',''), d.get('state',''), d.get('pincode',''), d.get('phone',''),
              d.get('drug_license_number',''), d.get('license_validity_date') or None,
              d.get('gst_number',''), d.get('manager_name','')))
        db.conn.commit()
        return jsonify({'success': True, 'shop_id': cursor.lastrowid})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/shops/<int:shop_id>', methods=['PUT'])
def shops_put(shop_id):
    try:
        db  = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        d   = request.get_json(force=True)
        cursor = db.conn.cursor()
        cursor.execute('''
            UPDATE shops SET shop_name=?, location=?, address=?, city=?, state=?,
                             pincode=?, phone=?, drug_license_number=?,
                             license_validity_date=?, gst_number=?, manager_name=?,
                             updated_at=CURRENT_TIMESTAMP
            WHERE shop_id=? AND user_id=?
        ''', (d.get('shop_name','').strip(), d.get('location',''), d.get('address',''),
              d.get('city',''), d.get('state',''), d.get('pincode',''), d.get('phone',''),
              d.get('drug_license_number',''), d.get('license_validity_date') or None,
              d.get('gst_number',''), d.get('manager_name',''), shop_id, uid))
        db.conn.commit()
        return jsonify({'success': True})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/shops/<int:shop_id>', methods=['DELETE'])
def shops_delete(shop_id):
    try:
        db  = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor = db.conn.cursor()
        cursor.execute('UPDATE shops SET is_active=0, updated_at=CURRENT_TIMESTAMP WHERE shop_id=? AND user_id=?',
                       (shop_id, uid))
        db.conn.commit()
        return jsonify({'success': True})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/transfers', methods=['GET'])
def transfers_get():
    try:
        db  = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        status = request.args.get('status', '').upper()
        cursor = db.conn.cursor()
        q = '''
            SELECT t.transfer_id, t.transfer_date, t.status, t.notes, t.approved_by,
                   t.created_at, t.from_shop_id, t.to_shop_id,
                   f.shop_name AS from_shop, g.shop_name AS to_shop
            FROM stock_transfers t
            LEFT JOIN shops f ON t.from_shop_id = f.shop_id
            LEFT JOIN shops g ON t.to_shop_id   = g.shop_id
            WHERE t.user_id=?
        '''
        params = [uid]
        if status:
            q += ' AND t.status=?'
            params.append(status)
        q += ' ORDER BY t.created_at DESC'
        cursor.execute(q, params)
        rows = [dict(r) for r in cursor.fetchall()]
        return jsonify({'success': True, 'transfers': rows})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/transfers', methods=['POST'])
def transfers_post():
    try:
        db  = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        d   = request.get_json(force=True)
        if not d.get('from_shop_id') or not d.get('to_shop_id'):
            return jsonify({'success': False, 'error': 'Both shops are required'}), 400
        if int(d['from_shop_id']) == int(d['to_shop_id']):
            return jsonify({'success': False, 'error': 'Source and destination shops cannot be the same'}), 400
        items = d.get('items', [])
        if not items:
            return jsonify({'success': False, 'error': 'At least one item is required'}), 400
        cursor = db.conn.cursor()
        cursor.execute('''
            INSERT INTO stock_transfers (user_id, from_shop_id, to_shop_id, transfer_date, status, notes)
            VALUES (?,?,?,?,?,?)
        ''', (uid, d['from_shop_id'], d['to_shop_id'],
              d.get('transfer_date', datetime.now().strftime('%Y-%m-%d')),
              'PENDING', d.get('notes', '')))
        transfer_id = cursor.lastrowid
        for it in items:
            cursor.execute('''
                INSERT INTO transfer_items (transfer_id, item_id, item_name, batch_number, quantity_sent)
                VALUES (?,?,?,?,?)
            ''', (transfer_id, it.get('item_id', 0), it.get('item_name', ''),
                  it.get('batch_number', ''), it.get('quantity_sent', 0)))
        db.conn.commit()
        return jsonify({'success': True, 'transfer_id': transfer_id})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/transfers/<int:transfer_id>/items', methods=['GET'])
def transfers_items_get(transfer_id):
    try:
        db  = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        cursor = db.conn.cursor()
        cursor.execute('SELECT transfer_id FROM stock_transfers WHERE transfer_id=? AND user_id=?',
                       (transfer_id, uid))
        if not cursor.fetchone():
            return jsonify({'success': False, 'error': 'Not found'}), 404
        cursor.execute('''
            SELECT transfer_item_id, item_id, item_name, batch_number,
                   quantity_sent, quantity_received
            FROM transfer_items WHERE transfer_id=?
        ''', (transfer_id,))
        rows = [dict(r) for r in cursor.fetchall()]
        return jsonify({'success': True, 'items': rows})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/transfers/<int:transfer_id>/receive', methods=['POST'])
def transfers_receive(transfer_id):
    try:
        db  = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        d   = request.get_json(force=True)
        cursor = db.conn.cursor()
        cursor.execute('SELECT status FROM stock_transfers WHERE transfer_id=? AND user_id=?',
                       (transfer_id, uid))
        row = cursor.fetchone()
        if not row:
            return jsonify({'success': False, 'error': 'Transfer not found'}), 404
        if row['status'] == 'RECEIVED':
            return jsonify({'success': False, 'error': 'Transfer already received'}), 400
        for ri in d.get('items', []):
            cursor.execute('''
                UPDATE transfer_items SET quantity_received=?
                WHERE transfer_item_id=? AND transfer_id=?
            ''', (ri.get('quantity_received', 0), ri['transfer_item_id'], transfer_id))
        cursor.execute('''
            UPDATE stock_transfers
            SET status='RECEIVED', approved_by=?, updated_at=CURRENT_TIMESTAMP
            WHERE transfer_id=?
        ''', (d.get('approved_by', ''), transfer_id))
        db.conn.commit()
        return jsonify({'success': True})
    except Exception as e:
        return _internal_error_response(e)


# ─────────────────────────────────────────────────────────────────────────────
# PHASE 10 — ADVANCED ANALYTICS (ABC Analysis + Trend Charts)
# ─────────────────────────────────────────────────────────────────────────────

@app.route('/api/analytics/abc', methods=['GET'])
def analytics_abc():
    try:
        db  = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        # Use date_from / date_to if provided, else all available data
        date_from = request.args.get('date_from')
        date_to   = request.args.get('date_to')
        cursor = db.conn.cursor()
        params = [uid]
        where  = 'user_id=? AND item_name IS NOT NULL AND item_name != \'\''
        if date_from:
            where += ' AND sale_date >= ?'
            params.append(date_from)
        if date_to:
            where += ' AND sale_date <= ?'
            params.append(date_to)
        cursor.execute(f'''
            SELECT item_name,
                   SUM(total_amount) AS annual_revenue,
                   SUM(quantity)     AS annual_qty
            FROM sales
            WHERE {where}
            GROUP BY item_name
            ORDER BY annual_revenue DESC
        ''', params)
        rows = cursor.fetchall()
        # Also return the actual date range present in DB for this user
        cursor.execute('SELECT MIN(sale_date) AS mn, MAX(sale_date) AS mx FROM sales WHERE user_id=?', (uid,))
        dr = cursor.fetchone()
        data_range = {'from': dr['mn'], 'to': dr['mx']} if dr else {}
        if not rows:
            return jsonify({'success': True, 'items': [], 'summary': {'A': 0, 'B': 0, 'C': 0},
                            'total_revenue': 0, 'data_range': data_range})
        total = sum((r['annual_revenue'] or 0) for r in rows)
        cumulative = 0
        items = []
        summary = {'A': 0, 'B': 0, 'C': 0}
        for r in rows:
            rev = r['annual_revenue'] or 0
            pct = (rev / total * 100) if total > 0 else 0
            cumulative += pct
            cat = 'A' if cumulative <= 80 else ('B' if cumulative <= 95 else 'C')
            summary[cat] += 1
            items.append({
                'item_name':      r['item_name'],
                'annual_revenue': round(rev, 2),
                'annual_qty':     round(r['annual_qty'] or 0, 2),
                'pct_revenue':    round(pct, 2),
                'cumulative_pct': round(cumulative, 2),
                'category':       cat
            })
        return jsonify({'success': True, 'items': items, 'summary': summary,
                        'total_revenue': round(total, 2), 'data_range': data_range})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/analytics/sales-trend', methods=['GET'])
def analytics_sales_trend():
    try:
        db  = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        date_from = request.args.get('date_from')
        date_to   = request.args.get('date_to')
        cursor = db.conn.cursor()
        params = [uid]
        where  = 'user_id=? AND sale_date IS NOT NULL'
        if date_from:
            where += ' AND sale_date >= ?'
            params.append(date_from)
        if date_to:
            where += ' AND sale_date <= ?'
            params.append(date_to)
        cursor.execute(f'''
            SELECT strftime('%Y-%m', sale_date) AS month,
                   SUM(total_amount)            AS revenue,
                   SUM(quantity)                AS qty,
                   COUNT(DISTINCT sale_id)      AS txn_count
            FROM sales
            WHERE {where}
            GROUP BY month
            ORDER BY month
        ''', params)
        rows = [dict(r) for r in cursor.fetchall()]
        cursor.execute('SELECT MIN(sale_date) AS mn, MAX(sale_date) AS mx FROM sales WHERE user_id=?', (uid,))
        dr = cursor.fetchone()
        data_range = {'from': dr['mn'], 'to': dr['mx']} if dr else {}
        return jsonify({'success': True, 'months': rows, 'data_range': data_range})
    except Exception as e:
        return _internal_error_response(e)


@app.route('/api/analytics/top-movers', methods=['GET'])
def analytics_top_movers():
    try:
        db  = get_db()
        uid = (get_session_user() or {}).get('user_id', 0)
        date_from = request.args.get('date_from')
        date_to   = request.args.get('date_to')
        cursor = db.conn.cursor()
        # Determine data range within the requested filter window
        base_where = 'user_id=?'
        base_params = [uid]
        if date_from:
            base_where += ' AND sale_date >= ?'
            base_params.append(date_from)
        if date_to:
            base_where += ' AND sale_date <= ?'
            base_params.append(date_to)
        cursor.execute(f'SELECT MIN(sale_date) AS mn, MAX(sale_date) AS mx FROM sales WHERE {base_where}', base_params)
        dr = cursor.fetchone()
        if not dr or not dr['mn']:
            return jsonify({'success': True, 'movers': [], 'data_range': {}})
        from datetime import date as _date
        min_d = _date.fromisoformat(dr['mn'][:10])
        max_d = _date.fromisoformat(dr['mx'][:10])
        mid_d = min_d + (max_d - min_d) // 2
        mid_str = mid_d.isoformat()
        # Build per-half queries respecting the filter window
        recent_where = base_where + " AND sale_date > ? AND item_name IS NOT NULL AND item_name != ''"
        prior_where  = base_where + " AND sale_date <= ? AND item_name IS NOT NULL AND item_name != ''"
        cursor.execute(f'SELECT item_name, SUM(total_amount) AS rev_recent FROM sales WHERE {recent_where} GROUP BY item_name',
                       base_params + [mid_str])
        recent = {r['item_name']: (r['rev_recent'] or 0) for r in cursor.fetchall()}
        cursor.execute(f'SELECT item_name, SUM(total_amount) AS rev_prior FROM sales WHERE {prior_where} GROUP BY item_name',
                       base_params + [mid_str])
        prior = {r['item_name']: (r['rev_prior'] or 0) for r in cursor.fetchall()}
        all_items = set(list(recent.keys()) + list(prior.keys()))
        movers = []
        for name in all_items:
            r_val = recent.get(name, 0)
            p_val = prior.get(name, 0)
            if p_val > 0:
                change_pct = ((r_val - p_val) / p_val) * 100
            elif r_val > 0:
                change_pct = 100.0
            else:
                change_pct = 0.0
            movers.append({
                'item_name':  name,
                'recent_rev': round(r_val, 2),
                'prior_rev':  round(p_val, 2),
                'change_pct': round(change_pct, 1)
            })
        movers.sort(key=lambda x: x['change_pct'], reverse=True)
        return jsonify({'success': True, 'movers': movers,
                        'split_date': mid_str,
                        'data_range': {'from': dr['mn'], 'to': dr['mx']}})
    except Exception as e:
        return _internal_error_response(e)


if __name__ == '__main__':
    # Initialize database tables
    try:
        db = InventoryDatabase()
        db.close()
    except Exception as e:
        print(f"Database initialization error: {e}")

    # Start server - try ports 5000-5010 until one is free
    import socket as _socket
    def _port_free(port):
        with _socket.socket(_socket.AF_INET, _socket.SOCK_STREAM) as s:
            try:
                s.bind(('127.0.0.1', port))
                return True
            except OSError:
                return False
    for _p in range(5000, 5011):
        if _port_free(_p):
            print(f"Starting server on http://127.0.0.1:{_p}")
            app.run(host='127.0.0.1', port=_p, debug=True, use_reloader=True)
            break
    else:
        print("ERROR: No free port found in range 5000-5010")

