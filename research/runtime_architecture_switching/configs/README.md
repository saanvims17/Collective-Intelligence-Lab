# Experiment Configurations

Store versioned, immutable configurations here after each design decision is approved.

A configuration should record:
- benchmark release and split;
- task sampling procedure and task IDs;
- model provider, exact model identifier/version, and endpoint/API version where relevant;
- decoding parameters;
- C1 system prompt and version/hash;
- C2 role prompts and aggregator prompt versions/hashes;
- context/state serialization version;
- checkpoint eligibility and trigger;
- iteration and token/resource limits;
- treatment arm and randomization metadata;
- retry, timeout, and failure-handling policy;
- evaluation version.

Never store API keys or secrets. Use environment variables and an example template with placeholders.