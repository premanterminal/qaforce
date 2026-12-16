[English](https://github.com/premanterminal/qaforce/blob/main/README.md) | Bahasa Indonesia

# QA Force

Test UI dan API dengan menulis langkah di file JSON atau YAML, lalu jalankan dengan satu perintah. Dibuat dengan Python dan Playwright. Gratis, open source (Apache 2.0).

File yang sama selalu memberi hasil yang sama. Jalan offline, tidak ada biaya per pemakaian, dan cukup cepat untuk CI. Inti tool ini tidak memakai AI. Kamu yang menulis test, tool yang menjalankannya.

![Contoh qaforce berjalan di terminal](https://raw.githubusercontent.com/premanterminal/qaforce/main/docs/images/terminal.svg)

Status: versi 1.0, mencakup test API dan web. Mobile (Android, iOS), perekam langkah, dan GUI sudah direncanakan tetapi belum dibuat (lihat roadmap).

## Instalasi

Butuh Python 3.9 atau lebih baru.

```bash
pip install qaforce
qaforce init my-project   # membuat folder, contoh test, dan menginstal browser Chromium
cd my-project
qaforce api run
```

Perintahnya sama di Windows, Linux, dan macOS. Kalau `qaforce` tidak ditemukan, pakai `python -m qaforce`. Panduan langkah demi langkah per sistem, termasuk virtual environment dan masalah umum: [docs/install.id.md](https://github.com/premanterminal/qaforce/blob/main/docs/install.id.md).

## Perintah

| Perintah | Fungsi |
|---|---|
| `qaforce init [folder]` | Membuat proyek dengan contoh test. `--skip-browser` melewati unduhan browser, `--ci github` menambah workflow GitHub Actions. |
| `qaforce api run [path]` | Menjalankan test API. Browser tidak dibuka. |
| `qaforce web run [path]` | Menjalankan test web di browser Playwright. |
| `qaforce run [path]` | Menjalankan test API dan web sekaligus. |
| `qaforce history [target]` | Menampilkan run terbaru dan test mana yang mulai atau berhenti gagal. |
| `qaforce report [run_dir]` | Membuat laporan html, pdf, atau excel dari run yang sudah selesai (`--format all`). |
| `qaforce api import <file>` | Mengubah file Postman, OpenAPI/Swagger, atau Insomnia jadi file test. Bisa juga lewat `qaforce import`. |
| `qaforce notify [channel]` | Mengatur dan menguji notifikasi Discord, Slack, Telegram, atau WhatsApp. |
| `qaforce list` | Menampilkan apa yang sudah dan belum terinstal. |
| `qaforce help` | Menampilkan semua perintah. |

Opsi yang berguna untuk perintah run: `--report html,pdf,excel` (atau `all`), `--var nama=nilai`, `--browser firefox`, `--headed`, `--evidence always`, `--timeout 5000`, `--target nama`, `--env staging`, `--notify discord`, `--no-notify`. Kode keluar 0 kalau semua test lulus dan 1 kalau ada yang gagal, jadi bisa langsung dipakai di CI.

## Format file test

Test API (`tests/users.yaml`):

```yaml
type: api
name: Users API
base_url: "{{host}}"
variables:
  host: https://jsonplaceholder.typicode.com
tests:
  - name: Ambil satu todo
    request:
      method: GET            # default GET
      path: /todos/1         # atau `url:` lengkap
      headers: {Accept: application/json}
      query: {page: 1}
      body: {title: hi}      # dict dan list dikirim sebagai JSON; `form:` untuk form
    expect:
      status: 200            # angka, daftar [200, 201], atau "2xx"
      max_time_ms: 2000
      json: {id: 1}          # path seperti data.items[0].name
      json_schema: {type: object, required: [id]}
      body_contains: "title"
      headers: {content-type: json}
```

Test web (`tests/home.yaml`):

```yaml
type: web
name: Halaman utama
base_url: https://example.com
tests:
  - name: Judul tampil
    steps:
      - open: /
      - expect_title: Example Domain
      - expect_text: Example Domain
      - expect_visible: h1
```

Langkah web: `open`, `click`, `fill`, `press`, `select`, `check`, `uncheck`, `wait` (ms), `expect_text`, `expect_visible`, `expect_hidden`, `expect_url`, `expect_title`, `screenshot`. Langkah yang butuh dua nilai ditulis seperti `fill: {selector: "#email", value: "a@b.c"}`. Selector memakai selector Playwright (CSS, `text=Login`, dan seterusnya).

File JSON bekerja sama seperti YAML.

## Environment

Definisikan environment di `qaforce.yaml`, lalu tulis file test dengan `{{variabel}}`, bukan alamat tetap:

```yaml
environment: dev            # default
environments:
  dev:        {variables: {host: https://dev.example.com}}
  staging:    {variables: {host: https://staging.example.com}}
  production: {variables: {host: https://example.com}}
```

```bash
qaforce api run --env staging
```

File test yang sama jalan di environment mana pun, dan nama environment muncul di laporan. Urutan prioritas dari yang terendah: `variables:` di file test, `variables:` tingkat atas di config, environment yang dipilih, lalu `--var`. Taruh token dan password di `qaforce.local.yaml` dengan kunci `environments:` yang sama, atau baca dari sistem operasi dengan `{{env.TOKEN_SAYA}}` (cocok untuk rahasia di CI).

## Chaining request

Sebuah test bisa menyimpan nilai dari response lewat `save:`, dan test berikutnya di file yang sama memakainya sebagai `{{nama}}`:

```yaml
tests:
  - name: login
    request: {method: POST, path: /login, body: {user: ana, password: "{{env.ANA_PASSWORD}}"}}
    expect: {status: 200}
    save:
      token: json:data.token          # dari body JSON (`json:` boleh dihilangkan)
      session: header:x-session       # dari header response
  - name: profile
    request: {path: /me, headers: {Authorization: "Bearer {{token}}"}}
    expect: {status: 200}
```

Sumber nilai: `json:path`, `header:nama`, dan `status`. Nilai yang isinya hanya satu placeholder mempertahankan tipenya, jadi `id: "{{user_id}}"` tetap angka. Nilai yang disimpan dengan nama mengandung token, secret, password, key, auth, session, atau cookie disamarkan di `results.json` dan laporan. Nilai tersimpan hanya berlaku di satu file test, tidak terbawa ke file berikutnya. Kalau test login gagal, test yang bergantung padanya menyebutkan test mana yang seharusnya menyimpan nilai itu.

## Notifikasi

```bash
qaforce notify discord      # tempel webhook, tersimpan, lalu pesan uji dikirim
qaforce notify slack
qaforce notify telegram     # menanyakan token bot dan chat id
qaforce notify whatsapp     # menanyakan provider: twilio atau meta, lalu kredensialnya
qaforce notify              # melihat channel mana yang sudah diatur (rahasia disamarkan)
qaforce notify discord --test      # kirim pesan uji lagi
qaforce notify discord --remove
```

Rahasia yang ditempel tidak tampil di layar. Disimpan di `qaforce.local.yaml`, yang dibuat dengan izin hanya untuk pemilik dan otomatis ditambahkan ke `.gitignore`. Dengan `--keychain` (butuh `pip install keyring`) rahasia masuk ke keychain sistem dan file hanya berisi penanda. Di skrip bisa pakai `--set webhook=...`, tetapi itu tercatat di riwayat shell.

Setelah tiap run, semua channel yang sudah diatur menerima ringkasan singkat: hasil, jumlah, beberapa test gagal pertama, dan folder hasil. Pilih channel dengan `notify: [discord]` di `qaforce.yaml` atau `--notify discord,slack`; matikan untuk satu run dengan `--no-notify`. Atur `notify_on: failed` supaya diam kalau semua lulus. Notifikasi yang gagal terkirim hanya menampilkan peringatan dan tidak mengubah kode keluar.

WhatsApp tidak punya API resmi gratis. QA Force mendukung Twilio dan Meta WhatsApp Cloud API; akun berbayarnya disiapkan sendiri.

## Hasil run

Setiap run disimpan di `results/<YYYY-MM-DD>/<target>_<YYYYMMDD>_<HHMMSS>/`:

```
results.json          hasil mentah, sumber semua laporan
report.html           buka di browser mana pun
report.xlsx           sheet: Summary, Tests, Checks
report.pdf            dicetak dari laporan HTML lewat Chromium
evidence/             screenshot, video (.webm), dan trace Playwright
```

![Laporan HTML dengan tren tiga run](https://raw.githubusercontent.com/premanterminal/qaforce/main/docs/images/report.png)

Mulai run kedua dari sebuah target, laporan menampilkan tren 10 run terakhir dan test mana yang baru gagal atau sudah diperbaiki. Riwayat disimpan di `results/history.jsonl`.

Format laporan diatur lewat `report:` di `qaforce.yaml` atau `--report`. Secara default screenshot, video, dan trace hanya disimpan untuk test yang gagal (`evidence: failed`). Buka trace dengan `python -m playwright show-trace evidence/<file>_trace.zip`.

## Menjalankan di CI

`qaforce` keluar dengan kode 0 kalau semua test lulus, 1 kalau ada yang gagal, dan 2 kalau dipakai salah. `qaforce init --ci github` menulis workflow GitHub Actions siap pakai yang menjalankan test dan menyimpan hasilnya sebagai artifact. Channel notifikasi bisa diatur dari variabel environment `QAFORCE_<CHANNEL>_<FIELD>`. Detail: [docs/ci.id.md](https://github.com/premanterminal/qaforce/blob/main/docs/ci.id.md).

## Dokumentasi

- [Memulai](https://github.com/premanterminal/qaforce/blob/main/docs/getting-started.id.md)
- [Format file test](https://github.com/premanterminal/qaforce/blob/main/docs/test-format.id.md): semua opsi untuk test API dan web
- [Panduan instalasi Windows, Linux, dan macOS](https://github.com/premanterminal/qaforce/blob/main/docs/install.id.md)
- [Panduan CI](https://github.com/premanterminal/qaforce/blob/main/docs/ci.id.md)
- [Contoh lengkap](https://github.com/premanterminal/qaforce/blob/main/examples)

## Mengimpor koleksi yang sudah ada

```bash
qaforce api import collection.json      # Postman v2.x
qaforce api import openapi.yaml         # OpenAPI 3 atau Swagger 2
qaforce api import insomnia-export.json # Insomnia v4 JSON atau v5 YAML
```

Jenis file dikenali otomatis. Tiap request menjadi satu test yang mengharapkan status 2xx. Untuk OpenAPI, status dan skema response diambil dari spesifikasi, dan nilai contoh dipakai untuk path parameter dan body. Hal yang tidak bisa dikonversi dicetak sebagai catatan. Baca file hasilnya sebelum dipercaya.

## Keterbatasan

- Skrip test Postman, body multipart, dan basic auth Insomnia belum dikonversi.
- Import OpenAPI hanya membuat satu test dasar per endpoint, tanpa alur. Endpoint yang butuh autentikasi perlu header atau variabel yang ditambah manual.
- Pengirim Discord, Slack, Telegram, dan WhatsApp diuji ke server palsu lokal, bukan ke layanan aslinya. Cek tiap channel dengan `qaforce notify <channel>` (mengirim pesan uji) sebelum diandalkan. Provider WhatsApp khususnya butuh akun berbayar yang belum bisa dicoba.
- Chaining hanya untuk test API, dan hanya di dalam satu file test.
- Test web dan laporan PDF butuh browser Playwright. WebKit di Linux butuh paket sistem tambahan.
- Pesan dan laporan masih berbahasa Inggris. Dokumentasi tersedia dalam bahasa Inggris dan Indonesia.
- Langkah instalasi Windows dan macOS serta workflow GitHub Actions mengikuti dokumentasi resmi, tetapi belum dijalankan langsung oleh pembuatnya di sistem itu.
- Tren butuh folder `results/` yang bertahan antar run. Checkout CI yang baru dimulai tanpa riwayat.

## Roadmap

Setiap versi sudah mencakup semua fitur versi sebelumnya.

| Versi | Fokus | Yang ditambahkan | Status |
|---|---|---|---|
| 0.1 | Inti | `init`, `run`, `list`, `help`; test API dari JSON/YAML; laporan HTML; folder `results/` per tanggal | Selesai |
| 0.2 | Test web | Test web dengan Playwright; screenshot, video, dan trace saat gagal; bukti tampil di laporan | Selesai |
| 0.3 | Laporan dan import | Laporan PDF dan Excel; import dari Postman, OpenAPI/Swagger, dan Insomnia | Selesai |
| 0.4 | Notifikasi dan environment | `notify` untuk Slack, Discord, Telegram, WhatsApp; environment dev/staging/production; chaining request | Selesai |
| 1.0 | Rilis penuh | Contoh CI, riwayat dan tren run, dokumentasi lengkap, panduan instalasi 3 OS, rilis PyPI | Selesai |
| 2 | Mobile Android | Test Appium, perintah `doctor` | Direncanakan |
| 3 | Mobile iOS | iOS di macOS, beberapa ukuran layar | Direncanakan |
| 4 | Perekam | Perekam langkah (`web record`) | Direncanakan |
| 5 | GUI | Tampilan grafis yang memanggil perintah CLI yang sama | Direncanakan |

## Pengembangan

```bash
pip install -e ".[dev]"
python -m pytest
```

Test memakai server lokal kecil, jadi tidak butuh internet. Test web dan PDF butuh Chromium.

## Lisensi

Apache 2.0. Lihat [LICENSE](https://github.com/premanterminal/qaforce/blob/main/LICENSE). Dibuat oleh [premanterminal](https://github.com/premanterminal).
