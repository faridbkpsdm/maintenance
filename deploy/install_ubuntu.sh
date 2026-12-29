#!/usr/bin/env bash
set -Eeuo pipefail

readonly APP_DIR="/srv/maintenance"
readonly DATA_DIR="${APP_DIR}/data"
readonly LEGACY_APP_DIR="/opt/maintenance"
readonly LEGACY_DATA_DIR="/var/lib/maintenance"
readonly SERVICE_USER="maintenance"
readonly ENV_FILE="${APP_DIR}/.env"
readonly LEGACY_ENV_FILE="${LEGACY_APP_DIR}/.env"
readonly SERVICE_FILE="/etc/systemd/system/maintenance.service"
readonly NGINX_AVAILABLE="/etc/nginx/sites-available/maintenance-project"
readonly NGINX_ENABLED="/etc/nginx/sites-enabled/maintenance-project"

SOURCE_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON_BIN="${PYTHON_BIN:-python3}"

fail() {
    printf '[ERROR] %s\n' "$*" >&2
    exit 1
}

read_env_value() {
    local key="$1"
    local env_path="${ENV_FILE}"
    if [[ ! -f "${env_path}" && -f "${LEGACY_ENV_FILE}" ]]; then
        env_path="${LEGACY_ENV_FILE}"
    fi
    if [[ -f "${env_path}" ]]; then
        awk -F= -v key="${key}" '$1 == key { sub(/^[^=]*=/, ""); print; exit }' "${env_path}"
    fi
}

if [[ "${EUID}" -ne 0 ]]; then
    fail "Jalankan installer dengan sudo: sudo bash deploy/install_ubuntu.sh"
fi
if [[ ! -f /etc/os-release ]] || ! grep -q '^ID=ubuntu$' /etc/os-release; then
    fail "Installer ini hanya mendukung Ubuntu."
fi
if [[ ! -f "${SOURCE_DIR}/manage.py" || ! -f "${SOURCE_DIR}/maintenance/wsgi.py" ]]; then
    fail "Jalankan installer dari folder project yang berisi manage.py."
fi
if [[ -e "${SERVICE_FILE}" ]] && ! grep -q 'Managed by the maintenance project deploy installer' "${SERVICE_FILE}"; then
    fail "File service sudah ada dan bukan milik installer: ${SERVICE_FILE}"
fi
if [[ -e "${NGINX_AVAILABLE}" ]] && ! grep -q 'Managed by the maintenance project deploy installer' "${NGINX_AVAILABLE}"; then
    fail "Konfigurasi Nginx sudah ada dan bukan milik installer: ${NGINX_AVAILABLE}"
fi
if [[ -e "${NGINX_ENABLED}" && ! -L "${NGINX_ENABLED}" ]]; then
    fail "Path Nginx sites-enabled sudah ada dan bukan symlink: ${NGINX_ENABLED}"
fi

SAVED_SSL_CERT="$(read_env_value NGINX_SSL_CERT)"
SAVED_SSL_KEY="$(read_env_value NGINX_SSL_KEY)"
SAVED_HTTPS_REDIRECT="$(read_env_value DJANGO_SECURE_SSL_REDIRECT)"
SSL_CERT_FILE="${SSL_CERT_FILE:-${SAVED_SSL_CERT}}"
SSL_KEY_FILE="${SSL_KEY_FILE:-${SAVED_SSL_KEY}}"
EXPLICIT_HTTPS_REDIRECT="${HTTPS_REDIRECT:-}"
HTTPS_REDIRECT="${EXPLICIT_HTTPS_REDIRECT:-${SAVED_HTTPS_REDIRECT}}"

if [[ -t 0 ]]; then
    read -r -p "Path sertifikat SSL fullchain (Enter=pakai yang tersimpan, -=tanpa TLS): " INPUT_CERT
    if [[ "${INPUT_CERT}" == "-" ]]; then
        SSL_CERT_FILE=""
        SSL_KEY_FILE=""
    elif [[ -n "${INPUT_CERT}" ]]; then
        SSL_CERT_FILE="${INPUT_CERT}"
    fi
    if [[ -n "${SSL_CERT_FILE}" ]]; then
        read -r -p "Path private key SSL (Enter=pakai yang tersimpan): " INPUT_KEY
        if [[ -n "${INPUT_KEY}" ]]; then
            SSL_KEY_FILE="${INPUT_KEY}"
        fi
    fi
fi

if [[ -n "${SSL_CERT_FILE}" || -n "${SSL_KEY_FILE}" ]]; then
    [[ -n "${SSL_CERT_FILE}" && -n "${SSL_KEY_FILE}" ]] || fail "Path sertifikat dan private key harus diisi berpasangan."
    [[ "${SSL_CERT_FILE}" == /* && "${SSL_KEY_FILE}" == /* ]] || fail "Path sertifikat dan private key harus berupa absolute path."
    [[ -r "${SSL_CERT_FILE}" && -f "${SSL_CERT_FILE}" ]] || fail "Sertifikat tidak ditemukan atau tidak bisa dibaca: ${SSL_CERT_FILE}"
    [[ -r "${SSL_KEY_FILE}" && -f "${SSL_KEY_FILE}" ]] || fail "Private key tidak ditemukan atau tidak bisa dibaca: ${SSL_KEY_FILE}"
    [[ "${SSL_CERT_FILE}" =~ ^/[A-Za-z0-9._/+-]+$ ]] || fail "Path sertifikat hanya boleh berisi karakter standar Linux tanpa spasi."
    [[ "${SSL_KEY_FILE}" =~ ^/[A-Za-z0-9._/+-]+$ ]] || fail "Path private key hanya boleh berisi karakter standar Linux tanpa spasi."
    if [[ -n "${SSL_CERT_FILE}" && -z "${SAVED_SSL_CERT}" && -z "${EXPLICIT_HTTPS_REDIRECT}" ]]; then
        HTTPS_REDIRECT="True"
    fi
    if [[ -z "${HTTPS_REDIRECT}" ]]; then
        HTTPS_REDIRECT="True"
    fi
    if [[ -t 0 ]]; then
        if [[ "${HTTPS_REDIRECT,,}" == "true" || "${HTTPS_REDIRECT}" == "1" || "${HTTPS_REDIRECT,,}" == "yes" ]]; then
            read -r -p "Alihkan HTTP ke HTTPS? [Y/n]: " HTTPS_ANSWER
            HTTPS_ANSWER="${HTTPS_ANSWER:-y}"
        else
            read -r -p "Alihkan HTTP ke HTTPS? [y/N]: " HTTPS_ANSWER
            HTTPS_ANSWER="${HTTPS_ANSWER:-n}"
        fi
        case "${HTTPS_ANSWER,,}" in
            n|no) HTTPS_REDIRECT="False" ;;
            *) HTTPS_REDIRECT="True" ;;
        esac
    elif [[ -z "${HTTPS_REDIRECT}" ]]; then
        HTTPS_REDIRECT="True"
    fi
    case "${HTTPS_REDIRECT,,}" in
        true|1|yes|y) HTTPS_REDIRECT="True" ;;
        false|0|no|n) HTTPS_REDIRECT="False" ;;
        *) fail "HTTPS_REDIRECT harus bernilai true atau false." ;;
    esac
else
    HTTPS_REDIRECT="False"
    printf 'TLS tidak dikonfigurasi; site akan aktif melalui HTTP. Isi path sertifikat pada deploy berikutnya untuk mengaktifkan HTTPS.\n'
fi
SECURE_COOKIES="False"
if [[ -n "${SSL_CERT_FILE}" ]]; then
    SECURE_COOKIES="True"
fi

printf '[1/9] Memasang paket sistem...\n'
apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install -y \
    nginx \
    openssl \
    iproute2 \
    rsync \
    curl \
    python3 \
    python3-venv \
    python3-pip
command -v openssl >/dev/null 2>&1 || fail "OpenSSL tidak tersedia untuk memvalidasi sertifikat."
if [[ -n "${SSL_CERT_FILE}" ]]; then
    openssl x509 -in "${SSL_CERT_FILE}" -noout >/dev/null 2>&1 || fail "File sertifikat bukan sertifikat PEM yang valid."
    openssl pkey -in "${SSL_KEY_FILE}" -noout -passin pass: >/dev/null 2>&1 || fail "Private key tidak valid atau menggunakan passphrase. Nginx memerlukan private key tanpa passphrase."
fi

command -v "${PYTHON_BIN}" >/dev/null 2>&1 || fail "Python tidak ditemukan: ${PYTHON_BIN}"
PYTHON_VERSION="$("${PYTHON_BIN}" -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
if ! "${PYTHON_BIN}" -c 'import sys; raise SystemExit(sys.version_info < (3, 12))'; then
    fail "Project memakai Django 6.1 dan memerlukan Python >=3.12. Python terdeteksi: ${PYTHON_VERSION}. Pasang Python 3.12+ atau set PYTHON_BIN."
fi

if [[ "${SOURCE_DIR}" != "${APP_DIR}" ]]; then
    printf '[2/9] Menyalin kode project ke %s...\n' "${APP_DIR}"
    install -d -o root -g root -m 0755 "${APP_DIR}"
    rsync -a \
        --exclude='.git/' \
        --exclude='.venv/' \
        --exclude='venv/' \
        --exclude='.env' \
        --include='.env.example' \
        --exclude='.env.*' \
        --exclude='__pycache__/' \
        --exclude='*.py[cod]' \
        --exclude='db.sqlite3' \
        --exclude='data/' \
        --exclude='media/' \
        --exclude='staticfiles/' \
        "${SOURCE_DIR}/" "${APP_DIR}/"
else
    printf '[2/9] Project sudah berada di %s.\n' "${APP_DIR}"
fi

printf '[3/9] Membuat user service dan folder data persisten...\n'
if ! id -u "${SERVICE_USER}" >/dev/null 2>&1; then
    useradd --system --home-dir "${DATA_DIR}" --shell /usr/sbin/nologin "${SERVICE_USER}"
else
    usermod --home "${DATA_DIR}" "${SERVICE_USER}"
fi
if systemctl is-active --quiet maintenance.service; then
    systemctl stop maintenance.service
fi
install -d -o "${SERVICE_USER}" -g "${SERVICE_USER}" -m 0750 \
    "${DATA_DIR}" "${DATA_DIR}/media" "${APP_DIR}/staticfiles"

if [[ ! -f "${ENV_FILE}" && -f "${LEGACY_ENV_FILE}" ]]; then
    install -o root -g "${SERVICE_USER}" -m 0640 \
        "${LEGACY_ENV_FILE}" "${ENV_FILE}"
fi

if [[ ! -f "${DATA_DIR}/db.sqlite3" ]]; then
    if [[ -f "${LEGACY_DATA_DIR}/db.sqlite3" ]]; then
        install -o "${SERVICE_USER}" -g "${SERVICE_USER}" -m 0640 \
            "${LEGACY_DATA_DIR}/db.sqlite3" "${DATA_DIR}/db.sqlite3"
    elif [[ -f "${SOURCE_DIR}/db.sqlite3" ]]; then
        install -o "${SERVICE_USER}" -g "${SERVICE_USER}" -m 0640 \
            "${SOURCE_DIR}/db.sqlite3" "${DATA_DIR}/db.sqlite3"
    fi
fi

if [[ ! -e "${DATA_DIR}/.media-initialized" ]]; then
    if [[ -d "${LEGACY_DATA_DIR}/media" ]]; then
        cp -an "${LEGACY_DATA_DIR}/media/." "${DATA_DIR}/media/"
    fi
    if [[ -d "${SOURCE_DIR}/media" ]]; then
        cp -an "${SOURCE_DIR}/media/." "${DATA_DIR}/media/"
    fi
    touch "${DATA_DIR}/.media-initialized"
fi
chown -R "${SERVICE_USER}:${SERVICE_USER}" "${DATA_DIR}"

printf '[4/9] Menyiapkan environment produksi dan virtualenv...\n'
if [[ ! -f "${ENV_FILE}" ]]; then
    SECRET_KEY="$("${PYTHON_BIN}" -c 'import secrets; print(secrets.token_urlsafe(64))')"
    umask 077
    cat > "${ENV_FILE}" <<EOF
DJANGO_SECRET_KEY=${SECRET_KEY}
DJANGO_DEBUG=False
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
DJANGO_CSRF_TRUSTED_ORIGINS=https://localhost
DJANGO_SECURE_SSL_REDIRECT=${HTTPS_REDIRECT}
DJANGO_SECURE_COOKIES=${SECURE_COOKIES}
DJANGO_DB_PATH=${DATA_DIR}/db.sqlite3
DJANGO_MEDIA_ROOT=${DATA_DIR}/media
NGINX_SSL_CERT=${SSL_CERT_FILE}
NGINX_SSL_KEY=${SSL_KEY_FILE}
EOF
    chown "root:${SERVICE_USER}" "${ENV_FILE}"
    chmod 0640 "${ENV_FILE}"
elif ! grep -q '^DJANGO_SECRET_KEY=.' "${ENV_FILE}"; then
    fail "${ENV_FILE} sudah ada tetapi DJANGO_SECRET_KEY belum diatur."
fi
umask 022

if [[ ! -x "${APP_DIR}/.venv/bin/python" ]]; then
    "${PYTHON_BIN}" -m venv "${APP_DIR}/.venv"
fi
"${APP_DIR}/.venv/bin/python" -m pip install --upgrade pip
"${APP_DIR}/.venv/bin/python" -m pip install \
    -r "${APP_DIR}/requirements.txt" \
    -r "${APP_DIR}/deploy/requirements-ubuntu.txt"

chown -R root:"${SERVICE_USER}" "${APP_DIR}"
chmod -R u=rwX,g=rX,o=rX "${APP_DIR}"
chown -R "${SERVICE_USER}:${SERVICE_USER}" "${DATA_DIR}"
chmod -R u=rwX,go= "${DATA_DIR}"
chown "root:${SERVICE_USER}" "${ENV_FILE}"
chmod 0640 "${ENV_FILE}"
chown "${SERVICE_USER}:${SERVICE_USER}" "${APP_DIR}/staticfiles"
chmod 0755 "${APP_DIR}/staticfiles"

update_env_values() {
    "${PYTHON_BIN}" - "${ENV_FILE}" "$@" <<'PY'
import os
import sys
from pathlib import Path

env_path = Path(sys.argv[1])
updates = dict(zip(sys.argv[2::2], sys.argv[3::2]))
lines = env_path.read_text().splitlines()
for key, value in updates.items():
    replacement = f"{key}={value}"
    for index, line in enumerate(lines):
        if line.startswith(f"{key}="):
            lines[index] = replacement
            break
    else:
        lines.append(replacement)
env_path.write_text("\n".join(lines) + "\n")
os.chmod(env_path, 0o640)
PY
    chown "root:${SERVICE_USER}" "${ENV_FILE}"
}

update_env_values \
    DJANGO_DB_PATH "${DATA_DIR}/db.sqlite3" \
    DJANGO_MEDIA_ROOT "${DATA_DIR}/media" \
    DJANGO_DEBUG False \
    DJANGO_SECURE_SSL_REDIRECT "${HTTPS_REDIRECT}" \
    DJANGO_SECURE_COOKIES "${SECURE_COOKIES}" \
    NGINX_SSL_CERT "${SSL_CERT_FILE}" \
    NGINX_SSL_KEY "${SSL_KEY_FILE}"

run_as_app() {
    runuser -u "${SERVICE_USER}" -- bash -c '
        set -a
        . "$1"
        set +a
        cd "$2"
        shift 2
        exec "$@"
    ' bash "${ENV_FILE}" "${APP_DIR}" "${APP_DIR}/.venv/bin/python" "$@"
}

printf '[5/9] Mencadangkan database lalu menjalankan migrasi...\n'
if [[ -f "${DATA_DIR}/db.sqlite3" ]]; then
    cp -p "${DATA_DIR}/db.sqlite3" \
        "${DATA_DIR}/db.sqlite3.backup.$(date +%Y%m%d%H%M%S)"
    chown "${SERVICE_USER}:${SERVICE_USER}" "${DATA_DIR}"/db.sqlite3.backup.*
fi
run_as_app manage.py migrate --noinput

SUPERUSER_COUNT="$(run_as_app -c '
import os
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "maintenance.settings")
import django
django.setup()
from django.contrib.auth import get_user_model
print(get_user_model().objects.filter(is_superuser=True, is_active=True).count())
')"
if [[ "${SUPERUSER_COUNT}" == "0" ]]; then
    if [[ -t 0 ]]; then
        read -r -p "Belum ada admin aktif. Buat superuser Django sekarang? [Y/n]: " CREATE_ADMIN
        CREATE_ADMIN="${CREATE_ADMIN:-y}"
        case "${CREATE_ADMIN,,}" in
            n|no) ;;
            *) run_as_app manage.py createsuperuser ;;
        esac
    else
        printf 'Belum ada admin. Setelah deploy, jalankan: cd %s && sudo -u %s .venv/bin/python manage.py createsuperuser\n' "${APP_DIR}" "${SERVICE_USER}"
    fi
fi

printf '[6/9] Membaca domain situs dan mengumpulkan static files...\n'
SITE_CONFIG_OUTPUT="$(run_as_app -c '
import os
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "maintenance.settings")
import re
import ipaddress
import subprocess
import django
django.setup()
from pages.models import MaintenanceSite

hosts = {"localhost", "127.0.0.1"}
local_ipv4s = set()
interface_output = subprocess.run(
    ["ip", "-o", "-4", "addr", "show", "up", "scope", "global"],
    check=True,
    capture_output=True,
    text=True,
).stdout
for line in interface_output.splitlines():
    match = re.search(r"\binet\s+([0-9.]+)/\d+", line)
    if match:
        local_ipv4s.add(str(ipaddress.IPv4Address(match.group(1))))
hosts.update(local_ipv4s)
site_hosts = set()
origins = set()
for site in MaintenanceSite.objects.all():
    names = [site.domain]
    names.extend(site.aliases.replace("\r\n", "\n").replace(",", "\n").splitlines())
    for raw_name in names:
        name = raw_name.strip().lower()
        if not name:
            continue
        if not re.fullmatch(r"[a-z0-9.-]+", name):
            raise SystemExit(f"Domain tidak valid di MaintenanceSite: {name!r}")
        hosts.add(name)
        site_hosts.add(name)
        origins.add(f"https://{name}")
        origins.add(f"http://{name}")
if not origins:
    raise SystemExit("Belum ada domain MaintenanceSite. Tambahkan domain sebelum deploy.")
print(",".join(sorted(hosts)))
print(",".join(sorted(origins)))
print(" ".join(sorted(site_hosts)))
print(" ".join(sorted(local_ipv4s)))
')" || fail "Tidak bisa membaca domain dari database project."
mapfile -t SITE_SETTINGS <<< "${SITE_CONFIG_OUTPUT}"
if [[ "${#SITE_SETTINGS[@]}" -lt 3 || -z "${SITE_SETTINGS[0]}" || -z "${SITE_SETTINGS[1]}" || -z "${SITE_SETTINGS[2]}" ]]; then
    fail "Tidak bisa membaca domain dari database project."
fi
SITE_HOSTS="${SITE_SETTINGS[0]}"
CSRF_ORIGINS="${SITE_SETTINGS[1]}"
NGINX_SERVER_NAMES="${SITE_SETTINGS[2]}"
SERVER_IPV4S="${SITE_SETTINGS[3]:-}"
NGINX_HTTP_SERVER_NAMES="${NGINX_SERVER_NAMES} localhost 127.0.0.1 ${SERVER_IPV4S}"
update_env_values \
    DJANGO_ALLOWED_HOSTS "${SITE_HOSTS}" \
    DJANGO_CSRF_TRUSTED_ORIGINS "${CSRF_ORIGINS}"
run_as_app manage.py check --deploy
run_as_app manage.py collectstatic --noinput

printf '[7/9] Memasang konfigurasi systemd dan Nginx...\n'
install -o root -g root -m 0644 \
    "${APP_DIR}/deploy/maintenance.service" "${SERVICE_FILE}"

"${PYTHON_BIN}" - \
    "${APP_DIR}/deploy/nginx-maintenance.conf" \
    "${NGINX_AVAILABLE}" \
    "${NGINX_HTTP_SERVER_NAMES}" \
    "${NGINX_SERVER_NAMES}" \
    "${HTTPS_REDIRECT}" \
    "${SSL_CERT_FILE}" \
    "${SSL_KEY_FILE}" <<'PY'
import json
import sys
from pathlib import Path

template = Path(sys.argv[1]).read_text()
output = Path(sys.argv[2])
http_server_names = sys.argv[3]
server_names = sys.argv[4]
redirect_http = sys.argv[5].lower() in {"true", "1", "yes"}
certificate = sys.argv[6]
private_key = sys.argv[7]
if not http_server_names or not server_names:
    raise SystemExit("Daftar server_name untuk Nginx kosong.")
if bool(certificate) != bool(private_key):
    raise SystemExit("Path sertifikat dan private key harus diisi berpasangan.")

http_policy = (
    "return 301 https://$host$request_uri;"
    if redirect_http
    else "# HTTP is proxied directly; HTTPS redirect is disabled."
)
if certificate:
    tls_server = f"""server {{
    listen 443 ssl;
    server_name {server_names};

    ssl_certificate {json.dumps(certificate)};
    ssl_certificate_key {json.dumps(private_key)};

    client_max_body_size 20m;
    gzip on;
    gzip_vary on;
    gzip_min_length 1024;
    gzip_types text/plain text/css application/json application/javascript application/xml text/xml image/svg+xml;

    location /static/ {{
        alias /srv/maintenance/staticfiles/;
        try_files $uri @maintenance;
        access_log off;
        expires 1h;
    }}

    location @maintenance {{
        proxy_pass http://maintenance_backend;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_redirect off;
    }}

    location / {{
        proxy_pass http://maintenance_backend;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_redirect off;
    }}
}}
"""
else:
    tls_server = """# TLS is disabled because no certificate paths were supplied.
# Example fullchain: /etc/ssl/certs/maintenance-fullchain.pem
# Example private key: /etc/ssl/private/maintenance-privkey.pem
# Re-run deploy/install_ubuntu.sh and enter both paths to enable HTTPS.
"""

rendered = (
    template
    .replace("__SERVER_NAMES__", http_server_names)
    .replace("__HTTP_POLICY__", http_policy)
    .replace("__TLS_SERVER__", tls_server)
)
output.write_text(rendered)
PY
chown root:root "${NGINX_AVAILABLE}"
chmod 0644 "${NGINX_AVAILABLE}"
if [[ -L "${NGINX_ENABLED}" ]] && [[ "$(readlink -f "${NGINX_ENABLED}")" != "$(readlink -f "${NGINX_AVAILABLE}")" ]]; then
    fail "Symlink Nginx sudah menunjuk konfigurasi lain: ${NGINX_ENABLED}"
fi
ln -sfn "${NGINX_AVAILABLE}" "${NGINX_ENABLED}"

printf '[8/9] Memvalidasi konfigurasi dan mengaktifkan service...\n'
nginx -t
systemctl daemon-reload
systemctl enable --now maintenance.service
systemctl enable --now nginx
systemctl reload nginx

if command -v ufw >/dev/null 2>&1 && ufw status | grep -q '^Status: active'; then
    ufw allow 80/tcp
    if [[ -n "${SSL_CERT_FILE}" ]]; then
        ufw allow 443/tcp
    fi
fi

printf '[9/9] Status deploy...\n'
FIRST_DOMAIN="${NGINX_SERVER_NAMES%% *}"
if [[ "${HTTPS_REDIRECT}" == "True" ]]; then
    RESPONSE_STATUS="$(curl --silent --show-error --location --insecure --max-time 30 \
        --resolve "${FIRST_DOMAIN}:80:127.0.0.1" \
        --resolve "${FIRST_DOMAIN}:443:127.0.0.1" \
        --output /dev/null --write-out '%{http_code}' "http://${FIRST_DOMAIN}/")" \
        || fail "Probe HTTP/HTTPS gagal. Periksa Nginx dan sertifikat."
else
    RESPONSE_STATUS="$(curl --silent --show-error --max-time 15 \
        --resolve "${FIRST_DOMAIN}:80:127.0.0.1" \
        --output /dev/null --write-out '%{http_code}' "http://${FIRST_DOMAIN}/")" \
        || fail "Probe HTTP gagal. Periksa Nginx dan Gunicorn."
    if [[ -n "${SSL_CERT_FILE}" ]]; then
        TLS_STATUS="$(curl --silent --show-error --insecure --max-time 15 \
            --resolve "${FIRST_DOMAIN}:443:127.0.0.1" \
            --output /dev/null --write-out '%{http_code}' "https://${FIRST_DOMAIN}/")" \
            || fail "Probe HTTPS gagal. Periksa sertifikat dan konfigurasi Nginx."
        case "${TLS_STATUS}" in
            200|503) ;;
            *) fail "Probe HTTPS mengembalikan HTTP ${TLS_STATUS}, bukan halaman maintenance." ;;
        esac
    fi
fi
case "${RESPONSE_STATUS}" in
    200|503) ;;
    *) fail "Probe web mengembalikan HTTP ${RESPONSE_STATUS}, bukan halaman maintenance." ;;
esac
systemctl is-active --quiet maintenance.service || fail "Service maintenance tidak aktif."
systemctl is-active --quiet nginx || fail "Service Nginx tidak aktif."
systemctl --no-pager --full status maintenance.service
printf '\nDeploy selesai.\n'
printf 'Domain dari database: %s\n' "${SITE_HOSTS}"
printf 'Nginx config: %s\n' "${NGINX_AVAILABLE}"
printf 'File .env (rahasia): %s\n' "${ENV_FILE}"
printf 'Log aplikasi: sudo journalctl -u maintenance.service -f\n'
if [[ -n "${SSL_CERT_FILE}" ]]; then
    printf 'HTTPS aktif menggunakan sertifikat: %s\n' "${SSL_CERT_FILE}"
else
    printf 'HTTPS belum aktif. Jalankan installer kembali dan masukkan path sertifikat untuk mengaktifkannya.\n'
fi
