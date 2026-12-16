from pathlib import Path

import pytest
import yaml

from qaforce.cli import main
from qaforce.errors import QAForceError
from qaforce.importers import convert_file, detect_format, dump_suite
from qaforce.loader import parse_file, load_test_file

S = Path(__file__).parent / "samples"


@pytest.mark.parametrize("name,fmt", [
    ("postman.json", "postman"), ("openapi3.yaml", "openapi"), ("swagger2.json", "openapi"),
    ("insomnia_v4.json", "insomnia"), ("insomnia_v5.yaml", "insomnia")])
def test_detects_format(name, fmt):
    assert detect_format(parse_file(S / name)) == fmt


def test_postman():
    fmt, suite, notes = convert_file(S / "postman.json")
    names = [t["name"] for t in suite["tests"]]
    assert names == ["Users / List users", "Users / Create user", "Upload"]
    first, second = suite["tests"][0]["request"], suite["tests"][1]["request"]
    assert first["url"] == "{{baseUrl}}/users" and first["query"] == {"page": "2"}
    assert second["body"] == {"name": "ana"} and second["headers"]["Authorization"] == "Bearer {{token}}"
    assert suite["variables"] == {"baseUrl": "https://api.shop.test"}
    assert any("test scripts" in n for n in notes) and any("form-data" in n for n in notes)


def test_openapi3():
    _, suite, _ = convert_file(S / "openapi3.yaml")
    assert suite["base_url"] == "https://pets.test/v1"
    get, post = suite["tests"]
    assert get["request"]["path"] == "/pets/7"
    assert get["expect"]["status"] == 200 and get["expect"]["json_schema"]["required"] == ["id", "name"]
    assert get["expect"]["json_schema"]["properties"]["tag"]["type"] == ["string", "null"]
    assert post["request"]["body"] == {"id": 1, "name": "rex", "tag": "string"}
    assert post["expect"]["status"] == 201


def test_swagger2():
    _, suite, _ = convert_file(S / "swagger2.json")
    assert suite["base_url"] == "https://old.test/api"
    assert suite["tests"][0]["request"]["query"] == {"limit": 1}
    assert suite["tests"][0]["expect"]["json_schema"]["type"] == "array"


def test_insomnia_v4():
    _, suite, _ = convert_file(S / "insomnia_v4.json")
    first, second = suite["tests"]
    assert first["name"] == "Invoices / List invoices"
    assert first["request"]["url"] == "{{base_url}}/invoices"
    assert first["request"]["headers"] == {"X-Trace": "1", "Authorization": "Bearer {{token}}"}
    assert second["request"]["body"] == {"amount": 10}
    assert suite["variables"]["base_url"] == "https://bill.test"


def test_insomnia_v5():
    _, suite, _ = convert_file(S / "insomnia_v5.yaml")
    assert suite["tests"][0]["name"] == "Notes folder / List notes"
    assert suite["variables"] == {"base_url": "https://notes.test"}


def test_wrong_format_is_explained():
    with pytest.raises(QAForceError) as exc:
        convert_file(S / "postman.json", "openapi")
    assert "--format postman" in exc.value.hint


def test_output_is_a_valid_test_file(tmp_path):
    for name in ("postman.json", "openapi3.yaml", "swagger2.json", "insomnia_v4.json", "insomnia_v5.yaml"):
        _, suite, _ = convert_file(S / name)
        out = tmp_path / (name + ".yaml")
        out.write_text(dump_suite(suite))
        loaded = load_test_file(out)
        assert loaded["type"] == "api" and loaded["tests"]


def test_cli_import_and_overwrite_guard(tmp_path, capsys):
    out = tmp_path / "x.yaml"
    assert main(["api", "import", str(S / "postman.json"), "--out", str(out)]) == 0
    assert "Detected postman" in capsys.readouterr().out
    assert main(["import", str(S / "postman.json"), "--out", str(out)]) == 2
    assert "--force" in capsys.readouterr().err
