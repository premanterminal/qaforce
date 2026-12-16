"""Insomnia export v4 (JSON) and v5 (YAML collection)."""
import json

from qaforce.importers import to_template_vars


def _request(src, name, notes):
    request = {"method": src.get("method", "GET"), "url": to_template_vars(src.get("url", ""))}
    params = {p["name"]: to_template_vars(p.get("value", "")) for p in (src.get("parameters") or [])
              if not p.get("disabled") and p.get("name")}
    if params:
        request["query"] = params
    headers = {h["name"]: to_template_vars(h.get("value", "")) for h in (src.get("headers") or [])
               if not h.get("disabled") and h.get("name")}
    auth = src.get("authentication") or {}
    if auth.get("type") == "bearer" and not auth.get("disabled"):
        headers.setdefault("Authorization", "Bearer " + to_template_vars(auth.get("token", "")))
    elif auth.get("type") == "basic" and not auth.get("disabled"):
        notes.append(f"'{name}': basic auth is not converted; add an Authorization header by hand.")
    body = src.get("body") or {}
    mime, text = body.get("mimeType", ""), body.get("text")
    if text and "json" in mime:
        text = to_template_vars(text)
        try:
            request["body"] = json.loads(text)
        except ValueError:
            request["body"] = text
    elif text:
        request["body"] = to_template_vars(text)
    elif body.get("params") and "urlencoded" in mime:
        request["form"] = {p["name"]: to_template_vars(p.get("value", "")) for p in body["params"] if not p.get("disabled")}
    elif body.get("params"):
        notes.append(f"'{name}': multipart bodies are not converted; add the body by hand.")
    if headers:
        request["headers"] = headers
    return request


def _convert_v4(data, notes):
    resources = data.get("resources", [])
    groups = {r["_id"]: r for r in resources if r.get("_type") == "request_group"}

    def folder_path(res):
        parts, parent = [], res.get("parentId")
        while parent in groups:
            parts.append(groups[parent].get("name", ""))
            parent = groups[parent].get("parentId")
        return " / ".join(reversed(parts))

    tests = []
    for res in resources:
        if res.get("_type") != "request":
            continue
        prefix = folder_path(res)
        name = f"{prefix + ' / ' if prefix else ''}{res.get('name', 'Request')}"
        tests.append({"name": name, "request": _request(res, name, notes), "expect": {"status": "2xx"}})
    variables = {}
    for res in resources:
        if res.get("_type") == "environment" and isinstance(res.get("data"), dict):
            variables.update({k: v for k, v in res["data"].items() if isinstance(v, (str, int, float))})
            break
    name = next((r.get("name") for r in resources if r.get("_type") == "workspace"), "Insomnia collection")
    return name, variables, tests


def _convert_v5(data, notes):
    tests = []

    def walk(items, prefix):
        for item in items or []:
            name = f"{prefix}{item.get('name', 'Request')}"
            if "children" in item:
                walk(item["children"], name + " / ")
            elif "url" in item:
                tests.append({"name": name, "request": _request(item, name, notes), "expect": {"status": "2xx"}})

    walk(data.get("collection"), "")
    env = (data.get("environments") or {}).get("data") or {}
    variables = {k: v for k, v in env.items() if isinstance(v, (str, int, float))}
    return data.get("name", "Insomnia collection"), variables, tests


def convert(data):
    notes = []
    if str(data.get("type", "")).startswith("collection.insomnia"):
        name, variables, tests = _convert_v5(data, notes)
    else:
        name, variables, tests = _convert_v4(data, notes)
    return {"name": name, "variables": variables, "tests": tests}, notes
