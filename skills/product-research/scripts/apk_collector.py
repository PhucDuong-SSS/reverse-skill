#!/usr/bin/env python3
"""Collect APK files of one explicitly authorized installed app from a local ADB device."""
import argparse
from pathlib import Path, PurePosixPath
import re
import sys
from collection_common import (
    CollectionError, LocalADB, atomic_capture, authorize_device, now, out_dir, require,
    safe_capture_id, write_json,
)
from apk_inventory import analyze_set, MAX_APK

REMOTE_APK=re.compile(r"/data/app/[A-Za-z0-9_.=+~/\-]+\.apk\Z")
MAX_SET=4*1024*1024*1024


def installed_paths(adb, package):
    text=adb.run(["shell","pm","path","--user","0",package])
    paths=[]
    for line in text.splitlines():
        if not line.strip():continue
        require(line.startswith("package:"),"Unexpected pm path response")
        path=line[len("package:"):].strip()
        require(REMOTE_APK.fullmatch(path) and ".." not in PurePosixPath(path).parts,
                "Refusing path outside installed /data/app APK directory")
        paths.append(path)
    require(1<=len(paths)<=128,"No APK found or too many installed split APKs")
    require(len(set(paths))==len(paths),"Duplicate installed APK path")
    require(len({PurePosixPath(p).name for p in paths})==len(paths),"Duplicate installed APK filename")
    require(len({str(PurePosixPath(p).parent) for p in paths})==1,"APK paths span multiple directories")
    return sorted(paths)


def remote_size(adb, path):
    text=adb.run(["shell","stat","-c","%s",path]).strip()
    require(re.fullmatch(r"[0-9]{1,12}",text),"Unexpected APK size result")
    size=int(text)
    require(0<size<=MAX_APK,"Remote APK file exceeds allowed size")
    return size


def collect(case, serial, package, capture_id, adb_factory=LocalADB):
    """Return committed case artifact path. Scope is checked before any ADB request."""
    scope=authorize_device(case,serial,package,"apk_collect")
    safe_capture_id(capture_id)
    parent=out_dir(scope["case"],"evidence/apks")
    with atomic_capture(parent,capture_id) as (stage,final):
        adb=adb_factory(serial)
        adb.ready()
        paths=installed_paths(adb,package)
        sizes={p:remote_size(adb,p) for p in paths}
        require(sum(sizes.values())<=MAX_SET,"Total APK set exceeds 4 GiB")
        for path in paths:
            local=stage/PurePosixPath(path).name
            adb.run(["pull",path,str(local)],timeout=180)
            require(local.is_file() and not local.is_symlink() and local.stat().st_size==sizes[path],
                    "Incomplete or invalid ADB pull: "+local.name)
        # Detect changes in package file layout while collecting.
        require(installed_paths(adb,package)==paths,"Installed package changed during collection")
        require({p:remote_size(adb,p) for p in paths}==sizes,"Installed APK size changed during collection")
        inventory=analyze_set([stage/PurePosixPath(p).name for p in paths])
        require(inventory["packageName"]==package,"Manifest package does not match authorized package")
        record={"schemaVersion":"1.0","kind":"adb_apk_collection","capturedAt":now(),"deviceSerial":serial,
                "requestedPackage":package,"androidUser":0,"status":inventory["status"],
                "files":[{"path":str((final/p["file"]).relative_to(scope["case"])).replace("\\","/"),
                          "sha256":p["sha256"],"sizeBytes":p["sizeBytes"]} for p in inventory["parts"]],
                "source":"ADB pm path --user 0 + adb pull; no app install or data extraction",
                "inventory":"inventory.json",
                "limitations":["Only currently installed APK files for Android user 0 are collected.",
                  "Manifest package/version is checked, not APK signing certificate.",
                  "Do not distribute APKs or raw evidence without permission."]}
        write_json(stage/"inventory.json",inventory)
        write_json(stage/"collection.json",record)
    return final


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--case-root",required=True,type=Path);p.add_argument("--serial",required=True)
    p.add_argument("--package",required=True);p.add_argument("--capture-id",required=True)
    a=p.parse_args(argv)
    try:
        print(collect(a.case_root,a.serial,a.package,a.capture_id))
        return 0
    except (CollectionError,OSError,ValueError) as exc:
        print("ERROR: "+str(exc),file=sys.stderr);return 2


if __name__=="__main__":
    raise SystemExit(main())
