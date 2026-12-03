# CIL-RB-v1 Benchmark Quality Checklist

## Item-level review rubric

Mark each criterion PASS, REVISE, or FAIL.

- [ ] One defensible gold answer is supported by the complete evidence.
- [ ] Every distractor is plausible to a competent but mistaken reasoner.
- [ ] Each distractor is contradicted, overconfident, or unsupported for a specific reason.
- [ ] The correct answer requires combining relevant evidence rather than matching one keyword.
- [ ] Time, scope, population, units, and denominators are consistent.
- [ ] The item does not require unstated domain policy or outside knowledge.
- [ ] Uncertainty and attribution limits are represented accurately.
- [ ] Options have comparable specificity and do not reveal the key through style or length.
- [ ] Evidence IDs and evaluator rationale are internally consistent.
- [ ] The task file contains no gold answer or evaluator-only annotation.

## Pilot revision r3 review log

| Task | Primary mechanism | Key | Main quality check |
|---|---|---:|---|
| CILR1-SWE-001 | Causal diagnosis | B | Added stable incoming-traffic evidence to distinguish retry amplification from traffic surge |
| CILR1-OPS-001 | Scope and reconciliation | C | Delivery, dispatch, and inspection explanations remain plausible but unverified |
| CILR1-SCI-001 | Evidence comparability | A | Separates pilot association, randomized primary endpoint, and unsupported subgroup claims |
| CILR1-SEC-001 | Attribution under missing evidence | D | Separates suspicious activity from confirmed compromise or exfiltration |
| CILR1-EXP-001 | Aggregation reversal | B | Separates descriptive aggregate rates from causal treatment effects |
| CILR1-FIN-001 | Contractual cutoff | C | Key depends on explicit acceptance condition and quarter-end status |
| CILR1-TEMP-001 | Temporal ordering | D | Distinguishes credential publication from first successful authentication |
| CILR1-SCOPE-001 | Measurement scope mismatch | A | Separates freshness and apparent authority from metric comparability |

## Important limitation

This is an expert-authored design audit, not empirical validation with human annotators or model pilot responses. Before using the benchmark for substantive claims, conduct independent annotation/review and a small pilot to detect ambiguity, unexpected interpretations, and ceiling effects.

## Answer-position distribution

For pilot r3: A=2, B=2, C=2, D=2. This is a balancing check, not a cue to preserve a fixed pattern in future benchmark batches.

## Revision r4: option-style control

The r4 wording pass aims to reduce obvious differences in option length and qualification. This is a design control, not proof that stylistic cues have been eliminated.

Before freezing the benchmark:
- [ ] Inspect option lengths and grammatical structure across every item.
- [ ] Ask independent reviewers to identify the best answer and explain their reasoning without seeing gold labels.
- [ ] Record reviewer disagreements and confidence.
- [ ] Pilot model responses to detect position, length, and wording preferences.
- [ ] Revise any item where the correct answer is identifiable mainly from cautious wording or option style.

