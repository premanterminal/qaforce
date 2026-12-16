"""Postman Collection v2.0/v2.1."""
import json

from qaforce.importers import to_template_vars


def _url(url):
    if isinstance(url, str):
        return url
    if isinstance(url, dict):
        if url.get("raw"):
            return url["raw"].split("?")[0]
        host = ".".join(url.get("host", [])) if isinstance(url.get("host"), list) else url.get("host", "")
        path = "/".join(url.get("path", [])) if isinstance(url.get("path"), list) else url.get("path", "")
        proto = url.get("protocol")
        return f"{proto + '://' if proto else ''}{host}/{path}"
    return ""


def _query(url):
    if isinstance(url, dict) and url.get("query"):
        return {q["key"]: to_template_vars(q.get("value", "")) for q in url["query"] if not q.get("disabled") and q.get("key")}
    if isinstance(url, str) and "?" in url:
        from urllib.parse import parse_qsl
        return dict(parse_qsl(url.split("?", 1)[1]))
    return {}


def _walk(items, prefix, out, notes):
    for item in items:
        name = f"{prefix}{item.get('name', 'Unnamed')}"
        if "item" in item:
            _walk(item["item"], name + " / ", out, notes)
            continue
        req = item.get("request")
        if not isinstance(req, dict):
            continue
        url = req.get("url", "")
        request = {"method": req.get("method", "GET"), "url": to_template_vars(_url(url).split("?")[0])}
        query = _query(url)
        if query:
            request["query"] = query
            if isinstance(url, str):
                request["url"] = to_template_vars(url.split("?")[0])
        headers = {h["key"]: to_template_vars(h.get("value", "")) for h in req.get("header", [])
                   if not h.get("disabled") and h.get("key")}
        auth = req.get("auth") or {}
        if auth.get("type") == "bearer":
            token = next((x.get("value") for x in auth.get("bearer", []) if x.get("key") == "token"), "")
            headers.setdefault("Authorization", "Bearer " + to_template_vars(token))
        body = req.get("body") or {}
        mode = body.get("mode")
        if mode == "raw":
            raw = to_template_vars(body.get("raw", ""))
            try:
                request["body"] = json.loads(raw)
            except ValueError:
                request["body"] = raw
        elif mode == "urlencoded":
            request["form"] = {f["key"]: to_template_vars(f.get("value", "")) for f in body.get("urlencoded", []) if not f.get("disabled")}
        elif mode == "formdata":
            notes.append(f"'{name}': multipart form-data bodies are not converted; add the body by hand.")
        if headers:
            request["headers"] = headers
        if any(e.get("listen") == "test" for e in item.get("event", [])):
            notes.append(f"'{name}': Postman test scripts are not converted. Only a 2xx status check was added.")
        out.append({"name": name, "request": request, "expect": {"status": "2xx"}})


def convert(data):
    notes, tests = [], []
    _walk(data.get("item", []), "", tests, notes)
    variables = {v["key"]: v.get("value", "") for v in data.get("variable", []) if v.get("key")}
    return {"name": data.get("info", {}).get("name", "Postman collection"), "variables": variables, "tests": tests}, notes
