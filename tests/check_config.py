"""Run by the release workflow: the downloaded engine must accept the config in every mode."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("PYACCESS_DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import netfix  # noqa: E402
from config_builder import ResolvedHost, build_config  # noqa: E402
from paths import ENGINE_EXE  # noqa: E402

hosts = [ResolvedHost("a.example.com", "203.0.113.1"), ResolvedHost("b.example.com", "203.0.113.2")]
for mode in netfix.MODES:
    path = Path(tempfile.mkdtemp()) / "config.json"
    path.write_text(json.dumps(build_config(hosts, "u", "p", str(path) + ".log", ["python"], mode=mode)))
    subprocess.run([str(ENGINE_EXE), "check", "-c", str(path)], check=True)
    print("config ok:", mode)
