# Ptero Auto Installer (Python)

Menu interaktif berbasis terminal untuk menginstall **Pterodactyl Panel + Wings** di Ubuntu 22.04 / 24.04.

Script ini adalah port Python dari installer otomatis Pterodactyl: satu file `ptero.py`, dijalankan sebagai root, lalu tinggal pilih menu.

> Dibuat untuk **Supriadin Putra (Dex)** · by **Zyrosh AI**

---

## ✨ Fitur (menu)

| Menu | Nama | Fungsi |
|:---:|---|---|
| `0` | Install All | Jalankan 1 + 7 + 3 + 5 sekaligus |
| `1` | Install Pterodactyl | Install Panel lengkap (PHP 8.3, MariaDB, Nginx, Redis, Composer, queue worker, cron) |
| `2` | Install Pterodactyl NAT | Sama seperti menu 1 (khusus konsep NAT, ada peringatan port) |
| `3` | Install phpMyAdmin | Pasang phpMyAdmin dan akses lewat folder panel |
| `4` | Install Tema | Backup panel lalu ekstrak tema zip ke panel |
| `5` | Import Egg | Import file egg JSON ke nest tertentu |
| `6` | Import Egg V2 | Sama, dengan input path egg |
| `7` | Auto Node | Buat node via API + install Wings (Docker) + systemd service |
| `8` | Auto Node V2 | Buat node di panel saja (tanpa Wings) |
| `9` | Create New User Admin | Buat user admin baru lewat API panel |
| `10` | Create Subdomain | Buat vhost Nginx + SSL Let's Encrypt (opsional) |
| `11` | Create Swap | Buat swapfile dan daftarkan di fstab |
| `12` | Test Benchmark | Tes CPU/RAM (sysbench), disk (dd), dan kecepatan jaringan |

---

## 📋 Kebutuhan

- **OS**: Ubuntu 22.04 atau 24.04
- **Akses**: root / `sudo`
- **RAM**: minimal ~2 GB untuk panel (Wings/game server butuh lebih)
- **Disk**: minimal ~10 GB kosong
- **VPS KVM / full akses** (Wings butuh Docker; tidak bisa di LXC/OpenVZ tanpa Docker)
- Domain (opsional, tapi disarankan untuk panel & node)

---

## 🚀 Cara Install & Run

### 1. Clone repo

```bash
git clone https://github.com/dexsamp/ptero-auto-installer.git
cd ptero-auto-installer
```

### 2. Jalankan

```bash
chmod +x ptero.py
sudo python3 ptero.py
```

### 3. Ikuti menu

- **Install panel**: pilih `1`
  - Masukkan **URL panel** (contoh `http://IP-VPS` dulu boleh, atau `https://panel.domain.com`)
  - Isi email, username, nama, dan password admin panel
  - Setelah selesai → buka URL panel di browser
- **Buat node**: pilih `7`
  - Butuh **Application API Key** (`ptla_...`) dari panel:
    `Admin → Application API → Create New Key`
  - Isi nama node, FQDN/domain node, RAM, dan disk
- **phpMyAdmin**: pilih `3`
- **Import egg**: taruh file egg JSON di server (mis. `/root/egg.json`) lalu pilih `5`
- **Subdomain + SSL**: pilih `10` (A record domain harus mengarah ke VPS dulu)

---

## 🔑 Data yang perlu disiapkan

| Data | Dipakai untuk |
|---|---|
| URL panel | Install panel, node, subdomain |
| Email / username / password admin | Akun admin panel pertama |
| Application API Key (`ptla_...`) | Menu 7, 8, 9 (node & user admin) |
| File egg JSON | Menu 5 / 6 |
| Domain + A record | Menu 10 (SSL Let's Encrypt) |

---

## ⚠️ Catatan penting

- Script ini **mengubah sistem secara signifikan** (install PHP, MariaDB, Nginx, Redis, Docker, Wings). Sebaiknya jalankan di **VPS baru/kosong**, bukan server produksi.
- **Known issue**: `require_root()` memanggil `sys.exit()` tetapi `sys` belum di-import. Jalankan selalu sebagai **root** (`sudo`), atau tambahkan `import sys` di bagian atas file.
- Menu **2 (NAT)** bukan mode NAT sungguhan — masih install biasa + peringatan soal forwarding port.
- Menu **12 (benchmark)** menulis file 1 GB ke `/tmp` saat tes disk — pastikan disk cukup.
- Menu **4 (tema)** menimpa file panel; ada backup otomatis di `/root/pterodactyl-backup-<timestamp>`.
- Wings/Docker **tidak bisa** jalan di container LXC/OpenVZ tanpa Docker.

---

## 🗂 Struktur file

```
ptero.py   # script utama (menu interaktif, semua fungsi ada di satu file)
```

Bagian di dalam `ptero.py`:

1. **Helper** — warna terminal, `ask`, `confirm`, `sh`, `apt`, `download`, `api`, `artisan`, `env_set`
2. **Fitur** — `install_pterodactyl`, `auto_node`, `install_phpmyadmin`, `install_theme`, `import_egg`, `create_admin`, `create_subdomain`, `create_swap`, `benchmark`
3. **Menu** — `MENU_ITEMS`, `ACTIONS`, `draw_menu()`, `main()`

---

## 📄 Lisensi

Bebas dipakai dan dimodifikasi untuk kebutuhan sendiri.

---

## 📣 Share

```
SHARE: PTERO AUTO INSTALLER
Script Python interaktif untuk install Pterodactyl Panel + Wings di Ubuntu 22.04 / 24.04.

Fitur:
- Install Panel full (PHP 8.3, MariaDB, Nginx, Redis)
- Auto Node + Wings (Docker & systemd)
- phpMyAdmin, tema panel, import egg JSON
- Buat user admin, subdomain + SSL Let's Encrypt
- Swap & benchmark VPS

Menu 0–12, tinggal pilih — cocok untuk yang malas setup manual.

Repo: https://github.com/dexsamp/ptero-auto-installer
By Dex
```
