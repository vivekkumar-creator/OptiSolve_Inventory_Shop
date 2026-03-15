const FALLBACK_IMAGES = [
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
];

const API_BASE = `${window.location.origin}/api`;

function setNoData(containerId, text) {
    const el = document.getElementById(containerId);
    if (!el) return;
    el.textContent = '';
    const p = document.createElement('p');
    p.className = 'no-data';
    p.textContent = text;
    el.appendChild(p);
}

function getSafeUrl(url, fallback = '#') {
    try {
        const parsed = new URL(String(url || ''), window.location.origin);
        if (parsed.protocol === 'http:' || parsed.protocol === 'https:') {
            return parsed.href;
        }
    } catch (_) {}
    return fallback;
}

function buildNewsCard(news, idx) {
    const fallback = FALLBACK_IMAGES[idx % FALLBACK_IMAGES.length];

    const card = document.createElement('a');
    card.className = 'news-card';
    card.href = getSafeUrl(news?.link, '#');
    card.target = '_blank';
    card.rel = 'noopener noreferrer';

    const img = document.createElement('img');
    img.src = getSafeUrl(news?.image_url, fallback);
    img.alt = 'Medical news image';
    img.loading = 'lazy';
    img.referrerPolicy = 'no-referrer';
    img.addEventListener('error', () => {
        img.src = fallback;
    });

    const body = document.createElement('div');
    body.className = 'news-card-body';

    const meta = document.createElement('div');
    meta.className = 'news-meta';
    const source = news?.source || 'Medical News';
    const published = news?.published_at || '-';
    meta.textContent = `${source} • ${published}`;

    const title = document.createElement('div');
    title.className = 'news-title';
    title.textContent = news?.title || '-';

    const desc = document.createElement('div');
    desc.className = 'news-desc';
    desc.textContent = news?.description || 'Click to read full article.';

    body.appendChild(meta);
    body.appendChild(title);
    body.appendChild(desc);

    card.appendChild(img);
    card.appendChild(body);

    return card;
}

async function apiFetch(url, options = {}) {
    const response = await fetch(url, { credentials: 'same-origin', ...options });
    if (!response.ok) {
        let message = `HTTP ${response.status}`;
        try {
            const data = await response.json();
            message = data.error || message;
        } catch (_) {}
        throw new Error(message);
    }
    return response.json();
}

async function loadMedicalNews() {
    const data = await apiFetch(`${API_BASE}/insights/medical-news?limit=8`);
    const items = data.items || [];
    const list = document.getElementById('newsList');
    const updatedAt = document.getElementById('newsUpdatedAt');

    if (updatedAt) {
        const value = data.fetched_at ? new Date(data.fetched_at).toLocaleString() : '-';
        updatedAt.textContent = `Last updated: ${value}`;
    }

    if (!items.length) {
        setNoData('newsList', 'No medicine news available right now');
        return;
    }

    list.textContent = '';
    items.forEach((news, idx) => {
        list.appendChild(buildNewsCard(news, idx));
    });
}

async function loadOverview() {
    try {
        await loadMedicalNews();
    } catch (error) {
        console.error('Overview load error:', error);
    }
}

document.addEventListener('DOMContentLoaded', () => {
    const refreshBtn = document.getElementById('refreshBtn');
    if (refreshBtn) refreshBtn.addEventListener('click', loadOverview);
    loadOverview();

    // Auto-refresh every 15 minutes silently in the background
    setInterval(() => {
        loadOverview();
    }, 15 * 60 * 1000);
});
