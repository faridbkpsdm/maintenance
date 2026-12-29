from .models import MaintenanceSite, SiteAccessLog
from .utils import get_effective_host, resolve_site_by_host


class SiteAccessLogMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        host = get_effective_host(request)
        site = resolve_site_by_host(host)
        response = self.get_response(request)

        if isinstance(site, MaintenanceSite):
            SiteAccessLog.objects.create(
                site=site,
                domain=host[:255],
                path=request.path_info[:512],
                method=request.method[:10],
                status_code=response.status_code,
                ip_address=request.META.get('REMOTE_ADDR', '')[:45],
                user_agent=request.META.get('HTTP_USER_AGENT', '')[:512],
            )

        return response
