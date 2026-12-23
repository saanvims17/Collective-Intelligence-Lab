"""Offline task-level Answer EM/F1 tests aligned with the official MuSiQue metric."""

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from benchmark.musique import MuSiQueEvaluationRecord  # noqa: E402
from benchmark.musique_scoring import (  # noqa: E402
    normalize_musique_answer,
    score_musique_answer,
    score_musique_answers,
)


def record(answer="The University of California", aliases=("UC Berkeley",), answerable=True):
    return MuSiQueEvaluationRecord(
        task_id="task_1",
        gold_answer=answer,
        answer_aliases=aliases,
        answerable=answerable,
        supporting_paragraph_ids=("P0",),
        supporting_paragraph_indices=(0,),
    )


def test_exact_match_uses_official_lowercase_punctuation_article_normalization():
    scored = score_musique_answer("THE, university of California!", record())
    assert scored.exact_match == 1
    assert scored.answer_f1 == pytest.approx(1.0)
    assert scored.matched_gold_alias == "The University of California"


def test_exact_match_accepts_any_gold_alias():
    scored = score_musique_answer("uc berkeley", record())
    assert scored.exact_match == 1
    assert scored.answer_f1 == pytest.approx(1.0)
    assert scored.matched_gold_alias == "UC Berkeley"


def test_partial_answer_is_not_primary_correct_even_when_f1_is_positive():
    scored = score_musique_answer("University of California", record())
    assert scored.exact_match == 0
    assert 0.0 < scored.answer_f1 < 1.0
    assert scored.matched_gold_alias is None


def test_wrong_answer_scores_zero_for_em_and_f1():
    scored = score_musique_answer("Oxford", record())
    assert scored.exact_match == 0
    assert scored.answer_f1 == 0.0


def test_empty_answer_is_incorrect_for_answerable_task():
    scored = score_musique_answer("", record())
    assert scored.exact_match == 0
    assert scored.answer_f1 == 0.0


def test_normalization_matches_official_article_punctuation_and_whitespace_rules():
    assert normalize_musique_answer("  The,  CAT! ") == "cat"
    # The official evaluator removes ASCII punctuation, not all Unicode symbols.
    assert normalize_musique_answer("Café—Bar") == "café—bar"


def test_answerable_only_scoring_rejects_unanswerable_record():
    with pytest.raises(ValueError, match="only for answerable"):
        score_musique_answer("", record(answer="", aliases=(), answerable=False))


def test_scoring_rejects_non_string_prediction():
    with pytest.raises(TypeError, match="string"):
        score_musique_answer(None, record())


def test_batch_scoring_preserves_order_and_checks_task_identity():
    second = MuSiQueEvaluationRecord(
        task_id="task_2",
        gold_answer="Mysuru",
        answer_aliases=("Mysore",),
        answerable=True,
        supporting_paragraph_ids=("P1",),
        supporting_paragraph_indices=(1,),
    )
    scores = score_musique_answers(
        [("task_1", "UC Berkeley"), ("task_2", "Mysore")],
        [record(), second],
    )
    assert [score.task_id for score in scores] == ["task_1", "task_2"]
    assert [score.exact_match for score in scores] == [1, 1]


def test_batch_scoring_rejects_misaligned_task_ids():
    with pytest.raises(ValueError, match="IDs/order"):
        score_musique_answers([("task_2", "UC Berkeley")], [record()])


def test_batch_scoring_rejects_count_mismatch():
    with pytest.raises(ValueError, match="counts must match"):
        score_musique_answers([], [record()])
