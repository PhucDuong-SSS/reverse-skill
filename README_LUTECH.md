# Lutech Reverse Skill v0.3 — hướng dẫn sử dụng

Bộ mở rộng Product Research của reverse-skill upstream v1.0.1, commit b972ad0e90f26d8f044828f004da22a4a585da12. Giữ nguyên LICENSE, routing.json, 44 PRIMARY routes và các toolchain của repo gốc. Không phải công cụ tự động tìm mọi tính năng của mọi APK: AI thực hiện nghiên cứu trên bằng chứng được phép; generator sinh HTML từ JSON.

## 1. Quick start (Ubuntu / Linux / macOS)

Giải nén ZIP, vào thư mục repo:
```bash
unzip lutech-reverse-skill-v0.3.zip
cd lutech-reverse-skill-v0.3
python3 -m venv .venv
source .venv/bin/activate
pip install -r skills/html-report/requirements.txt
```
Pip chỉ chạy khi bạn chấp thuận tải và cài dependency. Nếu môi trường offline đã có Python 3.10+ và jsonschema 4.x, không cần pip. Không cần database, Node.js, Java hay Android emulator để generate HTML demo.

File demo đã tạo: `demo/lutech-report/index.html`. Mở trực tiếp bằng Chrome/Firefox/Edge. Không cần chạy web server. Tất cả dữ liệu demo là giả định/đề xuất, không phải kết quả phân tích APK.

Nếu muốn tạo lại demo:
```bash
python3 skills/html-report/scripts/generate.py --demo --out demo/lutech-report
```
Nếu muốn phục vụ trong mạng nội bộ, tự cân nhắc quyền truy cập và chỉ sau khi đã kiểm tra nội dung:
```bash
python3 -m http.server 8089 --bind 127.0.0.1 --directory demo/lutech-report
```
Mở http://localhost:8089. Lệnh chỉ bind loopback; file HTML vẫn mở trực tiếp được.

## 2. Dùng với Claude Code hoặc Codex

Mở client trong thư mục repo đã giải nén (Claude Code đọc CLAUDE.md, Codex đọc AGENTS.md). Không cần cài bộ v0.1 và không ghi cấu hình global. Trên một project khác, cung cấp đường dẫn tuyệt đối đến repo và yêu cầu AI đọc AGENTS.md, RULES.md, skills/apk-reverse/SKILL.md và skills/product-research/SKILL.md. Sử dụng workspace của project để lưu work/<case>/.

Prompt:
> Sử dụng Lutech Product Research mode của repo này để phân tích mẫu APK đã được cấp phép ở đường dẫn [APK]. Project mới: [Tên]. Lập phạm vi offline, phân tích bằng tool hiện có (không cài tự động, không chỉnh sửa APK, không can thiệp cơ chế bảo vệ hoặc truy cập hệ thống ngoài phạm vi). Đọc kỹ các bằng chứng, phân biệt observed/static/inferred/unknown/proposed/tbd. Tạo report Markdown gốc, research/report.json theo schema v2.0, đề xuất MVP/PRD/Backend API/Analytics/estimate Android, iOS, BE, UI/UX, QA, kiểm tra case review và xuất HTML tiếng Việt. Nêu mọi giới hạn; xin xác nhận trước khi thực thi script theo RULES.md.

Agent điều phối thứ tự: router → scope → kiểm tra tool → đọc tĩnh hoặc UI được phép → Evidence / Finding / Path → Markdown → Product JSON → strict review → HTML.

Lưu ý: đây là repo mở cho agent đọc, không đăng ký slash command global tự động. Prompt trên là giao diện sử dụng được hỗ trợ; không giả định client đã cài /reverse-product.

## 3. Luồng manual — APK được cấp phép

Chỉ chạy sau khi đã đồng ý plan, đúng mẫu bạn có quyền phân tích. Lệnh case-init không tự biến một APK bất kỳ thành mẫu được cấp phép.
```bash
# Linux/macOS. Với Windows, dùng .ps1 tương ứng theo AGENTS.md.
bash skills/scripts/master-route.sh --hint "APK product research"
bash skills/scripts/case-init.sh --hint "APK product research" --case-name my-app
# Xem scope.md, điền xác nhận phạm vi, sample, auth, network_profile thực tế.
bash skills/scripts/case-guard.sh --case-root work/my-app
```
Nếu scope chưa sẵn sàng, dừng lại. Đọc tool-index (tạo bằng platform refresh khi bạn đồng ý). Đối với nghiên cứu tĩnh, dùng công cụ JADX/apktool đã cài và output mới trong case root, không dùng chức năng tự cài đặt/xóa dữ liệu nếu chưa duyệt. Có thể kiểm kê APK bằng helper sau (chỉ đọc ZIP/decoded XML, không giải mã hoặc thực thi APK):
```bash
python3 skills/html-report/scripts/collect_metadata.py /path/to/authorized.apk
# Với AndroidManifest.xml đã giải mã hợp lệ và đã xác minh nguồn:
python3 skills/html-report/scripts/collect_metadata.py /path/to/authorized.apk --manifest work/my-app/notes/AndroidManifest.xml
```
Helper in JSON ra stdout. Lưu kết quả vào notes/evidence nếu cần, ghi SHA-256, lệnh tái lập và provenance. Không có decoded Manifest thì package/version/permissions chưa xác định; đây không phải lỗi thành công giả.

Không chạy APK chưa biết trên host. Nếu cần quan sát UI, chỉ dùng thiết bị/emulator và hoạt động đã được phép, không làm thay đổi app/entitlement, không vượt cơ chế bảo vệ, không truy cập máy chủ ngoài scope. Thu thập screenshot được phép và đã che thông tin nhạy cảm; ảnh PNG/JPG/WebP để trong case/research/screenshots.

### 3.1 Android Collection — mới v0.3

- **APK Collector**: lấy base + split APK đang cài của một package được phép từ USB/emulator local, lưu trong case và hash; không tự tải/cài app.
- **Split APK Analyzer**: kiểm kê bộ APK tại thư mục local, đọc binary manifest, kiểm tra cùng package/version, ghi nhận dependency thiếu, DEX, ABI, permissions, components; không merge/re-sign.
- **Screenshot Collector**: chụp màn hình hiện tại trên emulator lab (kiểm tra foreground package trước/sau), lưu PNG + provenance; không crawler/tap, không bypass màn secure. Người dùng review/redact trước khi thêm vào HTML.

Đặt bộ APK local được phép trong `samples/<package>/<version>/`; các APK lấy từ ADB được lưu ở `work/<case>/evidence/apks/<capture-id>/`. Ba script Python dùng standard library (3.10+), chỉ APK Collector/Screenshot Collector cần ADB đã cài riêng. Scope phải khai báo chính xác asset/activity và có signoff; không tự tạo quyền.

**Hướng dẫn đầy đủ và lệnh cho từng module:** [Android Collection](skills/product-research/references/android-collection.md). V0.3 giữ nguyên schema 2.0, HTML generator và 44 PRIMARY routes; case v0.2 tiếp tục sử dụng bình thường.

## 4. Tạo báo cáo

Cấu trúc:
```text
work/my-app/
  scope.md
  timeline.md
  workitems.md
  evidence/E-*.md
  evidence/apks/                  # v0.3 raw APK/inventory, private
  evidence/split-analysis/        # v0.3 inventory từ thư mục local
  evidence/screenshots/           # v0.3 raw PNG/metadata, private
  report/analysis.md              # F-* và P-* theo upstream contract
  research/report.json           # schema v2.0, nguồn dữ liệu sản phẩm
  research/screenshots/           # chỉ bản đã kiểm tra để chia sẻ
  report/html/index.html          # báo cáo phát sinh
```
Agent tạo JSON từ nghiên cứu thật, tham khảo `skills/html-report/examples/report.json` nhưng bỏ toàn bộ ví dụ. Schema: `skills/html-report/schemas/report.schema.json`.

- 6 mức: observed/static/inferred/unknown/proposed/tbd.
- Observed/static bắt buộc có Evidence ID và Finding ID đã tồn tại.
- F- và E- là hồ sơ Markdown gốc; generator không sinh thêm bằng chứng.
- Case reviewer gốc kiểm tra hash đã ghi trong hồ sơ và mối liên kết; PASS không chứng minh ngữ nghĩa sản phẩm.
- Proposal cần ghi rõ là đề xuất, không tự chuyển thành fact.
- Không để token, PII, URL private, dữ liệu thật của người dùng, raw code hoặc raw log trong JSON. Human review trước khi chia sẻ.

Kiểm tra (chỉ khi đã duyệt lệnh):
```bash
python3 skills/case-review/scripts/review_case.py work/my-app --verify-hashes --strict
python3 skills/html-report/scripts/generate.py --case-root work/my-app --validate-only
python3 skills/html-report/scripts/generate.py --case-root work/my-app --out work/my-app/report/html
```
Generator gọi reviewer gốc ở strict mode. Lỗi review hoặc schema thì không thay HTML cũ. Output phải bên trong case/report. Demo và draft không tạo factual claims.

Nếu chưa có evidence nhưng cần bản PRD đề xuất, đặt mọi bản ghi là proposed/unknown/tbd hoặc inferred có nêu giới hạn; evidenceIds/findingIds rỗng, không screenshot. Tạo bản DRAFT riêng để tránh ghi đè báo cáo đã review:
```bash
python3 skills/html-report/scripts/generate.py --case-root work/my-app --draft --out work/my-app/report/draft
```

## 5. Update PRD không reverse lại
Sửa research/report.json theo yêu cầu PO. Giữ ID ổn định. Cập nhật các liên kết screen, feature, flow, API, event và estimate bị ảnh hưởng. Không đổi claim/evidence lịch sử khi chưa có bằng chứng mới. Validate và generate lại. HTML tự xuất, không sửa tay.

V0.1 dùng JSON schema chung và không tích hợp canonical case. V0.2 dùng schema 2.0 có kiểu riêng. Dữ liệu JSON v0.1 không tương thích trực tiếp; chuyển mapping sang schema mới và bổ sung Evidence/Finding khi có thật. Không có migration tự động trong lần phát hành này.

## 6. Kiểm thử
```bash
python3 -m unittest discover -s skills/html-report/tests -v
python3 -m unittest discover -s skills/product-research/tests -v
bash skills/scripts/test-routing.sh
```
Unit test không liên quan APK thật. Node.js dùng cho JS logic test tùy chọn. Playwright + Chromium local dùng cho browser smoke test tùy chọn; không tải browser tự động. Windows PowerShell coherence/smoke và bootstrap manifest là kiểm thử upstream nên chạy theo AGENTS.md sau khi duyệt các lệnh tương ứng. Nếu có PowerShell, regenerate skills/INDEX.md bằng extract-summaries.ps1 và chạy -Check. Xem CHANGELOG_LUTECH_V0.3.md và CHANGELOG_LUTECH.md cho kết quả thực tế.

## 7. Phạm vi / giới hạn
- Không sửa upstream decode.sh/ps1 hoặc cài thêm công cụ. Metadata helper bổ sung, dùng riêng để không ảnh hưởng backwards compatibility.
- Không crawler tự động, không dynamic instrumentation hay xác thực API server. V0.3 hỗ trợ thu APK/screenshot được phép nhưng chỉ đã test với fixture và ADB mock, chưa thử trên thiết bị thật.
- Chỉ chuẩn hóa data và trình bày; không tự làm wireframe chính thức hoặc tạo hình đối thủ.
- HTML offline 1 file, ảnh nhúng; giới hạn 8 MiB/ảnh, 30 MiB tổng. Browser layout và download cần xác nhận thực tế khi có Chromium.
- Repo vẫn chứa các module bảo mật upstream chưa chạy; chỉ sử dụng đúng phạm vi/ủy quyền.
