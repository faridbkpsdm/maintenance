import ipaddress
from types import SimpleNamespace
from django.core.cache import cache
from django.db import OperationalError, ProgrammingError
from .defaults import get_default_sites_payload
from .models import MaintenanceSite

SITES_CACHE_KEY = 'maintenance_active_sites_v1'


def _normalize_host(raw_host: str) -> str:
    if not raw_host:
        return ''
    first = raw_host.split(',')[0].strip().lower()
    if first.startswith('['):
        # IPv6 like [::1]:8000
        end_bracket = first.find(']')
        if end_bracket != -1:
            return first[: end_bracket + 1]
    return first.split(':', 1)[0].strip()


def get_effective_host(request) -> str:
    forwarded = request.META.get('HTTP_X_FORWARDED_HOST', '')
    if forwarded:
        return _normalize_host(forwarded)
    original = request.META.get('HTTP_X_ORIGINAL_HOST', '')
    if original:
        return _normalize_host(original)
    try:
        return _normalize_host(request.get_host())
    except Exception:
        return _normalize_host(request.META.get('HTTP_HOST', ''))


def is_local_or_ip_host(host: str) -> bool:
    if not host:
        return True
    if host in {'localhost', 'testserver', '[::1]'}:
        return True
    if host.endswith('.local') or host.endswith('.test'):
        return True
    try:
        ipaddress.ip_address(host.strip('[]'))
        return True
    except ValueError:
        return False


def _dict_to_site_obj(item: dict):
    steps = []
    for raw_line in (item.get('maintenance_steps') or '').splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if '|' in line:
            status, label = line.split('|', 1)
            steps.append({'status': status.strip().lower(), 'label': label.strip()})
        else:
            steps.append({'status': 'pending', 'label': line})

    aliases = [
        a.strip().lower()
        for a in (item.get('aliases') or '').replace(',', '\n').splitlines()
        if a.strip()
    ]
    return SimpleNamespace(
        domain=item['domain'],
        aliases=item.get('aliases', ''),
        slug=item['slug'],
        app_name=item['app_name'],
        organization=item.get('organization', 'BKPSDM Kabupaten Pamekasan'),
        theme=item.get('theme', 'system'),
        badge_text=item.get('badge_text', 'PEMELIHARAAN SISTEM'),
        headline=item['headline'],
        description=item['description'],
        progress_percent=item.get('progress_percent', 75),
        estimated_end=item.get('estimated_end'),
        estimated_label=item.get('estimated_label', ''),
        contact_label=item.get('contact_label', ''),
        contact_url=item.get('contact_url', ''),
        http_status=item.get('http_status', 503),
        retry_after_seconds=item.get('retry_after_seconds', 3600),
        is_active=item.get('is_active', True),
        is_default=item.get('is_default', False),
        clean_progress=lambda: max(0, min(100, int(item.get('progress_percent', 75)))),
        get_aliases_list=lambda: aliases,
        get_steps=lambda: steps,
        get_logo_url=lambda: '',
        get_favicon_url=lambda: '',
    )


def get_all_sites():
    cached = cache.get(SITES_CACHE_KEY)
    if cached is not None:
        return cached
    try:
        sites = list(MaintenanceSite.objects.filter(is_active=True).order_by('id'))
        if sites:
            cache.set(SITES_CACHE_KEY, sites, timeout=60)
            return sites
    except (OperationalError, ProgrammingError):
        pass
    return [_dict_to_site_obj(item) for item in get_default_sites_payload()]


def resolve_site_by_host(host: str):
    sites = get_all_sites()
    normalized = (host or '').lower().strip()
    for site in sites:
        if site.domain.lower().strip() == normalized:
            return site
        if normalized in site.get_aliases_list():
            return site
    return None


def resolve_site_by_slug(slug: str):
    sites = get_all_sites()
    target = (slug or '').lower().strip()
    for site in sites:
        if site.slug.lower().strip() == target:
            return site
    return None


def get_default_site():
    sites = get_all_sites()
    for site in sites:
        if site.is_default:
            return site
    return sites[0] if sites else None
