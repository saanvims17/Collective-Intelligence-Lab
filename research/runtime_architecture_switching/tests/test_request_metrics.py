import pytest

from agent.request_metrics import RequestMetrics


def make_metrics():
    return RequestMetrics(
        preflight_latency_ms=120.5,
        generation_latency_ms=850.5,
        counted_input_tokens=1500,
        generation_input_tokens=1500,
        output_tokens=120,
    )


def test_request_metrics_calculates_total_latency():
    assert make_metrics().total_request_latency_ms == 971.0


def test_request_metrics_is_immutable():
    metrics = make_metrics()
    with pytest.raises(AttributeError):
        metrics.preflight_latency_ms = 200


@pytest.mark.parametrize("value", [-1, float("inf"), float("nan"), True])
def test_request_metrics_rejects_invalid_latency(value):
    with pytest.raises(ValueError):
        RequestMetrics(value, 100, 100, 100, 20)


@pytest.mark.parametrize("value", [-1, True, 1.5, "100"])
def test_request_metrics_rejects_invalid_token_counts(value):
    with pytest.raises(ValueError):
        RequestMetrics(100, 200, value, 100, 20)


def test_request_metrics_allows_zero_latency_and_tokens():
    metrics = RequestMetrics(0, 0, 0, 0, 0)
    assert metrics.total_request_latency_ms == 0


def test_request_metrics_records_optional_reasoning_tokens():
    metrics = RequestMetrics(10, 20, 30, 30, 12, reasoning_tokens=7)
    assert metrics.reasoning_tokens == 7


@pytest.mark.parametrize("value", [-1, True, 1.5, "7"])
def test_request_metrics_rejects_invalid_reasoning_token_count(value):
    with pytest.raises(ValueError):
        RequestMetrics(10, 20, 30, 30, 12, reasoning_tokens=value)
