import hashlib
import json
import os
from datetime import datetime


SKIP_DIRS = {".git", "venv", "__pycache__", ".ipynb_checkpoints", "node_modules", "logs", "models"}
LARGE_BYTES = 100 * 1024 * 1024  # 100MB


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    os.makedirs("reports", exist_ok=True)
    os.makedirs("logs", exist_ok=True)
    overhaul_log = os.path.join("logs", "overhaul.log")
    errors_log = os.path.join("logs", "errors.log")

    def log(msg: str) -> None:
        with open(overhaul_log, "a", encoding="utf-8") as f:
            f.write(f"{datetime.utcnow().isoformat()} {msg}\n")

    def log_err(msg: str) -> None:
        with open(errors_log, "a", encoding="utf-8") as f:
            f.write(f"{datetime.utcnow().isoformat()} {msg}\n")

    candidates = []
    for root, dirs, files in os.walk("."):
        # prune
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in files:
            path = os.path.join(root, name)
            try:
                st = os.stat(path)
                size = st.st_size
                reason = None
                if size >= LARGE_BYTES:
                    reason = "large_file"
                elif name.endswith(('.pyc', '.pyo')):
                    reason = "compiled_python"
                elif name.endswith(('.pickle', '.pkl')):
                    reason = "pickle_candidate"
                elif "demo_" in name or name.startswith("example_"):
                    reason = "demo_or_example"
                if reason:
                    checksum = sha256_file(path)
                    candidates.append({
                        "path": path.replace(".\\", ""),
                        "size": size,
                        "sha256": checksum,
                        "reason": reason,
                    })
            except Exception as e:  # noqa: BLE001
                log_err(f"stat/hash error for {path}: {e}")

    out_path = os.path.join("reports", "cleanup_candidates.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({"timestamp": datetime.utcnow().isoformat(), "candidates": candidates}, f, ensure_ascii=False, indent=2)
    log(f"Cleanup DRY RUN report: {out_path}")
    print(out_path)


if __name__ == "__main__":
    main()


