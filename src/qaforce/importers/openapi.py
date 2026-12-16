"""OpenAPI 3.x and Swagger 2.0 -> one basic test per endpoint."""
import copy

HTTP_METHODS = ("get", "post", "put", "patch", "delete", "head", "options")
MAX_REF_DEPTH = 6


def _resolve(node, root, depth=0, seen=()):
    """Resolve local $ref pointers. `depth` counts followed refs, so deep but
    non-recursive schemas work and circular ones stop. Remote refs are left alone."""
    if depth > MAX_REF_DEPTH:
        return {}
    if isinstance(node, dict):
        ref = node.get("$ref")
        if isinstance(ref, str) and ref.startswith("#/"):
            if ref in seen:
                return {}
            target = root
            for part in ref[2:].split("/"):
                target = target.get(part.replace("~1", "/").replace("~0", "~"), {}) if isinstance(target, dict) else {}
            return _resolve(copy.deepcopy(target), root, depth + 1, seen + (ref,))
        return {k: _resolve(v, root, depth, seen) for k, v in node.items()}
    if isinstance(node, list):
        return [_resolve(v, root, depth, seen) for v in node]
    return node


def _example(schema):
    """Build a small example value from a JSON schema."""
    if not isinstance(schema, dict):
        return None
    if "example" in schema:
        return schema["example"]
    if "default" in schema:
        return schema["default"]
    if schema.get("enum"):
        return schema["enum"][0]
    for key in ("allOf",):
        if key in schema:
            merged = {}
            for part in schema[key]:
                value = _example(part)
                if isinstance(value, dict):
                    merged.update(value)
            return merged
    for key in ("oneOf", "anyOf"):
        if schema.get(key):
            return _example(schema[key][0])
    kind = schema.get("type") or ("object" if "properties" in schema else None)
    if kind == "object":
        return {name: _example(sub) for name, sub in (schema.get("properties") or {}).items()}
    if kind == "array":
        return [_example(schema.get("items", {}))]
    if kind == "integer":
        return schema.get("minimum", 1)
    if kind == "number":
        return schema.get("minimum", 1.5)
    if kind == "boolean":
        return True
    if kind == "string":
        return {"date-time": "2026-01-01T00:00:00Z", "date": "2026-01-01", "email": "user@example.com",
                "uuid": "123e4567-e89b-12d3-a456-426614174000"}.get(schema.get("format"), "string")
    return None


def _base_url(data):
    if "openapi" in data:
        servers = data.get("servers") or []
        url = servers[0].get("url", "") if servers else ""
        for name, spec in ((servers[0].get("variables") or {}).items() if servers else []):
            url = url.replace("{" + name + "}", str(spec.get("default", "")))
        return url or "{{base_url}}"
    host = data.get("host")
    if not host:
        return "{{base_url}}"
    scheme = (data.get("schemes") or ["https"])[0]
    return f"{scheme}://{host}{data.get('basePath', '')}"


def _param_value(param):
    schema = param.get("schema", param)
    value = _example({**schema, **({"example": param["example"]} if "example" in param else {})})
    return "1" if value is None else value


def _response_schema(responses, is_v3, status_code):
    response = responses.get(status_code) or {}
    if is_v3:
        content = response.get("content") or {}
        media = content.get("application/json") or next(
            (v for k, v in content.items() if "json" in k), None)
        return (media or {}).get("schema")
    return response.get("schema")


def _clean_schema(schema):
    """Drop OpenAPI-only keywords that a JSON Schema validator does not know."""
    if isinstance(schema, dict):
        out = {}
        for key, value in schema.items():
            if key in ("example", "xml", "externalDocs", "discriminator", "readOnly", "writeOnly", "deprecated"):
                continue
            if key == "nullable":
                continue
            out[key] = _clean_schema(value)
        if schema.get("nullable") and isinstance(out.get("type"), str):
            out["type"] = [out["type"], "null"]
        return out
    if isinstance(schema, list):
        return [_clean_schema(v) for v in schema]
    return schema


def convert(data):
    notes = []
    is_v3 = "openapi" in data
    tests = []
    for path, path_item in (data.get("paths") or {}).items():
        shared = path_item.get("parameters", [])
        for method in HTTP_METHODS:
            op = path_item.get(method)
            if not isinstance(op, dict):
                continue
            op = _resolve(op, data)
            params = [_resolve(p, data) for p in shared] + op.get("parameters", [])
            url_path, query, headers = path, {}, {}
            for p in params:
                value = _param_value(p)
                if p.get("in") == "path":
                    url_path = url_path.replace("{" + p["name"] + "}", str(value))
                elif p.get("in") == "query" and (p.get("required") or "example" in p):
                    query[p["name"]] = value
                elif p.get("in") == "header" and p.get("required"):
                    headers[p["name"]] = str(value)
            request = {"method": method.upper(), "path": url_path}
            if query:
                request["query"] = query
            if is_v3:
                body = ((op.get("requestBody") or {}).get("content") or {})
                media = body.get("application/json")
                if media:
                    request["body"] = media.get("example", _example(media.get("schema", {})))
                elif body:
                    notes.append(f"{method.upper()} {path}: body type {', '.join(body)} is not converted.")
            else:
                for p in params:
                    if p.get("in") == "body":
                        request["body"] = _example(p.get("schema", {}))
            if headers:
                request["headers"] = headers
            responses = op.get("responses") or {}
            ok = sorted(c for c in responses if str(c).isdigit() and str(c).startswith("2"))
            expect = {"status": int(ok[0]) if ok else "2xx"}
            schema = _response_schema(responses, is_v3, ok[0]) if ok else None
            if schema:
                expect["json_schema"] = _clean_schema(schema)
            if any(s for s in (op.get("security") or data.get("security") or [])):
                notes.append(f"{method.upper()} {path}: needs authentication. Add an Authorization header or variable.")
            name = op.get("summary") or op.get("operationId") or f"{method.upper()} {path}"
            tests.append({"name": f"{method.upper()} {path} - {name}" if name != f"{method.upper()} {path}" else name,
                          "request": request, "expect": expect})
    base = _base_url(data)
    variables = {"base_url": ""} if base == "{{base_url}}" else {}
    if variables:
        notes.append("The spec has no server address. Fill `variables.base_url` in the generated file.")
    return {"name": (data.get("info") or {}).get("title", "OpenAPI import"),
            "base_url": base, "variables": variables, "tests": tests}, notes
