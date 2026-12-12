# Prior Work Audit: What Do Agents Communicate?

## Paper
Title: What Do Agents Communicate? Characterizing Information Exchange in Multi-Agent Systems
Authors: Yong Jin Chun and Iftekhar Ahmed
arXiv: 2605.20548
URL: https://arxiv.org/abs/2605.20548

## Audit Objective
Determine whether this paper already establishes which information should be transferred between agents, how information removal affects performance, and whether its recovery method overlaps with our proposed handoff design.

## 1. Research Questions
- What are the paper's exact research questions?
- What information categories are identified?
- How are categories defined and annotated?

## 2. Experimental Design
- Which multi-agent architectures are evaluated?
- Which benchmarks and models are used?
- How are communication traces collected?
- Are upstream and downstream roles controlled?
- Is the initial agent's correctness measured?

## 3. Information Removal / Occlusion
- Which information categories are removed?
- Is removal performed independently or jointly?
- Is message length controlled?
- Are token budgets matched?
- Is the same execution checkpoint used?

## 4. Recovery Augmentation (CARA)
- What information does CARA add?
- How is essential information identified?
- Does it preserve evidence, reasoning, verification, uncertainty, or answer state?
- Is recovery evaluated on previously failed tasks?
- Is there a comparison against full trace and fresh restart?

## 5. Evaluation
- Which accuracy and cost metrics are used?
- Are initially correct and incorrect outputs separated?
- Are wrong-to-right and right-to-wrong transitions measured?
- Are results reported per information category?
- Are statistical tests and uncertainty intervals reported?

## 6. Limitations
- What limitations do the authors explicitly state?
- Which handoff conditions remain untested?
- Does the paper study SAS-to-MAS escalation specifically?
- Does it study matched post-switch budgets?

## 7. Overlap With Our Research

| Proposed experiment | Existing evidence | Degree of overlap |
|---|---|---|
| Fresh restart vs state handoff | | |
| Answer-only handoff | | |
| Summary handoff | | |
| Full-trace handoff | | |
| Selective handoff | | |
| First-stage correctness stratification | | |
| Matched post-switch budgets | | |
| Recovery transition analysis | | |

## 8. Evidence Log

| Claim | Exact section/page/table | Direct evidence or interpretation? |
|---|---|---|
| | | |
| | | |
| | | |

## 9. Audit Conclusion
- Existing contributions:
- Direct experimental overlap:
- Unexamined conditions:
- Required changes to our design:
- Remaining possible contribution:

Novelty status: NOT VERIFIED until full-paper and appendix audit is complete.

## 10. Full-paper audit: experimental setup and scope

Source: Chun and Ahmed, "What Do Agents Communicate? Characterizing Information Exchange in Multi-Agent Systems", arXiv:2605.20548v1, 19 May 2026.
Primary source: https://arxiv.org/html/2605.20548

### 10.1 Research questions and contributions

The paper asks:
- RQ1: What categories of information do agents exchange in multi-agent systems?
- RQ2: How does removing information categories impact multi-agent task performance?
- RQ3: Can enforcing essential information categories recover failed multi-agent tasks?

It studies five multi-agent configurations across six benchmarks, three task domains, and two open-source model backbones. The reported experiment set contains 4,133 samples.

### 10.2 Communication taxonomy

The authors identify five mutually exclusive span categories:
- C1 Answer: final answer or closest decision.
- C2 Reasoning: logical steps used to derive the answer.
- C3 Verification: assessment of reasoning and/or answer validity.
- C4 Reference: explicit reference to another agent's reasoning or answer.
- C5 Unchanged: explicit statement that the prior answer remains unchanged.

The categories are assigned at sentence-span level. The authors report 92% annotation accuracy and Cohen's kappa of 0.88 for their LLM annotator against a held-out human-labelled set.

### 10.3 Experimental architecture

The evaluated configurations are:
- Sequential Uniform (Seq-U)
- Sequential Role (Seq-R)
- Debate
- Collective Refinement with Majority Consensus (CR-MC)
- Collective Refinement with Simple Voting (CR-SV)

The systems use three agents and three interaction rounds. In sequential configurations, each subsequent agent receives the task instruction and the preceding agent's response. In collective refinement, prior responses are shared among agents.

The experiment is a multi-agent collaboration study. It does not describe a single-agent first attempt followed by a failure-triggered escalation into a multi-agent system. It does not compare a fresh restart against multiple handoff payloads from the same single-agent checkpoint.

### 10.4 Occlusion analysis

The authors remove one information category at a time from communication traces, replacing the selected spans with [MASK]. Other prompt instructions and non-target spans remain unchanged. A random span of equivalent average length is masked as a control.

The reported total is 247,980 occlusion runs. The paper reports that:
- Removing Answer (C1) can improve performance in some settings.
- Removing Reasoning (C2) can substantially degrade performance.
- Verification (C3) has task- and architecture-dependent effects.
- Reference (C4) and Unchanged (C5) can be important in particular collaboration protocols.

This establishes prior work on category-level communication ablation and context-dependent information utility. These concepts cannot be claimed as novel in the proposed research.

### 10.5 Outcome transitions and recovery

The authors partition sample outcomes before and after occlusion into:
- True–True (TT)
- True–False (TF)
- False–True (FT)
- False–False (FF)

They report that removing Answer and Unchanged information can yield more FT than TF outcomes in some settings. Therefore, analyzing transitions between correct and incorrect outcomes is not novel by itself.

The paper also proposes Category-Aware Recovery Augmentation (CARA). It enforces Reasoning (C2), Verification (C3), and, for agents receiving prior responses, Reference (C4). It uses prompt augmentation and response checks, with up to three retries. CARA is evaluated on selected TF and FF cases.

CARA is an important prior method for structured communication and recovery. The proposed research must distinguish its intervention from choosing what historical state to disclose when escalating a failed single-agent attempt.

### 10.6 What the paper does not establish

Within the evaluated setup and reported experiments, the paper does not establish:
- A failure-triggered transition from one completed SAS attempt to an MAS.
- A fresh-restart baseline against which handoff conditions are compared.
- A controlled comparison of no state, answer-only, summary, full trace, and selective handoff from the same first-stage checkpoint.
- Matched post-switch inference budgets across those alternatives.
- A paired counterfactual design that holds the first-stage attempt fixed while changing only the transferred state.
- A cost comparison of restart and alternative escalation payloads under matched post-switch budgets.

These are observations about the inspected paper's experimental design, not claims that no other paper has studied these questions.

### 10.7 Limitations stated by the authors

The authors identify:
- The information-category taxonomy may not be exhaustive.
- Results may depend on the selected multi-agent systems.
- Results may not generalize beyond the six datasets and two LLMs.
- Potential data leakage may exist, although the authors argue it affects methods equally in their relative comparisons.

The authors do not explicitly identify SAS-to-MAS escalation or handoff-payload selection as a limitation. Do not attribute this proposed research gap to the authors.

### 10.8 Overlap assessment

| Proposed experiment | Overlap | Audit assessment |
|---|---|---|
| Information-category taxonomy | Direct | Already studied |
| Category removal / occlusion | Direct | Already studied |
| Answer anchoring and harmful propagation | Direct / partial | Already studied in multi-agent communication |
| Correct-to-incorrect and incorrect-to-correct transitions | Direct | Already analyzed around occlusion |
| Structured communication enforcement | Direct | CARA |
| Single-agent failure-triggered escalation | Not demonstrated here | Potentially distinct |
| Fresh restart vs state handoff | Not demonstrated here | Potentially distinct |
| Answer-only vs summary vs full trace vs selective handoff | Not demonstrated here | Potentially distinct |
| Same-checkpoint paired counterfactuals | Not demonstrated here | Potentially distinct |
| Matched post-switch budgets and total cost | Not demonstrated here | Potentially distinct |

### 10.9 Audit conclusion

Novelty status: NOT VERIFIED.

This paper substantially narrows the defensible novelty claim. We must not claim that information categories, selective removal, answer anchoring, transition analysis, or structured communication recovery are new.

A narrower candidate contribution remains: a controlled study of what state should cross a failure-triggered SAS-to-MAS escalation boundary, comparing restart and alternative handoff payloads from a shared first-stage checkpoint under matched post-switch budgets, with explicit accounting for total cost and first-stage correctness.

This candidate is not yet a verified novelty claim. It must be checked against the other directly relevant literature, especially controlled upstream-message studies, information-bottleneck relay studies, and recent work on handoff representations.

### 10.10 Primary source locations checked

- Sections 2.1–2.4: experimental configurations, datasets, annotation and taxonomy.
- Sections 3.1–3.3: occlusion methodology, category effects, and outcome transitions.
- Sections 4.1–4.2: CARA intervention and recovery results.
- Section 6: author-stated limitations.
- Appendix A: dataset and resource details.
- Appendix B: agent communication templates.
- Appendix C: occlusion controls and additional results.
