[English](install.md) | Bahasa Indonesia

# Instalasi QA Force

QA Force butuh Python 3.9 atau lebih baru. Untuk test web dan laporan PDF juga butuh browser Playwright. Test API saja tidak butuh browser.

Sebelum paketnya ada di PyPI, instal dari repository: `pip install git+https://github.com/premanterminal/qaforce`. Setelah rilis PyPI, pakai `pip install qaforce`. Semua langkah di bawah memakai virtual environment supaya Python sistem tidak tersentuh.

> Langkah Linux sudah dicek di lingkungan Python 3.12 yang bersih. Langkah Windows dan macOS mengikuti dokumentasi resmi Python dan Playwright, tetapi belum dijalankan langsung oleh pembuatnya di sistem itu. Kalau ada langkah yang gagal, tolong buka issue.

## Windows

1. Instal Python dari <https://www.python.org/downloads/>. Centang **Add python.exe to PATH** di layar pertama.
2. Buka PowerShell di folder proyek, lalu jalankan:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install qaforce
qaforce init my-project
cd my-project
qaforce api run
```

- Kalau PowerShell menolak menjalankan `Activate.ps1`, jalankan `Set-ExecutionPolicy -Scope Process RemoteSigned` sekali di jendela itu, lalu coba lagi. Pengguna Command Prompt bisa memakai `.venv\Scripts\activate.bat`.
- Kalau `qaforce` "not recognized", pakai `py -m qaforce`, atau aktifkan virtual environment dulu.
- `qaforce init` mengunduh Chromium (sekitar 150 MB). Untuk melewatinya dulu: `qaforce init my-project --skip-browser`.

## Linux (Debian, Ubuntu)

```bash
sudo apt update
sudo apt install python3 python3-venv python3-pip
python3 -m venv .venv
source .venv/bin/activate
pip install qaforce
qaforce init my-project
cd my-project
qaforce api run
```

- Ubuntu dan Debian terbaru menolak `pip install` di luar virtual environment ("externally managed environment"). Karena itu langkahnya memakai `venv`.
- Di server baru, browser bisa kekurangan library sistem. Instal dengan `python -m playwright install --with-deps chromium` (butuh `sudo`). Ini juga yang dibutuhkan CI.
- Distribusi lain caranya sama, hanya baris pertama (package manager) yang berbeda.

## macOS

```bash
brew install python          # atau instal dari python.org
python3 -m venv .venv
source .venv/bin/activate
pip install qaforce
qaforce init my-project
cd my-project
qaforce api run
```

- Mac Intel dan Apple Silicon sama-sama bisa. Playwright mengunduh build browser yang sesuai.
- Test WebKit (`--browser webkit`) jalan di macOS tanpa paket tambahan. Instal dengan `python -m playwright install webkit`.

## Alternatif: pipx

`pipx install qaforce` memberi perintah `qaforce` global di environment terpisah, di ketiga sistem.

## Cek instalasi

```bash
qaforce --version
qaforce list        # menampilkan paket dan browser yang sudah ada
```

`qaforce list` mencetak perintah yang tepat untuk apa pun yang belum terpasang.
