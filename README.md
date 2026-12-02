# Collective Intelligence Lab (CIL)

**A research platform for studying evidence-grounded reasoning, reliability, and coordination in multi-agent AI systems.**

CIL is an experimental research codebase for investigating how language-model agents reason over evidence, how evidence allocation affects collective performance, and how structured reasoning procedures affect the interpretation of contradictory or incomplete information.

The project is being developed as a controlled experimental environment. It prioritizes measurable comparisons, reproducible experiment configurations, explicit limitations, and preservation of raw outputs.

> **Research status:** Experiments 1.0–3.3.3 have been conducted in the current research sequence. The current findings are preliminary and are based primarily on small, synthetic benchmarks. They should not be interpreted as evidence of general performance across real-world tasks.

---

## Table of contents

- [Research motivation](#research-motivation)
- [Research questions](#research-questions)
- [Current system design](#current-system-design)
- [Technology stack](#technology-stack)
- [Repository structure](#repository-structure)
- [Experimental programme](#experimental-programme)
- [Current findings](#current-findings)
- [Limitations](#limitations)
- [Getting started](#getting-started)
- [Running experiments](#running-experiments)
- [Reproducibility and research practice](#reproducibility-and-research-practice)
- [Roadmap](#roadmap)

## Research motivation

Multi-agent systems can distribute reasoning across several agents, but adding agents does not automatically improve reliability. Agents may receive different information, overlook evidence, make correlated errors, express unwarranted confidence, or fail to resolve contradictory reports.

CIL investigates these issues in controlled settings. The initial research sequence focuses on:

1. Establishing and testing the reliability of evidence and claim evaluation.
2. Comparing single-agent reasoning with multiple agents that receive identical or diverse evidence.
3. Studying the effects of evidence availability and restoration.
4. Examining how agents detect, classify, and resolve conflicting evidence.
5. Building a foundation for later work on communication, disagreement, consensus, monitoring, and intervention.

A central design principle is to measure whether a proposed coordination or reasoning strategy helps, rather than assuming that it does.

## Research questions

The current research programme includes the following questions:

- How does evidence allocation affect individual and collective answer accuracy?
- Does evidence diversity increase the coverage of relevant evidence?
- Can collective decisions recover individual errors, and how often do they fail to produce a decisive result?
- Are failures associated with missing evidence, temporal reasoning, or unresolved contradictions?
- Does restoring omitted evidence improve an agent's answer?
- Do explicit evidence-comparison and conflict-resolution procedures improve conflict handling?
- What are the associated costs in tokens, latency, and estimated model-call cost?

## Current system design

CIL currently uses Python orchestration and LiteLLM calls. The multi-agent experiments use independent agents: agents do not communicate with one another, do not see peer outputs, and do not share memory during a run unless a particular experiment explicitly changes that design.

### Experimental flow

```text
Research task and evidence
          |
          v
Experiment configuration
          |
          v
Evidence allocation
          |
          v
Independent agent calls
          |
          v
Structured response validation
          |
          v
Evidence citation validation
          |
          v
Result storage
          |
          v
Analysis and evaluation
          |
          v
Accuracy, disagreement, evidence coverage,
confidence, latency, tokens, estimated cost
```

### Agent response and evaluation

The current implementation uses Pydantic schemas for structured responses and validation. Depending on the experiment, outputs include:

- Selected answer
- Confidence
- Reasoning
- Claims
- Evidence identifiers cited
- Uncertainty
- Token usage
- Latency
- Estimated model-call cost
- Execution status and error details

Gold answers are used for scoring and are not supplied to agents as part of the task prompt.

### Important scope distinction

The current experiment runner uses Python `asyncio` and LiteLLM. **LangGraph is not currently the orchestration layer**; it may be considered in future development. The frontend is also a planned component, not a prerequisite for running the current backend experiments.

## Technology stack

| Area | Technologies |
|---|---|
| Language | Python 3.12 |
| API framework | FastAPI, Uvicorn |
| Data validation and settings | Pydantic, pydantic-settings |
| Model interface | LiteLLM |
| Default model configuration | `gpt-4o-mini` |
| Alternative model configuration | `gemini/gemini-2.5-flash-lite` |
| Multi-agent execution | Python `asyncio` |
| Database | SQLite, aiosqlite |
| Analysis | Pandas, NumPy, scikit-learn, SciPy |
| HTTP client | HTTPX |
| Testing | pytest, pytest-asyncio |
| Planned frontend | React, Vite, TypeScript, Tailwind CSS |

The active model is selected through project configuration. Model availability, pricing, and provider behaviour may change over time.

## Repository structure

The repository contains the backend application, experiment scripts, benchmark inputs, experiment outputs, and tests.

```text
CIL/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── services/
│   │   │   ├── llm_service.py
│   │   │   ├── agent_factory.py
│   │   │   ├── experiment_runner.py
│   │   │   ├── evaluator.py
│   │   │   ├── claim_evaluator.py
│   │   │   ├── rationale_extractor.py
│   │   │   ├── structured_claim_evaluator.py
│   │   │   ├── evidence_distributor.py
│   │   │   ├── multi_agent_schemas.py
│   │   │   ├── multi_agent_runner.py
│   │   │   └── multi_agent_analyzer.py
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── main.py
│   │   └── schemas.py
│   ├── data/
│   │   ├── evaluator_reliability_cases.json
│   │   ├── experiment_3_2_benchmark.json
│   │   ├── experiment_3_3_3_conflict_benchmark.json
│   │   └── experiment_3_3_results/
│   ├── scripts/
│   │   ├── run_experiment_3_0.py
│   │   ├── run_experiment_3_1.py
│   │   ├── run_experiment_3_2.py
│   │   ├── run_experiment_3_3.py
│   │   ├── run_experiment_3_3_2.py
│   │   └── run_experiment_3_3_3.py
│   ├── tests/
│   ├── .env.example
│   ├── requirements.txt
│   └── pytest.ini
├── .gitignore
└── README.md
```

The listing is representative rather than exhaustive. Additional experiment scripts, benchmark files, and result artifacts are retained in the repository.

## Experimental programme

### Experiments 1.x — Evaluator reliability

The first phase examined the reliability of claim and evidence evaluation, including evidence conflicts, numerical consistency, claim scope, temporal grounding, causal reasoning, ambiguity, and structured evaluation.

A key outcome was that prompt and evaluator refinements did not improve every benchmark case consistently. The strongest full-benchmark result recorded in this sequence was Experiment 1.6, with 56 correct evaluations out of 57 (98.25%). Later refinements exposed trade-offs, including overly conservative classifications.

**Research decision:** Freeze the evaluator rather than continuing prompt tuning based only on a small set of targeted cases.

### Experiment 3.0 — Independent evidence-diverse reasoning

**Question:** How do independent agents behave when they receive different subsets of evidence?

The initial FIN-001 demonstration used three agents with different evidence allocations. The agents operated independently, with no communication or shared memory.

The run illustrated that an agent receiving growth evidence without risk-specific evidence could still infer a risk-related answer. This motivated more systematic testing of evidence allocation and reasoning reliability.

### Experiment 3.1 — Single agent vs identical and diverse agents

Three conditions were compared:

- **A:** One agent receives the full evidence set.
- **B:** Three independent agents each receive the full evidence set.
- **C:** Three independent agents receive diverse evidence subsets.

Across 10 trials of the initial task:

| Condition | Correct agent outputs | Accuracy |
|---|---:|---:|
| A — Single agent, full evidence | 10/10 | 100% |
| B — Three agents, identical full evidence | 30/30 | 100% |
| C — Three agents, diverse evidence | 20/30 | 66.67% |

The majority answer in Condition C was correct in all 10 trials. However, the comparison combines agent count and evidence completeness; it does not isolate evidence diversity as a single causal factor.

### Experiment 3.2 — Multi-task generalisation benchmark

A 10-task synthetic benchmark was created across financial, business, operational, evidence-conflict, and temporal reasoning scenarios.

| Condition | Correct agent outputs | Accuracy |
|---|---:|---:|
| A — Single agent, full evidence | 10/10 | 100% |
| B — Three agents, identical full evidence | 30/30 | 100% |
| C — Three agents, diverse evidence | 28/30 | 93.33% |

Condition C's majority answer was correct on all 10 tasks. The benchmark was small and showed ceiling effects in the full-evidence conditions.

### Experiment 3.3 — Robustness and evidence-allocation sensitivity

The 10-task benchmark was repeated across five trials, comparing the same three conditions. Evidence allocation in the diverse condition was rotated across trials.

| Condition | Correct agent outputs | Accuracy |
|---|---:|---:|
| A — Single agent, full evidence | 50/50 | 100% |
| B — Three agents, identical full evidence | 150/150 | 100% |
| C — Three agents, diverse evidence | 133/150 | 88.67% |

For Condition C, 46 of 50 trials produced a strict majority decision; all 46 resolved majority decisions were correct. Four trials ended in ties. Thus, the 100% figure is **conditional majority accuracy**, not 100% decision coverage.

Errors were concentrated in evidence-conflict and temporal tasks. The five repeated trials of each task are repeated observations, not 50 independent benchmark tasks.

### Experiment 3.3.1 — Disagreement and failure analysis

The analysis examined incorrect outputs, missing evidence, correct peers, confidence, task category, and ties.

Key observations:

- 17 of 150 agent outputs were incorrect.
- Mean confidence was 0.8150 for correct outputs and 0.8265 for incorrect outputs.
- All 17 errors involved evidence that was available to at least one correct peer.
- Evidence-conflict and temporal tasks accounted for the observed errors.
- Four diverse-agent trials did not produce a strict majority.

These observations indicate associations in this experiment; they do not establish that missing evidence alone caused the errors. Agent position and evidence allocation were also confounded.

### Experiment 3.3.2 — Counterfactual evidence restoration

The experiment revisited 17 previously observed failure cases. Each case was evaluated using its original partial evidence and a restored full evidence set, with three repetitions per condition.

| Condition | Correct outputs | Accuracy |
|---|---:|---:|
| Original partial evidence | 6/51 | 11.76% |
| Restored full evidence | 24/51 | 47.06% |

Among the 45 runs that were originally incorrect, 24 became correct after evidence restoration (53.33%). However, six originally correct runs became incorrect.

Category-level results:

- **Evidence conflict:** 0/21 correct under both conditions.
- **Temporal reasoning:** 6/30 correct with original evidence; 24/30 with restored evidence.

This targeted set contains repeated observations from only three underlying task identities. It does not establish general performance across a broad task population. Restoring the complete evidence package also does not isolate the effect of each individual evidence item.

### Experiment 3.3.3 — Conflict-aware reasoning

**Question:** Can structured conflict-aware reasoning improve an agent's ability to identify, interpret, and resolve contradictory evidence compared with ordinary independent reasoning?

Three single-agent prompt conditions were tested on five synthetic conflict-related tasks, with three repetitions per task and condition:

- **A — Standard reasoning:** Existing independent reasoning prompt.
- **B — Explicit evidence comparison:** Compare claims, values, periods, sources, agreements, and disagreements.
- **C — Structured conflict-aware reasoning:** Identify claims and supporting or contradicting evidence; compare source authority and periods; assess scope and definitions; classify the disagreement; resolve only when justified; and communicate uncertainty.

All conditions used the same model configuration and full evidence for each task. Agents did not communicate with one another.

| Condition | Correct outputs | Accuracy |
|---|---:|---:|
| A — Standard reasoning | 15/15 | 100% |
| B — Explicit evidence comparison | 12/15 | 80% |
| C — Structured conflict-aware reasoning | 15/15 | 100% |

Condition B failed on the task where an authoritative audited statement conflicted with an unverified internal draft. It identified the contradiction and source hierarchy but still classified the issue as unresolved. Conditions A and C both selected the answer supported by the authoritative source.

The structured condition did not outperform the standard baseline on this benchmark. Its estimated cost was higher, and the benchmark contained only five unique synthetic tasks. Confidence was not discriminative in this run: the mean was 0.85 across all three conditions, including incorrect outputs in Condition B.

**Interpretation:** The result motivates a more controlled ablation and a larger, independently reviewed benchmark. It does not demonstrate that structured conflict reasoning is generally superior.

## Current findings

The experiments so far support several cautious observations:

1. More agents do not automatically improve accuracy. In the tested synthetic benchmarks, one full-evidence agent matched the identical full-evidence multi-agent condition.
2. Diverse evidence allocation can increase the range of evidence seen across a group, but individual agents may miss information needed to answer correctly.
3. A majority decision can recover individual errors, but a system must also report when it cannot reach a strict majority.
4. Restoring omitted evidence substantially improved temporal-task performance in the targeted failure set, but did not fix the evidence-conflict cases.
5. Confidence alone was not a dependable indicator of correctness in the analysed runs.
6. Explicitly comparing evidence is not sufficient by itself; a system also needs a justified resolution rule when source reliability, time, or scope establishes which claim should take precedence.
7. All these findings are preliminary because the benchmarks are small and synthetic.

## Limitations

The current research has important limitations:

- Most tasks are synthetic and may not represent the complexity of real-world evidence.
- Several experiments reuse the same task identities across repetitions; repeated calls are not independent benchmark examples.
- The current results use a limited set of model configurations.
- Some comparisons combine multiple factors, such as agent count and evidence completeness.
- Evidence allocation and agent position are not fully disentangled in every experiment.
- Automated answer accuracy does not fully measure the quality of conflict detection, classification, source assessment, or resolution.
- Cost values recorded by the application are estimates and may differ from provider billing.
- No claim of general superiority should be made from the current benchmark sizes.

## Getting started

### Requirements

- macOS, Linux, or another environment capable of running Python
- Python 3.12
- Git
- A model-provider API key for live LLM experiments

### 1. Clone the repository

```bash
git clone https://github.com/saanvims17/Collective-Intelligence-Lab.git
cd Collective-Intelligence-Lab
```

### 2. Create and activate a virtual environment

macOS/Linux:

```bash
python3.12 -m venv venv
source venv/bin/activate
```

### 3. Install backend dependencies

```bash
cd backend
pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a local `.env` file using the example:

```bash
cp .env.example .env
```

Add the API key required by the configured model provider to `backend/.env`. Keep this file private. It is excluded from Git by the ignore rules.

Do not commit API keys, credentials, or other secrets.

### 5. Run the API

From the `backend/` directory:

```bash
python -m uvicorn app.main:app --reload
```

The API application is configured in `app/main.py`. Check its routes and configuration for the available endpoints.

## Running experiments

Run experiment scripts as Python modules from the `backend/` directory, with the virtual environment activated.

For example:

```bash
python -m scripts.run_experiment_3_3_3
```

Other experiment entry points include:

```bash
python -m scripts.run_experiment_3_0
python -m scripts.run_experiment_3_1
python -m scripts.run_experiment_3_2
python -m scripts.run_experiment_3_3
python -m scripts.run_experiment_3_3_2
```

Experiment scripts may make live model calls and incur provider charges. Review the script configuration, model selection, repetition count, and benchmark inputs before running them.

Run the test suite from `backend/`:

```bash
pytest
```

For a focused test file:

```bash
pytest tests/test_claim_evaluator.py
```

## Reproducibility and research practice

When adding an experiment:

1. State the research question and hypotheses before running it.
2. Define conditions so that the factor being studied is clear.
3. Keep benchmark inputs and gold labels separate from agent prompts.
4. Record model, temperature, prompt version, evidence allocation, and repetitions.
5. Preserve raw outputs and interim results.
6. Report failures, ties, and unresolved cases, not only successful decisions.
7. Separate accuracy among resolved decisions from decision coverage.
8. Report tokens, latency, and estimated cost alongside accuracy.
9. Distinguish repeated trials from independent task examples.
10. Record limitations and avoid generalising beyond the evidence.

## Roadmap

The following are research directions, not claims of completed implementation:

- **Conflict-reasoning ablation:** Separate the effects of evidence comparison, explicit resolution rules, and the full structured procedure.
- **Benchmark expansion and validation:** Develop a larger and more balanced set of distinct conflict scenarios, with independent review of task wording and gold labels.
- **Richer evaluation:** Measure conflict detection, classification, source assessment, temporal assessment, scope assessment, valid resolution, and unsupported resolution separately from final answer accuracy.
- **Coordination experiments:** Introduce controlled communication, disagreement, and aggregation only after the independent-agent baselines are established.
- **Reliability-aware coordination:** Explore monitoring, interventions, and evidence-grounded coordination policies.
- **Frontend:** Build a React-based interface for configuring experiments and inspecting results.

---

## Repository

**GitHub:** https://github.com/saanvims17/Collective-Intelligence-Lab

CIL is an evolving research project. Experimental results, code, and conclusions may change as benchmarks and methods are refined.
