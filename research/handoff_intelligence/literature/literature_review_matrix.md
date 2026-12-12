# Literature Review Matrix

## Research Theme

Information transfer from a first-stage single-agent execution to a multi-agent system after escalation.

## Review Status

Initial literature scan — 12 December 2026.

This is a preliminary review, not a completed systematic literature review. Claims about missing experiments or unreported mechanisms must be verified against full papers, appendices, and available implementations.

---

## 1. Single-agent or Multi-agent Systems? Why Not Both?

- Authors: Mingyan Gao et al.
- Year: 2025
- Source: https://arxiv.org/abs/2505.18286
- Status: arXiv preprint.
- Relevance: Critical — directly studies SAS-to-MAS cascading.

### Contribution

Compares single-agent and multi-agent systems across agentic applications and proposes hybrid agent routing and agent cascading to balance accuracy and cost.

### Escalation mechanism

The cascade first sends a request to a single-agent system. Its output is evaluated for quality. If satisfactory, it is returned. Otherwise, the request is escalated to a multi-agent system.

### Information transfer

The paper establishes the SAS-to-MAS transition, but the exact treatment of the first-stage answer and intermediate reasoning must be inspected in its implementation and prompts. Do not assume that all four proposed handoff representations are compared.

### Budget accounting

The paper explicitly includes the cost of the first-stage SAS attempt and the expected cost of escalation in its cascade formula.

### Relevant findings

- Identifies downstream overload from excessive upstream information.
- Identifies propagation of errors through agent interaction paths.
- Describes correct intermediate reasoning being lost during summarization.
- Reports that cascade execution can improve accuracy while reducing cost relative to always using MAS.

### Limitation relevant to our research

The central contribution is hybrid SAS/MAS deployment and cost-efficient escalation. The initial scan has not established a controlled comparison of restart, answer-only, summary, and full-trace handoffs under matched post-switch budgets.

### Research implication

This paper prevents us from claiming novelty for SAS-to-MAS escalation, failure-triggered escalation, or sunk-cost accounting alone.

---

## 2. CascadeDebate: Multi-Agent Deliberation for Cost-Aware LLM Cascades

- Authors: Raeyoung Chang, Dongwook Kwon, Jisoo Lee, Nikhil Verma.
- Year: 2026.
- Venue: ACL 2026 Industry Track.
- Source: https://aclanthology.org/2026.acl-industry.93/
- arXiv: https://arxiv.org/abs/2604.12262
- Relevance: Critical.

### Contribution

Integrates selective multi-agent deliberation into cost-aware cascaded LLM systems.

### Escalation mechanism

Confidence-based routing activates lightweight agent ensembles for uncertain cases. Unresolved cases can advance to larger models or human experts.

### Information transfer

The initial inspection confirms the escalation architecture but does not establish a systematic ablation of first-stage handoff content.

### Budget accounting

Studies token and expert costs and uses online threshold optimization.

### Limitations relevant to our research

The initial scan identifies sequential latency, error propagation from prematurely accepted outputs, and limited diversity from homogeneous agents.

### Research implication

We must distinguish multi-agent deliberation at an escalation boundary from experimentally isolating what information the next tier receives.

---

## 3. MeterRouter: Budget-Aware Dynamic Routing for Multi-Agent Systems

- Authors: Yue Xu et al.
- Year: 2026.
- Source: https://arxiv.org/abs/2611.34327
- Relevance: High.

### Contribution

Dynamically constructs a multi-agent collaboration graph under a per-query monetary budget.

### Information transfer

Models communication edges, incoming information, previous agent observations, execution history, and accumulated state.

### Budget accounting

Tracks input tokens, output tokens, monetary cost, and remaining budget.

### Limitation relevant to our research

Its central problem is budget-aware MAS topology and model assignment, rather than the controlled comparison of information disclosure from a failed initial single-agent attempt.

### Research implication

We must account for communication volume and information transfer cost. Handoff content is not free.

---

## 4. ProgRouter: Online Progress-Guided Orchestration for Multi-Agent LLM Workflows

- Authors: Songyuan Li, Ahmed M. Abdelmoniem, Shiqiang Wang.
- Year: 2026.
- Venue: Findings of EMNLP 2026.
- Source: https://arxiv.org/abs/2608.25992
- Relevance: High.

### Contribution

Uses workflow progress, subtask completion, progress trends, and state quality to adaptively route LLM agents.

### Information transfer

The router uses evolving workflow-state representations. The exact relationship between its state representation and our four handoff conditions requires further inspection.

### Budget accounting

Optimizes progress and task quality under time and cost constraints.

### Research implication

A simple router comparison would be incremental. Our experiment must isolate the causal effect of handoff content rather than merely introduce state-aware routing.

---

## 5. Humanize MLE Agents: Multi-Agent Session Alternation Beyond Single-Agent Limits

- Authors: Changye Li et al.
- Year: 2026.
- Source: https://arxiv.org/abs/2610.13494
- Relevance: High.

### Contribution

Alternates agent sessions using a shared workspace while resetting context between sessions.

### Information transfer

Preserves work artifacts in a shared workspace while resetting conversational context. This is an important distinction between preserving external work and transferring internal reasoning traces.

### Evaluation

Evaluates long-horizon machine-learning engineering tasks on MLE-bench.

### Research implication

Our review must distinguish workspace persistence, context reset, and explicit reasoning-trace handoff.

---

## 6. MasRouter: Learning to Route LLMs for Multi-Agent Systems

- Authors: Yanwei Yue et al.
- Year: 2025.
- Venue: ACL 2025.
- Source: https://aclanthology.org/2025.acl-long.757/
- Relevance: High.

### Contribution

Introduces multi-agent system routing, including collaboration-mode determination, role allocation, and LLM routing.

### Information transfer

The initial scan establishes routing and collaboration decisions, but does not establish an experimental comparison of first-stage handoff representations.

### Research implication

Use as a routing baseline reference, not as evidence that handoff-content novelty has been established.

---

## 7. From Belief Entrenchment to Robust Reasoning in LLM Agents

- Authors: Jihwan Oh, Minchan Jeong, Jongwoo Ko, Se-Young Yun.
- Year: 2026.
- Venue: TACL 2026.
- Source: https://aclanthology.org/2026.tacl-1.58/
- Relevance: High.

### Contribution

Studies belief entrenchment in multi-agent debate and proposes diversity-oriented interventions.

### Information transfer

Focuses on prior beliefs and debate dynamics rather than the specific SAS-to-MAS escalation interface.

### Research implication

Supports the theoretical motivation for testing whether full-trace handoffs can increase anchoring and correlated reasoning.

---

## 8. Who Convinced Whom? Tracing How LLMs Change Their Minds in Multi-Agent Systems

- Authors: Arnesh Batra et al.
- Year: 2026.
- Source: https://arxiv.org/abs/2610.35930
- Relevance: High.

### Contribution

Studies how peer communication changes individual decisions and collective outcomes.

### Information transfer

Investigates the influence of peer answers, reasoning messages, and source attribution.

### Research implication

Provides a useful basis for measuring answer changes, agreement, and error correlation after information is shared.

---

## 9. Open Research Questions

1. Has any prior work compared no handoff, answer-only, summary, and full-trace transfer under a common first-stage checkpoint?
2. Has the effect of handoff content been isolated while holding the post-switch budget constant?
3. Are first-stage sunk costs consistently included in comparisons?
4. Does the best handoff depend on whether the first-stage answer is correct?
5. Does full-trace disclosure reduce independent agent exploration?
6. Can structured summaries preserve useful evidence while suppressing misleading intermediate conclusions?
7. How does the effect vary with the escalation trigger?

## 10. Preliminary Research Gap

The broad SAS-to-MAS cascade is established.

The effects of upstream information overload, summarization loss, and multi-agent belief entrenchment are also established research concerns.

A narrower candidate contribution is:

A controlled, paired evaluation of alternative first-stage information handoff representations during SAS-to-MAS escalation, with matched post-switch budgets, explicit sunk-cost accounting, and analysis conditioned on first-stage correctness.

This is a candidate gap, not a verified novelty claim.

## 11. Next Literature Review Tasks

- Read the full methodology and appendix of Single-agent or Multi-agent Systems? Why Not Both?
- Inspect its agent cascade implementation and prompts.
- Read the complete CascadeDebate methodology.
- Inspect MeterRouter's state and communication representations.
- Read ProgRouter's workflow-state design.
- Examine Humanize MLE Agents' shared-workspace handoff mechanism.
- Review literature on anchoring, belief entrenchment, and independent reflection.
- Search for papers directly comparing context reset, answer transfer, summary transfer, and full-trace transfer.
- Record exact evidence and page/section references before finalizing the research gap.

## 12. Novelty Decision

Status: NOT YET VERIFIED.

No claim of being the first study of handoff content, context transfer, or SAS-to-MAS escalation is permitted until the remaining literature and implementation audit is complete.
