English | [Bahasa Indonesia](getting-started.id.md)

# Getting started

This walks through one project from nothing to a report. Install first: see [install.md](install.md).

## 1. Create a project

```bash
qaforce init my-project
cd my-project
```

You get `qaforce.yaml` (settings), `tests/` with one API and one web example, and a `.gitignore` that already excludes `results/` and `qaforce.local.yaml`. Add `--ci github` to also get a GitHub Actions workflow.

## 2. Run the tests

```bash
qaforce api run          # API tests only, no browser
qaforce web run          # web tests in Chromium
qaforce run              # both
```

Pass a file or folder to run only part of the suite: `qaforce api run tests/users.yaml`.

The terminal shows one line per test. Failed tests list the checks that failed. The exit code is `0` when everything passed, `1` when a test failed, `2` when the command was used wrongly (bad file, missing variable, unknown option). CI relies on that.

## 3. Open the report

Every run has its own folder:

```
results/2026-12-16/my-project_20261216_143000/
  results.json  report.html  evidence/
```

Open `report.html`. Failed tests are expanded; web failures show a screenshot, a video and a trace. From the second run on, the report adds a trend: the last 10 runs of the same target, and which tests started or stopped failing.

Other formats: `qaforce run --report html,pdf,excel` (or `all`), or build them later from any finished run with `qaforce report [run_folder] --format all`. `qaforce history` prints the recent runs in the terminal.

## 4. Write your own test

Copy an example from `tests/` and change it. The full list of options is in [test-format.md](test-format.md). More complete examples are in the [examples](../examples) folder.

Already have Postman, OpenAPI/Swagger or Insomnia files? `qaforce api import <file>` converts them. Read the generated file; it only checks for a successful status unless the spec says more.

## 5. Use environments and secrets

Put server addresses in `qaforce.yaml` under `environments:` and write `base_url: "{{host}}"` in the tests. Then `--env staging` switches targets. Keep tokens in `qaforce.local.yaml` (gitignored) or read them from the operating system with `{{env.MY_TOKEN}}`.

## 6. Get told when a run fails

```bash
qaforce notify discord
```

Paste the webhook when asked. A test message is sent, and later runs send a summary. Slack, Telegram and WhatsApp work the same way.

## Troubleshooting

- `The chromium browser is not installed yet`: run `python -m playwright install chromium`.
- `Variable {{host}} is used ... but has no value`: define it under `variables:`, in an environment, or pass `--var host=https://...`.
- `qaforce list` shows what is installed and what is missing.
