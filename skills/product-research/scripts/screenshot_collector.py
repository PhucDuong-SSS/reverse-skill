#!/usr/bin/env python3
"""Capture current visible UI of an explicitly authorized foreground app on a local test emulator."""
import argparse
from pathlib import Path
import re
import struct
import sys
import zlib
from collection_common import (
    CollectionError, LocalADB, atomic_capture, authorize_device, hash_file, now,
    out_dir, require, safe_capture_id, write_json,
)

PNG_SIG=b"\x89PNG\r\n\x1a\n"
MAX_PNG=16*1024*1024
SCREEN_ID=re.compile(r"SCR-[A-Za-z0-9_-]{1,60}\Z")
RESUMED=re.compile(r"(?:topResumedActivity|mResumedActivity)\s*[=:]\s*ActivityRecord\{[^\n}]*?\bu(\d+)\s+([A-Za-z][A-Za-z0-9_.]+)/[^\s}]+")
EMULATOR=re.compile(r"emulator-[0-9]{4,6}\Z")


def check_foreground(adb, package):
    # Do not save raw dumpsys output, which can contain unrelated states.
    text=adb.run(["shell","dumpsys","activity","activities"],max_bytes=8*1024*1024)
    observed={(user,pkg) for user,pkg in RESUMED.findall(text)}
    require(observed=={("0",package)},
            "Foreground app cannot be verified as the single authorized package on user 0; capture refused")


def png_dimensions(data):
    require(45<=len(data)<=MAX_PNG and data.startswith(PNG_SIG),"Invalid or oversized PNG screenshot")
    off=8;dimensions=None;seen_idat=False;seen_iend=False
    while off<len(data):
        require(off+12<=len(data),"Truncated PNG chunk")
        size,kind=struct.unpack_from(">I4s",data,off)
        end=off+12+size
        require(end<=len(data),"Truncated PNG payload")
        payload=data[off+8:off+8+size]
        expected=struct.unpack_from(">I",data,off+8+size)[0]
        require(zlib.crc32(kind+payload)&0xffffffff==expected,"PNG CRC mismatch")
        if dimensions is None:
            require(kind==b"IHDR" and size==13,"Missing PNG header")
            w,h=struct.unpack_from(">II",payload)
            require(1<=w<=8192 and 1<=h<=8192 and w*h<=32_000_000,"Screenshot dimensions outside supported limit")
            dimensions=(w,h)
        elif kind==b"IHDR":
            raise CollectionError("Duplicate PNG header")
        if kind==b"IDAT":seen_idat=True
        if kind==b"IEND":
            require(size==0 and end==len(data),"Invalid PNG end")
            seen_iend=True;break
        off=end
    require(seen_idat and seen_iend and dimensions is not None,"Incomplete PNG screenshot")
    return dimensions


def capture(case, serial, package, capture_id, screen_id, label, adb_factory=LocalADB):
    require(EMULATOR.fullmatch(serial),"Screenshot Collector supports local Android emulators only")
    scope=authorize_device(case,serial,package,"screenshot_collect")
    safe_capture_id(capture_id)
    require(SCREEN_ID.fullmatch(screen_id),"screen-id must use SCR- prefix (PRD screen ID)")
    require(0<len(label.strip())<=100 and not any(ord(x)<32 for x in label),"Invalid screen label")
    parent=out_dir(scope["case"],"evidence/screenshots")
    with atomic_capture(parent,capture_id) as (stage,final):
        adb=adb_factory(serial)
        adb.ready()
        check_foreground(adb,package)
        payload=adb.run(["exec-out","screencap","-p"],binary=True,max_bytes=MAX_PNG,timeout=30)
        captured_at=now()
        # A second foreground check reduces, but cannot eliminate, focus/overlay races.
        check_foreground(adb,package)
        w,h=png_dimensions(payload)
        photo=stage/"screenshot.png"
        photo.write_bytes(payload)
        record={"schemaVersion":"1.0","kind":"adb_ui_screenshot","status":"private_unreviewed",
          "capturedAt":captured_at,"deviceSerial":serial,"packageName":package,"androidUser":0,
          "screenId":screen_id,"label":label.strip(),"width":w,"height":h,"sizeBytes":len(payload),
          "artifactPath":str((final/"screenshot.png").relative_to(scope["case"])).replace("\\","/"),
          "sha256":hash_file(photo),"source":"adb exec-out screencap -p; foreground checked before and after",
          "limitations":["Manual navigation only; screenshot does not prove the whole user flow.",
             "System overlays, notifications, account information or transient focus may be visible.",
             "Raw capture is private. Review, redact and obtain sharing permission before copying to research/screenshots.",
             "Secure/blank screens are not bypassed."]}
        write_json(stage/"capture.json",record)
    return final


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--case-root",required=True,type=Path);p.add_argument("--serial",required=True)
    p.add_argument("--package",required=True);p.add_argument("--capture-id",required=True)
    p.add_argument("--screen-id",required=True);p.add_argument("--label",required=True)
    args=p.parse_args(argv)
    try:
        print(capture(args.case_root,args.serial,args.package,args.capture_id,args.screen_id,args.label));return 0
    except (CollectionError,OSError,ValueError) as exc:
        print("ERROR: "+str(exc),file=sys.stderr);return 2


if __name__=="__main__":
    raise SystemExit(main())
