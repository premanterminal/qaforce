"""Command line entry point: qaforce <verb> ..."""
import argparse
import difflib
import importlib.util
import os
import platform
import sys
from pathlib import Path

from qaforce import __version__
from qaforce.config import init_project, load_config, resolve_environment
from qaforce.errors import QAForceError
from qaforce.reports import FORMATS, load_results, parse_formats, write_reports
from qaforce.results import latest_run_dir

COMMANDS = ["init", "run", "list", "help", "report", "history", "import", "notify", "api", "web", "mobile"]

DESCRIPTION = """\
QA Force: UI and API tests from JSON or YAML files. Free, deterministic, works offline.

Common commands:
  qaforce init [folder]       create a project with example tests
  qaforce api run [path]      run API tests (no browser)
  qaforce web run [path]      run web tests with a Playwright browser
  qaforce run [path]          run every test, API and web
  qaforce history [target]    show how recent runs of a target went
  qaforce report [run_dir]    rebuild reports from a finished run
  qaforce api import <file>   convert a Postman, OpenAPI/Swagger or Insomnia file
  qaforce notify [channel]    set up and test Discord, Slack, Telegram or WhatsApp
  qaforce list                show what is installed and what is missing
  qaforce help                show this text
"""


class FriendlyParser(argparse.ArgumentParser):
    def error(self, message):
        hint = ""
        if "invalid choice" in message:
            word = message.split("'")[1] if "'" in message else ""
            close = difflib.get_close_matches(word, COMMANDS, n=1)
            if close:
                hint = f"\nDid you mean `qaforce {close[0]}`?"
        sys.stderr.write(f"Error: {message}.{hint}\nType `qaforce help` to see what you can do "
                         f"or `{self.prog} --help` for this command.\n")
        raise SystemExit(2)


def _add_run_options(p, default_path=True):
    p.add_argument("path", nargs="?", help="a test file or a folder (default: tests_dir from qaforce.yaml)")
    p.add_argument("--target", help="name used for the run folder (default: file name or project name)")
    p.add_argument("--report", help="html, pdf, excel or all, comma separated (default: from qaforce.yaml)")
    p.add_argument("--var", action="append", default=[], metavar="NAME=VALUE", help="set a {{variable}}")
    p.add_argument("--browser", choices=["chromium", "firefox", "webkit"], help="browser for web tests")
    p.add_argument("--headed", action="store_true", help="show the browser window")
    p.add_argument("--evidence", choices=["failed", "always", "never"], help="when to keep video, trace and screenshots")
    p.add_argument("--timeout", type=int, metavar="MS", help="timeout per request or step, in milliseconds")
    p.add_argument("--env", metavar="NAME", help="environment from qaforce.yaml (dev, staging, production, ...)")
    p.add_argument("--notify", metavar="CHANNELS", help="send the summary to these channels (comma separated)")
    p.add_argument("--no-notify", action="store_true", help="do not send any notification for this run")


def build_parser():
    parser = FriendlyParser(prog="qaforce", description=DESCRIPTION, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--version", action="version", version=f"qaforce {__version__}")
    sub = parser.add_subparsers(dest="command", parser_class=FriendlyParser, metavar="command")

    p = sub.add_parser("init", help="create a project folder")
    p.add_argument("folder", nargs="?", default=".", help="folder to create (default: current folder)")
    p.add_argument("--skip-browser", action="store_true", help="do not install the Playwright browser")
    p.add_argument("--ci", choices=["github"], help="also create a CI workflow file (GitHub Actions)")

    p = sub.add_parser("run", help="run all tests (api and web)")
    _add_run_options(p)

    sub.add_parser("list", help="show installed and missing requirements")
    sub.add_parser("help", help="show all commands")

    p = sub.add_parser("history", help="show recent runs and what changed")
    p.add_argument("target", nargs="?", help="target name (default: every target)")
    p.add_argument("-n", "--last", type=int, default=10, help="how many runs to show (default: 10)")

    p = sub.add_parser("report", help="build reports from a finished run")
    p.add_argument("run_dir", nargs="?", help="run folder (default: the latest run)")
    p.add_argument("--format", default="all", help="html, pdf, excel or all (default: all)")

    p = sub.add_parser("import", help="same as `qaforce api import`")
    _add_import_options(p)

    api = sub.add_parser("api", help="API tests").add_subparsers(dest="action", parser_class=FriendlyParser, metavar="action")
    _add_run_options(api.add_parser("run", help="run API tests"))
    _add_import_options(api.add_parser("import", help="import Postman, OpenAPI/Swagger or Insomnia"))

    web = sub.add_parser("web", help="web tests").add_subparsers(dest="action", parser_class=FriendlyParser, metavar="action")
    _add_run_options(web.add_parser("run", help="run web tests"))

    p = sub.add_parser("notify", help="set up and test notification channels")
    p.add_argument("channel", nargs="?", choices=["discord", "slack", "telegram", "whatsapp"],
                   help="channel to set up (leave out to see the status of all channels)")
    p.add_argument("--set", action="append", default=[], metavar="NAME=VALUE",
                   help="give a value on the command line instead of typing it (shows in shell history)")
    p.add_argument("--test", action="store_true", help="only send a test message with the saved settings")
    p.add_argument("--no-test", action="store_true", help="save without sending a test message")
    p.add_argument("--keychain", action="store_true", help="keep secrets in the system keychain (needs `pip install keyring`)")
    p.add_argument("--remove", action="store_true", help="delete the saved settings of this channel")

    sub.add_parser("mobile", help="mobile tests (planned for version 2)")
    return parser


def _add_import_options(p):
    p.add_argument("file", help="exported collection or spec (.json, .yaml)")
    p.add_argument("--format", default="auto", choices=["auto", "postman", "openapi", "insomnia"],
                   help="source format (default: detect from the file)")
    p.add_argument("--out", help="output file (default: <tests_dir>/<name>.yaml)")
    p.add_argument("--force", action="store_true", help="overwrite the output file if it exists")


def _shown(path):
    """Show a path relative to the current folder when that is shorter and clearer."""
    try:
        return str(Path(path).resolve().relative_to(Path.cwd().resolve()))
    except ValueError:
        return str(path)


def _parse_vars(items):
    result = {}
    for item in items:
        if "=" not in item:
            raise QAForceError(f"--var '{item}' is not in NAME=VALUE form.", "Example: --var token=abc123")
        key, value = item.split("=", 1)
        result[key.strip()] = value
    return result


# ---- commands ---------------------------------------------------------------

def cmd_init(args):
    target, created, browser_ok = init_project(args.folder, install_browser=not args.skip_browser, ci=args.ci)
    print(f"Project ready in {target}")
    for name in created:
        print(f"  created {name}")
    if browser_ok is False:
        print("\nThe browser install failed. API tests still work. For web tests run:\n"
              "  python -m playwright install chromium")
    where = "" if str(args.folder) == "." else f"cd {args.folder}\n  "
    print(f"\nNext:\n  {where}qaforce api run")
    return 0


def _browser_installed(name):
    custom = os.environ.get("PLAYWRIGHT_BROWSERS_PATH")
    if custom and custom != "0":
        roots = [Path(custom)]
    elif platform.system() == "Windows":
        roots = [Path(os.environ.get("LOCALAPPDATA", "")) / "ms-playwright"]
    elif platform.system() == "Darwin":
        roots = [Path.home() / "Library" / "Caches" / "ms-playwright"]
    else:
        roots = [Path.home() / ".cache" / "ms-playwright"]
    return any(r.is_dir() and any(r.glob(f"{name}-*")) for r in roots)


def cmd_list(args):
    print(f"QA Force {__version__} on Python {platform.python_version()} ({platform.system()})\n")
    ok = True
    print("Python packages")
    for label, module in [("playwright", "playwright"), ("PyYAML", "yaml"), ("jsonschema", "jsonschema"), ("openpyxl", "openpyxl")]:
        found = importlib.util.find_spec(module) is not None
        ok &= found
        print(f"  [{'x' if found else ' '}] {label}" + ("" if found else f"   -> pip install {label}"))
    print("\nBrowsers (needed for web tests and PDF reports)")
    for name in ("chromium", "firefox", "webkit"):
        found = _browser_installed(name)
        print(f"  [{'x' if found else ' '}] {name}" + ("" if found else f"   -> python -m playwright install {name}"))
    print("\nMobile (Appium, Android SDK) arrives in version 2. `qaforce doctor` will check it.")
    config = load_config()
    if config["has_config"]:
        tests = Path(config["root"]) / config["tests_dir"]
        count = len([p for p in tests.rglob("*") if p.suffix in (".yaml", ".yml", ".json")]) if tests.is_dir() else 0
        if config.get("environments"):
            default = config.get("environment")
            names = ", ".join(n + (" (default)" if n == default else "") for n in config["environments"])
            print(f"\nEnvironments: {names}")
        print(f"\nProject: {config['project']}  ({count} test file(s) in {config['tests_dir']}/)")
    else:
        print("\nNo qaforce.yaml here. Run `qaforce init` to start a project.")
    return 0 if ok else 1


def _prepare_config(args):
    config = load_config()
    if args.timeout:
        config["timeout_ms"] = args.timeout
    if args.browser:
        config["browser"] = args.browser
    if args.headed:
        config["headless"] = False
    if args.evidence:
        config["evidence"] = args.evidence
    return config


def _execute(args, kinds):
    from qaforce.runner import run_tests

    config = _prepare_config(args)
    path = Path(args.path) if args.path else Path(config["root"]) / config["tests_dir"]
    if not args.path and not path.exists():
        raise QAForceError(f"There is no '{config['tests_dir']}' folder here.",
                           "Run `qaforce init`, or pass a path: `qaforce api run my_test.yaml`.")
    formats = parse_formats(args.report) if args.report else parse_formats(config["report"])
    env_name, env_vars = resolve_environment(config, args.env)
    variables = {**(config.get("variables") or {}), **env_vars, **_parse_vars(args.var)}

    def announce(suite):
        print(f"- {suite['name']} ({suite['type']}, {len(suite['tests'])} tests)")

    print(f"QA Force {__version__}" + (f"  (environment: {env_name})" if env_name else ""))
    run_dir, data, written, skipped = run_tests(
        config, path, kinds, target=args.target, extra_vars=variables, formats=formats,
        on_suite=announce, environment=env_name)
    for suite in data["suites"]:
        for test in suite["tests"]:
            mark = "PASS" if test["status"] == "passed" else "FAIL"
            print(f"  {mark}  {test['name']}  ({test['duration_ms']} ms)")
            if test["status"] == "failed":
                for check in test["checks"]:
                    if not check["passed"]:
                        print(f"        - {check['name']}: {check.get('detail', '')}")
                if test.get("error"):
                    print(f"        ! {test['error']}")
    s = data["summary"]
    print(f"\n{s['passed']} passed, {s['failed']} failed, {s['total']} total in {s['duration_ms']} ms")
    if skipped:
        print(f"Skipped {len(skipped)} file(s) of another type. Use `qaforce run` to run everything.")
    for name, file in written.items():
        print(f"Report ({name}): {_shown(file)}")
    if "report_error" in data:
        err = data["report_error"]
        print(f"\nCould not write some reports: {err.message}" + (f"\n  {err.hint}" if err.hint else ""))
    print(f"Results folder: {_shown(run_dir)}")
    _notify_after_run(config, args, data)
    return 0 if s["failed"] == 0 else 1


def _notify_after_run(config, args, data):
    """Send the summary. A failed notification never changes the test exit code."""
    from qaforce import notify as notifier
    from qaforce.secrets_store import configured_channels, load_channel

    if args.no_notify:
        return
    if args.notify:
        channels = [c.strip() for c in args.notify.split(",") if c.strip()]
    elif config.get("notify") is not None:
        channels = list(config["notify"])
    else:
        channels = configured_channels(config)
    if not channels:
        return
    if config.get("notify_on") == "failed" and data["summary"]["failed"] == 0 and not args.notify:
        print("Notifications skipped: all tests passed and notify_on is 'failed'.")
        return
    text = notifier.build_message(data)
    for channel in channels:
        try:
            if channel not in notifier.CHANNELS:
                raise QAForceError(f"Unknown channel '{channel}'.", "Use discord, slack, telegram or whatsapp.")
            settings = load_channel(config, channel)
            if settings is None:
                raise QAForceError(f"{channel} is not set up.", f"Run `qaforce notify {channel}` first.")
            notifier.send(channel, settings, text)
            print(f"Notification sent to {channel}.")
        except QAForceError as exc:
            print(f"Notification to {channel} skipped: {exc.message} {exc.hint or ''}".strip())
        except notifier.NotifyError as exc:
            print(f"Notification to {channel} failed: {exc}")


def _mask(value):
    value = str(value)
    return "***" if len(value) <= 8 else value[:3] + "..." + value[-3:]


def cmd_notify(args):
    import getpass

    from qaforce import notify as notifier
    from qaforce.secrets_store import KEYCHAIN_MARKER, configured_channels, load_channel, remove_channel, save_channel

    config = load_config()
    root = config["root"]
    if args.channel is None:
        print("Notification channels\n")
        done = configured_channels(config)
        for name in notifier.CHANNELS:
            if name in done:
                shown = ", ".join(f"{k}={'(keychain)' if v == KEYCHAIN_MARKER else _mask(v) if k in notifier.secret_fields(name) else v}"
                                  for k, v in config["channels"][name].items())
                print(f"  [x] {name:9} {shown}")
            else:
                print(f"  [ ] {name:9} -> qaforce notify {name}")
        return 0

    channel = args.channel
    if args.remove:
        print(f"Removed {channel}." if remove_channel(root, channel) else f"{channel} was not set up.")
        return 0

    if args.test:
        settings = load_channel(config, channel)
        if settings is None:
            raise QAForceError(f"{channel} is not set up yet.", f"Run `qaforce notify {channel}` to save it.")
        return _send_test(notifier, channel, settings)

    given = {}
    for item in args.set:
        if "=" not in item:
            raise QAForceError(f"--set '{item}' is not in NAME=VALUE form.", "Example: --set webhook=https://...")
        key, value = item.split("=", 1)
        given[key.strip()] = value.strip()

    values = {}
    fields = notifier.fields_for(channel, given)
    index = 0
    while index < len(fields):
        name, label, secret = fields[index]
        if name in given:
            values[name] = given[name]
        else:
            if not sys.stdin.isatty():
                raise QAForceError(f"Nothing to read for '{name}' and this is not an interactive terminal.",
                                   f"Pass it with `--set {name}=...`.")
            ask = getpass.getpass if secret else input
            hint = " (hidden while you type, just paste and press Enter)" if secret else ""
            values[name] = ask(f"{label}{hint}: ").strip()
        if name == "provider":  # WhatsApp asks different questions per provider
            fields = notifier.fields_for(channel, {"provider": values["provider"]})
        index += 1
    for extra in ("api_base",):
        if extra in given:
            values[extra] = given[extra]

    for warning in notifier.check_values(channel, values):
        print(f"Warning: {warning}")
    path = save_channel(root, channel, values, notifier.secret_fields(channel), use_keychain=args.keychain)
    where = "the system keychain (marker in " + path.name + ")" if args.keychain else path.name
    print(f"Saved {channel} settings in {where}. That file is listed in .gitignore.")
    if args.no_test:
        return 0
    return _send_test(notifier, channel, load_channel(load_config(), channel))


def _send_test(notifier, channel, settings):
    try:
        notifier.send(channel, settings, "QA Force test message: notifications are working.")
    except notifier.NotifyError as exc:
        print(f"Test message failed: {exc}")
        return 1
    print(f"Test message sent to {channel}.")
    return 0


def cmd_history(args):
    from qaforce.history import compare_last_two, load_history

    config = load_config()
    root = Path(config["root"]) / config["results_dir"]
    runs = load_history(root, target=args.target, limit=args.last)
    if not runs:
        raise QAForceError("There are no runs to show yet.", "Run `qaforce api run` first.")
    print(f"{'Started':20} {'Target':16} {'Env':10} {'Passed':>6} {'Failed':>6} {'Time':>9}")
    for r in runs:
        print(f"{r['started_at'].replace('T', ' '):20} {r['target'][:16]:16} {(r.get('environment') or '-')[:10]:10} "
              f"{r['passed']:>6} {r['failed']:>6} {r['duration_ms']:>7} ms")
    new_fail, fixed = compare_last_two([r for r in runs if r["target"] == runs[-1]["target"]])
    if new_fail:
        print("\nNewly failing since the previous run of this target:")
        for name in new_fail:
            print(f"  - {name}")
    if fixed:
        print("\nFixed since the previous run of this target:")
        for name in fixed:
            print(f"  - {name}")
    return 0


def cmd_report(args):
    config = load_config()
    run_dir = Path(args.run_dir) if args.run_dir else latest_run_dir(Path(config["root"]) / config["results_dir"])
    if run_dir is None:
        raise QAForceError("There are no finished runs yet.", "Run `qaforce api run` first.")
    data = load_results(run_dir)
    written = write_reports(run_dir, data, parse_formats(args.format))
    for name, file in written.items():
        print(f"Report ({name}): {_shown(file)}")
    return 0


def cmd_import(args):
    from qaforce.importers import convert_file, dump_suite
    from qaforce.results import safe_name

    config = load_config()
    fmt, suite, notes = convert_file(args.file, args.format)
    if args.out:
        out = Path(args.out)
    else:
        out = Path(config["root"]) / config["tests_dir"] / f"{safe_name(suite['name']).lower()}.yaml"
    if out.exists() and not args.force:
        raise QAForceError(f"{out} already exists.", "Add `--force` to overwrite it, or pick another name with `--out`.")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(dump_suite(suite), encoding="utf-8")
    print(f"Detected {fmt}. Converted {len(suite['tests'])} request(s) into {out}")
    for note in notes:
        print(f"  note: {note}")
    print(f"Run it with: qaforce api run {out}")
    return 0


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command is None or args.command == "help":
            print(DESCRIPTION)
            return 0
        if args.command == "init":
            return cmd_init(args)
        if args.command == "list":
            return cmd_list(args)
        if args.command == "report":
            return cmd_report(args)
        if args.command == "history":
            return cmd_history(args)
        if args.command == "import":
            return cmd_import(args)
        if args.command == "notify":
            return cmd_notify(args)
        if args.command == "run":
            return _execute(args, {"api", "web"})
        if args.command == "mobile":
            raise QAForceError("Mobile tests are planned for version 2.", "For now use `qaforce api run` or `qaforce web run`.")
        if args.command in ("api", "web"):
            if args.action is None:
                raise QAForceError(f"`qaforce {args.command}` needs an action.",
                                   f"Type `qaforce {args.command} run`" + (" or `qaforce api import <file>`." if args.command == "api" else "."))
            if args.action == "import":
                return cmd_import(args)
            return _execute(args, {args.command})
    except QAForceError as exc:
        sys.stderr.write(f"Error: {exc.message}\n")
        if exc.hint:
            sys.stderr.write(f"What to do: {exc.hint}\n")
        return 2
    except KeyboardInterrupt:
        sys.stderr.write("Stopped.\n")
        return 130
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
