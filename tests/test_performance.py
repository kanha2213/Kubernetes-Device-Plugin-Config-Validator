"""Performance target: a 500-line nested file in under 200 ms and 30 MB."""

import time
import tracemalloc

from device_validator.cli import validate_file
from device_validator.rules import get_profile


def test_500_line_file_is_fast_and_small(fixtures_dir):
    path = str(fixtures_dir / "perf" / "large_500_lines.yaml")
    rules = get_profile("intel-gpu")
    validate_file(path, rules, 1024 * 1024, verbose=False)  # warm-up

    tracemalloc.start()
    start = time.perf_counter()
    report = validate_file(path, rules, 1024 * 1024, verbose=False)
    elapsed = time.perf_counter() - start
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    assert not report.fatal and report.errors == 0
    # Generous margin so slow CI machines do not flake; locally this is ~10x faster.
    assert elapsed < 0.2, f"took {elapsed * 1000:.0f} ms"
    assert peak < 30 * 1024 * 1024, f"peak memory {peak / 1e6:.1f} MB"
