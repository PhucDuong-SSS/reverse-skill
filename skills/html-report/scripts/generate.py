#!/usr/bin/env python3
"""Validate a sanitized product model; generate a self-contained offline HTML report."""
import argparse
import base64
import copy
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import tempfile
from urllib.parse import urlsplit

from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[1]
GROUPS = ("competitors", "features", "screens", "flows", "apis", "analytics", "estimates", "decisions", "resources")
FACTS = {"observed", "static"}
MAX_JSON = 8 * 1024 * 1024
MAX_IMAGE = 8 * 1024 * 1024
MAX_IMAGES = 30 * 1024 * 1024


class ReportError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise ReportError(message)


def read_json(path):
    path = Path(path)
    require(path.is_file() and path.stat().st_size <= MAX_JSON, "JSON missing or too large: " + path.name)
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "Duplicate JSON key: " + key)
            result[key] = value
        return result
    def invalid(value):
        raise ReportError("Non-finite JSON number: " + value)
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique, parse_constant=invalid)


def check_schema(data):
    schema = read_json(ROOT / "schemas/report.schema.json")
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    errors = sorted(validator.iter_errors(data), key=lambda x: list(map(str, x.absolute_path)))
    if errors:
        error = errors[0]
        raise ReportError("Schema: " + "/".join(map(str, error.absolute_path)) + ": " + error.message[:250])


def local_path(root, relative):
    root = Path(root).resolve()
    path = Path(relative)
    require(not path.is_absolute() and ".." not in path.parts, "Absolute/traversal path forbidden")
    resolved = (root / path).resolve()
    require(resolved.is_relative_to(root), "Path escapes case")
    return resolved


def check_links(data):
    check_schema(data)
    seen = {}
    by_group = {}
    for group in GROUPS:
        by_group[group] = set()
        for item in data[group]:
            ident = item["id"]
            require(ident not in seen, "Duplicate ID: " + ident)
            seen[ident] = item
            by_group[group].add(ident)
    refs = {"competitorIds": "competitors", "featureIds": "features", "screenIds": "screens", "dependencies": "estimates"}
    events = set()
    estimated = {}
    for group in GROUPS:
        for item in data[group]:
            ident = item["id"]
            for field, target in refs.items():
                require(set(item.get(field, [])) <= by_group[target], "Unknown reference: " + ident + "." + field)
            if group == "analytics":
                key = (item["eventName"], item["status"] in FACTS)
                require(key not in events, "Duplicate analytics event in same evidence class: " + item["eventName"])
                events.add(key)
                params = [p["name"] for p in item["parameters"]]
                require(len(params) == len(set(params)), "Duplicate analytics parameter: " + ident)
            if group == "flows":
                nodes = [n["id"] for n in item["nodes"]]
                require(len(nodes) == len(set(nodes)), "Duplicate flow node: " + ident)
                for edge in item["edges"]:
                    require(edge["from"] in nodes and edge["to"] in nodes, "Unknown flow endpoint: " + ident)
            if group == "estimates":
                require(item["hours"] is None or math.isfinite(item["hours"]), "Invalid estimate: " + ident)
                estimated[ident] = item["dependencies"]
            if group == "resources":
                parsed = urlsplit(item["url"])
                require(parsed.scheme in {"http", "https"} and bool(parsed.hostname) and not parsed.username and not parsed.password,
                        "Only public HTTP(S) links without user credentials are supported: " + ident)
            if item["status"] in FACTS:
                require(bool(item["evidenceIds"] and item["findingIds"]), "Missing Evidence/Finding for " + ident)
            if item["status"] in {"proposed", "unknown", "tbd"}:
                require(not item["findingIds"], "Do not attribute a proposal or unknown to a Finding: " + ident)
    def visit(node, stack, done):
        require(node not in stack, "Cyclic estimate dependency: " + node)
        if node in done:
            return
        for dep in estimated[node]:
            visit(dep, stack | {node}, done)
        done.add(node)
    done = set()
    for node in estimated:
        visit(node, set(), done)
    return seen


def load_reviewer():
    path = ROOT.parent / "case-review/scripts/review_case.py"
    spec = importlib.util.spec_from_file_location("upstream_case_review", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def review_and_bind(case, data):
    reviewer = load_reviewer()
    # Upstream reads Markdown only; ensure symlinks cannot lead outside this case.
    for folder in ("evidence", "report"):
        require((case / folder).resolve().is_relative_to(case), "Case directory escapes root")
        for path in (case / folder).rglob("*.md"):
            require(path.resolve().is_relative_to(case), "Markdown escapes case")
    for name in ("scope.md", "workitems.md", "timeline.md"):
        require((case / name).resolve().is_relative_to(case), "Case Markdown escapes root")
    result = reviewer.review_case(case, strict=True, verify_hashes=True)
    require(result["status"] == "PASS", "Strict case review failed: " + ", ".join(x["code"] for x in result["issues"][:8]))
    scope = result["scope"]
    require(scope["auth_status"] == "granted" and scope["ready_for_act"] == "true" and scope["assets"],
            "Case scope not ready or asset list empty")
    issues = []
    findings, paths, _ = reviewer.parse_reports(case, issues)
    require(bool(findings and paths), "Canonical Markdown Finding and Path required")
    evidence, _ = reviewer.parse_evidence(case, reviewer.parse_workitems(case, issues)[0], issues, True)
    require(not any(x["level"] == "error" for x in issues), "Case graph invalid")
    by_finding = {f["id"]: f for f in findings}
    public_evidence, public_findings = {}, {}
    for group in GROUPS:
        for item in data[group]:
            ident = item["id"]
            for eid in item["evidenceIds"]:
                require(eid in evidence and evidence[eid]["status"] in {"observed", "validated"},
                        "Evidence missing or not active observed/validated: " + eid)
                public_evidence[eid] = {"id": eid, "status": evidence[eid]["status"],
                                       "record": "evidence/" + eid + ".md"}
            linked = set()
            for fid in item["findingIds"]:
                f = by_finding.get(fid)
                require(f is not None and f["status"] in {"candidate", "validated", "accepted_risk"},
                        "Finding missing or inactive: " + fid)
                linked.update(f["evidence_ids"])
                public_findings[fid] = {"id": fid, "status": f["status"], "evidenceIds": f["evidence_ids"]}
            if item["findingIds"]:
                require(set(item["evidenceIds"]) <= linked, "Evidence/Finding mismatch: " + ident)
                require(all(set(by_finding[fid]["evidence_ids"]) & set(item["evidenceIds"]) for fid in item["findingIds"]),
                        "Finding not supported by listed Evidence: " + ident)
    return {"status": "PASS", "summary": result["summary"], "evidence": list(public_evidence.values()),
            "findings": list(public_findings.values()), "note": "Kiểm tra cấu trúc, tham chiếu và hash đã ghi; không xác nhận tính đúng ngữ nghĩa."}


def embed_images(data, case):
    total = 0
    for screen in data["screens"]:
        if not screen.get("image"):
            continue
        image = local_path(case, screen["image"])
        require(image.is_relative_to((case / "research/screenshots").resolve()), "Screenshot must be under research/screenshots")
        require(image.is_file() and 0 < image.stat().st_size <= MAX_IMAGE, "Screenshot missing or too large: " + screen["id"])
        payload = image.read_bytes()
        total += len(payload)
        require(total <= MAX_IMAGES, "Total screenshot bytes exceed limit")
        suffix = image.suffix.lower()
        if suffix == ".png" and payload.startswith(b"\x89PNG\r\n\x1a\n"):
            mime = "image/png"
        elif suffix in {".jpg", ".jpeg"} and payload.startswith(b"\xff\xd8\xff"):
            mime = "image/jpeg"
        elif suffix == ".webp" and payload[:4] == b"RIFF" and payload[8:12] == b"WEBP":
            mime = "image/webp"
        else:
            raise ReportError("Screenshot signature mismatch: " + screen["id"])
        screen["imageData"] = "data:" + mime + ";base64," + base64.b64encode(payload).decode("ascii")
        del screen["image"]


def prepare(data, case=None, demo=False, draft=False):
    result = copy.deepcopy(data)
    check_links(result)
    if demo or draft:
        for group in GROUPS:
            for item in result[group]:
                require(item["status"] not in FACTS and not item["findingIds"] and not item["evidenceIds"] and not item.get("image"),
                        "Draft/demo must not include factual claims, case references or screenshots: " + item["id"])
        result["review"] = {"status": "DEMO" if demo else "DRAFT", "summary": {}, "evidence": [], "findings": [],
                            "note": "Dữ liệu minh họa" if demo else "Bản đề xuất chưa qua case review"}
    else:
        require(case is not None, "A reviewed case is required")
        result["review"] = review_and_bind(Path(case).resolve(), result)
        embed_images(result, Path(case).resolve())
    return result


def html_text(data):
    raw = json.dumps(data, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    template = (ROOT / "templates/index.html").read_text(encoding="utf-8")
    require(template.count("__REPORT_DATA__") == 1, "Invalid template placeholder")
    return template.replace("__REPORT_DATA__", raw)


def write_report(out, html):
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    destination = out / "index.html"
    fd, temporary = tempfile.mkstemp(prefix=".report-", suffix=".html", dir=out)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(html)
        os.replace(temporary, destination)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return destination


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--demo", action="store_true")
    mode.add_argument("--case-root", type=Path)
    parser.add_argument("--data", type=Path, help="Case-relative research JSON; defaults to research/report.json")
    parser.add_argument("--draft", action="store_true")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--validate-only", action="store_true")
    args = parser.parse_args(argv)
    try:
        require(args.validate_only or args.out is not None, "--out required unless --validate-only")
        if args.demo:
            require(not args.data and not args.draft, "--demo only uses the bundled sample")
            data = read_json(ROOT / "examples/report.json")
            prepared = prepare(data, demo=True)
        else:
            case = args.case_root.resolve()
            require(case.is_dir(), "Case root missing")
            path = local_path(case, args.data or "research/report.json")
            require((case / "research").resolve().is_relative_to(case) and path.is_relative_to((case / "research").resolve()), "Data must be inside case/research")
            data = read_json(path)
            if args.out:
                require((case / "report").resolve().is_relative_to(case) and args.out.resolve().is_relative_to((case / "report").resolve()), "Output must be inside case/report")
            prepared = prepare(data, case, draft=args.draft)
        html = html_text(prepared)
        if args.validate_only:
            print("PASS: schema, references, review mode = " + prepared["review"]["status"])
        else:
            print(write_report(args.out, html))
        return 0
    except (ReportError, OSError, ValueError) as exc:
        print("ERROR: " + str(exc), file=__import__("sys").stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
