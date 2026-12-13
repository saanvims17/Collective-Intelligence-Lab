# Phase 78F — Architecture Capability Modeling, Feasibility Constraints, and Initial Architecture Selection

**Status:** Design specification complete; implementation not started  
**Research area:** Runtime Architecture Switching (RAS)  
**Branch:** research/race-v2-stochastic-simulator  
**Inputs:** Phases 78A–78E

## 1. Purpose and research relationship

This phase defines how RAS represents the capabilities and operational constraints of candidate execution architectures, determines which architectures are feasible for a task, and selects an initial architecture before execution begins.

Initial selection is only the first decision in an adaptive runtime. It must be distinguished from later runtime re-evaluation and switching. The selector chooses an appropriate starting configuration from information available before execution; the runtime policy may later reconsider that choice using observations gathered during execution.

The central research question remains:

> Can an orchestrator adaptively select and switch execution architectures during task execution, based on task requirements and observed execution conditions, to improve task reliability while controlling computational cost?

This phase contributes the initial-selection and feasibility foundation without narrowing the research to static architecture selection. Partial-execution recovery remains a supporting reliability investigation. The fixed C1/C2 four-condition experiment remains separate from the adaptive RAS system.

### 1.1 Objectives

1. Define architecture capability descriptors independently of provider/model configuration.
2. Define task requirement descriptors and the evidence needed to assess fit.
3. Specify hard feasibility constraints and soft suitability dimensions.
4. Define capability matching, compatibility, and uncertainty handling.
5. Specify initial architecture selection and deterministic fallback behavior.
6. Separate architecture selection from model/provider selection.
7. Preserve the distinction between initial selection, runtime switching, and recovery.
8. Establish evaluation criteria and implementation gates.

### 1.2 Non-goals

This phase does not:
- implement architecture adapters, selectors, or policies;
- establish empirically optimal architecture rankings;
- assume parallel or multi-agent execution is inherently better;
- assume every task can be decomposed into independent subtasks;
- authorize transitions or override the safety gate;
- modify the fixed FourConditionRunner or its experimental arms;
- change existing OpenAI-specific executors, aggregators, or frozen pilot configuration.

## 2. Architecture catalog and capability model

The architecture catalog describes execution topologies and their operational contracts. It must not encode one specific model or provider as the identity of an architecture.

Candidate architecture families retained from the master RAS blueprint:

| ID | Architecture | Structural description |
|---|---|---|
| A1 | Single-Agent | One sequential execution owner performs reasoning and tool use |
| A2 | Parallel Multi-Agent | Multiple independent branches execute bounded work concurrently, followed by coordination/aggregation |
| A3 | Hierarchical Multi-Agent | A supervisor decomposes, delegates, monitors, and integrates subordinate work |
| A4 | Specialized Multi-Agent | Role- or capability-specialized agents collaborate through defined handoffs and integration |

These are candidate families, not assumptions that every implementation in a family has identical capabilities. Each registered architecture implementation requires its own descriptor and version.

### 2.1 Architecture descriptor

A candidate descriptor should include:

- architecture_id and architecture_family;
- implementation_id and implementation_version;
- lifecycle protocol version and supported operations;
- topology description and coordination pattern;
- supported task/operation classes;
- decomposition and parallelization capabilities;
- context/state import-export capabilities;
- pause, quiescence, resume, cancellation, and shutdown guarantees;
- tool and external-effect handling capabilities;
- concurrency and branch limits;
- resource requirements and capacity constraints;
- failure-containment and recovery properties;
- observability and telemetry coverage;
- migration compatibility declarations;
- known limitations and unsupported features;
- validation status and evidence references.

The descriptor must distinguish declared capabilities from empirically validated capabilities. A declaration is a claim by an adapter; validation evidence establishes behavior under a defined test protocol.

### 2.2 Capability dimensions

Capability modeling should cover at least these dimensions:

| Dimension | Questions |
|---|---|
| Task execution | Which task types and operation patterns can this architecture execute? |
| Decomposition | Can it split work into bounded, independently verifiable subtasks? |
| Parallelism | Can independent branches run concurrently without violating dependencies? |
| Coordination | What synchronization, aggregation, and conflict-resolution mechanisms exist? |
| Specialization | Can distinct roles or capabilities be assigned and composed? |
| Context capacity | What context/state sizes and formats can it accept? |
| State portability | Can it import/export the state required for continuation or migration? |
| Lifecycle control | Can it pause safely, quiesce, resume, cancel, and report terminal status? |
| Side-effect control | Can it track, fence, deduplicate, or reconcile external operations? |
| Reliability | What failure isolation and recovery guarantees are validated? |
| Observability | Which operation, branch, progress, and resource signals are available? |
| Resource profile | What concurrency, latency, token, compute, and coordination costs are expected? |
| Safety constraints | What tool permissions, data boundaries, and execution restrictions can it enforce? |

A capability descriptor should express support as one of:
- SUPPORTED_VALIDATED;
- SUPPORTED_DECLARED;
- PARTIAL;
- UNSUPPORTED;
- UNKNOWN.

Unknown must not be treated as supported. Declared but unvalidated capabilities may be permitted only under an explicitly defined non-confirmatory or restricted operating mode.

### 2.3 Architecture and model/provider are orthogonal

Architecture describes how execution is organized; model/provider describes the inference engine used by one or more architecture components.

Represent them as separate configuration dimensions:

    Architecture configuration:
        architecture_family
        implementation_id
        topology
        coordination protocol
        lifecycle adapter

    Model/provider configuration:
        component_role
        provider_id
        model_id
        model_version
        context limit
        capability profile
        pricing/usage profile

A2 may use one model across branches or different models per branch. A3 may use a stronger supervisor and smaller child models. Those are model-allocation choices within an architecture, not different architecture families.

The action space must preserve:
- ArchitectureSwitch;
- ModelSwitch;
- JointSwitch.

A model/provider failure should not automatically be classified as an architecture mismatch.

## 3. Task requirement model

Architecture selection requires an explicit representation of what the task needs. The selector must not infer requirements solely from task length or a vague difficulty label.

### 3.1 Task requirement descriptor

Candidate task descriptor fields:

- task_id and task_family/version;
- task specification and success criteria references;
- required capabilities;
- optional capabilities;
- prohibited capabilities or execution modes;
- dependency graph and ordering constraints;
- decomposition opportunities and independence evidence;
- required tools and permissions;
- context/data volume estimates;
- expected output structure and validation method;
- state durability and external-effect requirements;
- latency deadline or service-level constraints;
- resource budget and cost ceiling;
- uncertainty/quality tolerance;
- privacy, safety, and data-residency constraints;
- requirement provenance and confidence;
- task descriptor version.

Requirements should be traceable to task specification, benchmark metadata, policy constraints, or an explicit inference method. Inferred requirements must carry uncertainty and provenance.

### 3.2 Requirement classes

Separate:

1. **Mandatory requirements:** violation makes an architecture infeasible.
2. **Conditional requirements:** apply only if a task condition is present.
3. **Preferred capabilities:** improve suitability but are not necessary.
4. **Prohibited properties:** architecture or configuration must not exhibit them.
5. **Unknown requirements:** insufficient evidence; may require clarification or conservative selection.

Examples:
- A task requiring a non-idempotent external operation with safe continuation may mandate effect tracking and ownership fencing.
- A task with genuinely independent subtasks may benefit from parallel execution.
- A task requiring tightly coupled sequential reasoning may not benefit from parallel decomposition.
- A task exceeding one model's context capacity may require retrieval, hierarchical decomposition, or another validated strategy; it does not automatically require multi-agent execution.

### 3.3 Decomposability is evidence-based

Represent decomposability with explicit attributes:
- candidate subtask count and definitions;
- dependency density and critical path;
- independence/overlap estimates;
- merge and reconciliation complexity;
- independent validation availability;
- expected coordination overhead;
- risk of inconsistent shared-state mutation.

A task should not be marked parallelizable merely because it can be divided into multiple prompts. Parallel work is useful only when subtask independence, integration, and validation justify its overhead.

## 4. Hard feasibility versus soft suitability

The selector must first determine whether an architecture can safely and validly execute the task. Only feasible candidates should be ranked by expected suitability.

### 4.1 Hard constraints

Candidate hard constraints include:

- required capability is unsupported or unknown under the applicable assurance mode;
- required tool or permission is unavailable;
- prohibited data handling or execution mode would be violated;
- context/state cannot be represented or transferred within validated limits;
- required lifecycle controls are absent;
- external effects cannot be safely tracked where the task requires it;
- concurrency exceeds available or permitted capacity;
- budget ceiling cannot be respected under conservative cost bounds;
- deadline cannot be met under defensible latency bounds;
- architecture implementation or adapter version is incompatible;
- required observability is absent for a safety-critical task;
- architecture is disabled, unhealthy, or not approved for the deployment.

A hard constraint must have a reason code, evidence reference, and version. Do not hide infeasibility inside a low suitability score.

### 4.2 Soft suitability dimensions

For candidates that pass hard constraints, estimate:

- expected task-success likelihood;
- expected task quality;
- expected execution cost;
- expected latency;
- expected coordination overhead;
- expected recovery burden;
- state portability and transition readiness;
- observability quality;
- uncertainty of the above estimates.

The estimates must be task-family and deployment aware. If evidence is insufficient, represent the estimate as unknown or broad uncertainty rather than assigning an arbitrary precise value.

### 4.3 Feasibility predicate

Let task requirements be T, candidate architecture be a, deployment constraints be D, and assurance mode be m. Define:

    Feasible(a | T, D, m) =
        RequirementsSatisfied(a, T, m)
        AND PermissionsSatisfied(a, T, D)
        AND LifecycleCompatible(a, T)
        AND ResourceFeasible(a, T, D)
        AND SafetyConstraintsSatisfied(a, T, D)
        AND VersionCompatible(a, T, D)

This is a conceptual predicate. Each term must resolve to a documented rule and evidence. Unknown results require explicit conservative handling; they must not silently evaluate to true.

### 4.4 Assurance modes

Capability evidence may be treated differently depending on the environment:

- **Confirmatory/research mode:** only validated capabilities and frozen versions count as established.
- **Development mode:** declared capabilities may be explored with explicit warnings and bounded tasks.
- **Restricted production mode:** unknown capabilities are excluded where they affect safety, state integrity, or external effects.

The exact modes and admission rules are deployment decisions. A mode change must be traced and must not retroactively relabel previous evidence.

## 5. Capability matching and evidence quality

A capability match should be a structured result, not a single boolean detached from its basis.

### 5.1 Match record

Candidate CapabilityMatch:

- task requirement ID;
- architecture capability ID;
- status;
- hard/soft classification;
- evidence type and reference;
- implementation/version tested;
- test conditions and date;
- confidence/uncertainty metadata;
- known limitations;
- assessor or validation procedure version.

### 5.2 Evidence hierarchy

For research-grade selection, distinguish:
1. independently validated implementation behavior under a relevant test;
2. repeatable internal validation with recorded protocol;
3. implementation declaration or documentation;
4. heuristic inference from architecture family;
5. unknown/no evidence.

Evidence relevance depends on task family and deployment conditions. A capability validated on small synthetic tasks may not be validated for long-running tasks with external side effects.

### 5.3 Compatibility matrix

Maintain a versioned matrix linking task requirement classes to architecture implementation capabilities. It should record:
- supported task families;
- validated task-size and resource ranges;
- state/lifecycle guarantees;
- failure conditions;
- prohibited combinations;
- validation protocol and evidence references.

The matrix is not a universal ranking. It is a traceable compatibility and evidence registry.

## 6. Initial architecture selection

Initial selection occurs before the logical execution begins, using the task descriptor, available architecture catalog, deployment constraints, and evidence available at that time.

### 6.1 Selection pipeline

    Task specification
          |
          v
    Task requirement characterization
          |
          v
    Architecture catalog/version snapshot
          |
          v
    Hard feasibility filtering
          |
          v
    Capability and evidence matching
          |
          v
    Cost / latency / quality estimation
          |
          v
    Uncertainty and risk assessment
          |
          v
    Initial architecture selector
          |
          v
    Independent safety / admission checks
          |
          v
    Selected architecture initialization
          |
          v
    Readiness validation and ownership activation

The selector proposes a candidate. Admission/safety checks remain independent. If initialization fails, the system must not silently claim that selection succeeded.

### 6.2 Candidate objective

For feasible architecture a, a candidate utility can be expressed as:

    U0(a | T) =
        E[Q_task | a, T]
        - lambda * E[C_total | a, T]
        - mu * E[L_task | a, T]
        - rho * Risk(a | T)

where:
- Q_task is task quality or success utility;
- C_total includes execution, coordination, migration (zero for initial selection unless setup cost applies), and expected recovery cost;
- L_task is latency;
- Risk captures explicitly defined operational/safety risk not already enforced as a hard constraint;
- lambda, mu, rho reflect predeclared objective priorities.

This is a candidate formulation, not a finalized reward function. Avoid double-penalizing risk already represented by hard constraints. Units and normalization must be explicit before terms are combined.

If the research objective is multi-objective, retain the Pareto frontier rather than forcing all trade-offs into one scalar. Report success, quality, cost, latency, and risk separately.

### 6.3 Uncertainty-aware selection

For each feasible candidate, preserve:
- point estimate where justified;
- interval/distribution or qualitative uncertainty;
- evidence volume and subgroup coverage;
- out-of-distribution status;
- confidence/calibration metadata;
- assumptions and missing inputs.

A conservative selector may use lower confidence bounds on success and upper bounds on cost/latency, but only when the bounds have defensible statistical meaning. Otherwise use transparent risk categories and conservative fallback rules.

Do not choose a more complex architecture merely because its uncertain point estimate is higher.

### 6.4 Tie-breaking and fallback

Specify deterministic tie-breaking, for example:
1. satisfy all mandatory requirements;
2. prefer validated over declared-only capability evidence;
3. prefer lower expected total cost among candidates with comparable quality and risk;
4. prefer lower operational complexity when evidence is otherwise equivalent;
5. use a stable architecture ID/version ordering as final deterministic tie-break.

If no architecture is feasible:
- do not launch an unqualified default;
- report the unsatisfied requirements and reason codes;
- consider task clarification, capability provisioning, a safe reduced-scope plan, or abstention/human review;
- preserve the task and selection trace.

A fallback to A1 may be reasonable only if A1 independently passes the same feasibility and safety checks. It is not a universal safe default.

## 7. Initial selection versus runtime switching

This boundary is central to the research.

| Dimension | Initial selection | Runtime architecture switching |
|---|---|---|
| Timing | Before task execution | During an active logical execution |
| Evidence | Task descriptor, catalog, prior validated data, deployment state | Initial evidence plus runtime observations and execution history |
| State migration | Usually no in-flight task state | Requires Phase 78C migration and ownership protocol |
| Objective | Choose suitable starting point | Improve expected remaining outcome net of switching cost/risk |
| Trigger | Task requirements and initial constraints | Monitor evidence, deterioration, opportunity, uncertainty |
| Evaluation | Initial choice quality | Value of adaptation and transition behavior |

A strong task-start selector does not establish runtime adaptation. To test the central RAS question, adaptive policies must be compared against task-start selection and fixed-architecture baselines under comparable budgets and task splits.

### 7.1 No hindsight in initial selection

The initial selector may use only information available before execution. It must not use:
- eventual task success/failure;
- future execution traces;
- post-hoc evaluator labels;
- features computed using future observations;
- test-set outcomes used to tune the selection rule.

Record the input snapshot, catalog version, policy version, and data cutoff.

### 7.2 Runtime policy remains separate

After execution begins, the runtime policy consumes Phase 78D snapshots and Phase 78E monitoring assessments, then evaluates whether to continue, recover, switch architecture, switch model/provider, jointly switch, or abstain. It must account for migration cost and risk as specified in later policy/transition phases.

The initial selector must not become a hidden runtime policy, and the runtime policy must not rewrite the historical initial-selection decision.

## 8. Architecture capability profiles: candidate design

The following table is a conceptual comparison of likely structural properties, not a claim that every implementation has these properties.

| Dimension | A1 Single-Agent | A2 Parallel | A3 Hierarchical | A4 Specialized |
|---|---|---|---|---|
| Sequential reasoning | Native | Per branch; integration required | Supervisor and child stages | Role-dependent |
| Independent parallel work | Limited | Core pattern | Possible through delegation | Possible across roles |
| Explicit decomposition | Within one agent | Required for useful parallelism | Core pattern | Role/task assignment |
| Coordination overhead | Usually lower | Join and aggregation | Supervisor/delegation | Handoff and integration |
| Shared-state complexity | Lower | Potentially high | Supervisor/child state | Role-specific state |
| Failure isolation | Limited by one execution | Branch-level possible | Child/supervisor boundaries | Specialist boundaries |
| Integration burden | Internal | Aggregation/reconciliation | Supervisor synthesis | Cross-role synthesis |
| State migration complexity | Depends on local state | Branch and join state | Hierarchy and delegation state | Role and handoff state |
| Observability needs | Step-level | Branch-level and aggregate | Supervisor/child | Role/handoff |
| Typical risk | Serial bottleneck | Duplication/conflict | Supervisor bottleneck | Handoff mismatch |

Use this matrix as a hypothesis-generating profile. Actual capability decisions require implementation-specific validation.

### 8.1 Candidate task-fit hypotheses

Potential hypotheses to validate:
- A1 may be efficient for bounded tasks with low decomposition benefit and limited coordination needs.
- A2 may help tasks with independent, verifiable subtasks when parallel benefit exceeds synchronization and integration costs.
- A3 may suit tasks requiring decomposition, dependency management, and centralized synthesis, provided supervisor overhead does not dominate.
- A4 may help tasks requiring distinct validated capabilities or role-specific evaluation, provided handoff and integration are reliable.

These are conditional hypotheses, not universal rules or empirically established rankings.

## 9. Resource feasibility and capacity reservation

Initial selection must consider not only expected cost but whether the required resources can actually be provisioned.

### 9.1 Resource dimensions

- provider/model quota and rate limits;
- token/context limits;
- maximum concurrent calls/branches;
- tool/API concurrency and permissions;
- memory and compute availability;
- execution deadline;
- monetary or token budget;
- event-store and trace capacity;
- migration/continuation reserve where required.

### 9.2 Reservation versus estimate

Distinguish:
- estimated resource requirement;
- available capacity;
- requested reservation;
- confirmed reservation;
- realized consumption;
- released capacity.

A cost estimate does not reserve quota. A reservation does not prove the work consumed that amount. The budget guard remains the enforcement authority; the selector consumes its feasibility information but cannot bypass it.

### 9.3 Conservative bounds

Where resource estimates are uncertain, use conservative bounds appropriate to the risk. For example, a parallel architecture may have a lower expected wall-clock latency but a higher tail cost due to retries and aggregation. Both dimensions must be represented.

Do not compare a single-agent mean cost with a multi-agent best-case latency and call that a fair trade-off.

## 10. Selection trace and reproducibility

Every initial selection attempt must be reconstructable.

Candidate InitialSelectionTrace fields:
- selection_id, task_id, logical_execution_id;
- task descriptor version and input snapshot ID;
- architecture catalog snapshot/version;
- deployment constraint snapshot;
- capability match records and evidence references;
- hard feasibility results and exclusion reason codes;
- candidate quality/cost/latency/risk estimates;
- estimator versions and uncertainty metadata;
- objective weights or Pareto configuration;
- selected proposal or abstention;
- tie-break explanation;
- independent admission/safety decision;
- resource reservation references;
- initialization/readiness outcome;
- selector version, configuration digest, timestamp.

Preserve rejected candidates and their reasons. This is necessary to audit selection bias and compare the selector with alternative policies.

Do not record hidden chain-of-thought, credentials, or unnecessary sensitive task content. Structured reasons and feature provenance are sufficient.

## 11. Evaluation design

Initial selection quality and runtime adaptation value require distinct estimands.

### 11.1 Initial selector evaluation

Evaluate:
- feasibility classification precision/recall;
- rate of selecting an architecture that fails mandatory requirements;
- task success and quality by selected architecture;
- cost, latency, and resource utilization;
- selection abstention and no-feasible-candidate rates;
- initialization/readiness failure rate;
- calibration of predicted quality, cost, and latency;
- subgroup performance by task family and deployment condition.

Use task/run-level splits and ensure the selector's input contains only pre-execution information.

### 11.2 Comparator policies

Candidate initial-selection baselines:
- fixed A1;
- fixed A2;
- fixed A3;
- fixed A4;
- simple rule-based task descriptor selector;
- evidence-aware selector.

Only architectures feasible for the task should be included in a valid comparison. Report infeasible baselines separately rather than silently dropping their failures.

### 11.3 Adaptive RAS evaluation

The central RAS evaluation must compare adaptive runtime policies with:
- the best feasible fixed-architecture baseline under the same information and budget assumptions;
- a task-start architecture selector that cannot switch after execution begins;
- relevant fixed model/provider allocation baselines where model switching is studied.

Measure the incremental benefit and cost of runtime adaptation. Include switch overhead, transition failures, abandoned work, and side-effect reconciliation.

The fixed C1/C2 four-condition experiment has a different intervention and estimand; it must not be represented as an adaptive RAS selector or runtime-policy evaluation.

### 11.4 Avoid selection leakage and unfair comparisons

- Freeze selector versions before held-out evaluation.
- Split by task identity/family as appropriate to prevent near-duplicate leakage.
- Keep task difficulty and benchmark versions consistent across arms.
- Use comparable budget definitions and report realized usage.
- Include initialization and coordination overhead.
- Report confidence intervals and task-family breakdowns.
- Distinguish predictive accuracy from causal benefit of the selected architecture.

## 12. Contract tests and failure-injection requirements

| Test area | Scenario | Expected behavior |
|---|---|---|
| Descriptor schema | Missing architecture identity/version | Reject descriptor |
| Capability status | Required capability UNKNOWN | Treat as unsupported under strict mode |
| Evidence | Declared capability without validation | Preserve declared-only status |
| Requirement mapping | Mandatory requirement unsupported | Exclude candidate with reason |
| Conditional requirement | Condition absent | Do not apply irrelevant constraint |
| Prohibited property | Candidate violates task prohibition | Mark infeasible |
| Context | Required state exceeds validated capacity | Reject or require an approved alternative |
| Decomposition | No independent subtasks | Do not assume A2 benefit |
| Resource | Concurrency reservation unavailable | Mark candidate infeasible or defer |
| Budget | Conservative cost bound exceeds ceiling | Reject candidate or abstain |
| Deadline | Defensible latency bound exceeds deadline | Mark infeasible or expose uncertainty |
| Model separation | Same architecture, different model | Do not classify as architecture switch |
| Selection leakage | Future outcome included as feature | Reject invalid input snapshot |
| Tie-breaking | Equivalent candidate estimates | Deterministic result |
| No feasible candidate | All candidates fail hard constraints | Abstain with reason codes |
| Initialization | Selected architecture fails readiness | Record failure; do not mark execution active |
| Catalog update | Descriptor changes after selection | Preserve original catalog snapshot |
| Evidence expiry | Validation outside approved validity window | Downgrade or require revalidation |
| Trace | Rejected candidates omitted | Fail trace completeness check |
| Safety | Selector proposes prohibited architecture | Independent gate rejects |

Failure injection should include missing catalog entries, stale capability metadata, unavailable providers, quota exhaustion, invalid reservations, architecture adapter version mismatch, initialization timeout, and resource-estimator underprediction.

## 13. Implementation sequence and dependency gates

Implementation requires explicit approval and must remain isolated within the RAS package.

1. **Architecture descriptor contract:** define stable IDs, versions, lifecycle capabilities, and evidence status.
2. **Task requirement contract:** represent mandatory, conditional, preferred, prohibited, and unknown requirements.
3. **Capability registry:** register architecture implementations and validation evidence.
4. **Compatibility evaluator:** implement hard constraints and structured reason codes.
5. **Resource feasibility interface:** read capacity and budget information without bypassing the budget guard.
6. **Candidate estimator interface:** provide task-specific quality, cost, latency, and uncertainty estimates.
7. **Initial selector:** implement deterministic, traceable selection and abstention.
8. **Admission/readiness integration:** validate independent safety and successful initialization before ownership activation.
9. **Offline evaluation:** compare feasible fixed and selector baselines on held-out tasks.
10. **Runtime boundary:** expose selected architecture and selection trace to the later RAS orchestrator without embedding runtime switching in the initial selector.

Do not register an architecture as validated based only on a successful smoke test. Validation scope, task family, resource range, failure conditions, and protocol version must accompany the evidence.

## 14. Open decisions

1. Which concrete implementations instantiate A1–A4 in the research environment?
2. Which task families have reliable requirement descriptors and success criteria?
3. What evidence threshold qualifies a capability as validated?
4. How long is capability evidence valid before revalidation?
5. Which task characteristics predict useful decomposition, and how are they measured without leakage?
6. Which resource and latency estimators have defensible uncertainty bounds?
7. Should selection use a scalar utility, constrained optimization, or Pareto ranking?
8. What is the conservative policy for declared-but-unvalidated capabilities?
9. Which deployment constraints are static and which require live capacity queries?
10. How should architecture initialization failures affect subsequent selection attempts?
11. What is the minimum set of architecture families needed for a meaningful first adaptive-policy evaluation?
12. How will architecture-specific configuration and model allocation be held constant or varied in controlled experiments?

These are unresolved research and engineering choices. This specification does not assert that one architecture is universally optimal.

## 15. Boundaries and protected components

- Design specification only; no source-code changes, tests, pilots, or experiments are authorized.
- Preserve the central Runtime Architecture Switching research question.
- Initial architecture selection is not the same as runtime architecture switching.
- Keep model/provider selection separate from architecture selection.
- Keep partial-execution recovery as a supporting reliability investigation.
- Keep the fixed FourConditionRunner and C1/C2 causal study separate from adaptive RAS.
- Do not modify or overwrite the existing OpenAI-specific executor, aggregator, or frozen OpenAI pilot configuration.
- If local Ollama support is later approved, add isolated provider-specific files/tests using provider-agnostic interfaces.
- Preserve untracked files and unrelated research work.
- The selector proposes; independent admission/safety checks authorize; the transition/runtime components execute.
- Do not claim capability validation or selector performance until supported by implementation and independent evaluation.

## 16. Phase conclusion

Phase 78F defines a versioned architecture capability model, task requirement descriptors, hard feasibility constraints, soft suitability dimensions, capability evidence quality, resource admission, uncertainty-aware initial selection, deterministic fallback/abstention, and traceable evaluation.

The key distinction is between **choosing where execution starts** and **deciding whether execution should change while it is running**. Initial selection provides a necessary baseline and starting configuration; it does not demonstrate the central RAS contribution. Runtime adaptation must later use causally valid monitoring evidence, account for transition costs and risks, and be evaluated against strong fixed and task-start baselines.

**Phase status:** Design specification complete. No source code, tests, pilots, or experiments are claimed.

**Next:** Phase 78G — Runtime Action Space, Decision Policy, and Action-Value Estimation.
