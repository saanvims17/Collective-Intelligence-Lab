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

The official evaluator reads JSONL records and aligns predictions to gold records by ordered `id`. Its prediction records must include `predicted_answer`, `predicted_support_idxs`, and `predicted_answerable`. The gold records are read for `answer`, `answer_aliases`, `paragraphs` (including `idx` and `is_supporting`), and `answerable`. For MuSiQue-Ans, report answer F1 and support F1; preserve the official evaluator rather than implementing a substitute.

Official evaluation command:

```bash
python evaluate_v1.0.py predictions.jsonl data/musique_ans_v1.0_dev.jsonl
```

These field names are confirmed from the official repository's `evaluate_v1.0.py`; the actual data-record schema still needs inspection.

## Dataset files of interest

- `musique_ans_v1.0_train.jsonl`
- `musique_ans_v1.0_dev.jsonl`
- `musique_ans_v1.0_test.jsonl`
- Corresponding MuSiQue-Full files if needed later.
- `dev_test_singlehop_questions_v1.0.json` for the released leakage-related IDs/questions.

Exact names should be confirmed against the downloaded release.

## Local download and structural inspection

Clone the official repository separately from this research repository, then download the release there:

```bash
mkdir -p ~/Desktop/CIL/datasets
git clone https://github.com/StonyBrookNLP/musique.git ~/Desktop/CIL/datasets/musique-official
cd ~/Desktop/CIL/datasets/musique-official
bash download_data.sh
```

After downloading, return to the research repository and run the offline inspector:

```bash
cd ~/Desktop/CIL/research/runtime_architecture_switching
python scripts/inspect_musique_jsonl.py \
  ~/Desktop/CIL/datasets/musique-official/data/musique_ans_v1.0_dev.jsonl \
  --limit 5
```

The inspector prints key names, observed types, paragraph counts, and nested object keys. It deliberately omits gold answers, aliases, support labels, and passage text. It does not make API calls or write dataset contents.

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
- the checkpoint is not selected using knowledge of the eventual gold answer;
- checkpoint information sufficiency can be assessed independently of answer correctness.

A one-step checkpoint is currently an engineering-pilot proposal, not a frozen
research setting. If the first step already contains a near-complete answer, or
if the checkpoint contains too little useful task information, the checkpoint
procedure must be reconsidered before confirmatory collection.

## Sampling and split discipline

- Use development split for pilot and protocol debugging.
- Keep test split untouched until protocol and prompts are frozen.
- Define sampling by hop count/difficulty and other available metadata before looking at treatment outcomes.
- Record dataset version, source URL, download date, split, and item IDs.
- Do not leak answers, supporting-fact labels, decomposition annotations, or gold rationales into agent prompts.
- Check the authors' leakage warning if any seed single-hop datasets are used for training or pretraining.

## Licensing and data handling

The official repository README states CC BY 4.0. Retain attribution and check the dataset's current license/terms before redistribution. Keep raw downloaded data out of Git; commit scripts and dataset manifests/IDs where appropriate, subject to license and repository policy.


## Verified development-split status (2026-12-05)

The local `musique_ans_v1.0_dev.jsonl` file was structurally inspected:
2,417 valid records, zero malformed JSON lines, zero schema-invalid records,
zero duplicate task IDs, and all 2,417 records answerable. Candidate passage
count is min 17, median 20, max 20. Supporting passage count is min 2, median
2, max 4 (mean 2.65). The file SHA-256 was recorded in the project notes.

The prediction writer was also exercised through the official Stony Brook
evaluator using a synthetic oracle fixture across all 2,417 records. Answer EM,
answer F1, and support F1 were each 1.0. This validates data-format and
evaluator plumbing only; it is not a model result.

The dev split is therefore the current primary pilot/benchmark candidate,
not yet a frozen confirmatory sample. MuSiQue-Ans contains only answerable
records; do not describe it as the full answerability setting.

## Next sampling-design check: hop-count distribution

Before selecting a pilot sample, inspect the number of decomposition steps per
record using the aggregate-only script:

```bash
python scripts/inspect_musique_hops.py \
  ~/Desktop/CIL/datasets/musique-official/data/musique_ans_v1.0_dev.jsonl
```

The decomposition is gold-side metadata. It may be used to describe the
benchmark and define prespecified sampling strata, but it must never be passed
to agents, included in checkpoints, or used to select tasks based on model
outcomes. Review the aggregate hop distribution before choosing whether to
sample proportionally across hop-count strata.

Do not freeze a sample size yet. The SAP requires selecting the minimum effect
of interest and estimating nuisance quantities from a methodological pilot
before freezing confirmatory N and repetitions. The sampling seed, task IDs,
stratum allocation, and exclusions must then be committed as an immutable
manifest before confirmatory execution.


## Reproducible hop-stratified sampler

A reusable sampler is available at `scripts/sample_musique_stratified.py`.
It requires an explicit sample size and seed, samples randomly within each
observed decomposition-length stratum, and writes a local JSON manifest
containing only task IDs, source line numbers, hop counts, stratum population
and allocation, and the source dataset SHA-256. It does not copy question text,
answers, aliases, passages, support labels, or decomposition contents.

Example syntax (do not run until pilot sample size and seed are approved):

```bash
python scripts/sample_musique_stratified.py \
  ~/Desktop/CIL/datasets/musique-official/data/musique_ans_v1.0_dev.jsonl \
  --n <APPROVED_SAMPLE_SIZE> \
  --seed <APPROVED_SEED> \
  --output ~/Desktop/CIL/datasets/musique-official/manifests/pilot.json
```

For the observed population, proportional allocation for a 24-task sample
would be 12 two-hop, 8 three-hop, and 4 four-hop tasks. This is an illustration,
not an approved sample size or a power calculation. The pilot sample size,
number of independent executions per arm, and seed must be explicitly decided
before generating a manifest. A pilot is for feasibility/nuisance estimation,
not a confirmatory efficacy claim; pilot tasks are not silently pooled into
the confirmatory analysis after protocol tuning.

## Technical feasibility pilot protocol

The proposed three-task engineering pilot is specified in
[`technical_pilot_protocol.md`](technical_pilot_protocol.md). It selects one
task from each observed hop stratum and runs one checkpoint per task. It is
strictly for end-to-end feasibility and resource-accounting checks, not for
estimating the D-versus-C effect or supporting accuracy claims.

For post-checkpoint step count s=1, C receives four sequential generation calls;
D receives three independent one-call agents plus one aggregator call. Both
receive matched aggregate C/D token ceilings. Initial C1, A, and B calls are
also counted in the cost estimate. The protocol estimates 33 generation calls. It uses local Ollama inference and
has no OpenAI API token charge; electricity, hardware depreciation, and
operational costs are not currently monetized. Do not apply legacy OpenAI
pricing or preflight-count assumptions to this local pilot.

The technical pilot protocol is proposed but not yet approved. No manifest has
been generated and no live local inference is authorized. The later
methodological pilot and confirmatory sample-size plan remain separate and must
follow the SAP.

## Current status

MuSiQue-Ans dev is the current pilot candidate. The earlier proposed MuSiQue/FEVER 70:30 mixture is not the current benchmark plan. Structural integrity and the official evaluator round-trip have been verified locally. The exact confirmatory sample size and sampling manifest remain unfrozen pending hop-count inspection and pilot-based power/precision planning.

## Protocol 1.3 sampling infrastructure — offline implementation

The hop-stratified sampler is now version-bound to Protocol 1.3 and reads a
separate top-level \`sampling\` configuration section. Historical
\`pilot.tasks\`, \`pilot.sampling_seed\`, and manifest fields remain preserved
as provenance for the earlier three-task manifest; they are not inputs to the
new sampler.

The proposed Protocol 1.3 sampling section records the verified MuSiQue-Ans
dev dataset digest, 2,417-record population, and hop strata (1,252 two-hop,
760 three-hop, 405 four-hop). Its new sample size, seed, manifest destination,
and manifest digest are intentionally null. All approval flags remain false.

The sampler now requires:
- an explicit Protocol 1.3 sampling schema;
- fresh \`status: approved\` and \`approval_protocol_version: "1.3"\`;
- all six protocol, seed, manifest, runtime, resource, and cost approval flags;
- explicit positive sample size and integer seed in the approved sampling block;
- a dataset digest and population/stratum match;
- a destination explicitly bound in the approved sampling block.

The CLI \`--validate-only\` mode checks configuration and dataset identity only.
It does not parse records for task selection, call the sampling routine, or
create a manifest. Actual selection is behind the approval gate. Manifest
publication uses atomic no-overwrite semantics.

**Current status:** offline implementation and regression tests added; local
test execution is pending. Protocol 1.3 remains proposed and unapproved.
No sample size or seed has been approved, no new manifest has been generated,
and no model inference is authorized.

