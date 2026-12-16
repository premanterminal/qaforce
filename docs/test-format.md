English | [Bahasa Indonesia](test-format.id.md)

# Test file format

Test files are YAML (`.yaml`, `.yml`) or JSON. QA Force reads every such file in the tests folder. The two kinds are told apart by `type:`.

## Top level

| Key | Meaning |
|---|---|
| `type` | `api` (default) or `web` |
| `name` | Name shown in the report. Defaults to the file name. |
| `base_url` | Prefix for relative paths. May use `{{variables}}`. |
| `variables` | Default values for `{{name}}`. |
| `tests` | A list of tests. Required. |

## API tests

```yaml
type: api
name: Users API
base_url: "{{host}}/api"
variables: {host: https://staging.example.com}
tests:
  - name: Create a user
    request:
      method: POST                 # default GET
      path: /users                 # or `url:` for a full address
      headers: {Authorization: "Bearer {{token}}"}
      query: {notify: "false"}
      body: {name: ana}            # dict or list: sent as JSON; a string is sent as it is
      # form: {name: ana}          # sends a url-encoded form instead
    expect:
      status: 201                  # 200, [200, 201] or "2xx"
      max_time_ms: 1500
      json:                        # exact value at a path
        name: ana
        "items[0].id": 1
      json_schema:                 # a JSON Schema (draft 2020-12)
        type: object
        required: [id]
      body_contains: ["ana"]       # a string or a list
      headers: {content-type: json}   # header contains this text
    save:
      user_id: json:id             # see "Chaining"
```

If `expect:` is left out, the test expects a 2xx status.

Paths in `json:` use dots and brackets: `data.items[0].name`. A key that contains dots or brackets must be quoted in YAML.

## Chaining

`save:` copies a value from the response into a variable that later tests in the **same file** can use.

| Source | Reads |
|---|---|
| `json:data.token` (or just `data.token`) | a value in the JSON body |
| `header:x-session` | a response header |
| `status` | the status code |

A value that is exactly one placeholder keeps its type: `id: "{{user_id}}"` sends a number if `user_id` is a number. Names containing token, secret, password, key, auth, session or cookie are masked in `results.json`, the report and notifications.

## Web tests

```yaml
type: web
name: Sign in
base_url: "{{web_host}}"
tests:
  - name: A user can sign in
    steps:
      - open: /login
      - fill: {selector: "#email", value: "ana@example.com"}
      - fill: {selector: "#password", value: "{{env.ANA_PASSWORD}}"}
      - click: "text=Sign in"
      - expect_url: /dashboard
      - expect_text: Welcome back
      - screenshot: dashboard
```

Steps run in order. The first failing step stops that test, and QA Force keeps a screenshot of the page at that moment, plus a video and a Playwright trace.

| Step | Value | Does |
|---|---|---|
| `open` | path or URL | Go to a page |
| `click` | selector | Click |
| `fill` | `{selector, value}` | Type into a field |
| `press` | `{selector, value}` | Press a key (`Enter`, `Tab`) |
| `select` | `{selector, value}` | Choose an option in a `<select>` |
| `check` / `uncheck` | selector | Tick or untick a box |
| `wait` | milliseconds | Pause (avoid when an `expect_` step will do) |
| `expect_text` | text | Wait until the text is visible |
| `expect_visible` / `expect_hidden` | selector | Wait for an element to show or go away |
| `expect_url` | text | URL contains the text |
| `expect_title` | text | Page title contains the text |
| `screenshot` | name | Save a screenshot into `evidence/` |

Selectors are Playwright selectors: CSS (`#id`, `.class`), text (`text=Sign in`), role and so on. Each test gets a fresh browser context, so tests do not share cookies.

## Variables

`{{name}}` can appear in any string. Sources, lowest priority first:

1. `variables:` in the test file
2. top-level `variables:` in `qaforce.yaml` or `qaforce.local.yaml`
3. the selected environment's `variables:`
4. saved values from `save:` (API tests)
5. `--var name=value` on the command line

`{{env.NAME}}` reads the operating system variable `NAME`. A missing variable stops the test with a message that says where it was used.

## Settings in qaforce.yaml

| Key | Default | Meaning |
|---|---|---|
| `tests_dir`, `results_dir` | `tests`, `results` | Folders |
| `timeout_ms` | `30000` | Per request or step |
| `report` | `[html]` | `html`, `pdf`, `excel` |
| `evidence` | `failed` | Keep screenshot, video, trace: `failed`, `always`, `never` |
| `browser`, `headless` | `chromium`, `true` | Web tests |
| `environment`, `environments` | none | See getting started |
| `notify`, `notify_on` | all configured, `always` | Notification channels and when to send |

Command line options override these for one run.
