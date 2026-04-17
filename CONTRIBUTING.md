# Contributing to LazyGate 😴

First off, thank you for considering contributing to LazyGate! It's people like you that make LazyGate such a great tool.

## How Can I Contribute?

### Reporting Bugs
This section guides you through submitting a bug report for LazyGate. Following these guidelines helps maintainers and the community understand your report, reproduce the behavior, and find related reports.

- Use a clear and descriptive title for the issue to identify the problem.
- Describe the exact steps which reproduce the problem in as many details as possible.
- Provide specific examples to demonstrate the steps.

### Suggesting Enhancements
This section guides you through submitting an enhancement suggestion for LazyGate, including completely new features and minor improvements to existing functionality.

- Use a clear and descriptive title for the issue to identify the suggestion.
- Provide a step-by-step description of the suggested enhancement in as many details as possible.
- Describe the current behavior and explain which behavior you expected to see instead and why.

### Pull Requests
1. Fork the repo and create your branch from `main`.
2. If you've added code that should be tested, add tests. 
3. Ensure the test suite passes (`python tester_agent.py` or `pytest tests/`).
4. Make sure your code adheres to standard Python styling (PEP 8).
5. Issue that pull request!

## Test Coverage
LazyGate comes with an internal AI-driven `tester_agent.py` that intrinsically scans `config.yaml` to ensure all declared workload profiles are bounded by tests. Whenever adding a new load profile heuristic or modifier, make sure to execute the agent or write native integration checks in `tests/test_main.py`.
