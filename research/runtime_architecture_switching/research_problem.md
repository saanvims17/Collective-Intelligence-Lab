# Research Problem and Scope

## Working title

*Causal and Mechanism-Aware Evaluation of Runtime Architecture Switching in Multi-Agent LLM Systems*

## Problem context

A running single-agent LLM execution may reach a point where continuing with the same executor is no longer ideal. A system could instead replace the executor or switch to a parallel multi-agent architecture. Parallel agents may introduce independent perspectives or complementary reasoning, but may also introduce correlated errors, information propagation, aggregation failures, state-transfer loss, coordination overhead, and higher resource consumption.

An observed improvement after a switch does not by itself establish that the architecture change caused the improvement. The improvement could instead result from replacing the executor, presenting the task state again, changing the prompt/context, increasing the compute budget, or stochastic variation.

## Central research question

When an ongoing single-agent LLM execution is switched to a parallel multi-agent architecture, does the change produce an independent improvement in task reliability beyond the effects of continuing the original executor or restarting a fresh single-agent executor from the same captured state?

## Supporting research questions

- **RQ1 — Causal effect:** What is the effect of switching from C1 to C2 compared with continuing the original C1 execution?
- **RQ2 — Executor replacement:** How does switching to C2 compare with restarting C1 from the same captured state?
- **RQ3 — Error dependence and propagation:** How do dependence among agent errors and information propagation affect the reliability of C2?
- **RQ4 — Aggregation:** When does centralized aggregation improve or harm the final result?
- **RQ5 — State and resources:** How do state-transfer quality and computational overhead affect the net value of switching?
- **RQ6 — State-dependent effects:** Which observable checkpoint characteristics are associated with switching being beneficial or harmful?

## Scope of the first study

The initial study focuses on one transition:

- **C1:** one generalist LLM executor operating sequentially.
- **C2:** three independent parallel LLM agents followed by a centralized aggregator.

The first benchmark candidate is multi-hop evidence synthesis / question answering using MuSiQue. The benchmark choice is provisional until the actual data schema and checkpoint feasibility are inspected.

The initial design excludes external tools unless a benchmark or later protocol revision requires them. Tool use would add another source of variation and should be treated as a separate setting.

## Three experimental conditions

At an eligible checkpoint state S:

- **A — Continue C1:** the original executor continues.
- **B — Restart C1:** a fresh executor receives the standardized captured state.
- **C — Switch to C2:** three parallel agents and an aggregator receive the same permitted task information and captured state.

A is the continuation reference. B helps separate executor replacement/state re-presentation from the architecture change. C is the architecture-switch treatment.

## Candidate hypotheses

- **H1:** Switching from C1 to C2 changes final task correctness relative to continuing C1.
- **H2:** The effect of switching to C2 is distinguishable from restarting a fresh C1 executor with the same captured state.
- **H3:** The effect varies across observable checkpoint-state characteristics.

Mechanism-specific hypotheses should be written only after each mechanism has a precise operational definition and a corresponding measurement or intervention.

## Candidate contribution

1. A controlled estimate of the effect of switching an ongoing single-agent execution to a parallel multi-agent architecture.
2. A decomposition that distinguishes continuation, executor replacement/state restoration, and architecture switching.
3. A mechanism-aware analysis of dependence, propagation, aggregation, state transfer, and resource cost.
4. An evaluation of state-dependent treatment effects.
5. An optional adaptive switching policy, only if the causal and mechanism evidence supports it.

## Explicit non-claims

The project does not currently claim:
- that runtime single-agent-to-multi-agent adaptation is new;
- that causal evaluation of agent interventions is new;
- that error propagation or multi-agent aggregation failures are new topics;
- that the proposed three-arm design has been proven absent from all prior work;
- that any architecture is more reliable before experiments are run.

## Scope boundary

The primary outcome is task reliability/correctness under a defined resource protocol. Efficiency, evidence coverage, unsupported claims, latency, token use, and cost are secondary or complementary outcomes. A broader adaptive orchestrator is not part of the initial core contribution.