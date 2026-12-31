# Lutech Reverse Skill v0.3 — báo cáo nâng cấp

Ngày: 30/12/2026 · Phiên bản Lutech: 0.3.0 · Nền tảng: v0.2 (reverse-skill upstream v1.0.1).

## 1. Đã triển khai

| Module | Chức năng | Output |
|---|---|---|
| APK Collector | Thu thập một package đã được phép từ thiết bị USB/emulator local; lấy base + installed splits, đối chiếu manifest/size trước và sau, SHA-256, giữ nguyên file. | `work/<case>/evidence/apks/<capture-id>/` |
| Split APK Analyzer | Kiểm kê bộ APK local: binary/text manifest, cùng package/version, base/split name, declared dependencies, permissions, SDK, thành phần, DEX, ABI, native lib/asset, SHA-256. | `work/<case>/evidence/split-analysis/<capture-id>/` |
| Screenshot Collector | Chụp PNG màn hình đang hiển thị của đúng package trên emulator local; xác minh foreground trước/sau, kiểm tra PNG, ghi screen ID, metadata, SHA-256. | `work/<case>/evidence/screenshots/<capture-id>/` |

- Thêm 5 script Python standard library tại `skills/product-research/scripts/`: `apk_collector.py`, `split_apk_analyzer.py`, `screenshot_collector.py`, `apk_inventory.py`, `collection_common.py`.
- Thêm 23 test tổng hợp và mock ADB, trong `skills/product-research/tests/test_collection.py`.
- Thêm thư mục `samples/` với README; cập nhật .gitignore tránh commit APK/base/split và các container app package (không có APK thật trong release).
- Cập nhật README gốc, README_LUTECH và Product Research SKILL.md. Hướng dẫn end-to-end tại `skills/product-research/references/android-collection.md`.
- Tích hợp quy trình bằng chứng: output thu thập riêng tư → review/redact → Evidence/Finding/Path → product JSON schema 2.0 → strict case review → HTML (8 tab). Không tự nhúng raw APK, screenshot, log hay dữ liệu cá nhân vào report.

## 2. Kiểm tra scope và tính toàn vẹn

- Yêu cầu scope.md hợp lệ, auth granted và signoff ready_for_act true, asset và hoạt động được khai báo chính xác (không wildcard); từ chối phạm vi loại trừ/không hợp lệ. Các script kiểm tra cấu trúc phạm vi, không thay thế ủy quyền thật của người dùng.
- ADB local loopback, chỉ serial/package được chỉ định; chỉ user 0, không tự cài/chạy app, root, bypass, remote ADB, download hoặc truy cập app data. Không thu thập system APK.
- Dùng output directory riêng theo capture-id, lưu staging và chỉ publish sau khi thành công; không ghi đè capture cũ.
- Từ chối bộ APK trộn package/version, nhiều/thiếu base, split trùng, path không hợp lệ; đánh dấu partial khi thiếu dependency khai báo.
- Giữ raw screenshot private, không tự điều hướng/crawler, không vượt FLAG_SECURE. Từ chối nếu foreground không xác minh được. Human review ảnh trước khi chia sẻ.

## 3. Kiểm thử thực tế trong workspace

| Bộ test | Kết quả |
|---|---|
| Product Research: mock ADB + APK/PNG tổng hợp | 23/23 PASS |
| HTML report: Python/JS, schema, evidence, refs, output | 21 PASS / 1 SKIP trên 22 test |
| Upstream routing regression | 221/221 PASS + default-root regression PASS |

Browser smoke test SKIP vì không có binary Chromium. Các lệnh test đã được người dùng đồng ý; không kết nối thiết bị thật, cài app, tải mạng hoặc thay đổi cấu hình máy. Không chạy PowerShell/bootstrap upstream trong lần này. Không có APK hoặc screenshot thật được phân tích trong release.

## 4. Tương thích và quyết định triển khai

- Tạo bản mới từ v0.2, không sửa ZIP v0.2 đã giao. Giữ toàn bộ 650 file v0.2; 645 file không đổi byte-for-byte, 5 file được chỉnh có chủ đích (.gitignore, LUTECH_VERSION, README.md, README_LUTECH.md, skills/product-research/SKILL.md). Thêm 9 file gồm scripts, tests, docs, samples README và changelog này.
- Giữ LICENSE, upstream VERSION, routing.json, 44 PRIMARY routes, HTML generator, demo HTML và schema 2.0 byte-identical. Không migration, không phụ thuộc Node/Java cho ba script mới, không cài global. Module thu thập là phần opt-in trong product research overlay.
- APK inventory tối giản, không thay thế parser/resources/signature đầy đủ; không xác thực signer, hoàn chỉnh mọi on-demand split, quyền thực tế hoặc hành vi runtime. Không hỗ trợ phân tích trực tiếp .apks/.xapk/.aab.
- Chưa nghiệm thu trực tiếp trên các phiên bản Android/ADB thực tế. Screenshot chỉ emulator, thao tác UI thủ công, foreground check không bảo đảm loại bỏ overlay/race; cần dùng tài khoản test, xem ảnh và che thông tin nhạy cảm. Không bypass màn secure.
- APK Collector chỉ lấy các file .apk dưới /data/app hiện đang cài được phép; tùy môi trường có thể không đọc được. Không tự thu APK của app chưa được cấp phép.
- HTML vẫn giữ schema và UI v0.2. Agent cập nhật report.json từ evidence đã review (không có auto-import claim hay tự tạo bằng chứng). Tài liệu hướng dẫn mapping; không có chức năng tự phân tích mọi feature hay UI state.

## 5. Cách sử dụng

Đọc `README_LUTECH.md`, nhất là mục Android Collection, và hướng dẫn chi tiết `skills/product-research/references/android-collection.md`: scope, thư mục sample, các lệnh collector/analyzer/screenshot, mapping screenshot đã review và generate HTML. Chỉ chạy trên thiết bị/sample được phép sau khi duyệt plan và lệnh.
