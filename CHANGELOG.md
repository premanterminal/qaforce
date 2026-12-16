# Changelog

## 1.0.0

- Run history in `results/history.jsonl`, a trend section in HTML and PDF reports, a History sheet in Excel, and `qaforce history`.
- `qaforce init --ci github` writes a GitHub Actions workflow. Exit codes are documented: 0 passed, 1 test failures, 2 wrong usage.
- Notification channels can be configured from `QAFORCE_<CHANNEL>_<FIELD>` environment variables, for CI.
- Reports show test file paths relative to the project and the CLI shows paths relative to the current folder.
- Documentation in English and Indonesian: getting started, test file format, CI, install guides for Windows, Linux and macOS. Complete examples in `examples/`.
- Packaging for PyPI.

## 0.4.0

- `qaforce notify` for Discord, Slack, Telegram and WhatsApp (Twilio or Meta). Secrets in `qaforce.local.yaml` or the system keychain.
- Environments (`--env`) and `{{env.NAME}}` for operating system variables.
- Request chaining with `save:`.

## 0.3.0

- PDF and Excel reports, `--report`, `qaforce report`.
- `qaforce api import` for Postman, OpenAPI/Swagger and Insomnia.

## 0.2.0

- Web tests with Playwright, screenshot, video and trace on failure.

## 0.1.0

- `init`, `run`, `list`, `help`, API tests from JSON or YAML, HTML report, results folders.
