"""
run_dw_load.py

Runs every DW loader in the right order, from a single command:
python python/run_dw_load.py

- Each loader skips itself if its table already has rows, so this is safe
  to re-run.
- Stops at the first loader that fails.
"""

import subprocess
import sys
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

LOADERS = [
    "load_dw_dims.py",
    "load_dw_fact_production.py",
    "load_dw_fact_downtime.py",
    "load_dw_fact_defects.py",
    "load_dw_fact_production_orders.py",
    "load_dw_fact_maintenance.py",
    "load_dw_fact_sensors.py",
]


def run(script):
    print(f"\n{'=' * 60}\n{script}\n{'=' * 60}")
    proc = subprocess.Popen(
        [sys.executable, str(HERE / script)],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    output = []
    for line in proc.stdout:
        print(line, end="")
        output.append(line)
    proc.wait()

    text = "".join(output)
    skipped = "SKIPPED" in text
    bad = any(word in text for word in ("MISMATCH", "ERROR", "problem(s)"))
    ok = (proc.returncode == 0 or skipped) and not bad
    return ok, skipped


def main():
    for script in LOADERS:
        ok, skipped = run(script)
        if not ok:
            print(f"\nSTOPPED: {script} failed. Fix it, then run this file again.")
            sys.exit(1)
    print("\nALL LOADERS FINISHED")


if __name__ == "__main__":
    main()
