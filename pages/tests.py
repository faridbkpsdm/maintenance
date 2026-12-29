import tempfile
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import MaintenanceSite, SiteAccessLog


class DomainMaintenanceRoutingTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_webinar_domain_via_host_header(self):
        response = self.client.get('/', HTTP_HOST='webinar.bkpsdmpamekasan.id')
        self.assertEqual(response.status_code, 503)
        self.assertIn('Retry-After', response)
        self.assertContains(response, 'Platform Webinar Sedang Ditingkatkan', status_code=503)
        self.assertContains(response, 'webinar.bkpsdmpamekasan.id', status_code=503)
        self.assertContains(response, 'id="live-footer-clock"', status_code=503)
        self.assertNotContains(response, 'fonts.googleapis.com', status_code=503)

    def test_mutasi_domain_via_host_header(self):
        response = self.client.get('/', HTTP_HOST='mutasi.bkpsdmpamekasan.id')
        self.assertEqual(response.status_code, 503)
        self.assertIn('Retry-After', response)
        self.assertContains(response, 'Pembaruan Sistem Layanan Mutasi ASN', status_code=503)
        self.assertContains(response, 'mutasi.bkpsdmpamekasan.id', status_code=503)

    def test_mutasi_domain_via_forwarded_host_header(self):
        response = self.client.get(
            '/usulan/kenaikan-pangkat',
            HTTP_HOST='127.0.0.1:8000',
            HTTP_X_FORWARDED_HOST='mutasi.bkpsdmpamekasan.id:443, 10.0.0.1',
        )
        self.assertEqual(response.status_code, 503)
        self.assertContains(response, 'Pembaruan Sistem Layanan Mutasi ASN', status_code=503)
        self.assertContains(response, 'mutasi.bkpsdmpamekasan.id', status_code=503)

    def test_alias_domain_matches_webinar(self):
        response = self.client.get('/jadwal/sesi-1', HTTP_HOST='www.webinar.bkpsdmpamekasan.id')
        self.assertEqual(response.status_code, 503)
        self.assertContains(response, 'Platform Webinar Sedang Ditingkatkan', status_code=503)

    def test_missing_static_asset_path_shows_domain_maintenance_page(self):
        response = self.client.get(
            '/static/portal/assets/images/lambang.9cc6dc32647c.png',
            HTTP_HOST='mutasi.bkpsdmpamekasan.id',
        )
        self.assertEqual(response.status_code, 503)
        self.assertContains(
            response,
            'Pembaruan Sistem Layanan Mutasi ASN',
            status_code=503,
        )

    def test_public_home_only_shows_site_previews(self):
        response = self.client.get('/', HTTP_HOST='localhost:8000')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Web Panel')
        self.assertContains(response, 'webinar.bkpsdmpamekasan.id')
        self.assertContains(response, 'mutasi.bkpsdmpamekasan.id')
        self.assertNotContains(response, 'Diagnostik Header Proxy')
        self.assertNotContains(response, 'Test Host Query')
        self.assertNotContains(response, 'Command Hub')
        self.assertContains(response, 'site-footer')
        self.assertContains(response, 'Lambang Kabupaten Pamekasan')

    def test_access_to_registered_domain_is_logged_without_query_string(self):
        site = MaintenanceSite.objects.get(domain='webinar.bkpsdmpamekasan.id')
        SiteAccessLog.objects.filter(site=site).delete()

        response = self.client.get(
            '/jadwal?token=private-value',
            HTTP_HOST='webinar.bkpsdmpamekasan.id',
            REMOTE_ADDR='192.0.2.10',
            HTTP_USER_AGENT='Maintenance test',
        )

        self.assertEqual(response.status_code, 503)
        log = SiteAccessLog.objects.get(site=site)
        self.assertEqual(log.domain, site.domain)
        self.assertEqual(log.path, '/jadwal')
        self.assertEqual(log.method, 'GET')
        self.assertEqual(log.status_code, 503)
        self.assertEqual(log.ip_address, '192.0.2.10')
        self.assertEqual(log.user_agent, 'Maintenance test')
        self.assertNotIn('private-value', log.path)

    def test_preview_routes_render_200(self):
        res_webinar = self.client.get('/__preview__/webinar/', HTTP_HOST='localhost:8000')
        self.assertEqual(res_webinar.status_code, 200)
        self.assertContains(res_webinar, 'Platform Webinar Sedang Ditingkatkan')

        res_mutasi = self.client.get('/__preview__/mutasi/', HTTP_HOST='localhost:8000')
        self.assertEqual(res_mutasi.status_code, 200)
        self.assertContains(res_mutasi, 'Pembaruan Sistem Layanan Mutasi ASN')

    def test_admin_edit_renders_missing_logo_and_favicon_previews(self):
        admin_user = get_user_model().objects.create_superuser(
            username='admin',
            email='admin@example.com',
            password='test-password',
        )
        self.client.force_login(admin_user)
        site = MaintenanceSite.objects.get(domain='mutasi.bkpsdmpamekasan.id')

        response = self.client.get(f'/admin/pages/maintenancesite/{site.pk}/change/')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Belum ada logo')
        self.assertContains(response, 'Belum ada favicon')

    def test_health_endpoint_reports_matched_site(self):
        response = self.client.get('/__health__/', HTTP_HOST='mutasi.bkpsdmpamekasan.id')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['status'], 'maintenance')
        self.assertEqual(data['matched_site'], 'mutasi.bkpsdmpamekasan.id')
        self.assertEqual(data['theme'], 'mutasi')

    def test_favicon_endpoint_returns_fast_svg(self):
        response = self.client.get('/favicon.ico', HTTP_HOST='mutasi.bkpsdmpamekasan.id')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'image/svg+xml')

    def test_estimated_end_renders_year_month_day_countdown_units(self):
        site = MaintenanceSite.objects.get(domain='mutasi.bkpsdmpamekasan.id')
        site.estimated_end = timezone.now() + timedelta(days=400)
        site.save()

        response = self.client.get('/', HTTP_HOST='mutasi.bkpsdmpamekasan.id')
        self.assertEqual(response.status_code, 503)
        self.assertContains(response, 'id="unit-years"', status_code=503)
        self.assertContains(response, 'id="unit-months"', status_code=503)
        self.assertContains(response, 'id="unit-days"', status_code=503)
        self.assertContains(response, 'Target:', status_code=503)

    def test_logo_and_favicon_upload_and_media_serving(self):
        with tempfile.TemporaryDirectory() as tmp_media:
            with override_settings(MEDIA_ROOT=tmp_media):
                site = MaintenanceSite.objects.get(domain='webinar.bkpsdmpamekasan.id')
                site.logo = SimpleUploadedFile(
                    'bkpsdm-logo.svg',
                    b'<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"></svg>',
                    content_type='image/svg+xml',
                )
                site.favicon = SimpleUploadedFile(
                    'bkpsdm-fav.svg',
                    b'<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16"></svg>',
                    content_type='image/svg+xml',
                )
                site.save()

                page_res = self.client.get('/', HTTP_HOST='webinar.bkpsdmpamekasan.id')
                self.assertEqual(page_res.status_code, 503)
                self.assertContains(page_res, site.logo.url, status_code=503)
                self.assertContains(page_res, site.favicon.url, status_code=503)

                media_res = self.client.get(site.logo.url, HTTP_HOST='webinar.bkpsdmpamekasan.id')
                self.assertEqual(media_res.status_code, 200)
                media_res.close()

    def test_large_raster_logo_and_favicon_are_auto_optimized_on_save(self):
        from io import BytesIO
        from PIL import Image

        buf = BytesIO()
        Image.new('RGBA', (1600, 1600), (16, 185, 129, 255)).save(buf, format='PNG')
        raw_png = buf.getvalue()

        with tempfile.TemporaryDirectory() as tmp_media:
            with override_settings(MEDIA_ROOT=tmp_media):
                site = MaintenanceSite.objects.get(domain='mutasi.bkpsdmpamekasan.id')
                site.logo = SimpleUploadedFile('big-logo.png', raw_png, content_type='image/png')
                site.favicon = SimpleUploadedFile('big-fav.png', raw_png, content_type='image/png')
                site.save()

                self.assertTrue(site.logo.name.endswith('.webp'))
                self.assertLess(site.logo.size, 10000)
                self.assertTrue(site.favicon.name.endswith('.png'))
                self.assertLess(site.favicon.size, 5000)

                with Image.open(site.logo.path) as logo_img:
                    self.assertLessEqual(max(logo_img.size), 512)
                with Image.open(site.favicon.path) as fav_img:
                    self.assertLessEqual(max(fav_img.size), 64)


class AdminSiteAccessLogTests(TestCase):
    def setUp(self):
        self.site = MaintenanceSite.objects.get(domain='webinar.bkpsdmpamekasan.id')
        admin_user = get_user_model().objects.create_superuser(
            username='log-admin',
            email='admin@example.com',
            password='test-password',
        )
        self.client.force_login(admin_user)

    def test_admin_dashboard_and_domain_access_logs_are_available(self):
        SiteAccessLog.objects.create(
            site=self.site,
            domain=self.site.domain,
            path='/jadwal/',
            method='GET',
            status_code=503,
            ip_address='192.0.2.10',
        )

        dashboard = self.client.get(reverse('admin:index'))
        self.assertEqual(dashboard.status_code, 200)
        self.assertContains(dashboard, 'Log Akses Domain')
        self.assertContains(dashboard, 'Dashboard')
        self.assertContains(dashboard, 'alt="Logo BKPSDM Kabupaten Pamekasan"')
        self.assertContains(dashboard, 'LOGO_BKPSDM_baru.webp')

        logs = self.client.get(
            reverse('admin:pages_siteaccesslog_changelist'),
            {'site__id__exact': self.site.id},
        )
        self.assertEqual(logs.status_code, 200)
        self.assertContains(logs, '/jadwal/')
        self.assertContains(logs, self.site.domain)
