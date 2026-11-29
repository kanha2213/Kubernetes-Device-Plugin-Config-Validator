# Kubernetes Device Plugin Config Validator

[![CI](https://github.com/kanha2213/Kubernetes-Device-Plugin-Config-Validator/actions/workflows/ci.yml/badge.svg)](https://github.com/kanha2213/Kubernetes-Device-Plugin-Config-Validator/actions/workflows/ci.yml)

A small Python command-line tool that checks Kubernetes **device plugin** configuration files
(JSON or YAML) **before** they are deployed. For every problem it shows the exact field path,
a rule ID, a severity and a fix hint, without printing secret values and without needing a
cluster or real hardware.

## Why

Device plugins let Kubernetes use special hardware such as GPUs, FPGAs and SR-IOV network cards.
Each plugin is controlled by a nested configuration file, and small mistakes (a missing key, a
wrong type, a value out of range, broken YAML) usually show up only after deployment, when the
plugin fails on a node. Tools like kubeval, kubeconform and kube-linter validate Kubernetes
manifests, but not the plugin-specific settings inside them. This tool fills that gap and runs
offline: on your laptop, in a pre-commit hook, or in CI.

## Features

- **Safe parsing** of JSON and YAML (PyYAML `SafeLoader`; files can never run code)
- **Exact field paths** such as `spec.nodeSelector["intel.feature.node.kubernetes.io/gpu"]`
- **Rule catalog** for required keys, data types, allowed values and numeric ranges
  ([docs/RULES.md](docs/RULES.md))
- **Secret masking**: passwords, tokens, keys and certificates are shown as `***REDACTED***`
- **Never crashes** on empty, malformed or hostile input (size, depth and node limits)
- **Exit codes** for scripts and CI: `0` valid, `1` errors, `2` fatal
- `--format json`, `--strict`, directory input and `--verbose` for unknown keys
- **Custom rule files**: describe another plugin's format in YAML/JSON with `--rules-file`, no Python needed

## Install

Requires Python 3.10 or newer.

```bash
git clone https://github.com/kanha2213/Kubernetes-Device-Plugin-Config-Validator.git
cd Kubernetes-Device-Plugin-Config-Validator
python3 -m venv .venv && source .venv/bin/activate
pip install .
```

## Usage

```bash
device-validator check --file examples/errors.yaml
device-validator check --file configs/            # every .json/.yaml/.yml file in a folder
device-validator check --file a.yaml --file b.json --strict
device-validator check --file a.yaml --format json
device-validator rules                            # list the rule catalog
device-validator check --rules-file my-rules.yaml --file config.json   # your own rules
```

| Option | Default | Meaning |
|---|---|---|
| `--file PATH`, `-f` | required | File or directory to validate; repeatable |
| `--profile NAME` | `intel-gpu` | Built-in rule catalog to apply |
| `--rules-file PATH` | none | Load the rule catalog from a YAML/JSON file instead of `--profile` |
| `--format text\|json` | `text` | Report for people or for machines |
| `--strict` | off | Treat warnings as failures (exit 1) |
| `--verbose`, `-v` | off | Also show INFO findings such as unknown keys |
| `--max-size BYTES` | 1 MiB | Largest file accepted |

Colour is used only when writing to a terminal, and never when `NO_COLOR` is set.

### Example

```text
$ device-validator check --file examples/errors.yaml
examples/errors.yaml
  ERROR    spec.sharedDevNum      T007  expected integer, got string (got 'ten')
           ↳ Use a whole number, e.g. 10
  ERROR    spec.logLevel          T008  expected integer, got boolean (got True)
           ↳ Use a whole number from 0 to 5
  ERROR    spec.enableMonitoring  T009  expected boolean, got string (got 'yes')
           ↳ Use true or false
  ERROR    spec.resourceManager   T010  expected boolean, got integer (got 1)
           ↳ Use true or false
────────────────────────────────────────────────────────────────────────
  24 rules evaluated · 4 errors · 0 warnings · FAILED

$ device-validator check --file examples/clean.yaml
examples/clean.yaml
  ✓ PASSED  28 rules evaluated · no problems found
```

### Exit codes

| Code | Meaning |
|---|---|
| `0` | No errors (warnings allowed unless `--strict`) |
| `1` | Validation errors, or warnings with `--strict` |
| `2` | A file could not be read or parsed, or the command was used incorrectly |

With several files, the worst result wins.

## Profiles

| Profile | Checks |
|---|---|
| `intel-gpu` | Intel GPU device plugin `GpuDevicePlugin` resources |

### Custom rule files

To check a plugin that has no built-in profile, describe its rules in a YAML or JSON file and pass
it with `--rules-file`. The repository includes an example for the SR-IOV network device plugin:

```text
$ device-validator check --rules-file examples/profiles/sriov-network.yaml --file tests/fixtures/sriov/bad_config.json
tests/fixtures/sriov/bad_config.json
  ERROR    resourceList[0].resourceName     K002  required key is missing
           ↳ Add resourceName, e.g. intel_sriov_netdevice
  ERROR    resourceList[1].resourceName     T003  expected string, got integer (got 42)
           ↳ Use text, e.g. intel_sriov_netdevice
  ERROR    resourceList[1].deviceType       V001  must be one of: netDevice, accelerator, auxNetDevice (got 'nic')
           ↳ Use netDevice, accelerator or auxNetDevice
  ERROR    resourceList[1].excludeTopology  T006  expected boolean, got string (got 'yes')
           ↳ Use true or false
────────────────────────────────────────────────────────────────────────
  12 rules evaluated · 4 errors · 0 warnings · FAILED
```

The file format is described in [docs/RULES.md](docs/RULES.md#custom-rule-files). A rules file is
checked strictly: any mistake in it stops the run with exit code `2` and says which rule is wrong.

Adding a built-in profile is a new module in `src/device_validator/rules/profiles/`. See
[CONTRIBUTING.md](CONTRIBUTING.md).

## How it works

```
file → loader → traverser → rule engine (+ redactor) → reporter → exit code
```

The loader parses safely, the traverser walks every nested field depth-first and records its path,
the engine applies the profile's rules, the redactor masks secrets, and the reporter prints text or
JSON. Details in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Demo

```bash
./scripts/demo.sh            # walks through every feature, pausing between steps
```

## Development

```bash
pip install -e ".[dev]"
pytest --cov=device_validator --cov-fail-under=85
```

The tests use 29 sample configuration files in `tests/fixtures/` (valid, invalid, malformed,
SR-IOV and a 500-line performance file).

CI runs the tests on Python 3.10–3.13 for every push and pull request.

## Limitations

- Static checks only: the tool does not connect to a cluster or to hardware, and it does not
  certify that hardware is compatible or healthy.
- Duplicate keys in YAML/JSON are resolved by the parser (the last one wins), so the tool cannot see them.
- Line numbers are reported for syntax errors only; other findings use field paths.
- One YAML document per file.

## License

[MIT](LICENSE)
