#!/usr/bin/env python3
"""Read-only inventory of an explicitly authorized local APK; no extraction or execution."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
import zipfile

ANDROID = "{http://schemas.android.com/apk/res/android}"


def collect(apk, manifest=None):
    apk = Path(apk)
    digest = hashlib.sha256()
    with apk.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(block)
    with zipfile.ZipFile(apk) as archive:
        names = [i.filename for i in archive.infolist() if not i.is_dir()]
        if "AndroidManifest.xml" not in names:
            raise ValueError("ZIP does not contain AndroidManifest.xml")
    result = {
        "apkSha256": digest.hexdigest(), "sizeBytes": apk.stat().st_size,
        "fileCount": len(names), "dexCount": sum(bool(re.fullmatch(r"classes(?:[0-9]+)?\.dex", n)) for n in names),
        "nativeLibraryCount": sum(n.startswith("lib/") and n.endswith(".so") for n in names),
        "abis": sorted({n.split("/")[1] for n in names if n.startswith("lib/") and len(n.split("/")) >= 3 and n.endswith(".so")}),
        "assetCount": sum(n.startswith("assets/") for n in names), "packageName": None,
        "versionName": None, "versionCode": None, "permissions": [], "componentCounts": {},
        "manifestStatus": "not_decoded", "limitations": ["ZIP inventory does not prove SDK runtime usage or server implementation."]
    }
    if manifest is not None:
        path = Path(manifest)
        if path.stat().st_size > 4 * 1024 * 1024:
            raise ValueError("Manifest exceeds size limit")
        raw = path.read_bytes()
        # Reject DTD/entity declarations, including UTF-16 encoded names.
        if b"<!DOCTYPE" in raw.replace(b"\x00", b"").upper() or b"<!ENTITY" in raw.replace(b"\x00", b"").upper():
            raise ValueError("DTD/entity declarations are not supported")
        root = ET.fromstring(raw)
        if root.tag != "manifest":
            raise ValueError("Not an Android manifest")
        result.update(packageName=root.get("package"), versionName=root.get(ANDROID+"versionName"),
                      versionCode=root.get(ANDROID+"versionCode"), manifestStatus="decoded_xml")
        result["permissions"] = sorted({e.get(ANDROID+"name") for e in root if e.tag.startswith("uses-permission") and e.get(ANDROID+"name")})
        result["componentCounts"] = {kind:len(root.findall("application/"+kind)) for kind in ("activity","service","receiver","provider")}
        result["limitations"].append("Decoded XML is user-supplied; document its origin and hash before using it as evidence.")
    else:
        result["limitations"].append("Binary manifest not decoded. Supply an authorized decoded XML file.")
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("apk", type=Path)
    p.add_argument("--manifest", type=Path)
    args = p.parse_args()
    print(json.dumps(collect(args.apk, args.manifest), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
