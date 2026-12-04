# Results

Store immutable raw run logs, processed predictions, analysis outputs, and reports here when permitted by data and repository policy.

Recommended separation:
- raw_runs/ — unmodified run logs;
- predictions/ — normalized agent outputs;
- metrics/ — task-level and aggregate metrics;
- analysis/ — statistical scripts and generated tables;
- reports/ — pilot and main-study reports.

Every result must identify the exact configuration, benchmark version/split, model version, run IDs, and analysis code version.

Do not describe pilot results as confirmatory. Do not overwrite raw logs. Keep sensitive prompts, secrets, and private data out of committed artifacts.