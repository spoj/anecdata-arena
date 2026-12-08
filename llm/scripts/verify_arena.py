#!/usr/bin/env python3
"""Entry point delegating to the unified HN-only verifier in scripts/verify_all.py."""

from pathlib import Path
import runpy
import sys

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts"))
runpy.run_path(str(REPO_ROOT / "scripts" / "verify_all.py"), run_name="__main__")
