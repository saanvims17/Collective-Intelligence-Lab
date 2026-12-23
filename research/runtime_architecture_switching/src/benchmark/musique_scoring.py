"""Task-level MuSiQue answer scoring aligned with the official evaluator.

Answer exact match is the primary binary correctness outcome. Answer F1 is
retained as a secondary continuous outcome. This module consumes evaluator-only
records and must never be called from an agent-facing execution path.
"""

from collections import Counter
from dataclasses import dataclass
import re
import string
from typing import Sequence


_ARTICLES = re.compile(r"\\b(a|an|the)\\b", re.UNICODE)
_PUNCTUATION = set(string.punctuation)


def normalize_musique_answer(answer: str) -> str:
    """Match StonyBrookNLP/musique metrics/answer.py normalize_answer()."""
    if not isinstance(answer, str):
        raise TypeError("Answer must be a string.")
    lowered = answer.lower()
    without_punctuation = "".join(
        character for character in lowered if character not in _PUNCTUATION
    )
    without_articles = _ARTICLES.sub(" ", without_punctuation)
    return " ".join(without_articles.split())


def _answer_tokens(answer: str) -> list[str]:
    normalized = normalize_musique_answer(answer)
    return normalized.split() if normalized else []


def _answer_f1(prediction: str, gold: str) -> float:
    predicted_tokens = _answer_tokens(prediction)
    gold_tokens = _answer_tokens(gold)
    if not predicted_tokens or not gold_tokens:
        return float(predicted_tokens == gold_tokens)

    overlap = sum((Counter(predicted_tokens) & Counter(gold_tokens)).values())
    if overlap == 0:
        return 0.0
    precision = overlap / len(predicted_tokens)
    recall = overlap / len(gold_tokens)
    return 2 * precision * recall / (precision + recall)


@dataclass(frozen=True)
class MuSiQueTaskAnswerScore:
    """Per-task answer metrics; exact_match is the primary binary outcome."""

    task_id: str
    exact_match: int
    answer_f1: float
    matched_gold_alias: str | None


def score_musique_answer(
    predicted_answer: str,
    evaluation_record: object,
) -> MuSiQueTaskAnswerScore:
    """Score one answer against the gold answer and aliases.

    The normalization and max-over-gold-aliases behavior mirror the official
    MuSiQue answer metric. MuSiQue-Ans is answerable-only; unanswerable records
    are rejected rather than silently assigned an answer-correctness score.
    """
    if not isinstance(predicted_answer, str):
        raise TypeError("predicted_answer must be a string.")

    task_id = getattr(evaluation_record, "task_id", None)
    gold_answer = getattr(evaluation_record, "gold_answer", None)
    aliases = getattr(evaluation_record, "answer_aliases", None)
    answerable = getattr(evaluation_record, "answerable", None)

    if not isinstance(task_id, str) or not task_id.strip():
        raise ValueError("Evaluation record must have a non-empty task_id.")
    if answerable is not True:
        raise ValueError(
            "Primary answer scoring is defined here only for answerable MuSiQue-Ans tasks."
        )
    if not isinstance(gold_answer, str):
        raise ValueError("Evaluation record gold_answer must be a string.")
    if not isinstance(aliases, (tuple, list)) or any(
        not isinstance(alias, str) for alias in aliases
    ):
        raise ValueError("Evaluation record answer_aliases must be strings.")

    gold_answers = [gold_answer, *aliases]
    if not gold_answers:
        raise ValueError("At least one gold answer is required.")

    normalized_prediction = normalize_musique_answer(predicted_answer)
    exact_matches = [
        gold for gold in gold_answers
        if normalized_prediction == normalize_musique_answer(gold)
    ]
    f1_scores = [_answer_f1(predicted_answer, gold) for gold in gold_answers]
    best_f1_index = max(range(len(f1_scores)), key=f1_scores.__getitem__)
    matched_gold = exact_matches[0] if exact_matches else None

    return MuSiQueTaskAnswerScore(
        task_id=task_id,
        exact_match=int(bool(exact_matches)),
        answer_f1=f1_scores[best_f1_index],
        matched_gold_alias=matched_gold,
    )


def score_musique_answers(
    predictions: Sequence[tuple[str, str]],
    evaluation_records: Sequence[object],
) -> list[MuSiQueTaskAnswerScore]:
    """Score ordered (task_id, predicted_answer) pairs against evaluator rows."""
    if len(predictions) != len(evaluation_records):
        raise ValueError("Prediction and evaluation-record counts must match.")

    scores = []
    for (prediction_task_id, answer), record in zip(predictions, evaluation_records):
        if prediction_task_id != getattr(record, "task_id", None):
            raise ValueError("Prediction and evaluation task IDs/order must match.")
        scores.append(score_musique_answer(answer, record))
    return scores
