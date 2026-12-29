# Deploy production ke Ubuntu

Installer satu-perintah untuk menyiapkan Django, Gunicorn, Nginx, systemd, SQLite, static files, media, dan konfigurasi HTTPS opsional.

Untuk development lokal, konfigurasi berada di `.env` pada root project (lihat `.env.example`). File lokal itu tidak dikirim ke Git atau disalin ke server; installer membuat secret dan `.env` production tersendiri di `/srv/maintenance/.env`.

## Sebelum menjalankan

1. Gunakan Ubuntu 24.04 (atau Ubuntu dengan Python 3.12+). Project memakai Django 6.1.
2. Salin seluruh folder project ke server, termasuk `manage.py`, `maintenance/`, `pages/`, `requirements.txt`, dan `deploy/`.
3. Pastikan domain yang tercatat pada `MaintenanceSite` mengarah ke IP server. Installer membaca domain dan alias dari database; migrasi akan menambahkan domain default jika database baru.
4. Pastikan port 80 dapat diakses dari internet. Jika memakai UFW, installer membuka port Nginx; firewall cloud/provider tetap perlu mengizinkan 80 dan 443.
5. Jika ingin HTTPS langsung aktif, siapkan sertifikat PEM/fullchain dan private key tanpa passphrase yang bisa dibaca root. Jika sertifikat belum tersedia, installer tetap memasang site HTTP; gunakan HTTP hanya sementara karena koneksi tidak terenkripsi.

Jika membawa `db.sqlite3` dan `media/` dari komputer lama, hentikan aplikasi yang sedang menggunakannya sebelum menyalin. Pada instalasi pertama, installer menyalinnya ke `/srv/maintenance/data/`; pada deploy ulang, data server tidak ditimpa. Jika server masih memiliki instalasi lama, installer menyalin `.env`, database, dan media dari `/opt/maintenance` serta `/var/lib/maintenance` ke lokasi baru tanpa menghapus file lama.

## Instalasi satu kali

Masuk ke **root folder project** melalui SSH, lalu jalankan:

```bash
sudo bash deploy/install_ubuntu.sh
```

Installer akan:

- memasang paket sistem dan dependency Python di virtualenv;
- menyalin kode dan skrip installer ke `/srv/maintenance`;
- menyimpan `.env` di `/srv/maintenance/.env`, serta SQLite, file upload, dan backup database di `/srv/maintenance/data/`;
- menjalankan migrasi, mengumpulkan static files, memasang Nginx dan service systemd;
- melayani file static langsung dari Nginx, mengaktifkan gzip untuk respons yang sesuai, dan memakai koneksi persisten ke Gunicorn;
- menguji konfigurasi Nginx serta melakukan probe HTTP/HTTPS ke halaman maintenance.

### Pertanyaan interaktif installer

- **Path sertifikat SSL fullchain** dan **path private key**. Tekan Enter untuk memakai path tersimpan; masukkan `-` untuk menonaktifkan TLS. Jika sertifikat diberikan, installer memvalidasinya dan menanyakan apakah HTTP perlu dialihkan ke HTTPS.
- **Buat admin Django sekarang?** Jika database belum memiliki superuser aktif, installer menawarkan pembuatan akun dan meminta username/email/password melalui prompt Django. Password tidak ditulis ke file konfigurasi.

Domain tidak perlu diketik ulang: daftar `domain` dan `aliases` di database dipakai untuk Nginx, `ALLOWED_HOSTS`, dan CSRF. Jika tidak memakai HTTPS pada instalasi awal, website langsung tersedia melalui HTTP; jalankan installer kembali setelah sertifikat siap.

Pada server itu sendiri, `http://localhost` dan `http://127.0.0.1` juga diarahkan ke aplikasi. Installer mendeteksi alamat IPv4 pada interface server dan memasukkannya ke Nginx serta `ALLOWED_HOSTS`, sehingga alamat LAN seperti `http://10.20.30.16` juga dapat digunakan. Jika membuka browser dari komputer lain, `localhost` menunjuk ke komputer tersebut, bukan ke server; gunakan domain atau alamat IP server. Jika HTTP otomatis dialihkan ke HTTPS, gunakan domain yang tercakup dalam sertifikat SSL.

## Hasil instalasi

- Project dan installer: `/srv/maintenance/` (installer ada di `/srv/maintenance/deploy/install_ubuntu.sh`)
- Konfigurasi project: `/srv/maintenance/.env`
- SQLite, media, dan backup database: `/srv/maintenance/data/`
- Static files: `/srv/maintenance/staticfiles/`
- Konfigurasi aktif Nginx: `/etc/nginx/sites-available/maintenance-project`
- Konfigurasi aktif systemd: `/etc/systemd/system/maintenance.service`

File `.env` berisi secret dan tidak disalin dari workstation saat deploy. File konfigurasi aktif Nginx dan systemd tetap berada di `/etc` sesuai standar Ubuntu; template sumbernya ada di `/srv/maintenance/deploy/`. Installer mempertahankan `.env` dan data server pada deploy ulang, serta membuat backup SQLite sebelum migrasi.

## Pemeriksaan dan log

```bash
sudo systemctl status maintenance nginx
sudo journalctl -u maintenance -f
sudo nginx -t
```

## Mengubah HTTPS setelah instalasi

Jalankan kembali installer dan masukkan path sertifikat serta private key. Ia akan memperbarui blok TLS Nginx dan menguji HTTPS. Untuk mengubah pilihan redirect, jawab prompt **Alihkan HTTP ke HTTPS?**. Periksa nilai `DJANGO_SECURE_SSL_REDIRECT` dan `DJANGO_SECURE_COOKIES` di `/srv/maintenance/.env` jika mengubah konfigurasi secara manual.

Installer tidak mengganti konfigurasi Nginx lain yang tidak dibuat olehnya; jika nama file site yang dipakai sudah dimiliki konfigurasi lain, installer berhenti agar konfigurasi lama tidak tertimpa.
