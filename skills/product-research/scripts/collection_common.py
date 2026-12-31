"""Shared scope, local ADB and case artifact helpers. No auto-install or remote ADB."""
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

PACKAGE = re.compile(r"[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+\Z")
SERIAL = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}\Z")
CAPTURE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z")
MODES = {"offline", "lab_only", "authorized_target_only", "unrestricted_lab"}


class CollectionError(ValueError):
    pass


def require(ok, message):
    if not ok:
        raise CollectionError(message)


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def hash_file(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1024*1024), b""):
            h.update(block)
    return h.hexdigest()


def safe_package(value):
    require(PACKAGE.fullmatch(value), "Invalid Android package name")
    return value


def safe_serial(value):
    require(SERIAL.fullmatch(value), "Specify a local USB serial or emulator-NNNN; remote/TCP serials not supported")
    return value


def safe_capture_id(value):
    require(CAPTURE_ID.fullmatch(value), "Capture ID must be 1-64 letters, numbers, hyphen/underscore")
    return value


def inside(root, relative):
    root = Path(root).resolve()
    rel = Path(relative)
    require(not rel.is_absolute() and ".." not in rel.parts, "Case-relative path required")
    path = (root / rel).resolve()
    require(path.is_relative_to(root), "Path escapes case")
    return path


def scope_fields(case):
    """Parse simple upstream scope contract, rejecting ambiguous duplicate headings/fields."""
    case = Path(case).resolve()
    scope = inside(case, "scope.md")
    require(case.is_dir() and scope.is_file() and scope.stat().st_size <= 1024*1024, "Missing/invalid case scope.md")
    sections, section, field = {}, None, None
    fenced = False
    for line in scope.read_text(encoding="utf-8-sig").splitlines():
        if re.match(r"^\s*(?:```|~~~)", line):
            fenced = not fenced
            continue
        if fenced:
            continue
        h = re.fullmatch(r"##\s+([A-Za-z_]+)\s*", line)
        if h:
            section = h[1].lower()
            require(section not in sections, "Duplicate scope section: " + section)
            sections[section] = {}
            field = None
            continue
        if line.startswith("#"):
            section, field = None, None
            continue
        if section is None:
            continue
        m = re.fullmatch(r"-\s+([A-Za-z_]+):\s*(.*)", line)
        if m:
            field = m[1]
            require(field not in sections[section], "Duplicate scope field: " + section + "." + field)
            sections[section][field] = [m[2].strip()] if m[2].strip() else []
        elif field and re.match(r"^\s{2,}-\s+\S", line):
            sections[section][field].append(re.sub(r"^\s+-\s+", "", line).strip())
    def val(s,f):
        values=sections.get(s,{}).get(f,[])
        return values[0] if len(values)==1 else ""
    def values(s,f):
        result=[]
        for v in sections.get(s,{}).get(f,[]):
            if v.startswith("[") and v.endswith("]"):
                result.extend(t.strip().strip("'\"") for t in v[1:-1].split(",") if t.strip())
            elif v:
                result.append(v.strip("'\""))
        return set(result)
    require(val("auth","status").lower()=="granted", "scope auth.status must be granted")
    require(val("signoff","ready_for_act").lower()=="true", "scope signoff.ready_for_act must be true")
    mode=val("network_profile","mode")
    require(mode in MODES, "Invalid scope network_profile.mode")
    require(val("auth","basis") in {"written_contract","bug_bounty_scope","ctf_public","own_system","lab_only"}, "Valid scope auth.basis required")
    proof=val("auth","evidence_of_auth")
    require(bool(proof) and proof.upper() not in {"FILL_ME","TBD","UNKNOWN","PENDING","NONE","N/A"} and not proof.upper().startswith("REPLACE_"), "scope evidence_of_auth required")
    return {"case":case,"mode":mode,"assets":values("in_scope","assets"),
            "activities":values("in_scope","activities"),"excluded_assets":values("out_of_scope","assets"),
            "excluded_activities":values("out_of_scope","activities")}


def authorize_device(case, serial, package, activity):
    safe_serial(serial);safe_package(package)
    scope=scope_fields(case)
    require(scope["mode"] in {"lab_only","authorized_target_only"}, "Device collection requires lab_only or authorized_target_only scope")
    for asset in ("adb:"+serial, "package:"+package):
        require(asset in scope["assets"] and asset not in scope["excluded_assets"], "Exact authorized asset missing/excluded: "+asset)
    require(activity in scope["activities"] and activity not in scope["excluded_activities"], "Activity not authorized: "+activity)
    return scope


def authorize_directory(case, directory):
    scope=scope_fields(case)
    require("split_analyze" in scope["activities"] and "split_analyze" not in scope["excluded_activities"],
            "Activity not authorized: split_analyze")
    directory=Path(directory).resolve()
    require(directory.is_dir(), "APK directory not found")
    require("apk-dir:"+str(directory) in scope["assets"] and "apk-dir:"+str(directory) not in scope["excluded_assets"],
            "Exact resolved apk-dir:<absolute path> required in scope")
    return scope


def out_dir(case, relative):
    path=inside(case,relative)
    path.mkdir(parents=True,exist_ok=True)
    require(path.is_dir() and path.resolve().is_relative_to(Path(case).resolve()), "Invalid artifact directory")
    return path


@contextmanager
def atomic_capture(parent, capture_id):
    """Fresh directory, publish only after complete; existing captures never replaced."""
    safe_capture_id(capture_id)
    parent=Path(parent)
    final=parent/capture_id
    lock=parent/("."+capture_id+".lock")
    require(not final.exists() and not final.is_symlink(), "Capture ID already exists")
    try:
        lock.mkdir()
    except FileExistsError as e:
        raise CollectionError("Capture ID is in use or stale lock exists") from e
    stage=None
    try:
        require(not final.exists() and not final.is_symlink(), "Capture ID already exists")
        stage=Path(tempfile.mkdtemp(prefix=".pending-",dir=parent))
        yield stage,final
        require(not final.exists() and not final.is_symlink(), "Capture ID already exists")
        stage.rename(final)
    finally:
        if stage and stage.exists():
            shutil.rmtree(stage)
        lock.rmdir()


def write_json(path, data):
    Path(path).write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf-8")


class LocalADB:
    """Send only fixed argv to a local adb server, never connect/root/install/tap."""
    def __init__(self, serial):
        self.serial=safe_serial(serial)
        self.exe=shutil.which("adb")
        require(self.exe, "ADB not found; install Android Platform Tools separately after approval")
        self.env=os.environ.copy()
        for key in ("ADB_SERVER_SOCKET","ANDROID_ADB_SERVER_ADDRESS","ANDROID_ADB_SERVER_PORT","ANDROID_SERIAL"):
            self.env.pop(key,None)
        self.prefix=[self.exe,"-H","127.0.0.1","-P","5037","-s",self.serial]
    def run(self,args,timeout=30,binary=False,max_bytes=8*1024*1024):
        try:
            # Use a temp file rather than unbounded captured stdout, and avoid retaining stderr.
            with tempfile.TemporaryFile() as out:
                result=subprocess.run(self.prefix+list(args),stdout=out,stderr=subprocess.DEVNULL,
                                      env=self.env,timeout=timeout,check=False)
                require(result.returncode==0,"ADB command failed: "+args[0]+" (exit "+str(result.returncode)+")")
                require(out.tell()<=max_bytes,"ADB response exceeded limit")
                out.seek(0);raw=out.read()
        except subprocess.TimeoutExpired as exc:
            raise CollectionError("ADB command timed out: "+args[0]) from exc
        return raw if binary else raw.decode("utf-8",errors="strict")
    def ready(self):
        require(self.run(["get-state"]).strip()=="device","ADB device not connected/authorized")
