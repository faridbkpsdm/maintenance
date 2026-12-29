from django.core.cache import cache
from django.db import models
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver
from .image_utils import optimize_image_field


class MaintenanceSite(models.Model):
    THEME_CHOICES = [
        ('webinar', 'Webinar & Live Streaming (Indigo / Cyan)'),
        ('mutasi', 'Mutasi & Kepegawaian (Emerald / Gold)'),
        ('system', 'System & Cloud Upgrade (Slate / Violet)'),
    ]

    HTTP_STATUS_CHOICES = [
        (503, '503 Service Unavailable (Rekomendasi SEO)'),
        (200, '200 OK (Jika proxy menimpa halaman 503)'),
    ]

    domain = models.CharField(
        max_length=255,
        unique=True,
        help_text='Domain utama tanpa http/https, misal: webinar.bkpsdmpamekasan.id',
    )
    aliases = models.TextField(
        blank=True,
        help_text='Domain alias (pisahkan dengan koma atau baris baru), misal: www.webinar.bkpsdmpamekasan.id',
    )
    slug = models.SlugField(max_length=100, unique=True)
    app_name = models.CharField(max_length=150)
    organization = models.CharField(
        max_length=150,
        default='BKPSDM Kabupaten Pamekasan',
    )
    logo = models.FileField(
        upload_to='branding/logos/',
        blank=True,
        null=True,
        help_text='Upload logo BKPSDM / aplikasi (PNG, SVG, JPG, WEBP)',
    )
    favicon = models.FileField(
        upload_to='branding/favicons/',
        blank=True,
        null=True,
        help_text='Upload favicon tab browser (ICO, PNG, SVG)',
    )
    theme = models.CharField(
        max_length=32,
        choices=THEME_CHOICES,
        default='system',
    )
    badge_text = models.CharField(
        max_length=100,
        default='PEMELIHARAAN SISTEM',
    )
    headline = models.CharField(max_length=200)
    description = models.TextField()
    progress_percent = models.PositiveSmallIntegerField(
        default=75,
        help_text='Persentase progres maintenance (0-100)',
    )
    maintenance_steps = models.TextField(
        blank=True,
        help_text=(
            'Satu baris per tahap dengan format: status|Judul Tahap '
            '(status: done, active, pending)'
        ),
    )
    estimated_end = models.DateTimeField(
        null=True,
        blank=True,
        help_text='Waktu target selesai untuk countdown timer (opsional)',
    )
    estimated_label = models.CharField(
        max_length=120,
        default='Estimasi selesai secepatnya',
        help_text='Teks estimasi jika countdown tidak diatur atau telah lewat',
    )
    contact_label = models.CharField(
        max_length=120,
        default='Hubungi Helpdesk BKPSDM',
    )
    contact_url = models.CharField(
        max_length=255,
        blank=True,
        help_text='Link bantuan, misal https://bkpsdm.pamekasankab.go.id atau https://wa.me/62...',
    )
    http_status = models.PositiveSmallIntegerField(
        choices=HTTP_STATUS_CHOICES,
        default=503,
    )
    retry_after_seconds = models.PositiveIntegerField(
        default=3600,
        help_text='Header Retry-After dalam detik (saat status 503)',
    )
    is_active = models.BooleanField(default=True)
    is_default = models.BooleanField(
        default=False,
        help_text='Gunakan sebagai halaman fallback untuk domain lain yang belum terdaftar',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['id']
        verbose_name = 'Situs Maintenance'
        verbose_name_plural = 'Daftar Situs Maintenance'

    def __str__(self):
        return f'{self.domain} ({self.app_name})'

    def save(self, *args, **kwargs):
        optimize_image_field(self.logo, max_dimension=512, output_format='WEBP')
        optimize_image_field(self.favicon, max_dimension=64, output_format='PNG')
        super().save(*args, **kwargs)

    def clean_progress(self):
        return max(0, min(100, int(self.progress_percent or 0)))

    def get_aliases_list(self):
        if not self.aliases:
            return []
        raw = self.aliases.replace('\r\n', '\n').replace(',', '\n')
        return [item.strip().lower() for item in raw.split('\n') if item.strip()]

    def get_steps(self):
        steps = []
        for raw_line in (self.maintenance_steps or '').splitlines():
            line = raw_line.strip()
            if not line:
                continue
            if '|' in line:
                status, label = line.split('|', 1)
                status = status.strip().lower()
                if status not in {'done', 'active', 'pending'}:
                    status = 'pending'
                steps.append({'status': status, 'label': label.strip()})
            else:
                steps.append({'status': 'pending', 'label': line})
        return steps

    def get_logo_url(self):
        try:
            return self.logo.url if self.logo else ''
        except ValueError:
            return ''

    def get_favicon_url(self):
        try:
            return self.favicon.url if self.favicon else ''
        except ValueError:
            return ''


class SiteAccessLog(models.Model):
    site = models.ForeignKey(
        MaintenanceSite,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='access_logs',
    )
    domain = models.CharField(max_length=255)
    path = models.CharField(max_length=512)
    method = models.CharField(max_length=10)
    status_code = models.PositiveSmallIntegerField()
    ip_address = models.CharField(max_length=45, blank=True)
    user_agent = models.CharField(max_length=512, blank=True)
    accessed_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-accessed_at']
        verbose_name = 'Log Akses Situs'
        verbose_name_plural = 'Log Akses Situs'
        indexes = [
            models.Index(
                fields=['site', '-accessed_at'],
                name='pages_access_site_time_idx',
            ),
            models.Index(
                fields=['domain', '-accessed_at'],
                name='pages_access_domain_time_idx',
            ),
        ]

    def __str__(self):
        return f'{self.domain} {self.method} {self.path} ({self.status_code})'


@receiver([post_save, post_delete], sender=MaintenanceSite)
def _invalidate_sites_cache(**kwargs):
    cache.delete('maintenance_active_sites_v1')
