from datetime import timedelta
from django.utils import timezone


def get_default_sites_payload():
    now = timezone.now()
    return [
        {
            'domain': 'webinar.bkpsdmpamekasan.id',
            'aliases': 'www.webinar.bkpsdmpamekasan.id',
            'slug': 'webinar',
            'app_name': 'Portal Webinar & Pengembangan Kompetensi ASN',
            'organization': 'BKPSDM Kabupaten Pamekasan',
            'theme': 'webinar',
            'badge_text': 'PEMELIHARAAN PORTAL WEBINAR',
            'headline': 'Platform Webinar Sedang Ditingkatkan',
            'description': (
                'Kami sedang melakukan optimalisasi server streaming, sinkronisasi presensi peserta, '
                'dan pembaruan generator e-sertifikat otomatis agar pelaksanaan webinar berjalan lebih stabil dan lancar.'
            ),
            'progress_percent': 76,
            'maintenance_steps': (
                'done|Pencadangan Data Peserta & Riwayat Sertifikat\n'
                'done|Pembaruan Modul Streaming & Ruang Virtual\n'
                'active|Optimalisasi Engine E-Sertifikat & Presensi Real-Time\n'
                'pending|Pengujian Beban & Verifikasi Keamanan Akhir'
            ),
            'estimated_end': now + timedelta(hours=2),
            'estimated_label': 'Estimasi selesai dalam ± 2 jam',
            'contact_label': 'Portal Resmi BKPSDM',
            'contact_url': 'https://bkpsdm.pamekasankab.go.id',
            'http_status': 503,
            'retry_after_seconds': 3600,
            'is_active': True,
            'is_default': True,
        },
        {
            'domain': 'mutasi.bkpsdmpamekasan.id',
            'aliases': 'www.mutasi.bkpsdmpamekasan.id',
            'slug': 'mutasi',
            'app_name': 'Sistem Layanan Mutasi & Kepegawaian ASN',
            'organization': 'BKPSDM Kabupaten Pamekasan',
            'theme': 'mutasi',
            'badge_text': 'PEMELIHARAAN LAYANAN MUTASI',
            'headline': 'Pembaruan Sistem Layanan Mutasi ASN',
            'description': (
                'Saat ini kami sedang melakukan pemeliharaan terstruktur pada sistem pengajuan berkas, '
                'alur verifikasi digital, dan sinkronisasi basis data kepegawaian demi keamanan serta ketepatan layanan mutasi.'
            ),
            'progress_percent': 68,
            'maintenance_steps': (
                'done|Pencadangan Terenkripsi Berkas Usulan Mutasi\n'
                'done|Pemutakhiran Validasi Dokumen & Alur Persetujuan\n'
                'active|Sinkronisasi Database Kepegawaian & Tracking SK\n'
                'pending|Audit Integritas Data & Aktivasi Layanan'
            ),
            'estimated_end': now + timedelta(hours=3),
            'estimated_label': 'Estimasi selesai dalam ± 3 jam',
            'contact_label': 'Portal Resmi BKPSDM',
            'contact_url': 'https://bkpsdm.pamekasankab.go.id',
            'http_status': 503,
            'retry_after_seconds': 3600,
            'is_active': True,
            'is_default': False,
        },
    ]
