# Rule catalog

Every finding has a rule ID. The prefix tells you what kind of problem it is:

| Prefix | Meaning | Default severity |
|---|---|---|
| `F` | Fatal: the file could not be read or parsed. Validation of that file stops. | ERROR (exit 2) |
| `K` | A required key is missing | ERROR |
| `T` | A value has the wrong data type | ERROR |
| `V` | A value is not one of the allowed values | ERROR |
| `R` | A number is outside its allowed range | ERROR or WARNING |
| `U` | An unknown key (often a vendor extension). Shown only with `--verbose` | INFO |

Exit codes: `0` valid (warnings allowed), `1` errors, or warnings with `--strict`, `2` fatal or usage error.

## Fatal rules (all profiles)

| ID | Condition | Fix hint |
|---|---|---|
| `F001` | File not found, or not a regular file | Check the path and try again |
| `F002` | File larger than the limit (1 MiB by default) | Use `--max-size` if the file is legitimate |
| `F003` | File cannot be read (permissions) or is not UTF-8 | Check permissions; save as UTF-8 |
| `F004` | Empty document, or only comments | Add the plugin configuration |
| `F005` | JSON/YAML syntax error, several YAML documents, or an unsafe YAML tag | Fix the syntax near the reported line and column |
| `F006` | Top level is not a mapping (e.g. a number or a list) | Start the file with `key: value` pairs |
| `F007` | Nesting deeper than 64 levels, or more than 100,000 nodes | Reduce nesting or remove repeated YAML aliases |

## Profile `intel-gpu`

Intel GPU device plugin (GpuDevicePlugin resource). This is the default profile.

| ID | Severity | Target | Check | Fix hint |
|---|---|---|---|---|
| `K001` | ERROR | `apiVersion` | must be present | Add apiVersion: deviceplugin.intel.com/v1 |
| `K002` | ERROR | `kind` | must be present | Add kind: GpuDevicePlugin |
| `K003` | ERROR | `metadata` | must be present | Add a metadata section with a name |
| `K004` | ERROR | `metadata.name` | must be present | Add metadata.name, e.g. gpudeviceplugin-sample |
| `K005` | ERROR | `spec` | must be present | Add a spec section |
| `K006` | ERROR | `spec.image` | must be present | Set spec.image, e.g. intel/intel-gpu-plugin:0.30.0 |
| `T001` | ERROR | `apiVersion` | expected string | Use text, e.g. deviceplugin.intel.com/v1 |
| `T002` | ERROR | `kind` | expected string | Use text: GpuDevicePlugin |
| `T003` | ERROR | `metadata` | expected mapping | Write metadata as key: value pairs |
| `T004` | ERROR | `metadata.name` | expected string | Use text, e.g. gpudeviceplugin-sample |
| `T005` | ERROR | `spec` | expected mapping | Write spec as key: value pairs |
| `T006` | ERROR | `spec.image` | expected string | Use text, e.g. intel/intel-gpu-plugin:0.30.0 |
| `T007` | ERROR | `spec.sharedDevNum` | expected integer | Use a whole number, e.g. 10 |
| `T008` | ERROR | `spec.logLevel` | expected integer | Use a whole number from 0 to 5 |
| `T009` | ERROR | `spec.enableMonitoring` | expected boolean | Use true or false |
| `T010` | ERROR | `spec.resourceManager` | expected boolean | Use true or false |
| `T011` | ERROR | `spec.preferredAllocationPolicy` | expected string | Use balanced, packed or none |
| `T012` | ERROR | `spec.nodeSelector` | expected mapping | Write nodeSelector as label: "value" pairs |
| `T013` | ERROR | `spec.nodeSelector.*` | expected string | Quote the value, e.g. "true" |
| `V001` | ERROR | `apiVersion` | must be one of: deviceplugin.intel.com/v1 | Use apiVersion: deviceplugin.intel.com/v1 |
| `V002` | ERROR | `kind` | must be one of: GpuDevicePlugin | Use kind: GpuDevicePlugin, or pick another --profile |
| `V003` | ERROR | `spec.preferredAllocationPolicy` | must be one of: balanced, packed, none | Use balanced, packed or none |
| `R001` | ERROR | `spec.sharedDevNum` | must be at least 1 | Set sharedDevNum to 1 or more |
| `R002` | WARNING | `spec.sharedDevNum` | must be at most 100 | Check the value; most setups use 1 to 100 |
| `R003` | ERROR | `spec.logLevel` | must be at least 0 | Use 0 or more |
| `R004` | WARNING | `spec.logLevel` | must be at most 5 | Use 0 to 5 unless you are debugging |
| `U001` | INFO | `(root)` | known keys: apiVersion, kind, metadata, spec, status | Check the spelling, or ignore if intentional |
| `U002` | INFO | `spec` | known keys: enableMonitoring, image, initImage, logLevel, nodeSelector, preferredAllocationPolicy, resourceManager, sharedDevNum, tolerations | Check the spelling, or ignore if it is a newer plugin option |

### Notes

- **Booleans are not numbers.** In Python `isinstance(True, int)` is `True`, so `sharedDevNum: true`
  would slip past a naive check. `T007` and `T008` reject booleans explicitly.
- **Wrong type is reported once.** Range rules skip values of the wrong type, so `sharedDevNum: "ten"`
  gives `T007` only, not `T007` and `R001`.
- **No cascades.** If `spec` is missing you get `K005` only, not one finding for every key inside it.
- **Label values must be quoted.** YAML reads unquoted `true` as a boolean, but Kubernetes label
  values are text, so `T013` asks you to write `"true"`.

The catalog above is generated from `src/device_validator/rules/profiles/intel_gpu.py`;
`device-validator rules` prints the same list.

## Custom rule files

`--rules-file PATH` replaces the built-in profile with rules read from a YAML or JSON file.
`device-validator rules --rules-file PATH` lists them. A complete example is
[`examples/profiles/sriov-network.yaml`](../examples/profiles/sriov-network.yaml).

```yaml
name: my-plugin                    # optional; defaults to the file name
description: My device plugin      # optional
rules:
  - id: K001                       # unique; IDs starting with F are reserved
    check: required                # required | type | range | one_of | known_keys
    target: spec.image             # field path; * or [*] matches any key or list item
    severity: error                # error | warning | info (default: error; info for known_keys)
    description: The image must be set
    hint: Set spec.image
```

Extra fields per check:

| `check` | Extra fields | Example |
|---|---|---|
| `required` | none (the target must end in a key name) | `target: devices[*].name` |
| `type` | `expected`: one name or a list of `string`, `integer`, `number`, `boolean`, `mapping`, `list` | `expected: [integer, number]` |
| `range` | `min`, `max` or both | `min: 1` and `max: 64` |
| `one_of` | `values`: list of allowed plain values | `values: [balanced, packed, none]` |
| `known_keys` | `allowed`: list of key names | `allowed: [image, logLevel]` |

The file is read with the same safe loader as configuration files and checked strictly. Unknown
fields, a bad target, a duplicate ID, a wrong type name or `min` larger than `max` all stop the run
with exit code `2` and a message naming the rule, for example:

```text
device-validator: error: rules file my-rules.yaml: rules[2] (R001): 'min' is larger than 'max'
```
