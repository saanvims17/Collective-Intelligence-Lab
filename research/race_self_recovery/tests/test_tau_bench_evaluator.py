import sys
from enum import Enum
from types import ModuleType, SimpleNamespace

import pytest

from race_recovery.tau_bench_evaluator import (
    UnsupportedEvaluationProtocol,
    evaluate_tau2_simulation_deterministic,
    validate_deterministic_tau2_task,
)


class Basis(str, Enum):
    DB = "DB"
    COMMUNICATE = "COMMUNICATE"
    NL_ASSERTION = "NL_ASSERTION"


def _task(*basis):
    return SimpleNamespace(
        evaluation_criteria=SimpleNamespace(reward_basis=list(basis))
    )


def _install_evaluator_stubs(monkeypatch, evaluator):
    tau2 = ModuleType("tau2")
    tau2.__path__ = []
    data_model = ModuleType("tau2.data_model")
    data_model.__path__ = []
    semantic = ModuleType("tau2.data_model.semantic_communication")

    class CommunicateScorer(str, Enum):
        SEMANTIC = "semantic"
        SUBSTRING = "substring"

    class CommunicateScoring:
        def __init__(self, *, scorer, judge):
            self.scorer = scorer
            self.judge = judge

    semantic.CommunicateScorer = CommunicateScorer
    semantic.CommunicateScoring = CommunicateScoring

    evaluator_package = ModuleType("tau2.evaluator")
    evaluator_package.__path__ = []
    evaluator_module = ModuleType("tau2.evaluator.evaluator")

    class EvaluationType(str, Enum):
        ALL = "all"

    evaluator_module.EvaluationType = EvaluationType
    evaluator_module.evaluate_simulation = evaluator

    orchestrator = ModuleType("tau2.orchestrator")
    orchestrator.__path__ = []
    modes = ModuleType("tau2.orchestrator.modes")

    class CommunicationMode(str, Enum):
        HALF_DUPLEX = "half_duplex"

    modes.CommunicationMode = CommunicationMode

    for name, module in {
        "tau2": tau2,
        "tau2.data_model": data_model,
        "tau2.data_model.semantic_communication": semantic,
        "tau2.evaluator": evaluator_package,
        "tau2.evaluator.evaluator": evaluator_module,
        "tau2.orchestrator": orchestrator,
        "tau2.orchestrator.modes": modes,
    }.items():
        monkeypatch.setitem(sys.modules, name, module)

    return CommunicateScorer, EvaluationType, CommunicationMode


def test_deterministic_evaluator_rejects_nl_judge_before_import():
    with pytest.raises(UnsupportedEvaluationProtocol, match="NL_ASSERTION"):
        validate_deterministic_tau2_task(
            _task(Basis.DB, Basis.NL_ASSERTION)
        )


def test_deterministic_evaluator_uses_substring_and_native_reward_basis(monkeypatch):
    captured = {}

    def fake_evaluate_simulation(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(
            reward=1.0,
            reward_basis=[Basis.DB, Basis.COMMUNICATE],
            db_check=object(),
            env_assertions=[],
            action_checks=[],
            communicate_checks=[],
            nl_assertions=None,
        )

    scorer, evaluation_type, communication_mode = _install_evaluator_stubs(
        monkeypatch, fake_evaluate_simulation
    )

    class FakeJournal:
        def __init__(self):
            self.records = []

        def append(self, event_type, payload):
            self.records.append((event_type, payload))

    simulation = SimpleNamespace(messages=[object()], ticks=None)
    task = _task(Basis.DB, Basis.COMMUNICATE)
    journal = FakeJournal()

    result = evaluate_tau2_simulation_deterministic(
        simulation=simulation,
        evaluator_task=task,
        domain="airline",
        solo_mode=False,
        env_kwargs={"fixture": "isolated"},
        journal=journal,
    )

    assert result.reward == 1.0
    assert captured["simulation"] is simulation
    assert captured["task"] is task
    assert captured["domain"] == "airline"
    assert captured["evaluation_type"] == evaluation_type.ALL
    assert captured["mode"] == communication_mode.HALF_DUPLEX
    assert captured["communicate_scoring"].scorer == scorer.SUBSTRING
    assert captured["communicate_scoring"].judge is None
    assert captured["env_kwargs"] == {"fixture": "isolated"}
    assert [event for event, _ in journal.records] == [
        "benchmark_evaluation_started",
        "benchmark_evaluation_completed",
    ]
    assert journal.records[-1][1]["reward"] == 1.0


def test_deterministic_evaluator_rejects_full_duplex(monkeypatch):
    _install_evaluator_stubs(monkeypatch, lambda **kwargs: None)
    simulation = SimpleNamespace(messages=[], ticks=[object()])

    with pytest.raises(UnsupportedEvaluationProtocol, match="half-duplex"):
        evaluate_tau2_simulation_deterministic(
            simulation=simulation,
            evaluator_task=_task(Basis.DB),
            domain="airline",
        )


def test_deterministic_evaluator_rejects_missing_message_trajectory(monkeypatch):
    _install_evaluator_stubs(monkeypatch, lambda **kwargs: None)
    simulation = SimpleNamespace(messages=None, ticks=None)

    with pytest.raises(ValueError, match="no half-duplex"):
        evaluate_tau2_simulation_deterministic(
            simulation=simulation,
            evaluator_task=_task(Basis.DB),
            domain="airline",
        )


def test_deterministic_evaluator_records_failure_without_hiding_exception(monkeypatch):
    def fail(**kwargs):
        raise RuntimeError("environment replay failed")

    _install_evaluator_stubs(monkeypatch, fail)

    class FakeJournal:
        def __init__(self):
            self.records = []

        def append(self, event_type, payload):
            self.records.append((event_type, payload))

    journal = FakeJournal()
    with pytest.raises(RuntimeError, match="environment replay failed"):
        evaluate_tau2_simulation_deterministic(
            simulation=SimpleNamespace(messages=[], ticks=None),
            evaluator_task=_task(Basis.DB),
            domain="airline",
            journal=journal,
        )

    assert [event for event, _ in journal.records] == [
        "benchmark_evaluation_started",
        "benchmark_evaluation_failed",
    ]
    assert journal.records[-1][1]["error_type"] == "RuntimeError"
