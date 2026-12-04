# MuSiQue Adapter Contract

## Status

The offline adapter is implemented in `src/benchmark/musique.py`. It is a parser and data-boundary component only; it does not select benchmark items, create checkpoints, call an LLM, or score predictions.

## Agent-facing mapping

For each JSONL record, the adapter creates a `TaskData` containing:

- `question`: the record's question.
- `evidence`: every candidate paragraph, in source order.
- `Evidence.source_id`: the paragraph index namespaced as `P{idx}`.
- `Evidence.content`: paragraph title and paragraph text.
- `success_criteria`: generic instructions to answer from supplied passages, cite source IDs, and state uncertainty when evidence is insufficient.

All candidate paragraphs are supplied. The adapter does not filter passages based on support labels.

## Evaluator-only mapping

The separate `MuSiQueEvaluationRecord` stores:

- source task ID;
- gold answer;
- answer aliases;
- answerability label;
- supporting paragraph IDs, represented with the same `P{idx}` namespace for internal matching;
- original supporting paragraph indices, preserved in their source string/integer type for the official evaluator.

This object must be retained by the evaluation pipeline and must never be passed to C1, A, B, C, D1-D3, or the D aggregator.

The source's `question_decomposition` is intentionally not mapped into either object. It is gold-side metadata and is not needed for the current answer/support evaluation contract.

## API

From the research project root, add `src/` to Python's import path (or set `PYTHONPATH=src`). Use:

```python
from benchmark.musique import load_musique_jsonl

examples = load_musique_jsonl(
    "PATH/TO/musique_ans_v1.0_dev.jsonl",
    limit=5,
)

agent_task = examples[0].agent_task
evaluator_record = examples[0].evaluation_only
```

For streaming a complete split, use `iter_musique_jsonl(path)` rather than loading all records into memory.

## Validation rules

- Required task ID, question, answer, title, and paragraph text must be non-empty strings.
- Answer aliases must be an array of strings.
- Answerability and support labels must be booleans.
- Paragraph indices must be strings or integers and unique within a task.
- Every task must have at least one candidate paragraph.
- An answerable task must have at least one supporting paragraph label.
- Malformed JSONL reports its line number.
- The adapter does not silently repair malformed records.

## Leakage safeguards

Offline tests verify that:

1. Gold-only sentinel strings and evaluator field names do not appear in the serialized agent task.
2. Changing support labels does not change the agent-facing task.
3. Decomposition metadata is not required or copied.
4. Every candidate passage is included and passage order is preserved.

A gold answer can naturally appear in a candidate passage. Therefore, leakage tests use gold-only sentinel values rather than asserting that the gold answer text can never occur in agent-visible evidence.

## Remaining work

- Run the adapter test suite locally against the installed project environment.
- Inspect a small sample of actual dev records through the adapter without printing gold labels or passage contents.
- Freeze a sampling manifest and determine how to create the fixed C1 checkpoint states.
- Implement the evaluator and official MuSiQue prediction writer separately from the agent-facing adapter.
