# Literature Audit 8: Do Not Restart — Residual Completion for Stateful Agent Handoffs

## Bibliographic details

- Authors: Runzhi Deng, Yiming Zhong, Fang Zhao, Pan Zhou
- Title: Do Not Restart: Residual Completion for Stateful Agent Handoffs
- arXiv: 2609.13800v4
- Version audited: v4, 26 September 2026
- Primary source: https://arxiv.org/html/2609.13800
- Abstract: https://arxiv.org/abs/2609.13800

## 1. Research problem

The paper studies stateful handoffs in which a successor model must continue an ongoing tool-use trajectory.

Unlike a fresh request, the successor inherits:
- Accepted choices that must remain fixed.
- Realized external effects that must not be duplicated or undone.
- Open obligations that remain to be completed.

The authors formulate this as commitment-constrained residual completion.

## 2. Core contribution: Commitment-Frontier Residual Completion (CFRC)

CFRC introduces three stages:

1. Reached-State Contract Construction (RSCC).
2. Executable Residual Completion (ERC).
3. Checked Execution (CE).

The three principles are:
- Target before proposal.
- Whole proposal before authority.
- Live evidence before success.

The framework aims to prevent a successor from redefining the task, omitting unfinished obligations, duplicating accepted effects, or claiming success without evidence.

## 3. Formal problem definition

Let:
- q be the original request.
- tau_t be the accepted trajectory prefix.
- s_t be the reached live state.
- R_t be trusted native receipts.
- B_t be accepted choice bindings.
- K_t be receipt-backed realized effects.
- O_t be the semantic request-scoped obligations still open.

Residual completion seeks a continuation that:
1. Executes from the reached state.
2. Preserves accepted bindings and realized effects.
3. Completes every open obligation before claiming success.

The authors call a handoff point with fixed progress and unfinished work a commitment frontier.

## 4. RSCC: Reached-State Contract Construction

RSCC constructs a proposal-independent residual contract before querying the successor.

It:
- Grounds accepted choices and receipt-backed effects.
- Extracts verified entities, values, files, and receipt fields.
- Compares accepted progress with the original request.
- Derives the remaining obligations.
- Specifies admissible residual effects and interfaces.
- Validates and freezes the resulting contract.

On structured surfaces, candidate obligations are extracted deterministically from request intents and public tool schemas.

On conversational surfaces, an extraction prompt decomposes the original request relative to the accepted prefix.

Important limitation: freezing a contract prevents the successor from omitting encoded obligations, but it cannot recover an obligation missed during contract construction.

## 5. ERC: Executable Residual Completion

The successor authors the complete remaining continuation.

Where safe snapshotting is available, it works against an isolated replica of the reached state.

A deterministic bridge constructs a closed evidence-linked directed acyclic graph containing:
- Typed calls.
- Arguments.
- Dependencies.
- Source bindings.
- Obligation coverage.
- Effects.
- Required authority.
- Terminal response.

Dynamic arguments bind to their evidence source rather than a replica-time value.

The bridge does not invent or repair task actions. It records and normalizes supported structure and exposes missing obligation coverage before live execution.

## 6. CE: Checked Execution

CE validates the complete proposed graph against the frozen contract before granting live write authority.

Admission requires:
- Allowed interfaces and grounded arguments.
- Effects that preserve accepted progress.
- Coverage of every encoded obligation.
- Explicit dependency and evidence paths.

After admission:
- Calls execute in dependency order.
- Dynamic values are rebound to live predecessor receipts.
- Native receipts are checked against the expected effect.
- Success is accepted only when live evidence discharges every obligation.

A failed proposal before live execution may be retried against the same frozen contract within budget. A failure after a state-changing live call ends the current tenure; the system does not assume rollback.

## 7. Theoretical guarantee

The paper establishes conditional contract-relative partial correctness.

Under assumptions including faithful graph closure, sound schemas and checks, valid live evidence, and tenure isolation:
- Successfully realized prefixes preserve frozen progress.
- The proposed graph covers every encoded obligation.
- Returned suffixes satisfy the frozen contract.

The guarantee lifts to the original residual task only if RSCC completely constructs the obligation contract.

The authors do not claim that the constructor always captures every semantic obligation, that a valid successor proposal will always be found, or that a failed execution rolls back the environment.

## 8. Experimental environments

Five stateful tool-use surfaces:
1. STATE-Bench.
2. tau^2-Retail.
3. tau^2-Airline.
4. ToolSandbox.
5. Agent-Diff.

All methods use the same frozen tasks, public tool environment, and scorer.

CFRC accesses public action schemas, effect types, and native receipts, not simulator internals, reference outputs, or evaluator rewards.

## 9. Models and baselines

Primary model pairs:
- GPT-5.4-mini / GPT-5.5.
- GPT-5.6 Luna / Sol.

Cross-provider pairs:
- Luna / Sonnet 5.
- Luna / Gemini 3.7 Flash.
- Haiku 4.5 / Sol.

Baselines include:
- Cheap and strong full-task agents.
- StepWise.
- MTRouter.
- RouteLLM-BERT.
- FrugalGPT.
- AgServe-QAC.

Policies and operating points are fixed before test evaluation.

## 10. End-to-end results

For GPT-5.4-mini / GPT-5.5:
- Strong full-task GPT-5.5 macro accuracy: 69.6%.
- CFRC macro accuracy: 70.8%.
- CFRC mean per-surface cost: 34.6% of the strong anchor.

For Luna / Sol:
- Strong full-task Sol macro accuracy: 70.0%.
- CFRC macro accuracy: 70.8%.
- CFRC mean per-surface cost: 22.0% of the strong anchor.

Cross-provider results:
- Luna / Sonnet 5: within 0.5 macro points of its strong anchor at 26.0% cost.
- Luna / Gemini 3.7 Flash: within 0.5 macro points at 44.1% cost.
- Haiku 4.5 / Sol: trails its strong anchor by 5.0 points at 57.4% cost.

The authors report five-run means for CFRC and strong anchors.

## 11. Component ablation

The paper evaluates:
- Direct Takeover.
- Certified Direct, adding RSCC.
- Contract Plan, adding ERC.
- Full CFRC, adding CE.

For GPT-5.4-mini / GPT-5.5, macro results:
- Direct Takeover: 58.9% at $68.82.
- Certified Direct: 62.1% at $47.06.
- Contract Plan: 65.4% at $45.25.
- Full CFRC: 70.8% at $38.80.

The paper attributes additional quality and cost improvements to whole-graph admission before live writes.

## 12. Cost accounting

The paper reports cache-neutral provider expenditure across all agent calls, excluding user-simulator and evaluator roles.

The CFRC cost decomposition includes:
- Cheap prefix.
- Contract construction.
- Residual execution.

The authors report a mean of $7.76 per surface for the primary decomposition, including $3.08 cheap-prefix cost, $0.21 RSCC cost, and $4.48 ERC+CE cost.

This is end-to-end agent-side cost accounting. It is not a matched post-switch compute-budget comparison against a fresh restart.

## 13. Contract and execution audits

Reported audits:
- Accepted-binding correctness: 50/50.
- Persistent write obligation recall: 62/68 (91.2%).
- Ungrounded live-write false accept: 0/50.
- Unnecessary CE block: 2/43.
- Omission-related false completion: 2/50.
- CE interventions before first live write: 124/124.
- Rejection replay consistency: 43/43.

The authors acknowledge that six persistent write obligations were missed. Two omissions resulted in false completion.

The formal lift to the original residual task remains conditional on complete contract construction.

## 14. Routing and successor selection scope

The paper studies one handoff tenure at a time.

It uses a fixed supported-frontier rule and does not:
- Optimize a general model-routing policy.
- Choose among multiple successor models.
- Re-evaluate the desirability of already accepted commitments.
- Study recursive routing policies as its primary contribution.

The authors state that multi-tier cascades can compose with CFRC, but recursive routing policies are outside the immediate scope.

## 15. Relationship to Handoff Intelligence

Already directly addressed:
- Stateful successor takeover.
- Preserving accepted progress.
- Identifying unfinished obligations.
- Residual completion rather than restarting.
- Evidence-backed successor execution.
- Full-task and routing baselines.
- End-to-end cost accounting.
- Component ablations of the recovery mechanism.
- Multiple environments and model pairs.

These cannot independently support a novelty claim.

Not directly established by this paper:
- A multi-agent successor that delegates to multiple specialized agents.
- A controlled comparison of fresh restart versus multi-agent recovery at matched post-switch compute budgets.
- First-stage correctness-stratified recovery comparisons.
- Trigger-quality comparisons across oracle, confidence, and self-consistency policies.
- General routing among multiple successor architectures.

These are candidate distinctions, not verified novelty claims.

## 16. Important methodological limitations

- Formal correctness depends on complete residual contract construction.
- The paper reports 91.2% persistent write-obligation recall in its audited cohort.
- Omission-related false completion is reported in 2 of 50 audited episodes.
- It studies one handoff tenure at a time.
- Recursive routing and successor selection are outside its scope.
- Five-run means are used for CFRC and strong anchors.
- The paper does not enforce equal post-switch budgets for restart and residual-completion arms.

## 17. Audit conclusion

Do Not Restart substantially pre-empts generic state-preserving recovery, accepted-progress preservation, residual-task completion, and evidence-backed handoff claims.

The remaining candidate distinction is not simply "continue rather than restart." It would need to study a genuinely different decision or architecture, such as multi-agent successor recovery versus fresh restart under matched post-switch budgets, with first-stage correctness explicitly analyzed.

Even that distinction remains provisional until SWE-Router, HSC-Bench, and the other directly relevant routing and takeover literature are audited.

No novelty claim is approved at this stage.

## 18. Source-grounded evidence locations

Primary source: https://arxiv.org/html/2609.13800

- Abstract and Section 1: problem, motivation, and contributions.
- Section 2: related work and positioning.
- Section 3.1: residual-completion formulation and commitment frontier.
- Section 3.2: RSCC.
- Section 3.3: ERC.
- Section 3.4: CE.
- Section 3.5: conditional correctness guarantee.
- Section 4.1: end-to-end quality and cost.
- Section 4.2: component ablations.
- Section 4.3: contract and execution audits.
- Section 5: scope and limitations.
