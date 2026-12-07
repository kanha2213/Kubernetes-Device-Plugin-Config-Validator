"""Rule profiles: which rules apply to which kind of configuration file."""

from ..models import Rule
from .profiles import intel_gpu

# Profile name -> the module that holds its NAME, DESCRIPTION and RULES.
_PROFILES = {intel_gpu.NAME: intel_gpu}

DEFAULT_PROFILE = intel_gpu.NAME


def profile_names() -> list[str]:
    return sorted(_PROFILES)


def get_profile(name: str) -> list[Rule]:
    if name not in _PROFILES:
        raise KeyError(f"unknown profile {name!r}; choose from: {', '.join(profile_names())}")
    return list(_PROFILES[name].RULES)


def profile_description(name: str) -> str:
    return _PROFILES[name].DESCRIPTION
