English | [Bahasa Indonesia](ci.id.md)

# Running QA Force in CI

QA Force needs nothing special in CI. It exits with `0` when all tests pass, `1` when any test fails and `2` when it was used wrongly, so any CI system can fail the build on a non-zero code.

## GitHub Actions

`qaforce init my-project --ci github` writes `.github/workflows/qaforce.yml`. This is essentially the same file:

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

- `if: always()` uploads the report even when tests fail, which is when you need it.
- Skip the browser line if you only run API tests (`qaforce api run`).
- GitHub Actions is free for public repositories; private repositories have a monthly allowance.

## Secrets

Add secrets in the repository settings (Settings, Secrets and variables, Actions) and pass them as environment variables. Tests read them with `{{env.API_TOKEN}}`. Do not put real tokens in `qaforce.yaml`.

## Notifications from CI

There is no `qaforce.local.yaml` in CI, so channels are read from environment variables named `QAFORCE_<CHANNEL>_<FIELD>`:

| Channel | Variables |
|---|---|
| Discord | `QAFORCE_DISCORD_WEBHOOK` |
| Slack | `QAFORCE_SLACK_WEBHOOK` |
| Telegram | `QAFORCE_TELEGRAM_TOKEN`, `QAFORCE_TELEGRAM_CHAT_ID` |
| WhatsApp (Twilio) | `QAFORCE_WHATSAPP_PROVIDER=twilio`, `QAFORCE_WHATSAPP_ACCOUNT_SID`, `QAFORCE_WHATSAPP_AUTH_TOKEN`, `QAFORCE_WHATSAPP_FROM`, `QAFORCE_WHATSAPP_TO` |
| WhatsApp (Meta) | `QAFORCE_WHATSAPP_PROVIDER=meta`, `QAFORCE_WHATSAPP_PHONE_NUMBER_ID`, `QAFORCE_WHATSAPP_ACCESS_TOKEN`, `QAFORCE_WHATSAPP_TO` |

Set `notify_on: failed` in `qaforce.yaml` if CI should only message you when something breaks.

## Trends in CI

The run history lives in `results/history.jsonl`. A fresh CI checkout starts with an empty history, so each job shows a single run. To keep trends, restore the `results/` folder between runs (for example with `actions/cache`, or by committing `history.jsonl` to a results branch). QA Force rebuilds the history from `results.json` files if only those are restored.

## Other CI systems

The steps are the same everywhere: install Python, `pip install qaforce`, `python -m playwright install --with-deps chromium` (only for web tests and PDF), run `qaforce run`, publish `results/` as an artifact.
