#!/usr/bin/env python3
# =====================================================================
#  Ptero Auto Installer (Python port)
#  Menu interaktif instalasi Pterodactyl Panel + Wings
#  Target : Ubuntu 22.04 / 24.04  (jalan sebagai root)
#  Author : Zyrosh
# =====================================================================
import json
import os
import shutil
import subprocess
import tempfile
import urllib.error
import urllib.request
from datetime import datetime
from getpass import getpass

PANEL_DIR = "/var/www/pterodactyl"
WINGS_DIR = "/etc/pterodactyl"

# ------------------------------- warna -------------------------------
R = "\033[0m"; B = "\033[1m"
CY = "\033[36m"; MG = "\033[35m"; GR = "\033[32m"
YE = "\033[33m"; RD = "\033[31m"; WH = "\033[97m"


def info(msg): print(f"{CY}[INFO]{R} {msg}", flush=True)
def ok(msg):   print(f"{GR}[ OK ]{R} {msg}", flush=True)
def warn(msg): print(f"{YE}[WARN]{R} {msg}", flush=True)
def err(msg):  print(f"{RD}[ERR ]{R} {msg}", flush=True)


# ------------------------------ helper ------------------------------
def require_root():
    if os.geteuid() != 0:
        err("Harus root. Jalankan: sudo python3 ptero.py")
        sys.exit(1)


def ask(prompt, default=""):
    if default:
        val = input(f"{prompt} [{default}]: ").strip()
    else:
        val = input(f"{prompt}: ").strip()
    return val or default


def ask_secret(prompt):
    return getpass(f"{prompt}: ")


def confirm(prompt):
    return input(f"{prompt} [y/N]: ").strip().lower().startswith("y")


def pause():
    input("\nTekan Enter untuk kembali ke menu...")


def sh(cmd, *, check=False, cwd=None, env=None, shell=False, text=False):
    if not shell:
        info(" ".join(cmd))
    return subprocess.run(cmd, check=check, cwd=cwd, env=env,
                          shell=shell, text=text)


def run_out(cmd):
    return subprocess.run(cmd, capture_output=True, text=True).stdout.strip()


def apt(*pkgs):
    env = dict(os.environ, DEBIAN_FRONTEND="noninteractive")
    subprocess.run(["apt-get", "update", "-y"], env=env)
    if pkgs:
        subprocess.run(["apt-get", "install", "-y", *pkgs], env=env)


def base_deps():
    apt("curl", "wget", "gnupg", "ca-certificates", "apt-transport-https",
        "software-properties-common", "lsb-release", "unzip", "tar", "git",
        "jq", "openssl")


def env_set(key, value, path):
    lines = []
    if os.path.exists(path):
        with open(path) as f:
            lines = f.read().splitlines()
    out, done = [], False
    for line in lines:
        if line.startswith(f"{key}="):
            out.append(f"{key}={value}")
            done = True
        else:
            out.append(line)
    if not done:
        out.append(f"{key}={value}")
    with open(path, "w") as f:
        f.write("\n".join(out) + "\n")


def download(url, dest):
    info(f"Unduh {url}")
    req = urllib.request.Request(url, headers={"User-Agent": "ptero-installer"})
    with urllib.request.urlopen(req, timeout=120) as resp, open(dest, "wb") as f:
        shutil.copyfileobj(resp, f)


def artisan(*args, cwd=PANEL_DIR, stdin=None):
    return subprocess.run(["php", "artisan", *args], cwd=cwd,
                          input=stdin, text=True)


def api(panel_url, key, path="", method="GET", data=None, raw=False):
    url = panel_url.rstrip("/") + "/api/application" + path
    body = json.dumps(data).encode() if data is not None else None
    headers = {"Authorization": f"Bearer {key}", "Accept": "application/json"}
    if body:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            text = resp.read().decode()
    except urllib.error.HTTPError as e:
        text = e.read().decode()
    if raw:
        return text
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {"raw": text}


# =========================== 1. PANEL ===============================
def install_pterodactyl():
    require_root()
    base_deps()
    panel_url = ask("URL panel", "https://panel.example.com")
    host = panel_url.split("://", 1)[-1].split("/")[0]

    info("Tambah repo PHP (ondrej)...")
    env = dict(os.environ, LC_ALL="C.UTF-8")
    subprocess.run(["add-apt-repository", "-y", "ppa:ondrej/php"], env=env)
    apt()

    php_pkgs = [f"php8.3-{m}" for m in
                ("cli", "common", "gd", "mysql", "mbstring",
                 "bcmath", "xml", "fpm", "curl", "zip")]
    info("Install PHP 8.3, MariaDB, Nginx, Redis...")
    apt("php8.3", *php_pkgs, "mariadb-server", "nginx", "redis-server")
    sh(["systemctl", "enable", "--now", "mariadb", "redis-server",
        "nginx", "php8.3-fpm"])

    if not shutil.which("composer"):
        info("Install Composer...")
        subprocess.run(
            "curl -sS https://getcomposer.org/installer | "
            "php -- --install-dir=/usr/local/bin --filename=composer",
            shell=True, check=False)

    db_pass = run_out(["openssl", "rand", "-hex", "16"])
    info("Membuat database panel...")
    sql = (
        "CREATE DATABASE IF NOT EXISTS panel;\n"
        f"CREATE USER IF NOT EXISTS 'pterodactyl'@'127.0.0.1' IDENTIFIED BY '{db_pass}';\n"
        "GRANT ALL PRIVILEGES ON panel.* TO 'pterodactyl'@'127.0.0.1';\n"
        "FLUSH PRIVILEGES;\n"
    )
    subprocess.run(["mysql", "-u", "root"], input=sql, text=True)

    os.makedirs(PANEL_DIR, exist_ok=True)
    if not os.path.exists(os.path.join(PANEL_DIR, "artisan")):
        info("Mengunduh Pterodactyl Panel...")
        archive = os.path.join(PANEL_DIR, "panel.tar.gz")
        download("https://github.com/pterodactyl/panel/releases/latest/download/panel.tar.gz",
                 archive)
        sh(["tar", "-xzf", archive, "-C", PANEL_DIR])
        os.remove(archive)

    env_path = os.path.join(PANEL_DIR, ".env")
    if not os.path.exists(env_path):
        shutil.copyfile(os.path.join(PANEL_DIR, ".env.example"), env_path)

    info("Composer install...")
    subprocess.run(["composer", "install", "--no-dev", "--optimize-autoloader"],
                   cwd=PANEL_DIR)

    info("Menulis konfigurasi .env...")
    for key, val in {
        "APP_ENV": "production", "APP_DEBUG": "false", "APP_URL": panel_url,
        "APP_TIMEZONE": "Asia/Jakarta", "APP_INSTALLED": "true",
        "DB_HOST": "127.0.0.1", "DB_DATABASE": "panel",
        "DB_USERNAME": "pterodactyl", "DB_PASSWORD": db_pass,
        "CACHE_DRIVER": "redis", "SESSION_DRIVER": "redis",
        "QUEUE_CONNECTION": "redis", "MAIL_MAILER": "log",
    }.items():
        env_set(key, val, env_path)

    artisan("key:generate", "--force")
    artisan("config:clear")
    info("Migrasi database...")
    artisan("migrate", "--seed", "--force")

    email = ask("Email admin", "admin@example.com")
    user = ask("Username admin", "admin")
    first = ask("Nama depan admin", "Admin")
    last = ask("Nama belakang admin", "Panel")
    password = ask_secret("Password admin")
    artisan("p:user:make", f"--email={email}", f"--username={user}",
            f"--name-first={first}", f"--name-last={last}",
            f"--password={password}", "--admin=1", "--no-interaction")

    subprocess.run(["chown", "-R", "www-data:www-data", PANEL_DIR])
    subprocess.run(["chmod", "-R", "755",
                    f"{PANEL_DIR}/storage", f"{PANEL_DIR}/bootstrap/cache"])

    info("Konfigurasi Nginx...")
    nginx_conf = f"""server {{
    listen 80;
    server_name {host};
    root {PANEL_DIR}/public;
    index index.php;
    charset utf-8;
    client_max_body_size 100m;

    location / {{ try_files $uri $uri/ /index.php?$query_string; }}
    location ~ \\.php$ {{
        fastcgi_pass unix:/run/php/php8.3-fpm.sock;
        fastcgi_param SCRIPT_FILENAME $realpath_root$fastcgi_script_name;
        include fastcgi_params;
    }}
    location ~ /\\.ht {{ deny all; }}
}}
"""
    with open("/etc/nginx/sites-available/pterodactyl.conf", "w") as f:
        f.write(nginx_conf)
    link = "/etc/nginx/sites-enabled/pterodactyl.conf"
    if os.path.lexists(link):
        os.remove(link)
    os.symlink("/etc/nginx/sites-available/pterodactyl.conf", link)
    if os.path.lexists("/etc/nginx/sites-enabled/default"):
        os.remove("/etc/nginx/sites-enabled/default")
    subprocess.run(["nginx", "-t"])
    sh(["systemctl", "reload", "nginx"])

    info("Queue worker + cron...")
    unit = """[Unit]
Description=Pterodactyl Queue Worker
After=redis-server.service
[Service]
User=www-data
Group=www-data
Restart=always
ExecStart=/usr/bin/php /var/www/pterodactyl/artisan queue:work --queue=high,standard,low --sleep=3 --tries=3
[Install]
WantedBy=multi-user.target
"""
    with open("/etc/systemd/system/pteroq.service", "w") as f:
        f.write(unit)
    sh(["systemctl", "daemon-reload"])
    sh(["systemctl", "enable", "--now", "pteroq"])
    subprocess.run(
        "( crontab -l 2>/dev/null | grep -v 'pterodactyl/artisan schedule:run'; "
        "echo '* * * * * php /var/www/pterodactyl/artisan schedule:run >> /dev/null 2>&1' "
        ") | crontab -", shell=True)

    ok(f"Panel terpasang: {panel_url}")


# ========================= 7. AUTO NODE =============================
def install_wings_deps():
    if not os.path.exists("/usr/local/bin/wings"):
        arch = "arm64" if os.uname().machine in ("aarch64", "arm64") else "amd64"
        info(f"Mengunduh Wings ({arch})...")
        download(
            f"https://github.com/pterodactyl/wings/releases/latest/download/wings_linux_{arch}",
            "/usr/local/bin/wings")
        os.chmod("/usr/local/bin/wings", 0o755)

    if not shutil.which("docker"):
        info("Install Docker...")
        os.makedirs("/etc/apt/keyrings", exist_ok=True)
        download("https://download.docker.com/linux/ubuntu/gpg",
                 "/etc/apt/keyrings/docker.asc")
        os.chmod("/etc/apt/keyrings/docker.asc", 0o644)
        codename = run_out(["lsb_release", "-cs"])
        arch = run_out(["dpkg", "--print-architecture"])
        with open("/etc/apt/sources.list.d/docker.list", "w") as f:
            f.write(f"deb [arch={arch} signed-by=/etc/apt/keyrings/docker.asc] "
                    f"https://download.docker.com/linux/ubuntu {codename} stable\n")
        apt("docker-ce", "docker-ce-cli", "containerd.io", "docker-compose-plugin")
        sh(["systemctl", "enable", "--now", "docker"])

    unit = """[Unit]
Description=Pterodactyl Wings Daemon
After=docker.service
Requires=docker.service
PartOf=docker.service
[Service]
User=root
WorkingDirectory=/etc/pterodactyl
LimitNOFILE=4096
ExecStart=/usr/local/bin/wings
Restart=on-failure
RestartSec=5s
[Install]
WantedBy=multi-user.target
"""
    with open("/etc/systemd/system/wings.service", "w") as f:
        f.write(unit)
    os.makedirs("/var/run/wings", exist_ok=True)
    sh(["systemctl", "daemon-reload"])


def auto_node():
    require_root()
    base_deps()
    panel_url = ask("URL panel", "https://panel.example.com")
    api_key = ask_secret("Application API Key (ptla_...)")
    node_name = ask("Nama node", "node-01")
    node_fqdn = ask("FQDN/domain node", "node.example.com")
    ip_default = run_out(["curl", "-4", "-s", "https://icanhazip.com"])
    node_ip = ask("IP publik node", ip_default)
    ram_default = str(int(int(run_out(["awk", "/MemTotal/{print $2}", "/proc/meminfo"])) // 1024))
    node_ram = int(ask("RAM total (MB)", ram_default))
    disk_default = run_out(["df", "-m", "--output=avail", "/"]).splitlines()[-1].strip()
    node_disk = int(ask("Disk (MB)", disk_default))

    scheme = "http"
    cert = f"/etc/letsencrypt/live/{node_fqdn}/fullchain.pem"
    if os.path.exists(cert):
        if confirm("Sertifikat SSL ditemukan. Pakai https?"):
            scheme = "https"
    else:
        warn(f"Belum ada sertifikat SSL untuk {node_fqdn} -> memakai http")

    info("Membuat node di panel...")
    node = api(panel_url, api_key, "/nodes", "POST", {
        "name": node_name, "location_id": 1, "fqdn": node_fqdn, "scheme": scheme,
        "memory": node_ram, "memory_overallocate": 0,
        "disk": node_disk, "disk_overallocate": 0,
        "upload_size": 100, "daemon_listen": 8080, "daemon_sftp": 2022,
        "daemon_base": "/var/lib/pterodactyl/volumes",
    })
    node_id = node.get("attributes", {}).get("id")
    if not node_id:
        err(f"Gagal membuat node: {node}")
        return
    ok(f"Node dibuat (ID: {node_id})")

    info("Membuat alokasi default (25565)...")
    api(panel_url, api_key, f"/nodes/{node_id}/allocations", "POST",
        {"ip": node_ip, "ports": ["25565"]})

    os.makedirs(WINGS_DIR, exist_ok=True)
    info("Mengambil konfigurasi Wings dari panel...")
    config = api(panel_url, api_key, f"/nodes/{node_id}/configuration", raw=True)
    if "token" not in config:
        err("Konfigurasi Wings tidak valid")
        return
    with open(os.path.join(WINGS_DIR, "config.yml"), "w") as f:
        f.write(config)

    install_wings_deps()
    sh(["systemctl", "enable", "--now", "wings"])
    ok("Wings berjalan. Cek: systemctl status wings")


# ==================== 8. AUTO NODE (NO WINGS) =======================
def auto_node_no_wings():
    require_root()
    base_deps()
    panel_url = ask("URL panel", "https://panel.example.com")
    api_key = ask_secret("Application API Key (ptla_...)")
    node_name = ask("Nama node", "node-02")
    node_fqdn = ask("FQDN/domain node", "node2.example.com")
    node_ip = ask("IP node", run_out(["curl", "-4", "-s", "https://icanhazip.com"]))
    node_ram = int(ask("RAM (MB)", "2048"))
    node_disk = int(ask("Disk (MB)", "20480"))

    node = api(panel_url, api_key, "/nodes", "POST", {
        "name": node_name, "location_id": 1, "fqdn": node_fqdn, "scheme": "http",
        "memory": node_ram, "memory_overallocate": 0,
        "disk": node_disk, "disk_overallocate": 0,
        "upload_size": 100, "daemon_listen": 8080, "daemon_sftp": 2022,
        "daemon_base": "/var/lib/pterodactyl/volumes",
    })
    node_id = node.get("attributes", {}).get("id")
    if not node_id:
        err(f"Gagal: {node}")
        return
    api(panel_url, api_key, f"/nodes/{node_id}/allocations", "POST",
        {"ip": node_ip, "ports": ["25565"]})
    ok(f"Node {node_name} (ID {node_id}) dibuat tanpa Wings.")


# ========================= 9. USER ADMIN ============================
def create_admin():
    require_root()
    panel_url = ask("URL panel", "https://panel.example.com")
    api_key = ask_secret("Application API Key (ptla_...)")
    email = ask("Email", "admin2@example.com")
    user = ask("Username", "admin2")
    first = ask("Nama depan", "Admin")
    last = ask("Nama belakang", "Dua")
    password = ask_secret("Password")

    res = api(panel_url, api_key, "/users", "POST", {
        "email": email, "username": user, "first_name": first,
        "last_name": last, "password": password, "root_admin": True,
    })
    ok(res.get("attributes", {}).get("username", res))


# ========================= 10. SUBDOMAIN ============================
def create_subdomain():
    require_root()
    sub = ask("Subdomain (tanpa domain)", "panel")
    domain = ask("Domain utama", "example.com")
    root = ask("Document root", f"{PANEL_DIR}/public")
    fqdn = f"{sub}.{domain}"
    ssl = confirm(f"Pasang SSL Let's Encrypt untuk {fqdn}?")

    conf = f"""server {{
    listen 80;
    server_name {fqdn};
    root {root};
    index index.php;
    client_max_body_size 100m;

    location / {{ try_files $uri $uri/ /index.php?$query_string; }}
    location ~ \\.php$ {{
        fastcgi_pass unix:/run/php/php8.3-fpm.sock;
        fastcgi_param SCRIPT_FILENAME $realpath_root$fastcgi_script_name;
        include fastcgi_params;
    }}
    location ~ /\\.ht {{ deny all; }}
}}
"""
    with open(f"/etc/nginx/sites-available/{fqdn}.conf", "w") as f:
        f.write(conf)
    link = f"/etc/nginx/sites-enabled/{fqdn}.conf"
    if os.path.lexists(link):
        os.remove(link)
    os.symlink(f"/etc/nginx/sites-available/{fqdn}.conf", link)
    subprocess.run(["nginx", "-t"])
    sh(["systemctl", "reload", "nginx"])

    pub_ip = run_out(["curl", "-4", "-s", "https://icanhazip.com"])
    dns_ip = run_out(["bash", "-c", f"getent hosts {fqdn} | awk '{{print $1}}' | head -1"])
    if not dns_ip or dns_ip != pub_ip:
        warn(f"DNS {fqdn} -> '{dns_ip or 'kosong'}', IP server '{pub_ip}'. "
             "Perbaiki A record dulu sebelum SSL.")

    if ssl:
        apt("certbot", "python3-certbot-nginx")
        sh(["certbot", "--nginx", "-d", fqdn, "--non-interactive",
            "--agree-tos", "-m", f"admin@{domain}", "--redirect"])
    ok(f"Subdomain {fqdn} siap.")


# ==================== 11. SWAP & 12. BENCHMARK ======================
def create_swap():
    require_root()
    current = run_out(["swapon", "--show"])
    if current:
        warn("Swap sudah aktif:"); print(current)
    size = int(ask("Ukuran swap (MB)", "2048"))
    if not os.path.exists("/swapfile"):
        with open("/swapfile", "wb") as f:
            f.truncate(size * 1024 * 1024)
        os.chmod("/swapfile", 0o600)
        sh(["mkswap", "/swapfile"])
    sh(["swapon", "/swapfile"])
    with open("/etc/fstab") as f:
        fstab = f.read()
    if "/swapfile" not in fstab:
        with open("/etc/fstab", "a") as f:
            f.write("/swapfile none swap sw 0 0\n")
        sh(["sysctl", "-w", "vm.swappiness=10"])
        with open("/etc/sysctl.conf", "a") as f:
            f.write("vm.swappiness=10\n")
    ok(f"Swap {size} MB aktif.")
    sh(["free", "-h"])


def benchmark():
    require_root()
    if not shutil.which("sysbench"):
        apt("sysbench")
    info("== CPU ==");  sh(["sysbench", "cpu", "--cpu-max-prime=20000", "run"])
    info("== RAM ==");  sh(["sysbench", "memory", "--memory-total-size=10G", "run"])
    info("== Disk ==")
    sh(["dd", "if=/dev/zero", "of=/tmp/bench", "bs=1M", "count=1024"])
    os.remove("/tmp/bench")
    info("== Jaringan ==")
    sh(["curl", "-o", "/dev/null", "-s", "-w", "Download: %{speed_download} B/s\n",
        "https://speed.cloudflare.com/__down?bytes=50000000"])


# ========================= 3. PHPMYADMIN ============================
def install_phpmyadmin():
    require_root()
    base_deps()
    env = dict(os.environ, DEBIAN_FRONTEND="noninteractive")
    subprocess.run(
        "echo 'phpmyadmin phpmyadmin/dbconfig-install boolean false' | debconf-set-selections; "
        "echo 'phpmyadmin phpmyadmin/reconfigure-webserver multiselect' | debconf-set-selections",
        shell=True, env=env)
    subprocess.run(["apt-get", "install", "-y", "phpmyadmin"], env=env)
    link = f"{PANEL_DIR}/public/phpmyadmin"
    if os.path.lexists(link):
        os.remove(link)
    os.symlink("/usr/share/phpmyadmin", link)
    ok(f"phpMyAdmin tersedia di {link}")


# ============================ 4. TEMA ===============================
def install_theme():
    require_root()
    src = ask("URL / path zip tema")
    if not src:
        err("Sumber tema kosong")
        return
    tmp = tempfile.mkdtemp()
    zip_path = src
    if not os.path.isfile(src):
        zip_path = os.path.join(tmp, "theme.zip")
        download(src, zip_path)

    bak = f"/root/pterodactyl-backup-{int(datetime.now().timestamp())}"
    info(f"Backup panel ke {bak}...")
    shutil.copytree(PANEL_DIR, bak)
    info("Menyalin file tema...")
    extract = os.path.join(tmp, "extract")
    os.makedirs(extract, exist_ok=True)
    shutil.unpack_archive(zip_path, extract)
    shutil.copytree(extract, PANEL_DIR, dirs_exist_ok=True)
    subprocess.run(["chown", "-R", "www-data:www-data", PANEL_DIR])
    artisan("view:clear")
    artisan("cache:clear")
    shutil.rmtree(tmp, ignore_errors=True)
    ok(f"Tema dipasang. Backup: {bak}")


# ============================ 5/6. EGG ==============================
def import_egg():
    require_root()
    path = ask("Path file egg JSON", "/root/egg.json")
    nest = ask("Nest ID", "1")
    if not os.path.isfile(path):
        err(f"File {path} tidak ada")
        return
    php = (
        "$svc = app(\\Pterodactyl\\Services\\Eggs\\Sharing\\EggImporterService::class);\n"
        f"$egg = $svc->handle('{path}', {int(nest)});\n"
        'echo "Imported egg: ".$egg->name.PHP_EOL;\n'
    )
    artisan("tinker", stdin=php)
    ok("Import egg selesai.")


# ============================ 0. ALL ================================
def install_all():
    install_pterodactyl()
    auto_node()
    install_phpmyadmin()
    import_egg()
    ok("Semua proses selesai.")


# ============================= MENU =================================
MENU_ITEMS = [
    ("0", "Install All", "(1+7+3+5)"),
    ("1", "Install Pterodactyl", ""),
    ("2", "Install Pterodactyl NAT", ""),
    ("3", "Install phpMyAdmin", ""),
    ("4", "Install Tema", ""),
    ("5", "Import Egg", ""),
    ("6", "Import Egg V2", "(Path)"),
    ("7", "Auto Node", ""),
    ("8", "Auto Node V2", "(No Wings)"),
    ("9", "Create New User Admin", ""),
    ("10", "Create Subdomain", ""),
    ("11", "Create Swap", ""),
    ("12", "Test Benchmark", ""),
]

ACTIONS = {
    "0": install_all,
    "1": install_pterodactyl,
    "2": lambda: (install_pterodactyl(),
                  warn("Mode NAT: atur port forwarding/allocations di router.")),
    "3": install_phpmyadmin,
    "4": install_theme,
    "5": import_egg,
    "6": import_egg,
    "7": auto_node,
    "8": auto_node_no_wings,
    "9": create_admin,
    "10": create_subdomain,
    "11": create_swap,
    "12": benchmark,
}


def draw_menu():
    os.system("clear")
    print(f"{CY}╔══════════════════════════════════════════════════════════════╗{R}")
    print(f"{CY}║{R}   {WH}{B}PTERODACTYL AUTO INSTALLER{R}  {YE}·{R} {MG}by Zyrosh{R}")
    print(f"{CY}╚══════════════════════════════════════════════════════════════╝{R}\n")
    for num, label, extra in MENU_ITEMS:
        tail = f" {YE}{extra}{R}" if extra else ""
        print(f"  {GR}{num:>2}{R}  {label}{tail}")
    print(f"\n{MG}╭──────────────────────────────────────────────────────────────╮{R}")
    print(f"{MG}│{R}   {RD}x{R}  Exit")
    print(f"{MG}╰──────────────────────────────────────────────────────────────╯{R}\n")


def main():
    require_root()
    while True:
        draw_menu()
        choice = input(f"{YE}➤{R} Pilihan menu [0-12 / x]: ").strip()
        if choice.lower() in ("x", "q"):
            print(f"{GR}Bye 👋{R}")
            return
        action = ACTIONS.get(choice)
        if not action:
            warn("Pilihan tidak valid.")
            continue
        try:
            action()
        except KeyboardInterrupt:
            warn("Dibatalkan.")
        except Exception as exc:  # noqa: BLE001
            err(f"{type(exc).__name__}: {exc}")
        pause()


if __name__ == "__main__":
    main()
