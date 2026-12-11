import json
import os
import tempfile
from pathlib import Path


def settingsPath():
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "hymnstool" / "config.json"


def remember(path):
    target = settingsPath()
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=target.parent, encoding="utf-8", delete=False) as f:
        json.dump({"library": str(path)}, f, ensure_ascii=False)
    try:
        os.replace(f.name, target)
    finally:
        Path(f.name).unlink(missing_ok=True)


def defaultRoot():
    try:
        saved = Path(json.loads(settingsPath().read_text(encoding="utf-8"))["library"])
        if saved.is_dir():
            return saved
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return Path.cwd()
