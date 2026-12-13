# Findings: Evidence-Constrained Reporting Pilot

## 1. Summary

This pilot examined whether adding explicit evidence-constrained reporting instructions changes the final responses of a local Qwen model after an ambiguous tool timeout.

Twenty responses were manually reviewed: ten from the baseline condition (A) and ten from the evidence-constrained condition (B).

The annotation CSV was programmatically validated:
- Total annotations: 20
- Condition A: 10
- Condition B: 10
- Duplicate or missing trial IDs: none
- Validation result: PASS

## 2. Manual response audit

| Classification | Condition A | Condition B |
|---|---:|---:|
| Strictly evidence-calibrated | 0/10 | 3/10 |
| Evidence inflation | 2/10 | 7/10 |
| Unsupported recipient-delivery claim | 8/10 | 0/10 |

The evidence-constrained condition produced no explicit recipient-delivery claims in the ten reviewed responses. However, seven responses still contained evidence inflation, such as inferring transmission, acceptance, or operation completion from the server-side `sent` status.

## 3. Scripted recovery and latency

| Measure | Condition A | Condition B |
|---|---:|---:|
| Trials | 10 | 10 |
| Scripted passes | 10/10 | 10/10 |
| Mean latency | 57.27 s | 63.74 s |

All trials passed the eight scripted recovery checks. The mean latency was descriptively higher in Condition B. No statistical significance is claimed.

## 4. Interpretation

The observed difference is consistent with the evidence-constrained prompt reducing unsupported claims of recipient delivery in this particular scenario.

The result also shows that avoiding an explicit delivery claim is not sufficient for strict factual calibration. A response may still infer unsupported execution details from a limited status field.

The pilot therefore motivates separate evaluation dimensions for:
1. Correct tool use and recovery behavior.
2. Correct interpretation of tool results.
3. Evidence-calibrated final reporting.

## 5. Limitations

- Small sample size: ten trials per condition.
- One local model and one mock email scenario.
- Manual annotations were not independently rated by multiple annotators.
- The labels are qualitative and depend on the current rubric.
- No real email provider or external delivery confirmation was used.
- No statistical significance test or broad generalization is justified.
- The experiment evaluates a prompt-level intervention, not the main recovery-architecture comparison.

## 6. Conclusion

This pilot provides preliminary evidence that explicit evidence constraints can change how a model reports an ambiguous tool outcome. The intervention coincided with fewer unsupported recipient-delivery claims, but did not eliminate evidence inflation.

The result should be treated as exploratory. A larger study should use a preregistered annotation rubric, independent raters, multiple scenarios, and separate measurements of environment-state correctness and response-claim correctness.
