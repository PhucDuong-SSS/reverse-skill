import base64
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


g = load("generate")
m = load("collect_metadata")


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.data = g.read_json(ROOT / "examples/report.json")

    def case_fixture(self, root):
        (root / "evidence").mkdir()
        (root / "report").mkdir()
        (root / "research/screenshots").mkdir(parents=True)
        artifact = root / "evidence/fixture.txt"
        artifact.write_text("synthetic fixture", encoding="utf-8")
        (root / "scope.md").write_text("# Scope\n\n## auth\n- status: granted\n\n## in_scope\n- assets:\n  - fixture.txt\n\n## network_profile\n- mode: offline\n\n## signoff\n- ready_for_act: true\n", encoding="utf-8")
        (root / "timeline.md").write_text("# Timeline\n\n## 2026-12-30T00:00:00Z | cre | static\n- evidence_ids: [E-001]\n", encoding="utf-8")
        (root / "workitems.md").write_text("| WI-001 | Fixture | cre | fixture.txt | binary | done | E-001 | |\n", encoding="utf-8")
        digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
        (root / "evidence/E-001.md").write_text("### E-001\n- severity: info\n- status: observed\n- content_hash: sha256:"+digest+"\n- artifact_path: evidence/fixture.txt\n- linked_workitem: WI-001\n- repro_command: synthetic fixture command\n- raw_excerpt: PRIVATE_FIXTURE\n", encoding="utf-8")
        (root / "report/analysis.md").write_text("### F-001\n- severity: info\n- status: candidate\n- confidence: medium\n- evidence_ids: [E-001]\n- location: fixture.txt:1\n\n### P-001\n- path_type: callflow\n- steps: |\n    1. Inspect fixture E-001 F-001.\n", encoding="utf-8")
        self.data["competitors"][0].update(status="static", evidenceIds=["E-001"], findingIds=["F-001"])

    def reject(self, fragment=None, mode="demo"):
        with self.assertRaises(g.ReportError) as caught:
            g.prepare(self.data, demo=mode=="demo", draft=mode=="draft")
        if fragment:
            self.assertIn(fragment, str(caught.exception))

    def test_demo_and_escaping(self):
        self.data["project"]["summary"] = '</script><script>alert("fixture")</script>'
        result = g.prepare(self.data, demo=True)
        html = g.html_text(result)
        self.assertIn("DEMO", html)
        self.assertNotIn('</script><script>alert("fixture")', html)
        self.assertIn(r"\u003c/script\u003e", html)
        self.assertNotIn("__REPORT_DATA__", html)

    def test_wrong_schema(self):
        del self.data["features"][0]["priority"]
        self.reject("Schema")

    def test_duplicate_id(self):
        self.data["features"].append(copy.deepcopy(self.data["features"][0]))
        self.reject("Duplicate ID")

    def test_unknown_feature_ref(self):
        self.data["screens"][0]["featureIds"]=["FEAT-unknown"]
        self.reject("Unknown reference")

    def test_bad_edge(self):
        self.data["flows"][0]["edges"][0]["to"]="missing"
        self.reject("Unknown flow endpoint")

    def test_cyclic_dependency(self):
        self.data["estimates"][0]["dependencies"]=["TASK-02"]
        self.reject("Cyclic")

    def test_missing_evidence(self):
        self.data["features"][0]["status"]="static"
        self.reject("Missing Evidence/Finding")

    def test_no_factual_demo(self):
        self.data["features"][0].update(status="observed", evidenceIds=["E-001"], findingIds=["F-001"])
        self.reject("Draft/demo")

    def test_draft_prohibits_evidence(self):
        self.data["features"][0]["evidenceIds"]=["E-001"]
        self.reject("Draft/demo", mode="draft")

    def test_unsafe_url(self):
        self.data["resources"][0]["url"]="https://name:secret@example.org/"
        self.reject("credentials")

    def test_reviewed_case_and_no_private_excerpt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            self.case_fixture(root)
            result=g.prepare(self.data, root)
            self.assertEqual(result["review"]["status"], "PASS")
            self.assertEqual(result["review"]["findings"][0]["status"], "candidate")
            self.assertEqual(result["review"]["evidence"][0]["id"], "E-001")
            self.assertNotIn("PRIVATE_FIXTURE",g.html_text(result))

    def test_hash_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            self.case_fixture(root)
            (root/"evidence/fixture.txt").write_text("changed")
            with self.assertRaisesRegex(g.ReportError,"artifact.hash_mismatch"):
                g.prepare(self.data, root)

    def test_unknown_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            self.case_fixture(root)
            self.data["competitors"][0]["evidenceIds"]=["E-999"]
            with self.assertRaisesRegex(g.ReportError,"Evidence missing"):
                g.prepare(self.data,root)

    def test_not_ready_scope(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            self.case_fixture(root)
            p=root/"scope.md"
            p.write_text(p.read_text().replace("granted","pending"))
            with self.assertRaisesRegex(g.ReportError,"Strict case review failed"):
                g.prepare(self.data,root)

    def test_image_embedded_and_no_path_leak(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            self.case_fixture(root)
            name="research/screenshots/safe.png"
            (root/name).write_bytes(base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRroAAAAASUVORK5CYII="))
            self.data["screens"][0]["image"]=name
            result=g.prepare(self.data, root)
            self.assertTrue(result["screens"][0]["imageData"].startswith("data:image/png;base64,"))
            self.assertNotIn(name,g.html_text(result))

    def test_invalid_image(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            self.case_fixture(root)
            name="research/screenshots/bad.png"
            (root/name).write_bytes(b"<svg/>")
            self.data["screens"][0]["image"]=name
            with self.assertRaisesRegex(g.ReportError,"signature mismatch"):
                g.prepare(self.data,root)

    def test_path_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(g.ReportError,"traversal"):
                g.local_path(Path(tmp),"research/../scope.md")

    def test_invalid_generation_keeps_existing_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);self.case_fixture(root)
            old=g.write_report(root/"report/html","old version")
            self.data["competitors"][0]["evidenceIds"]=["E-MISSING"]
            (root/"research/report.json").write_text(json.dumps(self.data))
            ret=g.main(["--case-root",str(root),"--out",str(old.parent)])
            self.assertEqual(ret,2);self.assertEqual(old.read_text(),"old version")

    def test_metadata_zip_only_and_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);apk=root/"fixture.apk"
            with zipfile.ZipFile(apk,"w") as z:
                for name in ["AndroidManifest.xml","classes.dex","classes2.dex","lib/arm64-v8a/libfixture.so","assets/demo"]:
                    z.writestr(name,"synthetic")
            inventory=m.collect(apk)
            self.assertEqual(inventory["dexCount"],2)
            self.assertIsNone(inventory["packageName"])
            manifest=root/"manifest.xml"
            manifest.write_text('<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="com.example.fixture" android:versionName="1"><uses-permission android:name="android.permission.INTERNET"/><application><activity/></application></manifest>')
            inventory=m.collect(apk,manifest)
            self.assertEqual(inventory["packageName"],"com.example.fixture")
            self.assertEqual(inventory["componentCounts"]["activity"],1)
            self.assertEqual(inventory["permissions"],["android.permission.INTERNET"])

    def test_metadata_rejects_non_apk_zip(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"wrong.apk"
            with zipfile.ZipFile(p,"w") as z:z.writestr("file.txt","sample")
            with self.assertRaisesRegex(ValueError,"AndroidManifest"):
                m.collect(p)


if __name__ == "__main__":
    unittest.main()
