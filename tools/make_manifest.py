#!/usr/bin/env python3
"""Writes clementina.yaml from tools/manifest.tmpl, listing the palettes and
instruments the art and music generators wrote."""
import glob, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
t = open(os.path.join(ROOT, "tools/manifest.tmpl")).read()
def lst(pat):
    files = sorted(os.path.relpath(p, ROOT) for p in glob.glob(os.path.join(ROOT, pat)))
    return "\n".join("    - " + f for f in files) if files else "    []"
t = t.replace("PALETTES", lst("assets/palettes/*.palette.json"))
t = t.replace("INSTRUMENTS", lst("assets/instruments/*.instrument.json"))
import sys
cheats = "--cheats" in sys.argv
t = t.replace("DEFINES", "    defines:\n      CHEATS: 1\n" if cheats else "")
open(os.path.join(ROOT, "clementina.yaml"), "w").write(t)
print("clementina.yaml written", "(cheats on)" if cheats else "")
