from django.contrib import admin
from django.utils.html import format_html
from .models import MaintenanceSite, SiteAccessLog

admin.site.site_header = 'BKPSDM Maintenance Control'
admin.site.site_title = 'Maintenance Admin'
admin.site.index_title = 'Dashboard Manajemen Situs'
admin.site.site_url = '/__hub__/'


@admin.register(MaintenanceSite)
class MaintenanceSiteAdmin(admin.ModelAdmin):
    list_display = (
        'brand_preview',
        'domain',
        'theme_badge',
        'progress_bar',
        'progress_percent',
        'http_badge',
        'is_active',
        'is_default',
        'preview_action',
    )
    list_display_links = ('brand_preview', 'domain')
    list_filter = ('theme', 'is_active', 'is_default', 'http_status')
    search_fields = ('domain', 'aliases', 'app_name', 'headline', 'organization')
    prepopulated_fields = {'slug': ('app_name',)}
    list_editable = ('progress_percent', 'is_active')
    readonly_fields = ('logo_preview', 'favicon_preview', 'created_at', 'updated_at')
    actions = ('activate_sites', 'deactivate_sites', 'mark_progress_complete')
    save_on_top = True

    fieldsets = (
        (
            'Identitas & Routing Domain',
            {
                'description': 'Atur domain utama, alias, dan identitas visual organisasi atau aplikasi.',
                'fields': (
                    ('domain', 'slug'),
                    'aliases',
                    ('app_name', 'organization'),
                    ('logo', 'logo_preview'),
                    ('favicon', 'favicon_preview'),
                    ('is_active', 'is_default'),
                ),
            },
        ),
        (
            'Tampilan & Konten Halaman',
            {
                'description': 'Pilih tema visual, teks utama, dan daftar tahapan pemeliharaan.',
                'fields': (
                    ('theme', 'badge_text'),
                    'headline',
                    'description',
                    'progress_percent',
                    'maintenance_steps',
                ),
            },
        ),
        (
            'Estimasi & Bantuan',
            {
                'fields': (
                    ('estimated_end', 'estimated_label'),
                    ('contact_label', 'contact_url'),
                )
            },
        ),
        (
            'Respons HTTP (Proxy / SEO)',
            {
                'classes': ('collapse',),
                'fields': (
                    ('http_status', 'retry_after_seconds'),
                    ('created_at', 'updated_at'),
                ),
            },
        ),
    )

    @admin.display(description='Aplikasi')
    def brand_preview(self, obj):
        logo_url = obj.get_logo_url() or obj.get_favicon_url()
        if logo_url:
            thumb = format_html(
                '<img src="{}" alt="" style="width:28px;height:28px;object-fit:contain;border-radius:7px;background:#f8fafc;border:1px solid #e2e8f0;padding:2px;" />',
                logo_url,
            )
        else:
            initials = (obj.app_name or 'BK')[:2].upper()
            thumb = format_html(
                '<span style="width:28px;height:28px;border-radius:7px;display:inline-flex;align-items:center;justify-content:center;background:linear-gradient(135deg,#0284c7,#4f46e5);color:#fff;font-weight:700;font-size:11px;">{}</span>',
                initials,
            )
        return format_html(
            '<div style="display:flex;align-items:center;gap:10px;">{}<span style="font-weight:600;color:#0f172a;">{}</span></div>',
            thumb,
            obj.app_name,
        )

    @admin.display(description='Tema', ordering='theme')
    def theme_badge(self, obj):
        styles = {
            'webinar': ('#e0f2fe', '#0369a1', '#bae6fd', 'Webinar'),
            'mutasi': ('#d1fae5', '#047857', '#a7f3d0', 'Mutasi'),
            'system': ('#ede9fe', '#6d28d9', '#ddd6fe', 'System'),
        }
        bg, fg, border, label = styles.get(
            obj.theme, ('#f1f5f9', '#334155', '#cbd5e1', obj.theme)
        )
        return format_html(
            '<span style="display:inline-flex;align-items:center;padding:3px 10px;border-radius:999px;font-size:11px;font-weight:700;background:{};color:{};border:1px solid {};">{}</span>',
            bg,
            fg,
            border,
            label,
        )

    @admin.display(description='Progres', ordering='progress_percent')
    def progress_bar(self, obj):
        pct = obj.clean_progress()
        color = '#059669' if pct >= 90 else ('#0284c7' if pct >= 50 else '#d97706')
        return format_html(
            '<div style="display:flex;align-items:center;gap:8px;min-width:110px;">'
            '<div style="flex:1;height:7px;background:#e2e8f0;border-radius:999px;overflow:hidden;">'
            '<div style="width:{}%;height:100%;background:{};border-radius:999px;"></div>'
            '</div>'
            '<span style="font-family:JetBrains Mono,monospace;font-size:11px;font-weight:600;color:#475569;">{}%</span>'
            '</div>',
            pct,
            color,
            pct,
        )

    @admin.display(description='HTTP', ordering='http_status')
    def http_badge(self, obj):
        if obj.http_status == 503:
            bg, fg = '#fef3c7', '#b45309'
        else:
            bg, fg = '#dcfce7', '#15803d'
        return format_html(
            '<span style="display:inline-block;padding:2px 8px;border-radius:6px;font-family:JetBrains Mono,monospace;font-size:11px;font-weight:700;background:{};color:{};">{}</span>',
            bg,
            fg,
            obj.http_status,
        )

    @admin.display(description='Aksi')
    def preview_action(self, obj):
        return format_html(
            '<a href="/__preview__/{}/" target="_blank" rel="noopener noreferrer" '
            'style="display:inline-flex;align-items:center;gap:4px;padding:4px 10px;border-radius:8px;'
            'background:#f0f9ff;color:#0284c7;border:1px solid #bae6fd;font-size:11.5px;font-weight:600;text-decoration:none;">'
            'Preview ↗</a>',
            obj.slug,
        )

    @admin.display(description='Pratinjau Logo')
    def logo_preview(self, obj):
        url = obj.get_logo_url()
        if not url:
            return format_html(
                '<span style="color:#94a3b8;font-size:12px;">{}</span>',
                'Belum ada logo',
            )
        return format_html(
            '<img src="{}" alt="Logo" style="max-height:56px;max-width:220px;object-fit:contain;border-radius:10px;padding:6px;background:#f8fafc;border:1px solid #e2e8f0;" />',
            url,
        )

    @admin.display(description='Pratinjau Favicon')
    def favicon_preview(self, obj):
        url = obj.get_favicon_url()
        if not url:
            return format_html(
                '<span style="color:#94a3b8;font-size:12px;">{}</span>',
                'Belum ada favicon',
            )
        return format_html(
            '<img src="{}" alt="Favicon" style="width:36px;height:36px;object-fit:contain;border-radius:8px;padding:4px;background:#f8fafc;border:1px solid #e2e8f0;" />',
            url,
        )

    @admin.action(description='Aktifkan situs terpilih')
    def activate_sites(self, request, queryset):
        updated = queryset.update(is_active=True)
        self.message_user(request, f'{updated} situs berhasil diaktifkan.')

    @admin.action(description='Nonaktifkan situs terpilih')
    def deactivate_sites(self, request, queryset):
        updated = queryset.update(is_active=False)
        self.message_user(request, f'{updated} situs berhasil dinonaktifkan.')

    @admin.action(description='Set progres pemeliharaan ke 100%%')
    def mark_progress_complete(self, request, queryset):
        updated = queryset.update(progress_percent=100)
        self.message_user(request, f'Progres {updated} situs diatur ke 100%.')


@admin.register(SiteAccessLog)
class SiteAccessLogAdmin(admin.ModelAdmin):
    list_display = (
        'accessed_at',
        'domain',
        'site',
        'method',
        'path',
        'status_code',
        'ip_address',
    )
    list_filter = ('site', 'method', 'status_code', 'accessed_at')
    search_fields = ('domain', 'path', 'ip_address', 'user_agent')
    date_hierarchy = 'accessed_at'
    ordering = ('-accessed_at',)
    readonly_fields = (
        'site',
        'domain',
        'path',
        'method',
        'status_code',
        'ip_address',
        'user_agent',
        'accessed_at',
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
