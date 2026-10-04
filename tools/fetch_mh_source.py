#!/usr/bin/env python3
"""fetch_mh_source.py - (re)download the few MakeHuman 1.2 files that tools/mh_body.py needs.

Does a blob-less sparse checkout of https://github.com/makehumancommunity/makehuman (master) into a
temp folder and copies into assets/_src/makehuman/ (git-ignored, ~114 MB, mostly the 348 macrodetails
.target text files):

    3dobjs/base.obj                      hm08 base mesh (CC0)
    targets/macrodetails/**/*.target     gender/age/ethnic, muscle/weight, height, proportions targets (CC0)
    rigs/default.mhskel, default_weights.mhw   default skeleton + weights (CC0)
    modifiers/modeling_modifiers.json, modeling_sliders.json
    LICENSE.md, LICENSE.ASSETS.md, SOURCE_COMMIT.txt

Usage:  py -3.14 tools/fetch_mh_source.py [--commit a8bc2d54ff0ac92e78ff71431b1023eda42bf482]
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

REPO_URL = "https://github.com/makehumancommunity/makehuman.git"
HERE = os.path.dirname(os.path.abspath(__file__))
DEST = os.path.join(os.path.dirname(HERE), "assets", "_src", "makehuman")
SPARSE = ["makehuman/data/3dobjs", "makehuman/data/rigs", "makehuman/data/modifiers", "makehuman/data/targets/macrodetails"]


def run(cmd, cwd=None):
    print("+", " ".join(cmd))
    subprocess.check_call(cmd, cwd=cwd)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--commit", default=None, help="pin to a commit (default: tip of master)")
    ap.add_argument("--dest", default=DEST)
    a = ap.parse_args()
    tmp = tempfile.mkdtemp(prefix="mh-src-")
    try:
        run(["git", "clone", "--depth", "1", "--filter=blob:none", "--sparse", REPO_URL, "src"], cwd=tmp)
        src = os.path.join(tmp, "src")
        if a.commit:
            run(["git", "fetch", "--depth", "1", "origin", a.commit], cwd=src)
            run(["git", "checkout", a.commit], cwd=src)
        run(["git", "sparse-checkout", "set"] + SPARSE, cwd=src)
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=src).decode().strip()
        date = subprocess.check_output(["git", "log", "-1", "--format=%cI"], cwd=src).decode().strip()
        data = os.path.join(src, "makehuman", "data")
        os.makedirs(a.dest, exist_ok=True)
        for sub in ("3dobjs", "rigs", "modifiers"):
            os.makedirs(os.path.join(a.dest, sub), exist_ok=True)
        shutil.copy2(os.path.join(data, "3dobjs", "base.obj"), os.path.join(a.dest, "3dobjs"))
        for fn in ("default.mhskel", "default_weights.mhw"):
            shutil.copy2(os.path.join(data, "rigs", fn), os.path.join(a.dest, "rigs"))
        for fn in ("modeling_modifiers.json", "modeling_sliders.json"):
            shutil.copy2(os.path.join(data, "modifiers", fn), os.path.join(a.dest, "modifiers"))
        tdest = os.path.join(a.dest, "targets", "macrodetails")
        if os.path.isdir(tdest):
            shutil.rmtree(tdest)
        shutil.copytree(os.path.join(data, "targets", "macrodetails"), tdest)
        for fn in ("LICENSE.md", "LICENSE.ASSETS.md"):
            shutil.copy2(os.path.join(src, fn), a.dest)
        with open(os.path.join(a.dest, "SOURCE_COMMIT.txt"), "w", encoding="utf-8") as fh:
            fh.write(f"repo={REPO_URL[:-4]}\ncommit={commit}\ndate={date}\nbranch=master\n")
        print("done ->", a.dest, commit)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
