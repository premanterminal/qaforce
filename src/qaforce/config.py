"""Project config (qaforce.yaml) and the files `qaforce init` creates."""
import subprocess
import sys
from pathlib import Path

import yaml

from qaforce.errors import QAForceError

CONFIG_NAME = "qaforce.yaml"
LOCAL_CONFIG_NAME = "qaforce.local.yaml"

DEFAULTS = {
    "project": "my-project",
    "tests_dir": "tests",
    "results_dir": "results",
    "timeout_ms": 30000,
    "report": ["html"],
    "evidence": "failed",  # failed | always | never
    "browser": "chromium",
    "headless": True,
    "environment": None,
    "environments": {},
    "variables": {},
    "notify": None,  # None = every configured channel
    "notify_on": "always",  # always | failed
}

CONFIG_TEMPLATE = """\
# QA Force project config
project: {project}
tests_dir: tests
results_dir: results

# Timeout per request or per web step, in milliseconds
timeout_ms: 30000

# Report formats written after every run: html, pdf, excel
report: [html]

# Keep screenshots, videos and traces: failed, always, never
evidence: failed

# Browser for web tests: chromium, firefox, webkit
browser: chromium
headless: true

# Environments: the same test files run against different servers.
# Pick one with `--env staging`, or set a default here.
# Secrets (tokens, passwords) belong in qaforce.local.yaml, under the same
# environments: keys. That file is gitignored.
environment: dev
environments:
  dev:
    variables:
      host: https://jsonplaceholder.typicode.com
  staging:
    variables:
      host: https://jsonplaceholder.typicode.com
  production:
    variables:
      host: https://jsonplaceholder.typicode.com

# Notifications after each run. Set up channels with `qaforce notify discord`
# (also slack, telegram, whatsapp). By default every configured channel is used.
# notify: [discord]
notify_on: always   # always | failed
"""

EXAMPLE_API = """\
type: api
name: Example API test
base_url: "{{host}}"

tests:
  - name: Get a todo item
    request:
      method: GET
      path: /todos/1
    expect:
      status: 200
      max_time_ms: 3000
      json:
        id: 1
      json_schema:
        type: object
        required: [id, title, completed]
        properties:
          id: {type: integer}
          title: {type: string}
          completed: {type: boolean}

  - name: Create a post
    request:
      method: POST
      path: /posts
      headers:
        Content-Type: application/json
      body:
        title: hello
        body: from qaforce
        userId: 1
    expect:
      status: 201
      json:
        title: hello
"""

EXAMPLE_WEB = """\
type: web
name: Example web test
base_url: https://example.com

tests:
  - name: Home page shows its heading
    steps:
      - open: /
      - expect_title: Example Domain
      - expect_text: Example Domain
      - expect_visible: h1
"""

GITIGNORE = "results/\nqaforce.local.yaml\n"

GITHUB_WORKFLOW = """\
name: QA Force

on:
  push:
  pull_request:
  workflow_dispatch:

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
        # Exit code 1 when a test fails, so the job fails too.
        run: qaforce run --env staging --report html,excel
        env:
          # Secrets used in tests as {{env.API_TOKEN}}
          API_TOKEN: ${{ secrets.API_TOKEN }}
          # Optional notifications (add the secret in the repository settings)
          # QAFORCE_DISCORD_WEBHOOK: ${{ secrets.DISCORD_WEBHOOK }}
      - name: Keep the results
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: qaforce-results
          path: results/
"""


def find_config_dir(start=None):
    """Return the nearest folder (this one or a parent) that holds qaforce.yaml."""
    current = Path(start or Path.cwd()).resolve()
    for folder in [current, *current.parents]:
        if (folder / CONFIG_NAME).is_file():
            return folder
    return None


def _read_yaml(path):
    try:
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise QAForceError(
            f"Cannot read {path}: the YAML is not valid ({exc}).",
            "Fix the file, or delete it and run `qaforce init` again.",
        )
    if not isinstance(data, dict):
        raise QAForceError(f"{path} must contain key: value pairs at the top level.")
    return data


def _deep_merge(base, extra):
    merged = dict(base)
    for key, value in extra.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def resolve_environment(config, name=None):
    """Return (environment name, its variables). Name falls back to config['environment']."""
    name = name or config.get("environment")
    envs = config.get("environments") or {}
    if not name:
        return None, {}
    if name not in envs:
        available = ", ".join(envs) or "none defined"
        raise QAForceError(
            f"There is no environment called '{name}' (available: {available}).",
            "Add it under `environments:` in qaforce.yaml, or pick one of the names above.",
        )
    return name, dict((envs[name] or {}).get("variables") or {})


def load_config(start=None):
    """Load qaforce.yaml (plus qaforce.local.yaml). Works without a config too."""
    config = dict(DEFAULTS)
    folder = find_config_dir(start)
    if folder is None:
        config["root"] = Path(start or Path.cwd()).resolve()
        config["has_config"] = False
        return config
    config = _deep_merge(config, _read_yaml(folder / CONFIG_NAME))
    local = folder / LOCAL_CONFIG_NAME
    if local.is_file():
        config = _deep_merge(config, _read_yaml(local))
    config["root"] = folder
    config["has_config"] = True
    return config


def init_project(target_dir, install_browser=True, ci=None):
    target = Path(target_dir).resolve()
    if (target / CONFIG_NAME).exists():
        raise QAForceError(
            f"{target / CONFIG_NAME} already exists, so this folder is already a project.",
            "Pick another folder name, e.g. `qaforce init my-new-project`.",
        )
    (target / "tests").mkdir(parents=True, exist_ok=True)
    (target / CONFIG_NAME).write_text(CONFIG_TEMPLATE.format(project=target.name), encoding="utf-8")
    (target / "tests" / "example_api.yaml").write_text(EXAMPLE_API, encoding="utf-8")
    (target / "tests" / "example_web.yaml").write_text(EXAMPLE_WEB, encoding="utf-8")
    gitignore = target / ".gitignore"
    if not gitignore.exists():
        gitignore.write_text(GITIGNORE, encoding="utf-8")
    created = [CONFIG_NAME, "tests/example_api.yaml", "tests/example_web.yaml", ".gitignore"]

    if ci == "github":
        workflow = target / ".github" / "workflows" / "qaforce.yml"
        if not workflow.exists():
            workflow.parent.mkdir(parents=True, exist_ok=True)
            workflow.write_text(GITHUB_WORKFLOW, encoding="utf-8")
            created.append(".github/workflows/qaforce.yml")

    browser_ok = None
    if install_browser:
        print("Installing the Playwright browser (chromium). This can take a minute...")
        result = subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"])
        browser_ok = result.returncode == 0
    return target, created, browser_ok
