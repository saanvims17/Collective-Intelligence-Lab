from race_recovery.metrics import detection_metrics, recovery_summary


def test_detection_metrics():
    result = detection_metrics({"a", "b"}, {"b", "c"})
    assert result["tp"] == 1 and result["fp"] == 1 and result["fn"] == 1
    assert result["precision"] == 0.5 and result["recall"] == 0.5 and result["f1"] == 0.5


def test_recovery_summary_reports_denominators():
    result = recovery_summary([
        {"attempted": True, "success": True, "induced_harm": False},
        {"attempted": True, "success": False, "induced_harm": True},
        {"attempted": False, "success": False, "induced_harm": False},
    ])
    assert result["runs"] == 3 and result["attempted"] == 2
    assert result["recovery_success_rate"] == 0.5 and result["recovery_harm_rate"] == 0.5
