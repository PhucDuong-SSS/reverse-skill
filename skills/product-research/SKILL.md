---
name: product-research
description: Optional authorized Android APK product research overlay for competitor analysis, original MVP/PRD, user flows, backend contract proposals, analytics, estimates, and eight-tab Vietnamese HTML reports. Requires upstream scope and evidence review; no target modification.
---

# Lutech Product Research

Use only when the user explicitly requests product research or PRD/HTML for an APK. This is an overlay after R1 rather than a PRIMARY route. Follow root RULES.md and AGENTS.md, including approval for scripts and separately authorized scope before target activity. Existing security analysis stays unchanged.

## 1. Intake and consent

Ask for APK(s), product name, target audience, desired locale, allowed sample/activities and case root. Explicitly disclose commands, file outputs and effects before executing repository scripts. No unknown APK on the host. Default to offline static analysis; check installed tooling using the upstream tool index. An isolated emulator with normal UI actions is optional only on a separately authorized device/scope; never circumvent login, entitlement, anti-tamper or privacy controls. Do not install anything automatically. Do not call production APIs or extract secrets. Use no unapproved external service. If tools unavailable, output limitations, not pretend observations.

Use platform-native router, case-init and case-guard per root rules. If missing tools, ask before bootstrap. Read upstream apk-reverse for available read-only static collection only; do not enter its modification, re-signing, hook or bypass workflows. Prefer fresh case-local decode directories; do not use --clean on existing case data.

## 2. Inventory and evidence

Read manifest, SDK references, resource categories, storage/client architecture and existing allowed UI screenshots. Optional local metadata inventory helper: scripts/collect_metadata.py in html-report. It reads a ZIP central directory and optionally a pre-decoded manifest without extracting APK content; it does not replace JADX/apktool. Use metadata only after scope authorization. Distinguish SDK presence from use, declared permissions from granted permissions, strings from reachable behavior, and client API contract from server logic.

Record exact versions, commands, date, sample ID/hash and limitations. Keep canonical scope.md, timeline.md, workitems.md and evidence/E-*.md per ../ops/evidence-finding-path.md and upstream helper/reviewer requirements. Produce a structured Markdown report inside case/report with F-* and P-* sections. Do not create dummy evidence to satisfy validation. Never publish raw code, tokens, PII, private endpoints or APK assets. Only share sanitized screenshots that the user is authorized to share. Keep originals private.

### 2.1 Android Collection (v0.3)

If explicitly requested, read references/android-collection.md for the approved scope contract, exact commands, limitations and private output paths. The three optional Python standard-library CLI helpers in scripts/ are:
- apk_collector.py: one authorized local USB/emulator serial + one installed Android user 0 package; collect base and installed split APK files with size and SHA-256 checks. No app install, root, remote ADB, app data collection or download.
- split_apk_analyzer.py: scoped local directory of regular APK files; inventory binary/text manifests, one base, consistent package/version, split identities and declared dependency gaps. No extraction, merging/re-signing or signature verification. A consistent_metadata result is not proof of installation or all possible split completeness.
- screenshot_collector.py: current visible screen in authorized local emulator; check authorized foreground package before/after, save raw PNG + capture metadata. Human navigation, no automatic tap, no crawler/bypass; reject unknown foreground state. Review for sensitive overlays and sharing rights.

Require root RULES approval for commands and an actual signed-off case with exact assets (adb:<serial>, package:<package>, or apk-dir:<absolute path>) and activities (apk_collect, split_analyze, screenshot_collect as applicable). Do not treat syntax of scope fields as proof of legal authorization. Offline mode only for local file analyzer; lab_only or authorized_target_only for device collection. No auto-install or network discovery.

Private collector directories under case/evidence/{apks,split-analysis,screenshots}/ are intermediate artifacts, not canonical observations or shareable report data. Record reviewed evidence provenance/repro/hash via canonical Evidence/Finding workflow. Review/redact permitted images before saving separate derivatives to case/research/screenshots and map screen.image with actual evidence/finding IDs. Preserve schema v2.0 and eight-tab generator without modifying HTML by hand. Do not promote an unreviewed capture automatically.

## 3. Research model

Use references/research-checklist.md and ../html-report/schemas/report.schema.json. Save the canonical product data at case/research/report.json; start with ../html-report/examples/report.json (demo only; remove demo data).
- Competitors: sanitized package/version, SDK evidence, observed feature summary and limitations.
- Features: product requirement, priority, keep/adapt/drop/new, business rules, edge cases, roles, acceptance criteria. Competitor-specific behavior belongs in evidence-backed classification; product proposals belong in separate proposed records.
- Screens: original interaction design, screen purpose and states, feature references, optional sanitized screenshot under research/screenshots/. No exact competitor UI recreation by default.
- Flows: nodes and labeled edges, alternate/error branches; stage for left-to-right layout; original product flows proposed.
- APIs: proposal based on client needs; verified client contracts only when linked to Evidence and Finding. Read references/backend-analysis.md.
- Analytics: event names, trigger, typed parameters, purpose; no user PII. Firebase events proposed unless verified.
- Estimates: role, hours, dependencies, assumptions and confidence. Unknown hours null; do not confuse estimate with actual.
- Decisions: owner, open question and status; never claim PO approved without evidence.
- Resources: URL, purpose, license if known; separate verified fact from suggestion.

For observed/static items, include canonical evidenceIds and findingIds. For inferred items, cite evidence when available and document limitations. For proposed/tbd/unknown, clearly identify unverified content. No invented data. Use dedicated IDs per group.

## 4. Review and report

Use docs-generator for canonical Markdown and diagram-generator for editable flow diagrams. Then use ../html-report/SKILL.md to run a strict read-only case review, validate schema/references and generate an offline HTML derivative. A failing strict case review blocks publication; fix actual missing evidence or make a separate proposal-only draft without inventing proof. Explicitly disclose that PASS checks traceability/file hash, not proof of product behavior.

## 5. Incremental updates

For an existing case, run only report-only workflow: read current research/report.json, make requested changes with stable IDs, preserve observed and static evidence, modify dependent flows/PRD/analytics/estimates consistently. Retain canonical records and do not reverse again unless explicitly requested. Regenerate HTML and state which records changed. No network or client configuration updates.

Default language: Vietnamese; keep code/IDs in English. No automatic publication, sending, skill install or community sharing.
