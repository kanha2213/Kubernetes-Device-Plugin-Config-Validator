# Contributing

Thanks for helping improve the Device Plugin Config Validator.

## Set up

```bash
git clone https://github.com/kanha2213/Kubernetes-Device-Plugin-Config-Validator.git
cd Kubernetes-Device-Plugin-Config-Validator
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest
```

## Workflow

1. Open an issue describing the bug or feature.
2. Create a branch from `main`: `feature/...`, `fix/...`, `docs/...` or `test/...`.
3. Make small, focused commits with imperative messages, e.g. `Add range check for logLevel`.
4. Run `pytest --cov=device_validator --cov-fail-under=85` before pushing.
5. Open a pull request, fill in the template and link the issue (`Closes #12`).
6. CI must pass on Python 3.10–3.13 before the PR is merged.

## Adding a rule

Rules live in `src/device_validator/rules/profiles/`. Each rule is one line built from a helper in
`rules/builders.py`:

```python
bounded("R001", "spec.sharedDevNum", 1, None,
        "A GPU must be shareable by at least one container",
        "Set sharedDevNum to 1 or more"),
```

Then:

- add a fixture under `tests/fixtures/invalid/` that breaks the rule, and a test that expects it;
- add the rule to `docs/RULES.md` (`device-validator rules` prints the current catalog).

Rule ID prefixes: `F` fatal, `K` required key, `T` type, `V` allowed value, `R` range, `U` unknown key.

To support a new plugin without changing the code, you can also write a rules file
(see `examples/profiles/` and the "Custom rule files" section of `docs/RULES.md`).

## Output format changes

The text report is checked against golden files in `tests/golden/`. If you change the format on
purpose, regenerate them with `UPDATE_GOLDEN=1 pytest tests/test_reporters.py` and review the diff.

## Security

Never add real secrets to fixtures. Values in findings must always go through `redact.summarize`.
