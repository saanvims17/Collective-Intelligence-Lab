# Source Code

Implementation is intentionally deferred.

Do not add experiment runners until Phase 3 (formal contribution), Phase 4 (causal methodology), and Phase 5 (experimental design) are sufficiently specified.

Planned modules, subject to design approval:
- benchmark loader and schema validation;
- C1 executor and observable event logger;
- checkpoint/state capsule serializer;
- C1 restart and C2 switch adapters;
- treatment assignment and run orchestration;
- resource and latency accounting;
- official benchmark evaluation adapter;
- analysis and reporting.

Reuse existing CIL infrastructure only after reviewing it for compatibility. Keep this research track's experimental protocol and outputs isolated.