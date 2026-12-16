[English](ci.md) | Bahasa Indonesia

# Menjalankan QA Force di CI

QA Force tidak butuh apa-apa yang khusus di CI. Kode keluarnya `0` kalau semua test lulus, `1` kalau ada yang gagal, dan `2` kalau dipakai salah, jadi sistem CI mana pun bisa menggagalkan build pada kode bukan nol.

## GitHub Actions

`qaforce init my-project --ci github` menulis `.github/workflows/qaforce.yml`. Isinya kurang lebih seperti ini:

```yaml
name: QA Force

on: [push, pull_request, workflow_dispatch]

jobs:
  qaforce:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - name: Install QA Force and the browser
        run: |
          pip install qaforce
          python -m playwright install --with-deps chromium
      - name: Run tests
        run: qaforce run --env staging --report html,excel
        env:
          API_TOKEN: ${{ secrets.API_TOKEN }}
      - name: Keep the results
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: qaforce-results
          path: results/
```

- `if: always()` mengunggah laporan walaupun test gagal, yaitu saat laporan paling dibutuhkan.
- Hapus baris browser kalau hanya menjalankan test API (`qaforce api run`).
- GitHub Actions gratis untuk repository publik; repository privat punya jatah bulanan.

## Rahasia

Tambahkan secret di pengaturan repository (Settings, Secrets and variables, Actions) dan teruskan sebagai variabel environment. Test membacanya dengan `{{env.API_TOKEN}}`. Jangan taruh token asli di `qaforce.yaml`.

## Notifikasi dari CI

Di CI tidak ada `qaforce.local.yaml`, jadi channel dibaca dari variabel environment bernama `QAFORCE_<CHANNEL>_<FIELD>`:

| Channel | Variabel |
|---|---|
| Discord | `QAFORCE_DISCORD_WEBHOOK` |
| Slack | `QAFORCE_SLACK_WEBHOOK` |
| Telegram | `QAFORCE_TELEGRAM_TOKEN`, `QAFORCE_TELEGRAM_CHAT_ID` |
| WhatsApp (Twilio) | `QAFORCE_WHATSAPP_PROVIDER=twilio`, `QAFORCE_WHATSAPP_ACCOUNT_SID`, `QAFORCE_WHATSAPP_AUTH_TOKEN`, `QAFORCE_WHATSAPP_FROM`, `QAFORCE_WHATSAPP_TO` |
| WhatsApp (Meta) | `QAFORCE_WHATSAPP_PROVIDER=meta`, `QAFORCE_WHATSAPP_PHONE_NUMBER_ID`, `QAFORCE_WHATSAPP_ACCESS_TOKEN`, `QAFORCE_WHATSAPP_TO` |

Atur `notify_on: failed` di `qaforce.yaml` kalau CI hanya boleh mengirim pesan saat ada yang rusak.

## Tren di CI

Riwayat run ada di `results/history.jsonl`. Checkout CI yang baru dimulai dengan riwayat kosong, jadi tiap job hanya menampilkan satu run. Untuk menjaga tren, pulihkan folder `results/` antar run (misalnya dengan `actions/cache`, atau dengan meng-commit `history.jsonl` ke branch hasil). QA Force membangun ulang riwayat dari file `results.json` kalau hanya itu yang dipulihkan.

## Sistem CI lain

Langkahnya sama di mana pun: instal Python, `pip install qaforce`, `python -m playwright install --with-deps chromium` (hanya untuk test web dan PDF), jalankan `qaforce run`, publikasikan `results/` sebagai artifact.
