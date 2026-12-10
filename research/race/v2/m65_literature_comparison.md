# M6.5 Related-Work Comparison v0.1

**Status:** Targeted literature review; not a completed systematic review.  
**Purpose:** Identify overlap and constrain novelty claims before implementation.

## 1. Multi-agent uncertainty and recovery

### EDGAR — Experience- and Graph-Guided Recovery for Agentic Reasoning
Yang et al., arXiv:2612.05065 (December 2026), https://arxiv.org/abs/2612.05065.

Reported scope: execution dependency graphs, affected-step identification, retention of independent work, and a learned recovery controller selecting among guided continuation, rollback, restart and reflective restart using diagnosis, budget and recovery history.

Overlap: graph-guided recovery, selective recovery scope, preservation of unaffected work, recovery action selection.

RACE implication: do not claim these as novel. Compare the actual controller, state representation, objective and experiments against EDGAR. Candidate distinction: explicit joint probabilistic artifact integrity and action-conditioned stochastic recovery transitions, with robust feasibility over uncertain transition parameters. This distinction requires full-paper comparison.

### PropUQ-MAS — Propagation-Aware Uncertainty Quantification for LLM Multi-Agent Systems
Liu et al., EMNLP 2026, https://aclanthology.org/2026.emnlp-main.891/, DOI: 10.18653/2026.emnlp-main.891.

Reported scope: represents multi-agent execution as a communication-structured graph and estimates step reliability from local uncertainty and inherited upstream uncertainty.

Overlap: uncertainty on graph-structured agent execution and upstream error propagation.

RACE implication: do not claim first graph-based uncertainty propagation. Distinguish reliability estimation from recovery-action optimization under uncertainty about the recovery model.

### UMAS — System-Level Uncertainty Quantification for Multi-Agent LLM Systems
Li et al., arXiv:2610.33013 (October 2026), https://arxiv.org/abs/2610.33013.

Reported scope: credibility-aware uncertainty updates over agent influence and system-level uncertainty aggregation.

Overlap: system-level uncertainty quantification and agent credibility.

RACE implication: distinguish system-level confidence estimation from artifact-recovery planning under uncertain transition parameters.

### When Planning Fails Despite Correct Execution: On Epistemic Calibration for LLM-Based Multi-Agent Systems
Wang et al., ICML 2026, PMLR 306, https://proceedings.mlr.press/v306/wang26ct.html.

Reported scope: epistemic miscalibration when multi-agent systems judge whether plans are supported by available information; EPC-AW assesses plan support under changing information conditions.

Overlap: epistemic calibration in multi-agent decision-making.

RACE implication: define epistemic uncertainty narrowly as uncertainty about the recovery model parameters, not simply uncertainty about plan correctness or agent knowledge.

## 2. Workflow provenance and fault recovery

### Improving Workflow Fault Tolerance through Provenance-Based Recovery
Köhler, Riddle, Zinn, McPhillips and Ludäscher, SSDBM 2011, https://web.cs.ucdavis.edu/~ludaesch/pubs/Improving-Fault-Tolerance-through-Provenance-SSDBM-2011.pdf.

Reported scope: provenance-based replay and checkpointing for recovery of scientific workflows, including stateful actors, multiple invocations and workflow state restoration.

Overlap: dependency/provenance-aware replay, checkpointing, avoiding redundant execution.

RACE implication: provenance-guided selective replay is established. RACE's proposed distinction concerns uncertain semantic artifact integrity and stochastic recovery success, not merely restoring execution state.

### A Formal Framework for Fault Tolerance in Hybrid Scientific Workflows
Mulone, Medic, Colonnelli and Aldinucci, Future Generation Computer Systems 176 (2026), DOI: 10.1016/j.future.2025.108188. Publisher page: https://www.sciencedirect.com/science/article/pii/S0167739X25004820.

Reported scope: provenance-informed rollback recovery for hybrid workflows across heterogeneous infrastructures, implemented in StreamFlow and evaluated with scientific and synthetic workflows.

Overlap: formal rollback recovery and provenance-based recovery workflow construction.

RACE implication: rollback across heterogeneous workflow infrastructure is not novel. Compare the recovery semantics and evaluation assumptions.

## 3. Checkpointing and reliability-aware scheduling

### ResCheckpointer: Building Program Error Resilience-Aware Checkpointing Mechanism for HPC Systems
Wei, Tong, Sun, Li and Yue, Journal of Computer Science and Technology 40(3), 2025, pp. 671-685, DOI: 10.1007/s11390-025-4634-6. Publisher page: https://jcst.ict.ac.cn/article/doi/10.1007/s11390-025-4634-6.

Reported scope: graph-learning-based prediction of program crash proneness and adaptive checkpoint intervals to reduce checkpoint/restart overhead.

Overlap: learned reliability prediction used to optimize recovery/checkpoint overhead.

RACE implication: reliability prediction plus cost optimization is established. Distinguish the artifact-integrity state and action-conditioned recovery-transition model.

### Checkpointing Strategies for Scheduling Computational Workflows
Aupy, Benoit, Casanova and Robert, International Journal of Networking and Computing 6(1), 2016, pp. 2-26, DOI: 10.15803/ijnc.6.1_2. https://www.ijnc.org/index.php/ijnc/article/view/115/

Reported scope: task scheduling and checkpoint decisions for workflow tasks on resources with stochastic failures, minimizing expected execution time.

Overlap: workflow dependency structures, stochastic failures, recovery costs and checkpoint decisions.

RACE implication: do not claim first stochastic cost-aware recovery optimization for workflows.

### A Generic Approach to Scheduling and Checkpointing Workflows
Han, Le Fèvre, Canon, Robert and Vivien, 2018. https://icl.utk.edu/files/publications/2018/icl-utk-1062-2018.pdf.

Reported scope: scheduling and checkpointing strategies for scientific workflows on failure-prone platforms.

Overlap: task graph scheduling and checkpoint placement.

RACE implication: compare recovery granularity, failure assumptions and objective.

## 4. Robust optimization and uncertain transition models

### Robust Markov Decision Processes: A Place Where AI and Formal Methods Meet
Suilen, Badings, Bovy, Parker and Jansen, arXiv:2411.11451 (2024), https://arxiv.org/abs/2411.11451.

Reported scope: survey of robust MDP semantics and methods for uncertain transition functions represented by uncertainty sets.

Overlap: robust decisions over uncertain transition probabilities.

RACE implication: robust parameter optimization is established. Current M6.5 is one-shot finite-plan robust optimization, not a sequential RMDP.

### Sequential Decision-Making under Uncertainty: A Robust MDPs Review
Ou and Bi, Annals of Operations Research 353 (2025), pp. 1239-1285, DOI: 10.1007/s10479-025-06738-x.

Reported scope: robust MDP ambiguity modeling, rectangularity, conservatism and non-rectangular complexity.

RACE implication: explicitly justify the rectangular parameter set and measure conservatism. Do not imply that rectangularity is novel.

### Rank-1 Transition Uncertainties in Constrained Markov Decision Processes
Varagapriya, Singh and Lisser, European Journal of Operational Research 318(1), 2024, DOI: 10.1016/j.ejor.2024.04.023.

Reported scope: robust constrained MDPs with uncertain transitions and polyhedral parameter structure.

RACE implication: uncertain transitions under reliability constraints have established foundations.

### Distributionally Robust Optimization with Generalized Total Variation Ambiguity Sets
Fontem and Ji, European Journal of Operational Research 328(3), 2026, pp. 894-911, DOI: 10.1016/j.ejor.2025.09.024.

Reported scope: data-driven ambiguity sets incorporating sample size, support, confidence level, empirical distribution and cost structure, with finite-sample guarantees.

RACE implication: ambiguity-set construction with statistical guarantees is established. M6.6 must choose and justify a suitable statistical construction rather than claim novelty for data-driven uncertainty sets.

## 5. Benchmark and fault-injection literature

### AgentChaosBench
Zhang, Li, Tian, Bachras and Jacobsen, TRUST 2026, DOI: 10.1145/3843782.3844662; preprint https://arxiv.org/abs/2608.14680.

Reported scope: 275 sanitized traces from five heterogeneous agent applications and ten operational fault types; focus on runtime fault detection and localization from telemetry.

RACE implication: potentially useful for realistic fault traces, but diagnosis is not the same as recovery planning. Inspect license, data format, labels and task compatibility before adoption.

### ToolMisuseBench
Akshey Sigdel and Rista Baral, arXiv (April 2026). Exact bibliographic metadata and benchmark availability must be re-verified before final citation.

Reported scope in current research notes: deterministic, replayable tool faults, recovery and budget metrics.

RACE implication: inspect task-level fault labels and recovery baselines; do not assume compatibility.

## 6. Provisional novelty statement

The most defensible candidate is:

"RACE studies artifact-level recovery-plan optimization under joint initial-integrity uncertainty and action-conditioned stochastic recovery transitions with shared execution context, and evaluates robust feasibility when the planner's recovery-model parameters are uncertain."

This is a candidate positioning, not a verified first-of-its-kind claim.

## 7. Required next literature work

Before declaring novelty:
1. Read EDGAR full paper and compare its controller, objective and fault model.
2. Read PropUQ-MAS and UMAS full methods and identify whether either estimates uncertainty over recovery outcomes, not only artifact/answer reliability.
3. Inspect the 2026 hybrid workflow fault-tolerance paper and compare rollback semantics.
4. Review workflow checkpointing and reliability-aware scheduling surveys for selective recovery and stochastic cost optimization.
5. Search robust workflow recovery and reliability-constrained planning beyond the papers listed here.
6. Record search databases, exact query strings, date, inclusion/exclusion rules and duplicate handling. Until this is done, describe the review as targeted rather than systematic.
