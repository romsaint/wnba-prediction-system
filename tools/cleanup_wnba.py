import os
import shutil
from pathlib import Path
from datetime import datetime


PROJECT_ROOT = Path(__file__).resolve().parents[1]
TRASH_DIR = PROJECT_ROOT / ".trash" / datetime.utcnow().strftime("%Y%m%d_%H%M%S")


def move_to_trash(p: Path) -> None:
    TRASH_DIR.mkdir(parents=True, exist_ok=True)
    target = TRASH_DIR / p.name
    try:
        if p.is_dir():
            shutil.move(str(p), str(target))
        elif p.exists():
            target.write_bytes(p.read_bytes())
            p.unlink()
    except Exception:
        pass


def main() -> None:
    # Directories to purge (API caches, logs, reports, temp outputs)
    dirs = [
        PROJECT_ROOT / "data" / "cache",
        PROJECT_ROOT / "logs",
    ]

    # File patterns to purge in project root and data dir (old csv/json/xlsx outputs)
    patterns = [
        "*.csv",
        "*.xlsx",
        "*_predictions*.json",
        "wnba_predictions_*.json",
        "wnba_predictions_*.csv",
        "*report*.md",
        "*report*.json",
    ]

    # Move directories
    for d in dirs:
        if d.exists():
            move_to_trash(d)

    # Move matching files in project root
    for pat in patterns:
        for fp in PROJECT_ROOT.glob(pat):
            if fp.is_file():
                move_to_trash(fp)

    # Move matching files under data/
    data_dir = PROJECT_ROOT / "data"
    if data_dir.exists():
        for pat in patterns:
            for fp in data_dir.rglob(pat):
                if fp.is_file():
                    move_to_trash(fp)

    # Remove empty directories left behind
    for root, dirs, files in os.walk(PROJECT_ROOT, topdown=False):
        p = Path(root)
        if p == TRASH_DIR:
            continue
        try:
            if not any(Path(root).iterdir()):
                p.rmdir()
        except Exception:
            pass


if __name__ == "__main__":
    main()


