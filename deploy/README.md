# Deploy production ke Ubuntu

Installer satu-perintah untuk menyiapkan Django, Gunicorn, Nginx, systemd, SQLite, static files, media, dan konfigurasi HTTPS opsional.

Untuk development lokal, konfigurasi berada di `.env` pada root project (lihat `.env.example`). File lokal itu tidak dikirim ke Git atau disalin ke server; installer membuat secret dan `.env` production tersendiri di `/opt/maintenance/.env`.

## Sebelum menjalankan

1. Gunakan Ubuntu 24.04 (atau Ubuntu dengan Python 3.12+). Project memakai Django 6.1.
2. Salin seluruh folder project ke server, termasuk `manage.py`, `maintenance/`, `pages/`, `requirements.txt`, dan `deploy/`.
3. Pastikan domain yang tercatat pada `MaintenanceSite` mengarah ke IP server. Installer membaca domain dan alias dari database; migrasi akan menambahkan domain default jika database baru.
4. Pastikan port 80 dapat diakses dari internet. Jika memakai UFW, installer membuka port Nginx; firewall cloud/provider tetap perlu mengizinkan 80 dan 443.
5. Jika ingin HTTPS langsung aktif, siapkan sertifikat PEM/fullchain dan private key tanpa passphrase yang bisa dibaca root. Jika sertifikat belum tersedia, installer tetap memasang site HTTP; gunakan HTTP hanya sementara karena koneksi tidak terenkripsi.

Jika membawa `db.sqlite3` dan `media/` dari komputer lama, hentikan aplikasi yang sedang menggunakannya sebelum menyalin. Pada instalasi pertama, installer menyalinnya ke lokasi data persisten; pada deploy ulang, data server tidak ditimpa.

## Instalasi satu kali

Masuk ke **root folder project** melalui SSH, lalu jalankan:

```bash
sudo bash deploy/install_ubuntu.sh
```

Installer akan:

- memasang paket sistem dan dependency Python di virtualenv;
- menyalin kode ke `/opt/maintenance`;
- menyimpan SQLite, file upload, dan backup database di `/var/lib/maintenance`;
- membuat `/opt/maintenance/.env` dengan secret acak dan permission terbatas;
- menjalankan migrasi, mengumpulkan static files, memasang Nginx dan service systemd;
- menguji konfigurasi Nginx serta melakukan probe HTTP/HTTPS ke halaman maintenance.

### Pertanyaan interaktif installer

- **Path sertifikat SSL fullchain** dan **path private key**. Tekan Enter untuk memakai path tersimpan; masukkan `-` untuk menonaktifkan TLS. Jika sertifikat diberikan, installer memvalidasinya dan menanyakan apakah HTTP perlu dialihkan ke HTTPS.
- **Buat admin Django sekarang?** Jika database belum memiliki superuser aktif, installer menawarkan pembuatan akun dan meminta username/email/password melalui prompt Django. Password tidak ditulis ke file konfigurasi.

Domain tidak perlu diketik ulang: daftar `domain` dan `aliases` di database dipakai untuk Nginx, `ALLOWED_HOSTS`, dan CSRF. Jika tidak memakai HTTPS pada instalasi awal, website langsung tersedia melalui HTTP; jalankan installer kembali setelah sertifikat siap.

## Hasil instalasi

- Project: `/opt/maintenance`
- Konfigurasi project: `/opt/maintenance/.env`
- SQLite dan media persisten: `/var/lib/maintenance/`
- Nginx: `/etc/nginx/sites-available/maintenance-project`
- Service: `maintenance.service`

File `.env` berisi secret dan tidak disalin dari workstation saat deploy. Installer mempertahankan `.env` dan data server pada deploy ulang, serta membuat backup SQLite sebelum migrasi.

## Pemeriksaan dan log

```bash
sudo systemctl status maintenance nginx
sudo journalctl -u maintenance -f
sudo nginx -t
```

## Mengubah HTTPS setelah instalasi

Jalankan kembali installer dan masukkan path sertifikat serta private key. Ia akan memperbarui blok TLS Nginx dan menguji HTTPS. Untuk mengubah pilihan redirect, jawab prompt **Alihkan HTTP ke HTTPS?**. Periksa nilai `DJANGO_SECURE_SSL_REDIRECT` dan `DJANGO_SECURE_COOKIES` di `/opt/maintenance/.env` jika mengubah konfigurasi secara manual.

Installer tidak mengganti konfigurasi Nginx lain yang tidak dibuat olehnya; jika nama file site yang dipakai sudah dimiliki konfigurasi lain, installer berhenti agar konfigurasi lama tidak tertimpa.
