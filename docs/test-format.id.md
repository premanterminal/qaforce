[English](test-format.md) | Bahasa Indonesia

# Format file test

File test berupa YAML (`.yaml`, `.yml`) atau JSON. QA Force membaca semua file seperti itu di folder tests. Dua jenisnya dibedakan oleh `type:`.

## Tingkat atas

| Kunci | Arti |
|---|---|
| `type` | `api` (default) atau `web` |
| `name` | Nama di laporan. Default: nama file. |
| `base_url` | Awalan untuk path relatif. Boleh memakai `{{variabel}}`. |
| `variables` | Nilai default untuk `{{nama}}`. |
| `tests` | Daftar test. Wajib. |

## Test API

```yaml
type: api
name: Users API
base_url: "{{host}}/api"
variables: {host: https://staging.example.com}
tests:
  - name: Buat user
    request:
      method: POST                 # default GET
      path: /users                 # atau `url:` untuk alamat lengkap
      headers: {Authorization: "Bearer {{token}}"}
      query: {notify: "false"}
      body: {name: ana}            # dict atau list: dikirim sebagai JSON; string dikirim apa adanya
      # form: {name: ana}          # mengirim form url-encoded
    expect:
      status: 201                  # 200, [200, 201] atau "2xx"
      max_time_ms: 1500
      json:                        # nilai persis pada sebuah path
        name: ana
        "items[0].id": 1
      json_schema:                 # JSON Schema (draft 2020-12)
        type: object
        required: [id]
      body_contains: ["ana"]       # string atau daftar
      headers: {content-type: json}   # header memuat teks ini
    save:
      user_id: json:id             # lihat "Chaining"
```

Kalau `expect:` tidak ditulis, test mengharapkan status 2xx.

Path di `json:` memakai titik dan kurung siku: `data.items[0].name`. Kunci yang mengandung titik atau kurung harus diberi tanda kutip di YAML.

## Chaining

`save:` menyalin nilai dari response ke variabel yang bisa dipakai test berikutnya di **file yang sama**.

| Sumber | Membaca |
|---|---|
| `json:data.token` (atau cukup `data.token`) | nilai di body JSON |
| `header:x-session` | header response |
| `status` | kode status |

Nilai yang isinya hanya satu placeholder mempertahankan tipenya: `id: "{{user_id}}"` mengirim angka kalau `user_id` angka. Nama yang mengandung token, secret, password, key, auth, session, atau cookie disamarkan di `results.json`, laporan, dan notifikasi.

## Test web

```yaml
type: web
name: Masuk
base_url: "{{web_host}}"
tests:
  - name: Pengguna bisa masuk
    steps:
      - open: /login
      - fill: {selector: "#email", value: "ana@example.com"}
      - fill: {selector: "#password", value: "{{env.ANA_PASSWORD}}"}
      - click: "text=Sign in"
      - expect_url: /dashboard
      - expect_text: Welcome back
      - screenshot: dashboard
```

Langkah dijalankan berurutan. Langkah pertama yang gagal menghentikan test itu, dan QA Force menyimpan screenshot halaman saat itu, plus video dan trace Playwright.

| Langkah | Nilai | Fungsi |
|---|---|---|
| `open` | path atau URL | Buka halaman |
| `click` | selector | Klik |
| `fill` | `{selector, value}` | Ketik di kolom |
| `press` | `{selector, value}` | Tekan tombol (`Enter`, `Tab`) |
| `select` | `{selector, value}` | Pilih opsi di `<select>` |
| `check` / `uncheck` | selector | Centang atau hilangkan centang |
| `wait` | milidetik | Jeda (hindari kalau `expect_` bisa dipakai) |
| `expect_text` | teks | Tunggu sampai teks terlihat |
| `expect_visible` / `expect_hidden` | selector | Tunggu elemen muncul atau hilang |
| `expect_url` | teks | URL memuat teks |
| `expect_title` | teks | Judul halaman memuat teks |
| `screenshot` | nama | Simpan screenshot ke `evidence/` |

Selector memakai selector Playwright: CSS (`#id`, `.class`), teks (`text=Sign in`), role, dan lainnya. Tiap test mendapat konteks browser baru, jadi cookie tidak dipakai bersama.

## Variabel

`{{nama}}` boleh muncul di string mana pun. Sumbernya, dari prioritas terendah:

1. `variables:` di file test
2. `variables:` tingkat atas di `qaforce.yaml` atau `qaforce.local.yaml`
3. `variables:` environment yang dipilih
4. nilai dari `save:` (test API)
5. `--var nama=nilai` di command line

`{{env.NAMA}}` membaca variabel sistem operasi `NAMA`. Variabel yang kosong menghentikan test dengan pesan yang menyebut di mana ia dipakai.

## Pengaturan di qaforce.yaml

| Kunci | Default | Arti |
|---|---|---|
| `tests_dir`, `results_dir` | `tests`, `results` | Folder |
| `timeout_ms` | `30000` | Per request atau langkah |
| `report` | `[html]` | `html`, `pdf`, `excel` |
| `evidence` | `failed` | Simpan screenshot, video, trace: `failed`, `always`, `never` |
| `browser`, `headless` | `chromium`, `true` | Test web |
| `environment`, `environments` | tidak ada | Lihat panduan memulai |
| `notify`, `notify_on` | semua yang diatur, `always` | Channel notifikasi dan kapan mengirim |

Opsi command line menimpa pengaturan ini untuk satu run.
