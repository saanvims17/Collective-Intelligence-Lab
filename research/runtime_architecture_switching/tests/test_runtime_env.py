from runtime_env import load_project_env


def test_load_project_env_reads_values_from_file(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("TEST_RUNTIME_VALUE=dummy_value\n")

    monkeypatch.delenv("TEST_RUNTIME_VALUE", raising=False)

    assert load_project_env(env_file) is True
    assert __import__("os").environ["TEST_RUNTIME_VALUE"] == "dummy_value"


def test_load_project_env_does_not_override_existing_values(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("TEST_RUNTIME_VALUE=file_value\n")

    monkeypatch.setenv("TEST_RUNTIME_VALUE", "existing_value")

    assert load_project_env(env_file) is True
    assert __import__("os").environ["TEST_RUNTIME_VALUE"] == "existing_value"


def test_load_project_env_returns_false_for_missing_file(tmp_path):
    missing_file = tmp_path / "missing.env"

    assert load_project_env(missing_file) is False
