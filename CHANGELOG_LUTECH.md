# Lutech Reverse Skill v0.2 — báo cáo triển khai

Ngày: 30/12/2026. Nền tảng: reverse-skill v1.0.1, commit b972ad0e90f26d8f044828f004da22a4a585da12 (ZIP người dùng cung cấp).

## Đã thực hiện
1. Tích hợp trực tiếp bản sao upstream, giữ 44 PRIMARY routes và định dạng workflow hiện có; không cài global hay kết nối dịch vụ ngoài.
2. Thêm Product Research mode: competitor, original MVP, PRD, UI, business rules, QA, analytics, monetization và backend.
3. Thêm HTML Report với schema 2.0 tách 9 nhóm dữ liệu, 8 tab UI, search toàn báo cáo, filter độ tin cậy, flow có nhánh, Mermaid source, PRD, API card, analytics CSV, estimate theo role/CSV, link và zoom screenshot nếu có ảnh được phép.
4. Liên kết canonical Evidence/Finding/Path từ case Markdown, sử dụng strict review và SHA-256 của upstream. Không chấp nhận fact không có Evidence/Finding; tách DEMO/DRAFT khỏi case reviewed.
5. Validate trước khi ghi HTML; atomic replace một file, kiểm tra path, duplicate IDs, cross-references, cycle dependency, flow endpoints, JSON keys, image signature/size, escape HTML và CSV formula prefix. Không nhúng raw source, raw logs hay URL private theo workflow; kiểm tra thủ công vẫn cần thiết.
6. Thêm helper metadata APK ZIP + decoded manifest, output JSON gồm hash, file count, DEX, ABI, native libs, permission, component counts, package/version nếu có. Không tự decompile hay tự bootstrap.
7. Demo Draw Sounds giả định. Updated entry docs cho Claude/Codex; README_LUTECH và hướng dẫn nâng cấp từ v0.1.

## Kết quả kiểm thử
- Python: 20 unit tests PASS (schema, evidence, case review thật trên fixture tổng hợp, hash mismatch, ảnh, metadata, output fail-safe, tham chiếu).
- Node template logic test: 1 PASS trên DOM stub, kiểm tra 8 renderer, search, filter, escape và flow.
- Browser smoke test: 1 SKIP vì Chromium launcher có nhưng binary Chromium bị thiếu, không cài thêm phần mềm.
- Tổng bộ test mới: 22 test, 21 PASS / 1 SKIP.
- Bash routing regression: 221/221 PASS + default-root regression PASS.
- HTML demo generation + JS syntax check: PASS.
- Không chạy PowerShell coherence/smoke, không chạy bootstrap regression hoặc cài công cụ (không trong scope test được duyệt). Routing config không đổi; navigation index được cập nhật tự động từ frontmatter của 2 skill mới, cần xác nhận bằng upstream PowerShell -Check khi có môi trường phù hợp.
- Không test APK thực tế hoặc kiểm chứng layout/tương tác bằng trình duyệt thực. Fixture chỉ là nội dung tổng hợp.

## Quyết định và hạn chế
- Giữ VERSION upstream; thêm LUTECH_VERSION riêng. Không thêm PRIMARY route để tránh thay đổi routing. Product workflow là overlay opt-in qua entry docs.
- Không patch upstream decode.sh/ps1; tách metadata helper mới để giữ tương thích. Vẫn cần kiểm tra scope, tool availability và kết quả decode trước khi phân tích.
- Không có crawler Android, wireframe tự động chính thức, APK thực hoặc API server thật. Flow hỗ trợ đồ thị nhỏ offline; sơ đồ phức tạp nên dùng upstream diagram-generator.
- Không thay đổi security capabilities, license, config client, hoặc thực hiện tìm kiếm/scan/modify ngoài scope.
- JSON v0.1 cần chuyển sang schema 2.0; không có migration tự động.
- PASS kiểm tra liên kết và hash đã ghi, không đảm bảo kết luận đúng ngữ nghĩa, license ảnh hay dữ liệu đã được làm sạch. Người dùng kiểm tra trước khi chia sẻ.

## Kiểm tra bảo toàn source
- 633 file upstream được giữ lại, 625 file byte-identical.
- 8 file gốc chỉnh sửa: AGENTS.md, CLAUDE.md, README.md, RULES.md, skills/INDEX.md, skills/SKILL.md, skills/apk-reverse/SKILL.md, skills/docs-generator/SKILL.md.
- 17 file mới (gồm docs, modules, tests và demo).
- skills/config/routing.json và LICENSE giống byte-for-byte với ZIP nguồn. Không mất file gốc.
