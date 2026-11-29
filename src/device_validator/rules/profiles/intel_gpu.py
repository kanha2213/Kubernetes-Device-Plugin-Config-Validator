"""Rules for the Intel GPU device plugin (``GpuDevicePlugin`` resource).

A valid configuration looks like::

    apiVersion: deviceplugin.intel.com/v1
    kind: GpuDevicePlugin
    metadata:
      name: gpudeviceplugin-sample
    spec:
      image: intel/intel-gpu-plugin:0.30.0
      sharedDevNum: 10
      logLevel: 4
      enableMonitoring: true
      resourceManager: false
      preferredAllocationPolicy: none
      nodeSelector:
        intel.feature.node.kubernetes.io/gpu: "true"
"""

from ...models import Severity
from ..builders import bounded, choice, known_keys, required, typed

NAME = "intel-gpu"
DESCRIPTION = "Intel GPU device plugin (GpuDevicePlugin resource)"

WARNING = Severity.WARNING

SPEC_KEYS = {
    "image", "initImage", "sharedDevNum", "logLevel", "enableMonitoring",
    "resourceManager", "preferredAllocationPolicy", "nodeSelector", "tolerations",
}

RULES = [
    # K: required keys
    required("K001", "apiVersion", "The resource API version must be set",
             "Add apiVersion: deviceplugin.intel.com/v1"),
    required("K002", "kind", "The resource kind must be set", "Add kind: GpuDevicePlugin"),
    required("K003", "metadata", "Every resource needs metadata", "Add a metadata section with a name"),
    required("K004", "metadata.name", "Every resource needs a name",
             "Add metadata.name, e.g. gpudeviceplugin-sample"),
    required("K005", "spec", "The plugin settings live under spec", "Add a spec section"),
    required("K006", "spec.image", "The plugin container image must be set",
             "Set spec.image, e.g. intel/intel-gpu-plugin:0.30.0"),

    # T: data types
    typed("T001", "apiVersion", str, "apiVersion is text", "Use text, e.g. deviceplugin.intel.com/v1"),
    typed("T002", "kind", str, "kind is text", "Use text: GpuDevicePlugin"),
    typed("T003", "metadata", dict, "metadata is a mapping", "Write metadata as key: value pairs"),
    typed("T004", "metadata.name", str, "The name is text", "Use text, e.g. gpudeviceplugin-sample"),
    typed("T005", "spec", dict, "spec is a mapping", "Write spec as key: value pairs"),
    typed("T006", "spec.image", str, "The image is text", "Use text, e.g. intel/intel-gpu-plugin:0.30.0"),
    typed("T007", "spec.sharedDevNum", int, "How many containers may share one GPU",
          "Use a whole number, e.g. 10"),
    typed("T008", "spec.logLevel", int, "Log verbosity is a whole number", "Use a whole number from 0 to 5"),
    typed("T009", "spec.enableMonitoring", bool, "Monitoring is on or off", "Use true or false"),
    typed("T010", "spec.resourceManager", bool, "Resource manager is on or off", "Use true or false"),
    typed("T011", "spec.preferredAllocationPolicy", str, "The allocation policy is text",
          "Use balanced, packed or none"),
    typed("T012", "spec.nodeSelector", dict, "nodeSelector maps label names to values",
          "Write nodeSelector as label: \"value\" pairs"),
    typed("T013", "spec.nodeSelector.*", str, "Kubernetes label values must be text",
          'Quote the value, e.g. "true"'),

    # V: allowed values
    choice("V001", "apiVersion", ["deviceplugin.intel.com/v1"],
           "Only this API version is supported", "Use apiVersion: deviceplugin.intel.com/v1"),
    choice("V002", "kind", ["GpuDevicePlugin"], "This profile checks GPU plugin resources",
           "Use kind: GpuDevicePlugin, or pick another --profile"),
    choice("V003", "spec.preferredAllocationPolicy", ["balanced", "packed", "none"],
           "Only these allocation policies exist", "Use balanced, packed or none"),

    # R: numeric ranges
    bounded("R001", "spec.sharedDevNum", 1, None, "A GPU must be shareable by at least one container",
            "Set sharedDevNum to 1 or more"),
    bounded("R002", "spec.sharedDevNum", None, 100, "Very high sharing usually means a typo",
            "Check the value; most setups use 1 to 100", severity=WARNING),
    bounded("R003", "spec.logLevel", 0, None, "Log level cannot be negative", "Use 0 or more"),
    bounded("R004", "spec.logLevel", None, 5, "Very high log levels flood the node's logs",
            "Use 0 to 5 unless you are debugging", severity=WARNING),

    # U: unknown keys (INFO, shown with --verbose)
    known_keys("U001", "(root)", {"apiVersion", "kind", "metadata", "spec", "status"},
               "Top-level keys this resource uses", "Check the spelling, or ignore if intentional"),
    known_keys("U002", "spec", SPEC_KEYS, "spec keys the Intel GPU plugin understands",
               "Check the spelling, or ignore if it is a newer plugin option"),
]
