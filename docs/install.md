English | [Bahasa Indonesia](install.id.md)

# Installing QA Force

QA Force needs Python 3.9 or newer and, for web tests and PDF reports, a Playwright browser. API tests alone need no browser.

Until the package is on PyPI, install from the repository: `pip install git+https://github.com/premanterminal/qaforce`. After the PyPI release, use `pip install qaforce`. Everything below uses a virtual environment so QA Force does not touch your system Python.

> The Linux steps were checked in a clean Python 3.12 environment. The Windows and macOS steps follow Python's and Playwright's own documentation but have not been run on those systems by the author. If a step fails, please open an issue.

## Windows

1. Install Python from <https://www.python.org/downloads/>. Tick **Add python.exe to PATH** on the first screen.
2. Open PowerShell in your project folder and run:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install qaforce
qaforce init my-project
cd my-project
qaforce api run
```

- If PowerShell refuses to run `Activate.ps1`, run `Set-ExecutionPolicy -Scope Process RemoteSigned` once in that window and try again. Command Prompt users can run `.venv\Scripts\activate.bat`.
- If `qaforce` is "not recognized", use `py -m qaforce` instead, or activate the virtual environment first.
- `qaforce init` downloads Chromium (about 150 MB). To skip it for now: `qaforce init my-project --skip-browser`.

## Linux (Debian, Ubuntu)

```bash
sudo apt update
sudo apt install python3 python3-venv python3-pip
python3 -m venv .venv
source .venv/bin/activate
pip install qaforce
qaforce init my-project
cd my-project
qaforce api run
```

- Recent Ubuntu and Debian refuse `pip install` outside a virtual environment ("externally managed environment"). That is why the steps use `venv`.
- On a fresh server the browser may miss system libraries. Install them with `python -m playwright install --with-deps chromium` (needs `sudo`). This is also what CI needs.
- Other distributions work the same way; only the first line (the package manager) differs.

## macOS

```bash
brew install python          # or install from python.org
python3 -m venv .venv
source .venv/bin/activate
pip install qaforce
qaforce init my-project
cd my-project
qaforce api run
```

- Intel and Apple Silicon Macs both work. Playwright downloads the right browser build.
- WebKit tests (`--browser webkit`) work on macOS without extra packages. Install it with `python -m playwright install webkit`.

## Alternative: pipx

`pipx install qaforce` gives you a global `qaforce` command in its own environment, on all three systems.

## Check the install

```bash
qaforce --version
qaforce list        # shows which packages and browsers are present
```

`qaforce list` prints the exact command for anything missing.
