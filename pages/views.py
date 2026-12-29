from django.conf import settings
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.static import serve

from .utils import (
    get_all_sites,
    get_default_site,
    get_effective_host,
    is_local_or_ip_host,
    resolve_site_by_host,
    resolve_site_by_slug,
)

THEME_TEMPLATES = {
    'webinar': 'pages/maintenance_webinar.html',
    'mutasi': 'pages/maintenance_mutasi.html',
    'system': 'pages/maintenance_system.html',
}

ID_MONTHS = (
    '',
    'Jan',
    'Feb',
    'Mar',
    'Apr',
    'Mei',
    'Jun',
    'Jul',
    'Agu',
    'Sep',
    'Okt',
    'Nov',
    'Des',
)


def _format_id_datetime(dt):
    if not dt:
        return ''
    local_dt = timezone.localtime(dt)
    month_name = ID_MONTHS[local_dt.month]
    return f'{local_dt.day:02d} {month_name} {local_dt.year}, {local_dt.strftime("%H:%M")} WIB'


def _render_maintenance(request, site, display_domain, is_preview=False):
    template_name = THEME_TEMPLATES.get(site.theme, 'pages/maintenance_system.html')
    estimated_iso = ''
    estimated_target_text = ''
    if site.estimated_end:
        local_end = timezone.localtime(site.estimated_end)
        estimated_iso = local_end.isoformat()
        estimated_target_text = _format_id_datetime(local_end)

    context = {
        'site': site,
        'display_domain': display_domain or site.domain,
        'steps': site.get_steps(),
        'progress': site.clean_progress(),
        'estimated_iso': estimated_iso,
        'estimated_target_text': estimated_target_text,
        'logo_url': site.get_logo_url(),
        'favicon_url': site.get_favicon_url(),
        'is_preview': is_preview,
        'server_time': timezone.localtime(timezone.now()),
    }

    status_code = 200 if is_preview else int(site.http_status or 503)
    response = render(request, template_name, context, status=status_code)
    if status_code == 503:
        response['Retry-After'] = str(site.retry_after_seconds or 3600)
    response['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
    response['Pragma'] = 'no-cache'
    return response


def maintenance_dispatch(request, extra_path=''):
    query_domain = request.GET.get('domain', '').strip().lower()
    if query_domain:
        site = resolve_site_by_host(query_domain) or get_default_site()
        return _render_maintenance(request, site, query_domain, is_preview=True)

    host = get_effective_host(request)
    matched_site = resolve_site_by_host(host)
    raw_host = request.META.get('HTTP_HOST', '')
    raw_fwd = request.META.get('HTTP_X_FORWARDED_HOST', '')
    if matched_site:
        print(
            f"[MAINTENANCE] host={raw_host!r} x_fwd_host={raw_fwd!r} "
            f"effective={host!r} -> matched={matched_site.domain!r} theme={matched_site.theme!r}",
            flush=True,
        )
        return _render_maintenance(request, matched_site, host, is_preview=False)

    # Localhost / direct LAN IP without domain header shows the management & preview hub
    if is_local_or_ip_host(host) and extra_path in ('', '/'):
        print(
            f"[MAINTENANCE] host={raw_host!r} x_fwd_host={raw_fwd!r} "
            f"effective={host!r} -> hub",
            flush=True,
        )
        sites = get_all_sites()
        return render(
            request,
            'pages/hub.html',
            {
                'sites': sites,
                'detected_host': host or '-',
                'raw_http_host': raw_host or '-',
                'raw_forwarded_host': raw_fwd or '-',
                'raw_forwarded_for': request.META.get('HTTP_X_FORWARDED_FOR', '-'),
            },
        )

    # Any unknown domain or deep path falls back to default maintenance site
    fallback_site = get_default_site()
    if fallback_site:
        print(
            f"[MAINTENANCE] host={raw_host!r} x_fwd_host={raw_fwd!r} "
            f"effective={host!r} -> fallback={fallback_site.domain!r}",
            flush=True,
        )
        return _render_maintenance(request, fallback_site, host, is_preview=False)
    return redirect('pages:hub')


def preview_site(request, slug):
    site = resolve_site_by_slug(slug) or get_default_site()
    return _render_maintenance(request, site, site.domain, is_preview=True)


def hub_view(request):
    sites = get_all_sites()
    return render(
        request,
        'pages/hub.html',
        {
            'sites': sites,
            'detected_host': get_effective_host(request) or '-',
            'raw_http_host': request.META.get('HTTP_HOST', '-'),
            'raw_forwarded_host': request.META.get('HTTP_X_FORWARDED_HOST', '-'),
            'raw_forwarded_for': request.META.get('HTTP_X_FORWARDED_FOR', '-'),
        },
    )


def health_check(request):
    host = get_effective_host(request)
    site = resolve_site_by_host(host)
    return JsonResponse(
        {
            'status': 'maintenance',
            'detected_host': host,
            'matched_site': site.domain if site else None,
            'theme': site.theme if site else None,
            'timestamp': timezone.now().isoformat(),
        }
    )


def favicon_view(request):
    host = get_effective_host(request)
    site = resolve_site_by_host(host) or get_default_site()
    if site and getattr(site, 'favicon', None):
        try:
            response = serve(request, site.favicon.name, document_root=settings.MEDIA_ROOT)
            response['Cache-Control'] = 'public, max-age=604800'
            return response
        except Exception:
            pass
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
        '<rect width="64" height="64" rx="14" fill="#06b6d4"/>'
        '<text x="50%" y="54%" dominant-baseline="middle" text-anchor="middle" '
        'fill="#ffffff" font-family="system-ui,sans-serif" font-weight="800" font-size="26">BK</text>'
        '</svg>'
    )
    response = HttpResponse(svg, content_type='image/svg+xml')
    response['Cache-Control'] = 'public, max-age=86400'
    return response
