#!/usr/bin/env python3
"""Inventory a scoped local APK set, reject mixed identity, and persist private JSON evidence."""
import argparse
from pathlib import Path
import sys
from collection_common import (
    CollectionError, atomic_capture, authorize_directory, hash_file, now, out_dir, require, safe_capture_id, write_json
)
from apk_inventory import analyze_set


def analyze(case, apk_dir, capture_id):
    scope=authorize_directory(case,apk_dir)
    safe_capture_id(capture_id)
    directory=Path(apk_dir).resolve()
    paths=sorted(p for p in directory.iterdir() if p.suffix.lower()==".apk")
    require(all(p.is_file() and not p.is_symlink() and p.resolve().parent==directory for p in paths),
            "Only top-level regular APK files are supported")
    report=analyze_set(paths)
    parent=out_dir(scope["case"],"evidence/split-analysis")
    with atomic_capture(parent,capture_id) as (stage,final):
        report["analyzedAt"]=now()
        write_json(stage/"inventory.json",report)
        write_json(stage/"analysis.json",{"kind":"offline_split_apk_inventory","analyzedAt":report["analyzedAt"],
                   "sourceDirectory":str(directory),"status":report["status"],
                   "artifactPath":str((final/"inventory.json").relative_to(scope["case"])).replace("\\","/"),
                   "artifactSha256":hash_file(stage/"inventory.json"),
                   "note":"Private observation; review before promoting to canonical Evidence/Finding."})
    return final


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--case-root",required=True,type=Path);p.add_argument("--apk-dir",required=True,type=Path)
    p.add_argument("--capture-id",required=True)
    args=p.parse_args(argv)
    try:
        print(analyze(args.case_root,args.apk_dir,args.capture_id));return 0
    except (CollectionError,OSError,ValueError) as exc:
        print("ERROR: "+str(exc),file=sys.stderr);return 2


if __name__=="__main__":
    raise SystemExit(main())
