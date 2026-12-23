"""Offline tests for pinned Qwen chat-template prompt estimation."""
from hashlib import sha256
import json

import pytest

from agent.ollama_prompt_estimator import (
    OllamaPromptEstimator,
    PromptEstimatorError,
    TOKENIZER_BLOB,
    TOKENIZER_CONFIG_BLOB,
    TOKENIZER_SHA256,
    TOKENIZER_CONFIG_SHA256,
    _select_chat_template,
    _verified_blob,
)


class FakeEncoding:
    def __init__(self, ids):
        self.ids = ids


class FakeTokenizer:
    def encode(self, text, add_special_tokens=False):
        assert add_special_tokens is False
        return FakeEncoding(text.split())


def test_estimator_renders_messages_and_generation_prompt():
    template = (
        "{% for message in messages %}"
        "<|im_start|>{{ message['role'] }}\\n{{ message['content'] }}<|im_end|>\\n"
        "{% endfor %}"
        "{% if add_generation_prompt %}<|im_start|>assistant\\n{% endif %}"
        "{% if not enable_thinking %}<think>\\n\\n</think>\\n\\n{% endif %}"
    )
    estimator = OllamaPromptEstimator(
        tokenizer=FakeTokenizer(),
        chat_template=template,
        enable_thinking=False,
    )
    messages = [
        {"role": "system", "content": "Follow the task."},
        {"role": "user", "content": "Answer from evidence."},
    ]

    rendered = estimator.render(messages)
    estimate = estimator.estimate(messages)

    assert "<|im_start|>system" in rendered
    assert "<|im_start|>user" in rendered
    assert rendered.endswith("<|im_start|>assistant\\n<think>\\n\\n</think>\\n\\n")
    assert estimate.token_count == len(rendered.split())
    assert estimate.rendered_characters == len(rendered)


def test_estimator_rejects_empty_or_malformed_messages():
    estimator = OllamaPromptEstimator(
        tokenizer=FakeTokenizer(),
        chat_template="{{ messages }}",
    )
    with pytest.raises(ValueError, match="non-empty"):
        estimator.estimate([])
    with pytest.raises(ValueError, match="role and content"):
        estimator.estimate([{"role": "user", "content": 42}])


def test_chat_template_selector_accepts_string_and_named_default():
    assert _select_chat_template("{{ messages }}") == "{{ messages }}"
    assert _select_chat_template([
        {"name": "other", "template": "other"},
        {"name": "default", "template": "default"},
    ]) == "default"


def test_chat_template_selector_rejects_missing_template():
    with pytest.raises(PromptEstimatorError, match="chat_template"):
        _select_chat_template(None)


def test_verified_blob_checks_hash(tmp_path):
    content = b"tokenizer fixture"
    filename = "sha256-" + sha256(content).hexdigest()
    (tmp_path / filename).write_bytes(content)
    assert _verified_blob(tmp_path, filename, sha256(content).hexdigest()).read_bytes() == content


def test_verified_blob_rejects_hash_mismatch(tmp_path):
    (tmp_path / TOKENIZER_BLOB).write_bytes(b"wrong")
    with pytest.raises(PromptEstimatorError, match="SHA-256 mismatch"):
        _verified_blob(tmp_path, TOKENIZER_BLOB, TOKENIZER_SHA256)


def test_verified_blob_rejects_missing_file(tmp_path):
    with pytest.raises(PromptEstimatorError, match="missing"):
        _verified_blob(tmp_path, TOKENIZER_CONFIG_BLOB, TOKENIZER_CONFIG_SHA256)
