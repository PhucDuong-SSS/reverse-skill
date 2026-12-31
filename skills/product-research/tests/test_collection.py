"""Synthetic APKs and fake ADB only. No real device, network or app execution."""
import hashlib
import json
from pathlib import Path
import shutil
import struct
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
import zipfile
import zlib

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from collection_common import CollectionError, scope_fields, hash_file, LocalADB
from apk_inventory import analyze_set, manifest_fields, ANDROID_URI, NO_INDEX
from apk_collector import collect, installed_paths
from split_apk_analyzer import analyze
from screenshot_collector import capture, png_dimensions

PACKAGE="com.example.fixture"
SERIAL="emulator-5554"
PREFIX="/data/app/~~fixture/com.example.fixture-123/"

def scope(case, directory, status="granted", ready="true", activities="apk_collect, split_analyze, screenshot_collect",
          mode="lab_only", excluded="[]", package=PACKAGE):
    (case/"scope.md").write_text(f"""# Case Scope
## auth
- status: {status}
- basis: lab_only
- evidence_of_auth: synthetic-fixture-approved
## in_scope
- assets:
  - adb:{SERIAL}
  - package:{package}
  - apk-dir:{directory.resolve()}
- activities: [{activities}]
## out_of_scope
- assets: {excluded}
- activities: []
## network_profile
- mode: {mode}
## signoff
- ready_for_act: {ready}
""",encoding="utf-8")

def xml_manifest(package=PACKAGE, version=7, split=None, config=None, dependency=None, major=0, version_name="1.0"):
    s=f' split="{split}"' if split else ""
    c=f' android:configForSplit="{config}"' if config is not None else ""
    v=f' android:versionName="{version_name}"' if version_name is not None else ""
    u=f'<uses-split android:name="{dependency}"/>' if dependency else ""
    return (f'<manifest xmlns:android="{ANDROID_URI}" package="{package}" android:versionCode="{version}" '
            f'android:versionCodeMajor="{major}"{v}{s}{c}>{u}'
            '<uses-sdk android:minSdkVersion="23" android:targetSdkVersion="35"/>'
            '<uses-permission android:name="android.permission.INTERNET"/>'
            '<application><activity android:name=".Main"/></application></manifest>').encode()

def binary_manifest(utf8=True, split=None):
    # Real ResXMLTree chunk layout; only synthetic fixture data.
    strings=["manifest","package",PACKAGE,ANDROID_URI,"versionCode","versionCodeMajor","versionName","1.0",
             "uses-permission","name","android.permission.INTERNET","application","activity",".Main","split","config.en"]
    ix={s:i for i,s in enumerate(strings)}
    encoded=[];offsets=[];n=0
    for s in strings:
        b=s.encode("utf-8" if utf8 else "utf-16-le")
        item=bytes([len(s),len(b)])+b+b"\0" if utf8 else struct.pack("<H",len(s))+b+b"\0\0"
        offsets.append(n);encoded.append(item);n+=len(item)
    data=b"".join(encoded);data+=b"\0"*((-len(data))%4)
    start=28+4*len(strings)
    pool=struct.pack("<HHIIIIII",1,28,start+len(data),len(strings),0,0x100 if utf8 else 0,start,0)
    pool+=struct.pack("<"+"I"*len(offsets),*offsets)+data
    def attr(ns,name,typ,val):
        return struct.pack("<IIIHBBI",ix[ns] if ns else NO_INDEX,ix[name],NO_INDEX,8,0,typ,ix[val] if typ==3 else val)
    def open_(name,attrs):
        blob=b"".join(attrs)
        return struct.pack("<HHIII",0x102,16,36+len(blob),1,NO_INDEX)+struct.pack("<IIHHHHHH",NO_INDEX,ix[name],20,20,len(attrs),0,0,0)+blob
    def close(name):
        return struct.pack("<HHIIIII",0x103,16,24,1,NO_INDEX,NO_INDEX,ix[name])
    a=[attr(None,"package",3,PACKAGE),attr(ANDROID_URI,"versionCode",0x10,7),attr(ANDROID_URI,"versionCodeMajor",0x10,1),
       attr(ANDROID_URI,"versionName",3,"1.0")]
    if split:a.append(attr(None,"split",3,split))
    body=pool+open_("manifest",a)+open_("uses-permission",[attr(ANDROID_URI,"name",3,"android.permission.INTERNET")])+close("uses-permission")
    body+=open_("application",[])+open_("activity",[attr(ANDROID_URI,"name",3,".Main")])+close("activity")+close("application")+close("manifest")
    return struct.pack("<HHI",3,8,8+len(body))+body

def write_apk(path, raw=None, **kwargs):
    with zipfile.ZipFile(path,"w") as z:
        z.writestr("AndroidManifest.xml",raw if raw is not None else xml_manifest(**kwargs))
        z.writestr("classes.dex",b"not-executable-fixture")
        z.writestr("lib/arm64-v8a/libfixture.so",b"fixture")
        z.writestr("assets/test.txt",b"fixture")
    return path

def png():
    def chunk(k,b):
        return struct.pack(">I",len(b))+k+b+struct.pack(">I",zlib.crc32(k+b)&0xffffffff)
    return b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",1,1,8,2,0,0,0))+chunk(b"IDAT",zlib.compress(b"\x00\x01\x02\x03"))+chunk(b"IEND",b"")

def resumed(package=PACKAGE, user=0):
    return f"  topResumedActivity=ActivityRecord{{5fdc32 u{user} {package}/.Main t5}}\n"

class FakeADB:
    def __init__(self, files=(), foreground=None, payload=None, incomplete=False, changed=False, change_size=False):
        self.files={PREFIX+p.name:p for p in files}
        self.foreground=list(foreground if foreground is not None else [resumed(),resumed()])
        self.payload=png() if payload is None else payload
        self.incomplete=incomplete;self.changed=changed;self.change_size=change_size;self.path_count=0;self.calls=[]
    def ready(self):
        self.calls.append(["get-state"])
    def run(self,args,**kw):
        self.calls.append(args)
        if args==["shell","pm","path","--user","0",PACKAGE]:
            self.path_count+=1
            if self.changed and self.path_count==2:return "package:"+PREFIX+"changed.apk\n"
            return "".join("package:"+p+"\n" for p in self.files)
        if args[:3]==["shell","stat","-c"]:
            return str(self.files[args[4]].stat().st_size+(1 if self.change_size and self.path_count==2 else 0))
        if args[0]=="pull":
            if self.incomplete:Path(args[2]).write_bytes(b"bad")
            else:shutil.copyfile(self.files[args[1]],args[2])
            return "ok"
        if args==["shell","dumpsys","activity","activities"]:return self.foreground.pop(0)
        if args==["exec-out","screencap","-p"]:return self.payload
        raise AssertionError(f"Unexpected mock command {args}")

class CollectionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.case=self.root/"case";self.case.mkdir()
        self.samples=self.root/"samples";self.samples.mkdir()
        self.base=write_apk(self.samples/"base.apk")
        self.split=write_apk(self.samples/"split_config.en.apk",split="config.en")
        scope(self.case,self.samples)
    def read(self,path):
        return json.loads(path.read_text(encoding="utf-8"))
    def test_scope_missing_or_denied_before_device(self):
        factory=Mock(side_effect=AssertionError("Unauthorized ADB"))
        for status in ("pending","denied"):
            scope(self.case,self.samples,status=status)
            with self.assertRaises(CollectionError):collect(self.case,SERIAL,PACKAGE,"x",factory)
        (self.case/"scope.md").unlink()
        with self.assertRaises(CollectionError):collect(self.case,SERIAL,PACKAGE,"x",factory)
        factory.assert_not_called()
    def test_wrong_scope_assets_activity_offline_and_signoff(self):
        factory=Mock(side_effect=AssertionError("Unauthorized ADB"))
        for opts in ({"package":"com.other.fixture"},{"activities":"split_analyze"},{"mode":"offline"},{"ready":"false"},
                     {"excluded":f"[package:{PACKAGE}]"}):
            scope(self.case,self.samples,**opts)
            with self.assertRaises(CollectionError):collect(self.case,SERIAL,PACKAGE,"x",factory)
        scope(self.case,self.samples)
        with self.assertRaises(CollectionError):collect(self.case,"127.0.0.1:5555",PACKAGE,"x",factory)
        factory.assert_not_called()
    def test_placeholder_or_invalid_authorization_rejected(self):
        path=self.case/"scope.md"
        original=path.read_text()
        for modified in (original.replace("synthetic-fixture-approved","REPLACE_WITH_ACTUAL_APPROVAL_REFERENCE"),
                         original.replace("basis: lab_only","basis: unknown")):
            path.write_text(modified)
            with self.assertRaises(CollectionError):scope_fields(self.case)
    def test_local_adb_uses_fixed_loopback(self):
        def fake_run(argv,**kwargs):
            self.assertEqual(argv,["/mock/adb","-H","127.0.0.1","-P","5037","-s",SERIAL,"get-state"])
            self.assertNotIn("ADB_SERVER_SOCKET",kwargs["env"])
            self.assertNotIn("ANDROID_ADB_SERVER_ADDRESS",kwargs["env"])
            self.assertNotIn("ANDROID_SERIAL",kwargs["env"])
            self.assertNotIn("shell",kwargs)
            kwargs["stdout"].write(b"device\n")
            return Mock(returncode=0)
        with patch("collection_common.shutil.which",return_value="/mock/adb"), \
             patch("collection_common.subprocess.run",side_effect=fake_run) as runner, \
             patch.dict("os.environ",{"ADB_SERVER_SOCKET":"tcp:remote:5037","ANDROID_ADB_SERVER_ADDRESS":"remote","ANDROID_SERIAL":"other"}):
            LocalADB(SERIAL).ready()
            runner.assert_called_once()
    def test_duplicate_scope_rejected(self):
        with (self.case/"scope.md").open("a") as f:f.write("\n## auth\n- status: granted\n")
        with self.assertRaises(CollectionError):scope_fields(self.case)
    def test_binary_utf8_utf16(self):
        for utf8 in (True,False):
            raw=binary_manifest(utf8)
            fields=manifest_fields(raw)
            self.assertEqual(fields["manifestFormat"],"binary_axml")
            self.assertEqual(fields["packageName"],PACKAGE)
            self.assertEqual(fields["versionCode"],str((1<<32)|7))
            self.assertEqual(fields["componentCounts"]["activity"],1)
            self.assertIn("android.permission.INTERNET",fields["permissions"])
            write_apk(self.base,raw=raw)
            write_apk(self.split,raw=binary_manifest(utf8,"config.en"))
            self.assertEqual(analyze_set([self.split,self.base])["splitCount"],1)
    def test_invalid_binary_and_xml(self):
        for b in (b"\x03\x00bad", binary_manifest()[:-1], b'<!DOCTYPE x [<!ENTITY a "b">]><manifest/>'):
            with self.assertRaises(CollectionError):manifest_fields(b)
    def test_inventory_fields(self):
        inv=analyze_set([self.split,self.base])
        self.assertEqual(inv["status"],"consistent_metadata")
        self.assertEqual(inv["apkCount"],2);self.assertEqual(inv["baseFile"],"base.apk")
        self.assertEqual(inv["splitCount"],1);self.assertEqual(inv["dexCount"],2)
        self.assertEqual(inv["abis"],["arm64-v8a"]);self.assertEqual(inv["declaredPermissions"],["android.permission.INTERNET"])
        self.assertEqual(inv["parts"][0]["sha256"],hash_file(self.base))
    def test_base_only(self):
        inv=analyze_set([self.base])
        self.assertEqual(inv["apkCount"],1)
        self.assertEqual(inv["splitCount"],0)
    def test_mixed_identity(self):
        for opts in ({"package":"com.other.fixture"},{"version":8},{"major":1},{"version_name":"2.0"}):
            write_apk(self.split,split="config.en",**opts)
            with self.assertRaises(CollectionError):analyze_set([self.base,self.split])
    def test_duplicate_or_missing_base_and_split(self):
        with self.assertRaises(CollectionError):analyze_set([self.split])
        extra=write_apk(self.samples/"extra.apk")
        with self.assertRaises(CollectionError):analyze_set([self.base,extra])
        write_apk(extra,split="config.en")
        with self.assertRaises(CollectionError):analyze_set([self.base,self.split,extra])
    def test_missing_dependency_is_partial(self):
        write_apk(self.split,split="feature.config.en",config="feature",dependency="feature")
        inv=analyze_set([self.base,self.split])
        self.assertEqual(inv["status"],"partial")
        self.assertEqual(inv["missingDeclaredSplits"],["feature"])
    def test_bad_zip_and_duplicate_manifest(self):
        self.split.write_bytes(b"not zip")
        with self.assertRaises(CollectionError):analyze_set([self.base,self.split])
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore",UserWarning)
            with zipfile.ZipFile(self.base,"a") as z:z.writestr("AndroidManifest.xml",xml_manifest())
        with self.assertRaises(CollectionError):analyze_set([self.base])
    def test_collect_two_apks_and_no_overwrite(self):
        adb=FakeADB([self.base,self.split])
        dest=collect(self.case,SERIAL,PACKAGE,"app-1",lambda serial:adb)
        self.assertEqual(dest,self.case/"evidence/apks/app-1")
        rec=self.read(dest/"collection.json");inv=self.read(dest/"inventory.json")
        self.assertEqual(inv["packageName"],PACKAGE)
        self.assertEqual(rec["files"][0]["sha256"],hash_file(dest/"base.apk"))
        self.assertEqual((dest/"base.apk").read_bytes(),self.base.read_bytes())
        self.assertEqual(adb.path_count,2)
        factory=Mock(side_effect=AssertionError("Should not overwrite"))
        with self.assertRaises(CollectionError):collect(self.case,SERIAL,PACKAGE,"app-1",factory)
        factory.assert_not_called()
    def test_collect_path_refusal(self):
        for bad in ("/data/user/0/com.example.fixture/base.apk","/data/app/../user/base.apk","/system/app/base.apk","/data/app/dir/base.apk;pwd"):
            mock=Mock();mock.run.return_value="package:"+bad+"\n"
            with self.assertRaises(CollectionError):installed_paths(mock,PACKAGE)
    def test_collect_failure_does_not_publish(self):
        for params in ({"incomplete":True},{"changed":True},{"change_size":True}):
            adb=FakeADB([self.base,self.split],**params)
            with self.assertRaises(CollectionError):collect(self.case,SERIAL,PACKAGE,"app-fail",lambda _:adb)
            self.assertFalse(list((self.case/"evidence/apks").iterdir()))
    def test_collector_wrong_manifest_rejected(self):
        write_apk(self.base,package="com.other.fixture")
        adb=FakeADB([self.base])
        with self.assertRaises(CollectionError):collect(self.case,SERIAL,PACKAGE,"wrong",lambda _:adb)
        self.assertFalse(list((self.case/"evidence/apks").iterdir()))
    def test_analyzer_offline_and_hash(self):
        scope(self.case,self.samples,mode="offline")
        dest=analyze(self.case,self.samples,"analysis")
        self.assertEqual(self.read(dest/"inventory.json")["splitCount"],1)
        self.assertEqual(self.read(dest/"analysis.json")["artifactSha256"],hash_file(dest/"inventory.json"))
        with self.assertRaises(CollectionError):analyze(self.case,self.samples,"analysis")
    def test_analyzer_scope_symlink_and_no_apks(self):
        other=self.root/"other";other.mkdir()
        with self.assertRaises(CollectionError):analyze(self.case,other,"bad")
        link=self.samples/"link.apk"
        link.symlink_to(self.base)
        with self.assertRaises(CollectionError):analyze(self.case,self.samples,"bad")
        scope(self.case,other,mode="offline")
        with self.assertRaises(CollectionError):analyze(self.case,other,"bad")
    def test_screenshot_capture_metadata(self):
        adb=FakeADB()
        dest=capture(self.case,SERIAL,PACKAGE,"home-01","SCR-HOME","Home",lambda _:adb)
        rec=self.read(dest/"capture.json")
        self.assertEqual(rec["width"],1);self.assertEqual(rec["height"],1)
        self.assertEqual(rec["sha256"],hashlib.sha256(png()).hexdigest())
        self.assertEqual(rec["status"],"private_unreviewed")
        self.assertEqual((dest/"screenshot.png").read_bytes(),png())
        self.assertEqual(adb.calls.count(["exec-out","screencap","-p"]),1)
        self.assertFalse((self.case/"research/screenshots").exists())
    def test_screenshot_wrong_foreground_pre_post(self):
        for states in ([resumed("com.other.app")],[resumed(),resumed("com.other.app")],[resumed(user=10)],[resumed()+resumed("com.other.app")],["not found"]):
            adb=FakeADB(foreground=states)
            with self.assertRaises(CollectionError):capture(self.case,SERIAL,PACKAGE,"home-01","SCR-HOME","Home",lambda _:adb)
            self.assertFalse(list((self.case/"evidence/screenshots").iterdir()))
    def test_screenshot_bad_png_and_scope(self):
        for payload in (b"not png",png()[:-5],png()[:30]+b"x"+png()[31:]):
            adb=FakeADB(payload=payload)
            with self.assertRaises(CollectionError):capture(self.case,SERIAL,PACKAGE,"home-01","SCR-HOME","Home",lambda _:adb)
        factory=Mock(side_effect=AssertionError("Unauthorized device"))
        for serial in ("usb123","emulator-5556"):
            with self.assertRaises(CollectionError):capture(self.case,serial,PACKAGE,"home-01","SCR-HOME","Home",factory)
        with self.assertRaises(CollectionError):capture(self.case,SERIAL,PACKAGE,"../bad","SCR-HOME","Home",factory)
        with self.assertRaises(CollectionError):capture(self.case,SERIAL,PACKAGE,"home-01","HOME","Home",factory)
        factory.assert_not_called()
    def test_png_dimensions(self):
        self.assertEqual(png_dimensions(png()),(1,1))

if __name__=="__main__":
    unittest.main()
