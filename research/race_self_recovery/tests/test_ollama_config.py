import pytest
from race_recovery.ollama import LocalQwenClient


def config(**updates):
    value = {"base_url":"http://127.0.0.1:11434","model":"qwen3.5:9b","expected_model_digest":"d63f830f28d515fefea546f213fca7a75e9dd5176ef51a6deabc952d1c99a911"}
    value.update(updates)
    return value


def test_client_rejects_remote_endpoint():
    with pytest.raises(ValueError, match="loopback"):
        LocalQwenClient(config(base_url="https://example.com"))


def test_client_rejects_non_qwen_model():
    with pytest.raises(ValueError, match="qwen3.5:9b"):
        LocalQwenClient(config(model="gpt-4"))
