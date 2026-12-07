# Architecture

## Overview

The tool is a **pipeline of small modules** (pipes and filters) inside a thin command-line shell.
Each stage takes data in and returns data; only `cli.py` prints, reads arguments or sets the exit code.

```
            argv
             │
             ▼
   ┌──────────────────┐
   │      cli.py      │  parse args · run pipeline per file · pick reporter · exit code
   └──────────────────┘
      │ path
      ▼
   loader.py      file checks + safe JSON/YAML parsing ──► data, or one fatal finding (F001–F006)
      │ dict
      ▼
   traverser.py   depth-first walk ──► ordered {path: value} for every node (F007 on limits)
      │ node map
      ▼
   engine.py      apply the profile's rules ──► sorted findings      uses: rules/, redact.py
      │ Report
      ▼
   reporters/     text (default) or json
```

`models.py` (data types) and `paths.py` (path helpers) sit underneath and import nothing from the
rest of the project, so there are no circular imports.

## Modules

| Module | Responsibility |
|---|---|
| `cli.py` | `argparse` commands (`check`, `rules`), catalog choice (`--profile` or `--rules-file`), directory expansion, exit codes. `main()` returns the code. |
| `models.py` | `Severity` (enum), `Rule` and `Finding` (frozen dataclasses), `Report`. |
| `paths.py` | Paths are tuples, e.g. `("spec", "devices", 0)`. `format_path`, `parse_pattern`, wildcard `matches`. |
| `loader.py` | Existence, size (checked before reading), UTF-8, emptiness, safe parsing, top-level mapping. Never raises. |
| `traverser.py` | Recursive depth-first walk with a path stack. Depth limit 64, node limit 100,000. |
| `rules/checks.py` | Check factories `is_type`, `in_range`, `one_of`. |
| `rules/builders.py` | One-line rule builders used by profiles. |
| `rules/profiles/` | One rule catalog per config family (`intel_gpu.py`). |
| `rules/external.py` | Loads and strictly checks a YAML/JSON rules file (`--rules-file`) into the same `Rule` objects. |
| `engine.py` | Matches rules to nodes, detects missing keys at the parent, sorts findings. |
| `redact.py` | Decides what a finding may show; masks secrets. |
| `reporters/` | `text.py` and `json.py`; both read the same `Report` objects. |

## Key decisions

- **Paths are tuples.** Kubernetes keys contain dots (`intel.com/gpu`); tuples keep paths unambiguous
  and can be dictionary keys. Display strings quote such keys: `labels["intel.com/gpu"]`.
- **Rules are data.** Profiles are lists of rules built from factories, so a new rule is one line and
  the engine never changes.
- **Missing keys are checked at the parent.** A missing key cannot be visited, so a `required` rule
  checks each matching parent. If the parent itself is missing nothing matches, so there is no cascade.
- **Wrong type is reported once.** Range and value checks skip values of the wrong type.
- **Booleans are not integers.** `bool` is a subclass of `int` in Python, so type checks reject it explicitly.
- **Secrets never enter a finding.** Values are masked when the finding is created, so no reporter can
  leak them. Parser error text is never copied (it quotes the broken line); only line and column are kept.
- **Hard limits.** 1 MiB file size, 64 levels of nesting and 100,000 nodes protect against huge files,
  deep recursion and YAML alias bombs ("billion laughs").
- **Deterministic output.** Findings are sorted by document position, then rule ID.
- **Unknown keys are INFO.** Vendors add their own fields; treating them as errors would cause false positives.
- **Rule files are checked strictly.** An external rules file becomes the same `Rule` objects as a built-in
  profile, so the engine does not know the difference. Any mistake in the file is fatal (exit 2), because a
  half-loaded catalog would silently skip checks.

## Data structures and algorithms

| Concept | Where |
|---|---|
| Hash map (dict) | Parsed config; the node map `{path: value}` gives O(1) lookups |
| Tree | The nested config itself: mappings and lists are nodes, values are leaves |
| Stack | The traverser's path stack: push when entering a node, pop when leaving |
| Tuple | Immutable, hashable field paths |
| Depth-first search | `traverser.walk`, recursive |
| Pattern matching | `paths.matches`: segment-by-segment comparison with wildcards |
| Sorting | Findings sorted by (position, rule ID), O(f log f) |

Complexity: traversal is O(n) for n nodes; rule evaluation is O(n × r) for r rules. The 500-line
performance fixture (about 530 nodes × 28 rules) is loaded and validated in about 3 ms (the rule
checks alone take about 1 ms) and under 1 MB of memory, excluding Python start-up.

## Testing

| Level | Files |
|---|---|
| Unit | `test_paths.py`, `test_loader.py`, `test_traverser.py`, `test_checks.py`, `test_redact.py` |
| Integration | `test_engine.py`: each fixture gives exactly the expected `(rule ID, path)` pairs |
| Golden files | `test_reporters.py` compares text output with `tests/golden/` |
| End to end | `test_cli.py`: the scenario matrix, exit codes, installed command |
| Security | `test_security.py`: planted secrets never appear in any output format |
| Rule files | `test_external_rules.py`: every check kind, every rules-file mistake, CLI use |
| Fixture sweep | `test_fixture_suite.py`: the CLI over all 29 fixture files; right exit code, valid JSON |
| Performance | `test_performance.py`: 500-line file under 200 ms and 30 MB |

CI (`.github/workflows/ci.yml`) runs everything on Python 3.10–3.13 with an 85% coverage gate.

## Future enhancements

- More profiles (NVIDIA device plugin, SR-IOV network device plugin) and automatic profile detection
- Line numbers for every finding
- SARIF output for GitHub code scanning, and a ready-made pre-commit hook
