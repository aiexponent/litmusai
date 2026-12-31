# Contributing to LitmusAI

Thank you for considering contributing to LitmusAI. This project is maintained by [AI Exponent LLC](https://aiexponent.com).

## How to Contribute

### Bug Reports

Open a GitHub issue with:
- LitmusAI version (`litmus --version`)
- Python version
- OS
- Steps to reproduce
- Expected vs actual behaviour

### Code Contributions

1. Fork the repo and create a feature branch from `main`.
2. Set up the dev environment: `pip install -e ".[dev]"`
3. Write tests first (TDD). Run: `python -m pytest tests/ --disable-socket`
4. Ensure lint passes: `ruff check src/ tests/ && ruff format --check src/ tests/ && mypy --strict src/`
5. Open a PR against `main`.

### Ruleset Contributions

**Reference ruleset changes** (the bundled `ruleset-2024-1689-v1.2` ruleset) require internal panel approval and are not accepted via drive-by PRs. If you believe a rule is incorrect, open an issue with the regulatory citation and your proposed change.

**BYO rulesets** are encouraged. See `docs/ruleset-authoring.md` for the schema and the optional signature block, which LitmusAI does not check. We welcome community-authored rulesets as separate files. A ruleset needs rules for all ten Article 5 points, or screens with it are incomplete.

## Code of Conduct

See [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
