[English](getting-started.md) | Bahasa Indonesia

# Memulai

Panduan ini mengikuti satu proyek dari nol sampai punya laporan. Instal dulu: lihat [install.id.md](install.id.md).

## 1. Buat proyek

```bash
qaforce init my-project
cd my-project
```

Hasilnya `qaforce.yaml` (pengaturan), folder `tests/` dengan satu contoh API dan satu contoh web, dan `.gitignore` yang sudah mengecualikan `results/` dan `qaforce.local.yaml`. Tambahkan `--ci github` untuk sekaligus mendapat workflow GitHub Actions.

## 2. Jalankan test

```bash
qaforce api run          # test API saja, tanpa browser
qaforce web run          # test web di Chromium
qaforce run              # keduanya
```

Beri file atau folder untuk menjalankan sebagian: `qaforce api run tests/users.yaml`.

Terminal menampilkan satu baris per test. Test yang gagal menampilkan pengecekan yang gagal. Kode keluar `0` kalau semua lulus, `1` kalau ada test gagal, dan `2` kalau perintah dipakai salah (file salah, variabel kosong, opsi tidak dikenal). CI bergantung pada ini.

## 3. Buka laporan

Setiap run punya folder sendiri:

```
results/2026-12-16/my-project_20261216_143000/
  results.json  report.html  evidence/
```

Buka `report.html`. Test yang gagal terbuka otomatis; kegagalan web menampilkan screenshot, video, dan trace. Mulai run kedua, laporan menambah tren: 10 run terakhir dari target yang sama, dan test mana yang mulai atau berhenti gagal.

Format lain: `qaforce run --report html,pdf,excel` (atau `all`), atau buat belakangan dari run yang sudah selesai dengan `qaforce report [folder_run] --format all`. `qaforce history` mencetak run terbaru di terminal.

## 4. Tulis test sendiri

Salin contoh dari `tests/` lalu ubah. Daftar lengkap opsi ada di [test-format.id.md](test-format.id.md). Contoh yang lebih lengkap ada di folder [examples](../examples).

Sudah punya file Postman, OpenAPI/Swagger, atau Insomnia? `qaforce api import <file>` mengubahnya. Baca file hasilnya; ia hanya mengecek status sukses kecuali spesifikasinya menyebut lebih.

## 5. Pakai environment dan rahasia

Taruh alamat server di `qaforce.yaml` pada `environments:` dan tulis `base_url: "{{host}}"` di test. Lalu `--env staging` berpindah target. Simpan token di `qaforce.local.yaml` (gitignored) atau baca dari sistem operasi dengan `{{env.TOKEN_SAYA}}`.

## 6. Diberi tahu saat run gagal

```bash
qaforce notify discord
```

Tempel webhook saat diminta. Pesan uji dikirim, dan run berikutnya mengirim ringkasan. Slack, Telegram, dan WhatsApp caranya sama.

## Pemecahan masalah

- `The chromium browser is not installed yet`: jalankan `python -m playwright install chromium`.
- `Variable {{host}} is used ... but has no value`: definisikan di `variables:`, di environment, atau beri `--var host=https://...`.
- `qaforce list` menampilkan apa yang sudah dan belum terpasang.
