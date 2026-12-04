# Benchmark Plan

## Objective

Use an established benchmark for the initial study rather than creating a new benchmark. The first candidate is MuSiQue, a multi-hop question-answering dataset created by composing single-hop questions.

## Candidate selection

### Primary candidate: MuSiQue-Ans

Reason for consideration:
- Multi-hop question answering with compositional reasoning.
- Includes answerable questions and supporting evidence annotations.
- Provides train, development, and test splits.
- The official repository provides an evaluation script.

The development split is the candidate for pilot work. The test split should remain held out for final evaluation after the protocol is frozen.

### Possible external validation: HotpotQA

HotpotQA has multi-document questions and supporting-fact annotations. It may be considered after the primary protocol is validated.

Do not begin with multiple benchmarks; first establish that the checkpoint and treatment protocol work on one.

## Official source

Repository: https://github.com/StonyBrookNLP/musique

The repository README states that the official download script is:

```bash
bash download_data.sh
```

The files are stored in `data/` and include train/dev/test splits for MuSiQue-Ans and MuSiQue-Full, plus single-hop question IDs relevant to leakage checks.

The official evaluation example uses:

```bash
python evaluate_v1.0.py predictions.jsonl data/musique_ans_v1.0_dev.jsonl
```

The README reports answer F1 and support F1 for MuSiQue-Ans. Use the official evaluator and verify its exact expected prediction schema before implementing a custom scorer.

## Dataset files of interest

- `musique_ans_v1.0_train.jsonl`
- `musique_ans_v1.0_dev.jsonl`
- `musique_ans_v1.0_test.jsonl`
- Corresponding MuSiQue-Full files if needed later.
- `dev_test_singlehop_questions_v1.0.json` for the released leakage-related IDs/questions.

Exact names should be confirmed against the downloaded release.

## Immediate inspection checklist

After obtaining the development JSONL file, inspect actual records and establish:
1. question ID and question text;
2. answer and answer aliases, if present;
3. paragraphs and paragraph titles/text;
4. supporting paragraph/sentence annotations;
5. decomposition or hop metadata, if present;
6. answerability field, if present;
7. any other fields relevant to sampling and evaluation.

Do not assume field names or availability until an actual record is inspected.

## Checkpoint feasibility

MuSiQue supplies tasks and annotations; it does not supply intermediate states from our C1 executor. We must create checkpoint states by running C1 and logging observable execution.

Before committing to MuSiQue, verify:
- tasks allow a meaningful, reproducible checkpoint before completion;
- all conditions can receive equivalent task evidence and state;
- the baseline has neither ceiling nor floor performance;
- answer and support annotations are sufficient for reliable scoring;
- the checkpoint is not selected using knowledge of the eventual gold answer.

## Sampling and split discipline

- Use development split for pilot and protocol debugging.
- Keep test split untouched until protocol and prompts are frozen.
- Define sampling by hop count/difficulty and other available metadata before looking at treatment outcomes.
- Record dataset version, source URL, download date, split, and item IDs.
- Do not leak answers, supporting-fact labels, decomposition annotations, or gold rationales into agent prompts.
- Check the authors' leakage warning if any seed single-hop datasets are used for training or pretraining.

## Licensing and data handling

The official repository README states CC BY 4.0. Retain attribution and check the dataset's current license/terms before redistribution. Keep raw downloaded data out of Git; commit scripts and dataset manifests/IDs where appropriate, subject to license and repository policy.

## Current status

MuSiQue is a candidate, not yet locked. The user has shared the official repository README text, but the actual JSONL dataset has not yet been inspected in this research track.