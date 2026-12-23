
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


def test_request_metrics_calculates_total_latency_with_legacy_fallback():
    metrics = make_metrics()

    assert metrics.generation_http_latency_ms is None
    assert metrics.total_request_latency_ms == 971.0


def test_request_metrics_uses_http_latency_for_total_request_latency():
    metrics = RequestMetrics(
        preflight_latency_ms=120.0,
        generation_latency_ms=250.0,
        counted_input_tokens=1500,
        generation_input_tokens=1500,
        output_tokens=120,
        generation_http_latency_ms=900.0,
    )

    assert metrics.generation_latency_ms == 250.0
    assert metrics.generation_http_latency_ms == 900.0
    assert metrics.total_request_latency_ms == 1020.0


def test_request_metrics_preserves_evaluation_and_http_latencies_separately():
    metrics = RequestMetrics(
        preflight_latency_ms=10.0,
        generation_latency_ms=2459.97,
        counted_input_tokens=263,
        generation_input_tokens=263,
        output_tokens=50,
        generation_http_latency_ms=9386.88,
    )

    assert metrics.generation_latency_ms == pytest.approx(2459.97)
    assert metrics.generation_http_latency_ms == pytest.approx(9386.88)
    assert metrics.total_request_latency_ms == pytest.approx(9396.88)


def test_request_metrics_is_immutable():
    metrics = make_metrics()

    with pytest.raises(AttributeError):
        metrics.preflight_latency_ms = 200


@pytest.mark.parametrize("value", [-1, float("inf"), float("nan"), True])
def test_request_metrics_rejects_invalid_latency(value):
    with pytest.raises(ValueError):
        RequestMetrics(value, 100, 100, 100, 20)


@pytest.mark.parametrize("value", [-1, float("inf"), float("nan"), True, "100"])
def test_request_metrics_rejects_invalid_http_latency(value):
    with pytest.raises(ValueError):
        RequestMetrics(
            preflight_latency_ms=100,
            generation_latency_ms=200,
            counted_input_tokens=100,
            generation_input_tokens=100,
            output_tokens=20,
            generation_http_latency_ms=value,
        )


@pytest.mark.parametrize("value", [-1, True, 1.5, "100"])
def test_request_metrics_rejects_invalid_token_counts(value):
    with pytest.raises(ValueError):
        RequestMetrics(100, 200, value, 100, 20)


def test_request_metrics_allows_zero_latency_and_tokens():
    metrics = RequestMetrics(0, 0, 0, 0, 0, generation_http_latency_ms=0)

    assert metrics.total_request_latency_ms == 0
