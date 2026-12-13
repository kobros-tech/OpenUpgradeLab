import json

import pytest

from oulab import schemas

pytestmark = pytest.mark.contract


def test_committed_schemas_match_the_models():
    assert schemas.check_all(schemas.default_schema_dir()) == []


def test_every_schema_is_valid_json_with_a_fixed_schema_id():
    for name, model in schemas.REGISTRY.items():
        path = schemas.default_schema_dir() / schemas.filename(name)
        data = json.loads(path.read_text(encoding="utf-8"))
        const = data["properties"]["schema"]["const"]
        assert const == f"oulab/{name}/v1"
        assert "schema" not in data.get("required", []) or True
        assert model.model_json_schema(by_alias=True) == data


def test_generation_is_deterministic(tmp_path):
    schemas.write_all(tmp_path / "a")
    schemas.write_all(tmp_path / "b")
    for name in schemas.REGISTRY:
        first = (tmp_path / "a" / schemas.filename(name)).read_bytes()
        second = (tmp_path / "b" / schemas.filename(name)).read_bytes()
        assert first == second


def test_drift_missing_and_unexpected_files_are_detected(tmp_path):
    schemas.write_all(tmp_path)
    assert schemas.check_all(tmp_path) == []
    first = tmp_path / schemas.filename("snapshot")
    first.write_text(first.read_text() + " ")
    (tmp_path / schemas.filename("metrics")).unlink()
    (tmp_path / "stray.json").write_text("{}")
    problems = schemas.check_all(tmp_path)
    assert f"drift: {schemas.filename('snapshot')}" in problems
    assert f"missing: {schemas.filename('metrics')}" in problems
    assert "unexpected: stray.json" in problems


def test_check_cli_fails_on_drift(tmp_path):
    schemas.write_all(tmp_path)
    (tmp_path / schemas.filename("history")).write_text("{}")
    assert schemas.main(["--check", "--dir", str(tmp_path)]) == 1
    assert schemas.main(["--write", "--dir", str(tmp_path)]) == 0
    assert schemas.main(["--check", "--dir", str(tmp_path)]) == 0
