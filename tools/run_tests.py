import json
import os
import subprocess
from datetime import datetime


def main() -> None:
    os.makedirs("reports", exist_ok=True)
    os.makedirs("logs", exist_ok=True)
    overhaul_log = os.path.join("logs", "overhaul.log")
    errors_log = os.path.join("logs", "errors.log")

    results = {"timestamp": datetime.utcnow().isoformat(), "exit_code": None, "stdout": None, "stderr": None}

    def log(msg: str) -> None:
        with open(overhaul_log, "a", encoding="utf-8") as f:
            f.write(f"{datetime.utcnow().isoformat()} {msg}\n")

    def log_err(msg: str) -> None:
        with open(errors_log, "a", encoding="utf-8") as f:
            f.write(f"{datetime.utcnow().isoformat()} {msg}\n")

    cmd = ["pytest", "-q"]
    if os.path.exists(".coveragerc") or os.path.exists("pyproject.toml"):
        cmd = ["pytest", "--maxfail=1", "-q"]
    log(f"RUN: {' '.join(cmd)}")
    try:
        p = subprocess.run(cmd, capture_output=True, text=True)
        results["exit_code"] = p.returncode
        results["stdout"] = p.stdout
        results["stderr"] = p.stderr
    except Exception as e:  # noqa: BLE001
        log_err(f"pytest error: {e}")
        results["stderr"] = str(e)
        results["exit_code"] = -1

    out_path = os.path.join("reports", "test_results.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(out_path)


if __name__ == "__main__":
    main()


