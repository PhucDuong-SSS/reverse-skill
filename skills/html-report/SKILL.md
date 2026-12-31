---
name: html-report
description: Validate Lutech product research JSON against canonical upstream case evidence and export an offline Vietnamese eight-tab product portal, or regenerate a report from an existing case without target activity.
---

# HTML report
- Source of truth: case/research/report.json plus case/evidence and case/report Markdown. HTML is generated, never manually edited.
- Read root AGENTS.md/RULES.md. Obtain exact script approval; no network, third-party content execution, APK execution, automatic installation or target contact.
- Requirements: Python 3.10+ and jsonschema 4.x (install only with explicit approval). Scripts are client-neutral.
- Demo (fictional, no APK claims): `python3 skills/html-report/scripts/generate.py --demo --out demo/lutech-report`.
- Existing reviewed case: `python3 skills/html-report/scripts/generate.py --case-root work/<case> --out work/<case>/report/html`.
- Validate without writing: append `--validate-only` (out optional).
- For real cases, generation calls the upstream strict case reviewer with hash verification; requires scope readiness, canonical Finding/Path and valid Evidence links. It accepts only sanitized data; no raw excerpts, paths outside the case or arbitrary HTML.
- Draft proposal-only output: add `--draft`; no observed/static claims, Evidence or Finding references, screenshots, or claims of completed review. It does not run target analysis. Demo is always marked clearly.
- If strict review fails, fix actual evidence or use proposal-only draft. A successful validation verifies structure, links and recorded artifact hash, not semantic truth. The reviewer and generator cannot automatically certify publication readiness or redact all secrets; human review required.
- Output is a self-contained index.html with approved screenshots embedded, native 8-tab navigation, cross-tab search, status filters, flow graph, analytics + estimates CSV, and PRD cards. No external CDN.
- Report limitations, actual command results and output path. Share sanitized report only after review; don't share the case folder.
