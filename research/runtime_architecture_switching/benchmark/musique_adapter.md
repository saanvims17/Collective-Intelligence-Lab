# MuSiQue Adapter and Checkpoint Contract

## Status

The offline adapter is implemented in `src/benchmark/musique.py`. The offline bridge in `src/benchmark/musique_checkpoint.py` connects its agent-facing view to the fixed-step C1 checkpoint interface.

The bridge creates checkpoints through the existing C1 scaffold. It does not select benchmark items, call an LLM by itself, or score predictions. Tests use a deterministic mock step executor; no live API call is needed.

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

## Adapter API

From the research project root, add `src/` to the Python import path (or set `PYTHONPATH=src`). Use:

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

## Fixed-step checkpoint bridge

The bridge receives a separated `MuSiQueExample`, but forwards only `example.task_id` and `example.agent_task` to `C1Agent.run_to_checkpoint`. It never forwards or serializes `example.evaluation_only`.

```python
from agent import C1Agent, StepExecution
from benchmark.musique import load_musique_jsonl
from benchmark.musique_checkpoint import run_musique_example_to_checkpoint
from checkpoint.schema import CheckpointStatus, ExecutionState

examples = load_musique_jsonl("PATH/TO/musique_ans_v1.0_dev.jsonl", limit=1)

def mock_step(task, previous_state, step_number):
    return StepExecution(
        state=ExecutionState(
            status=CheckpointStatus.INCOMPLETE,
            completed_steps=previous_state.completed_steps + (f"Mock step {step_number}.",),
            observable_history=previous_state.observable_history + ("Offline mock.",),
        )
    )

checkpoint, path = run_musique_example_to_checkpoint(
    examples[0],
    c1_agent=C1Agent(checkpoint_directory="data/checkpoints"),
    step_executor=mock_step,
    checkpoint_id="CK_MUSIQUE_0001",
    checkpoint_after_steps=2,
    model_id="offline-mock",
)
```

This example is intentionally offline. Replacing the mock executor with an API-backed executor is a separate, explicitly authorized step; this bridge does not itself authorize or initiate API use.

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
5. The C1 step executor receives only `TaskData`, not the adapter example or evaluator record.
6. The persisted checkpoint contains the agent-facing task and observable mock state, but no evaluator-only labels, aliases, or decomposition fields.
7. The evaluator record remains unchanged after checkpoint creation.

A gold answer can naturally appear in a candidate passage. Therefore, leakage tests use gold-only sentinel values rather than asserting that the gold answer text can never occur in agent-visible evidence.


## Full-split structural inspection

Run the aggregate-only inspector from the project root:

```bash
python scripts/inspect_musique_distribution.py \
  ~/Desktop/CIL/datasets/musique-official/data/musique_ans_v1.0_dev.jsonl
```

It streams the complete file and reports:

- physical, blank, malformed-JSON, schema-invalid, and valid-record counts;
- unique and duplicate task-ID counts (without printing any IDs);
- answerable and unanswerable record totals, as evaluator-only aggregates;
- min, median, nearest-rank p90, max, and mean candidate-passage counts;
- the same aggregate distribution for supporting-passage counts, without exposing record-level labels.

Malformed lines and schema-invalid records are counted and skipped so inspection can continue. This is a descriptive dataset audit, not a sampling manifest and not permission to select records based on model outcomes.


## Official evaluator prediction format

The official Stony Brook evaluator expects one prediction row per gold row, in
the same order, with these fields:

- `id`: source task ID;
- `predicted_answer`: final answer string;
- `predicted_support_idxs`: original paragraph indices (integer values);
- `predicted_answerable`: boolean answerability prediction.

The adapter's `P{idx}` evidence IDs must be mapped back to the original
paragraph index before writing predictions. The official support metric converts
predicted and gold support indices to integers, so prediction indices must be
integer-compatible. Do not send `P0` strings to the official evaluator.

`src/benchmark/musique_predictions.py` provides a small prediction dataclass
and JSONL writer. It checks unique task IDs and, when expected IDs are supplied,
requires exact count and order before writing. It does not calculate metrics.

`src/benchmark/musique_scoring.py` provides evaluator-side task-level answer
scoring. **Answer EM is the primary binary correctness outcome**: it applies the
official Stony Brook normalization (lowercase, remove ASCII punctuation, remove
whole-word articles "a", "an", "the", and collapse whitespace), then checks for
an exact match against the gold answer or any answer alias. Answer F1 is retained
as a secondary continuous outcome and uses the official token-overlap F1 with
maximum over gold answers/aliases. The scorer rejects unanswerable records;
MuSiQue-Ans is an answerable-only split. Its evaluator-only input must never be
passed to agents.

The batch scorer checks prediction/evaluator task-ID alignment and preserves
task order, providing one unrounded EM value per task for the paired primary
analysis. The official aggregate evaluator remains the validation authority for
aggregate answer EM, answer F1, and support F1:
https://github.com/StonyBrookNLP/musique/blob/main/evaluate_v1.0.py.

The offline tests validate output shape, ordering, support-index normalization,
and invalid-input rejection. No model predictions or live API calls are involved.


## Offline round-trip against the official evaluator

The prediction writer's unit tests verify JSONL fields and ordering. To verify
that the output is accepted by the actual Stony Brook evaluator, run the
synthetic oracle check:

```bash
git clone https://github.com/StonyBrookNLP/musique.git \
  ~/Desktop/CIL/datasets/musique-official-repo

python scripts/validate_musique_official_evaluator.py \
  --gold ~/Desktop/CIL/datasets/musique-official/data/musique_ans_v1.0_dev.jsonl \
  --official-repo ~/Desktop/CIL/datasets/musique-official-repo
```

This creates temporary predictions directly from evaluator-only gold answers
and support labels, writes them through our prediction writer, and invokes
the official `evaluate_v1.0.py`. It must produce answer EM=1.0, answer F1=1.0,
and support F1=1.0. The temporary prediction file is deleted afterward.

**This is only a format/evaluator plumbing test.** It is an intentionally
perfect synthetic oracle, not an agent result, baseline, experiment, or
benchmark score. Gold fields are used only in this local validation script;
they are never included in agent prompts or API requests. The evaluator
repository's README documents the command and the three metrics for
MuSiQue-Ans.

## Validation status and remaining work

Completed offline validation:
- The complete runtime architecture switching test suite passed locally: 223 passed, 0 failed (reported by the user on 2026-12-23).
- The focused stratified sampler suite passed locally: 18 passed, 0 failed.
- The synthetic oracle round-trip invoked the official Stony Brook evaluator on all 2,417 MuSiQue-Ans dev records and returned Answer EM=1.0, Answer F1=1.0, and Support F1=1.0. This validates prediction/evaluator plumbing only, not model performance.

Remaining work before the technical pilot:
- Inspect a larger sample of actual dev records without printing gold labels or passage contents, if additional schema assurance is needed.
- Approve the three-task technical pilot protocol, choose and record the explicit seed, and approve the local manifest destination.
- Capture and verify the exact local Qwen model digest and Ollama server/client versions.
- Keep evaluator-only scoring code separate from the agent-facing adapter and execution path.
- Do not generate a sampling manifest or run local inference before the approval gate is satisfied.
