from django import template
from django.db.models import Avg
from pages.models import MaintenanceSite

register = template.Library()


@register.simple_tag
def get_maintenance_stats():
    qs = MaintenanceSite.objects.all()
    total = qs.count()
    active = qs.filter(is_active=True).count()
    inactive = total - active
    avg_raw = qs.aggregate(avg=Avg('progress_percent'))['avg']
    avg_progress = round(avg_raw) if avg_raw is not None else 0
    sites = list(qs.order_by('-is_active', 'id')[:8])
    return {
        'total': total,
        'active': active,
        'inactive': inactive,
        'avg_progress': avg_progress,
        'sites': sites,
    }
