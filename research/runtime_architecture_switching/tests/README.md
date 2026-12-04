# Tests

Tests will be added alongside implementation.

Planned test categories:
- benchmark record parsing and schema validation;
- gold-label isolation from agent-visible inputs;
- checkpoint serialization and round-trip fidelity;
- equality of permitted information across experimental arms;
- treatment assignment and arm execution;
- resource accounting;
- output normalization and official scoring compatibility;
- failure and timeout handling;
- reproducibility and configuration hashing.

Tests should use mocked model responses by default. Live API tests must be explicitly marked and must not run in the standard unit-test suite.