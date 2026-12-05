#!/usr/bin/env python3
"""Copy the shared engine (shared/scripts/wrapped.py, shared/assets/) into every skill.

Each skill must be self-contained, because `npx skills add ... --skill NAME` installs one
skill folder on its own. shared/ is the only place to edit; tests/test_engine.py fails
if a skill's copy drifts.

usage: python3 scripts/sync-shared.py
"""
import filecmp, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHARED = ROOT / "shared"
SKILLS = ["creator-wrapped", "church-year-in-review"]


def shared_files():
    for p in sorted(SHARED.rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts and p.name != ".DS_Store":
            yield p.relative_to(SHARED)


def main():
    for skill in SKILLS:
        for rel in shared_files():
            dst = ROOT / "skills" / skill / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            if not dst.exists() or not filecmp.cmp(SHARED / rel, dst, shallow=False):
                shutil.copy2(SHARED / rel, dst)
                print(f"updated skills/{skill}/{rel}")
    print("in sync")


if __name__ == "__main__":
    main()
