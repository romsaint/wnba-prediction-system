import json
import os
import shutil
import subprocess
import sys
from datetime import datetime


def main() -> None:
    os.makedirs("reports", exist_ok=True)
    os.makedirs("logs", exist_ok=True)
    overhaul_log = os.path.join("logs", "overhaul.log")
    errors_log = os.path.join("logs", "errors.log")

    report = {"linter": {}, "types": {}, "dependencies": {}, "timestamp": datetime.utcnow().isoformat()}

    def log(msg: str) -> None:
        with open(overhaul_log, "a", encoding="utf-8") as f:
            f.write(f"{datetime.utcnow().isoformat()} {msg}\n")

    def log_err(msg: str) -> None:
        with open(errors_log, "a", encoding="utf-8") as f:
            f.write(f"{datetime.utcnow().isoformat()} {msg}\n")

    # choose scan targets to avoid scanning huge dirs
    scan_targets = [p for p in ("src", "tools", "tests") if os.path.exists(p)] or ["."]

    # Linter: ruff or flake8
    try:
        linter_cmd = None
        if shutil.which("ruff"):
            linter_cmd = ["ruff", *scan_targets, "--format", "json"]
        elif shutil.which("flake8"):
            linter_cmd = ["flake8", *scan_targets, "--format=json"]
        if linter_cmd:
            log(f"RUN: {' '.join(linter_cmd)}")
            try:
                p = subprocess.run(linter_cmd, capture_output=True, text=True, timeout=20)
                try:
                    report["linter"] = json.loads(p.stdout or "{}")
                except Exception:
                    report["linter_raw"] = p.stdout
                if p.returncode not in (0, 1):
                    log_err(f"Linter exited with code {p.returncode}")
            except subprocess.TimeoutExpired:
                log_err("Linter timed out after 60s; skipping detailed lints")
    except Exception as e:  # noqa: BLE001
        log_err(f"Linter error: {e}")

    # Types: mypy (if present)
    try:
        if shutil.which("mypy"):
            cmd = ["mypy", *scan_targets, "--pretty"]
            log(f"RUN: {' '.join(cmd)}")
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            report["types"] = {"exit_code": p.returncode, "stdout": p.stdout, "stderr": p.stderr}
    except Exception as e:  # noqa: BLE001
        log_err(f"Mypy error: {e}")

    # Dependencies: outdated list (pip)
    try:
        if os.path.exists("requirements.txt"):
            cmd = [sys.executable, "-m", "pip", "list", "--outdated", "--format", "json"]
            log(f"RUN: {' '.join(cmd)}")
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            try:
                report["dependencies"]["outdated"] = json.loads(p.stdout or "[]")
            except Exception:
                report["dependencies"]["outdated_raw"] = p.stdout
    except Exception as e:  # noqa: BLE001
        log_err(f"Deps audit error: {e}")

    out_path = os.path.join("reports", "static_analysis.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(out_path)


if __name__ == "__main__":
    main()


