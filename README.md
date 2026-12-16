English | [Bahasa Indonesia](https://github.com/premanterminal/qaforce/blob/main/README.id.md)

# QA Force

Test UI and APIs by writing steps in a JSON or YAML file and running one command. Built on Python and Playwright. Free, open source (Apache 2.0).

The same file gives the same result every time. It runs offline, costs nothing per run, and is quick enough for CI. There is no AI in the core. You write the test, the tool runs it.

![A qaforce run in the terminal](https://raw.githubusercontent.com/premanterminal/qaforce/main/docs/images/terminal.svg)

Status: version 1.0, covering API and web tests. Mobile (Android, iOS), a step recorder and a GUI are planned but not built yet (see the roadmap).

## Install

You need Python 3.9 or newer.

```bash
pip install qaforce
qaforce init my-project   # creates the folder, example tests, and installs the Chromium browser
cd my-project
qaforce api run
```

Windows, Linux and macOS use the same commands. If `qaforce` is not found, use `python -m qaforce` instead. Step-by-step guides per system, including virtual environments and common problems: [docs/install.md](https://github.com/premanterminal/qaforce/blob/main/docs/install.md).

## Commands

| Command | What it does |
|---|---|
| `qaforce init [folder]` | Create a project with example tests. `--skip-browser` skips the browser download, `--ci github` adds a GitHub Actions workflow. |
| `qaforce api run [path]` | Run API tests. No browser is started. |
| `qaforce web run [path]` | Run web tests in a Playwright browser. |
| `qaforce run [path]` | Run API and web tests together. |
| `qaforce history [target]` | Show recent runs and which tests started or stopped failing. |
| `qaforce report [run_dir]` | Build html, pdf or excel reports from a finished run (`--format all`). |
| `qaforce api import <file>` | Convert Postman, OpenAPI/Swagger or Insomnia files. Also available as `qaforce import`. |
| `qaforce notify [channel]` | Set up and test Discord, Slack, Telegram or WhatsApp notifications. |
| `qaforce list` | Show what is installed and what is missing. |
| `qaforce help` | Show all commands. |

Useful options for the run commands: `--report html,pdf,excel` (or `all`), `--var name=value`, `--browser firefox`, `--headed`, `--evidence always`, `--timeout 5000`, `--target name`, `--env staging`, `--notify discord`, `--no-notify`. Exit code is 0 when all tests pass and 1 when any fail, so CI can use it directly.

## Test file format

API test (`tests/users.yaml`):

```yaml
type: api
name: Users API
base_url: "{{host}}"
variables:
  host: https://jsonplaceholder.typicode.com
tests:
  - name: Get a todo
    request:
      method: GET            # default GET
      path: /todos/1         # or a full `url:`
      headers: {Accept: application/json}
      query: {page: 1}
      body: {title: hi}      # dicts and lists are sent as JSON; `form:` sends a form
    expect:
      status: 200            # a number, a list [200, 201], or "2xx"
      max_time_ms: 2000
      json: {id: 1}          # paths like data.items[0].name
      json_schema: {type: object, required: [id]}
      body_contains: "title"
      headers: {content-type: json}
```

Web test (`tests/home.yaml`):

```yaml
type: web
name: Home page
base_url: https://example.com
tests:
  - name: Heading is visible
    steps:
      - open: /
      - expect_title: Example Domain
      - expect_text: Example Domain
      - expect_visible: h1
```

Web steps: `open`, `click`, `fill`, `press`, `select`, `check`, `uncheck`, `wait` (ms), `expect_text`, `expect_visible`, `expect_hidden`, `expect_url`, `expect_title`, `screenshot`. Steps that need two values look like `fill: {selector: "#email", value: "a@b.c"}`. Selectors are Playwright selectors (CSS, `text=Login`, and so on).

JSON files work the same way as YAML files.

## Environments

Define environments in `qaforce.yaml` and write test files with `{{variables}}` instead of fixed addresses:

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

The same test file now runs against any of them, and the environment name appears in the report. Order of precedence, lowest to highest: `variables:` in the test file, top-level `variables:` in the config, the selected environment, then `--var`. Put tokens and passwords in `qaforce.local.yaml` under the same `environments:` keys, or read them from the operating system with `{{env.MY_TOKEN}}` (good for CI secrets).

## Chaining requests

A test can save values from its response with `save:`, and later tests in the same file can use them as `{{name}}`:

```yaml
tests:
  - name: login
    request: {method: POST, path: /login, body: {user: ana, password: "{{env.ANA_PASSWORD}}"}}
    expect: {status: 200}
    save:
      token: json:data.token          # from the JSON body (`json:` is optional)
      session: header:x-session       # from a response header
  - name: profile
    request: {path: /me, headers: {Authorization: "Bearer {{token}}"}}
    expect: {status: 200}
```

Sources: `json:path`, `header:name`, and `status`. A value that is exactly one placeholder keeps its type, so `id: "{{user_id}}"` stays a number. Values saved under names that contain token, secret, password, key, auth, session or cookie are hidden in `results.json` and in the report. Saved values live for the one test file; they do not carry over to the next file. If a login test fails, the tests that depend on it say which test should have saved the value.

## Notifications

```bash
qaforce notify discord      # paste the webhook, it is saved and a test message is sent
qaforce notify slack
qaforce notify telegram     # asks for the bot token and chat id
qaforce notify whatsapp     # asks for a provider: twilio or meta, then its credentials
qaforce notify              # shows which channels are set up (secrets are masked)
qaforce notify discord --test      # send a test message again
qaforce notify discord --remove
```

Pasted secrets are hidden on screen. They are saved in `qaforce.local.yaml`, which is created with owner-only permissions and added to `.gitignore` automatically. With `--keychain` (needs `pip install keyring`) the secrets go to the system keychain and the file only holds a marker. In scripts you can use `--set webhook=...`, but that shows up in shell history.

After each run, every configured channel gets a short summary: result, counts, the first failed tests and the results folder. Choose channels with `notify: [discord]` in `qaforce.yaml` or `--notify discord,slack`; turn them off for one run with `--no-notify`. Set `notify_on: failed` to stay quiet when everything passes. A notification that cannot be sent prints a warning and never changes the exit code.

WhatsApp has no free official API. QA Force supports Twilio and the Meta WhatsApp Cloud API; you bring your own paid account.

## Results

Every run writes to `results/<YYYY-MM-DD>/<target>_<YYYYMMDD>_<HHMMSS>/`:

```
results.json          raw results, the source for all reports
report.html           open in any browser
report.xlsx           sheets: Summary, Tests, Checks
report.pdf            printed from the HTML report with Chromium
evidence/             screenshots, videos (.webm) and Playwright traces
```

![The HTML report with a trend of three runs](https://raw.githubusercontent.com/premanterminal/qaforce/main/docs/images/report.png)

From the second run of a target on, the report shows a trend of its last 10 runs and which tests newly fail or were fixed. The history is kept in `results/history.jsonl`.

Which reports are written is set by `report:` in `qaforce.yaml` or `--report`. By default screenshots, video and trace are kept only for failed tests (`evidence: failed`). Open a trace with `python -m playwright show-trace evidence/<file>_trace.zip`.

## Running in CI

`qaforce` exits with 0 when all tests pass, 1 when a test fails, and 2 when it was used wrongly. `qaforce init --ci github` writes a ready GitHub Actions workflow that runs the tests and keeps the results as an artifact. Notification channels can be set from `QAFORCE_<CHANNEL>_<FIELD>` environment variables. Details: [docs/ci.md](https://github.com/premanterminal/qaforce/blob/main/docs/ci.md).

## Documentation

- [Getting started](https://github.com/premanterminal/qaforce/blob/main/docs/getting-started.md)
- [Test file format](https://github.com/premanterminal/qaforce/blob/main/docs/test-format.md): every option for API and web tests
- [Install guide for Windows, Linux and macOS](https://github.com/premanterminal/qaforce/blob/main/docs/install.md)
- [CI guide](https://github.com/premanterminal/qaforce/blob/main/docs/ci.md)
- [Complete examples](https://github.com/premanterminal/qaforce/blob/main/examples)

## Importing existing collections

```bash
qaforce api import collection.json      # Postman v2.x
qaforce api import openapi.yaml         # OpenAPI 3 or Swagger 2
qaforce api import insomnia-export.json # Insomnia v4 JSON or v5 YAML
```

The format is detected from the file. Each request becomes a test that expects a 2xx status; for OpenAPI the expected status and response schema come from the spec, and example values fill path parameters and request bodies. Import prints notes for anything it could not convert. Always read the generated file before trusting it.

## Limitations

- Postman test scripts, multipart bodies and Insomnia basic auth are not converted.
- OpenAPI import makes one basic test per endpoint. It does not build workflows, and endpoints that need authentication need a header or variable added by hand.
- The Discord, Slack, Telegram and WhatsApp senders are tested against a local fake server, not against the real services. Check each channel with `qaforce notify <channel>` (it sends a test message) before relying on it. The WhatsApp providers in particular need a paid account that I could not try.
- Chaining works for API tests only, and only inside one test file.
- PDF reports and web tests need a Playwright browser. WebKit on Linux needs extra system packages.
- Messages and reports are in English for now. The documentation is in English and Indonesian.
- The Windows and macOS install steps and the GitHub Actions workflow follow the official documentation but were not run on those systems by the author.
- Trends need the `results/` folder to persist between runs. A fresh CI checkout starts with no history.

## Roadmap

Each version includes everything from the versions before it.

| Version | Focus | What is added | Status |
|---|---|---|---|
| 0.1 | Core | `init`, `run`, `list`, `help`; API tests from JSON/YAML; HTML report; `results/` folders by date | Done |
| 0.2 | Web tests | Playwright web tests; screenshot, video and trace on failure; evidence shown in the report | Done |
| 0.3 | Reports and import | PDF and Excel reports; import from Postman, OpenAPI/Swagger and Insomnia | Done |
| 0.4 | Notifications and environments | `notify` for Slack, Discord, Telegram, WhatsApp; dev/staging/production environments; request chaining | Done |
| 1.0 | Full release | CI example, run history and trends, full docs, install guides for 3 OS, PyPI release | Done |
| 2 | Mobile Android | Appium tests, `doctor` command | Planned |
| 3 | Mobile iOS | iOS on macOS, several screen sizes | Planned |
| 4 | Recorder | Step recorder (`web record`) | Planned |
| 5 | GUI | Graphical front end that calls the same CLI commands | Planned |

## Development

```bash
pip install -e ".[dev]"
python -m pytest
```

The tests start a small local server, so they need no internet. The web and PDF tests need Chromium.

## License

Apache 2.0. See [LICENSE](https://github.com/premanterminal/qaforce/blob/main/LICENSE). Made by [premanterminal](https://github.com/premanterminal).
