# Android Collection — v0.3 (hướng dẫn thực hành)

Ba module bổ sung vào Product Research, không thay thế upstream `apk-reverse`, không thay đổi routing hoặc schema báo cáo HTML 2.0. Chỉ làm việc với thiết bị, bản APK và hoạt động bạn thực sự có quyền thực hiện. Sở hữu thiết bị không đồng nghĩa với quyền sao chép/phân phối mọi app trên thiết bị đó.

## Chuẩn bị

- Python 3.10+ (module mới chỉ dùng standard library); Android SDK Platform Tools đã cài riêng cho ADB collector. Analyzer offline không cần ADB, Java, JADX, apktool hay emulator. Các tool thu thập không tự cài thêm dependency.
- APK mẫu do bạn sở hữu/được phép nghiên cứu: đặt trong `samples/<package>/<version>/`, mỗi thư mục chỉ chứa một bộ APK cùng phiên bản. Không commit/bundle APK.
- Hoặc sử dụng emulator lab chứa app đã được cài hợp lệ. APK Collector hỗ trợ thiết bị USB đã được người dùng cho phép và emulator local; screenshot chỉ hỗ trợ emulator local. Không `adb connect`, không root, không cài app, không trích xuất dữ liệu người dùng, không bypass entitlement/security.
- Đọc [hướng dẫn ADB chính thức](https://developer.android.com/tools/adb) nếu thiết bị chưa được thiết lập. Kết nối/khởi chạy emulator là thao tác do bạn thực hiện. Trong lab, dùng tài khoản thử nghiệm, tắt thông báo cá nhân và giới hạn network đúng phạm vi đã duyệt.
- Xem plan của agent và duyệt rõ ràng các lệnh trước khi agent chạy theo AGENTS.md/RULES.md. Việc khai báo scope không thay cho sự đồng ý này. Các lệnh dưới đây là ví dụ, chưa chạy trên thiết bị thật.

## 1. Khởi tạo case và scope

Từ thư mục repo, chạy sau khi duyệt:

```bash
bash skills/scripts/case-init.sh --hint "APK product research" --case-name my-app
adb devices -l
```

`adb devices -l` chỉ dùng để xác định serial của thiết bị lab được phép. Chọn package ID dựa trên ứng dụng mà bạn có quyền khảo sát. Không tự thu thập tất cả ứng dụng. Sửa **các trường tương ứng của** `work/my-app/scope.md`, giữ các phần meta, deliverables, constraints, checklist và references còn lại theo contract. Ví dụ cấu trúc (không copy nguyên ví dụ thay cho ủy quyền thật):

```markdown
## auth
- status: granted
- basis: lab_only
- evidence_of_auth: REPLACE_WITH_ACTUAL_APPROVAL_REFERENCE

## in_scope
- assets:
  - adb:emulator-5554
  - package:com.example.app
  - apk-dir:/absolute/path/to/repo/work/my-app/evidence/apks/sample-01
  - apk-dir:/absolute/path/to/repo/samples/com.example.app/1.0
- surfaces: [mobile]
- activities: [apk_collect, split_analyze, screenshot_collect]

## out_of_scope
- assets: []
- activities: [dos, phishing_real_users, unrestricted_exfil]

## network_profile
- mode: lab_only

## signoff
- ready_for_act: true
```

Thay serial, package, đường dẫn bằng giá trị thực (đường dẫn apk-dir phải là **absolute path đã resolve**, không dùng wildcard). Chỉ đặt status granted / ready_for_act true khi có ủy quyền và đã review in/out scope. Nếu chỉ dùng APK local: mode offline, activity split_analyze, asset apk-dir đúng thư mục; không cần asset adb/package cho thao tác offline. Không dùng mode offline cho thao tác ADB. Chạy upstream case-guard theo quy định trước khi ACT:

```bash
bash skills/scripts/case-guard.sh --case-root work/my-app
```

## 2. APK Collector

```bash
python3 skills/product-research/scripts/apk_collector.py \
  --case-root work/my-app \
  --serial emulator-5554 \
  --package com.example.app \
  --capture-id sample-01
```

- Liệt kê APK đang được cài cho Android user 0 bằng `pm path`, chỉ lấy các file trong `/data/app/` cùng thư mục của package qua ADB pull.
- Lấy cả base APK và các split được cài hiện tại. Kiểm tra kích thước trước/sau, manifest package/version, SHA-256, trùng tên và trạng thái bộ file.
- Output `work/my-app/evidence/apks/sample-01/`: APK gốc, `collection.json`, `inventory.json`. Nếu lỗi giữa chừng, không publish capture hoàn chỉnh; capture ID không ghi đè.
- Không tự tải APK từ Internet/Play Store, không lấy system APK, app private data, vùng nhớ hoặc expansion file. Các module on-demand chưa được cài không nằm trong bộ thu được. Có thể thất bại nếu hệ điều hành hoặc app không cho phép đọc các file APK; không thử bypass.

## 3. Split APK Analyzer

Đã có bộ file được phép trong samples:

```bash
python3 skills/product-research/scripts/split_apk_analyzer.py \
  --case-root work/my-app \
  --apk-dir samples/com.example.app/1.0 \
  --capture-id local-analysis-01
```

Hoặc kiểm kê lại bộ thu từ ADB đã được khai báo trong scope:

```bash
python3 skills/product-research/scripts/split_apk_analyzer.py \
  --case-root work/my-app \
  --apk-dir work/my-app/evidence/apks/sample-01 \
  --capture-id adb-analysis-01
```

Tool đọc các file .apk trực tiếp trong thư mục, không giải nén/chạy, không merge/re-sign. Đọc AndroidManifest.xml dạng binary AXML và XML text; đối chiếu một base APK, package, long version code, version name nếu hiện diện, split identity và dependency đã khai báo. Thống kê DEX, ABI, native lib, asset, permissions khai báo và thành phần theo từng part. Có SHA-256 từng file, tổng size, filename, min/target SDK nếu có. APK Collector cũng tạo inventory bằng cùng parser.

Output `work/my-app/evidence/split-analysis/<capture-id>/inventory.json` và `analysis.json`. 
- `consistent_metadata`: các trường identity có thể đọc nhất quán và không thiếu dependency được phát hiện; **không** chứng nhận chữ ký, toàn vẹn mã, đầy đủ mọi split hoặc khả năng cài đặt.
- `partial`: thiếu dependency khai báo; xem `missingDeclaredSplits`.
- Lỗi: không có base, nhiều base, package/version không khớp, tên/hash split trùng, file không hợp lệ, v.v. Không publish output thành công.

Giới hạn: 128 APK, 2 GiB/file, 4 GiB/bộ, manifest tối đa 4 MiB, 150.000 ZIP entries/file. Parser là inventory tối giản, không phải trình phân tích resources/signature hoàn chỉnh; tham chiếu resource chưa resolve có thể thiếu. Version code biểu diễn bằng string để không mất độ chính xác. Không đọc trực tiếp container .apks/.xapk/.aab; hãy cung cấp bộ .apk đã được phép ở thư mục riêng. Thiết bị thật, APK vendor đặc thù và APK signer chưa được kiểm thử trong release này.

## 4. Screenshot Collector

Trên emulator lab, tự mở app được phép và điều hướng đến màn cần khảo sát bằng UI thông thường. Không mở dữ liệu nhạy cảm hoặc nhập tài khoản thật. Giữ màn hình ổn định, tắt overlay/thông báo trước khi chụp.

```bash
python3 skills/product-research/scripts/screenshot_collector.py \
  --case-root work/my-app \
  --serial emulator-5554 \
  --package com.example.app \
  --capture-id home-01 \
  --screen-id SCR-HOME \
  --label "Home"
```

Lặp lại bằng capture ID riêng cho màn onboarding, home, settings, paywall, v.v. khi từng màn đã được phép quan sát. Tool không tap, không tự điều hướng, không tự crawler. Nó kiểm tra foreground app/user 0 trước và sau khi chụp; nếu không đọc được tín hiệu foreground hoặc sai package, tool dừng. Chụp PNG bằng `adb exec-out screencap -p`; kiểm tra signature, chunk/CRC, kích thước trước khi lưu. Không vô hiệu FLAG_SECURE, ảnh đen hoặc bị bảo vệ phải ghi nhận giới hạn. Không đảm bảo phát hiện overlay, race hay ảnh đen; kiểm tra ảnh bằng mắt.

Output riêng tư:
```text
work/my-app/evidence/screenshots/home-01/
  screenshot.png
  capture.json
```

JSON gồm SHA-256, thời điểm UTC, package, serial, kích thước, screen ID, label và artifact path. Ảnh raw có thể chứa dữ liệu nhạy cảm, **không auto nhúng vào HTML**. Giới hạn PNG 16 MiB, tối đa 8192 mỗi chiều, 32 triệu pixel. Report v0.2 có giới hạn nhỏ hơn: 8 MiB/ảnh, 30 MiB ảnh tổng; cần tạo bản đã kiểm tra và thu nhỏ nếu cần.

## 5. Tích hợp vào báo cáo HTML hiện tại

```text
work/my-app/
  scope.md, timeline.md, workitems.md
  evidence/
    apks/sample-01/                 # APK + collection.json + inventory.json (private)
    split-analysis/adb-analysis-01/  # inventory.json + analysis.json (private)
    screenshots/home-01/           # screenshot.png + capture.json (private)
    E-*.md                         # hồ sơ Evidence đã review
  report/analysis.md               # F-* và P-* theo upstream
  research/
    report.json                    # schema 2.0 không đổi
    screenshots/scr-home.png        # chỉ bản được phép chia sẻ đã redact
  report/html/index.html
```

1. Review inventory, không biến quyền khai báo thành hành vi runtime, không suy diễn backend từ metadata. Dùng artifact hash và lệnh thực tế ghi E-* theo `skills/ops/evidence-finding-path.md`; liên kết F-* và timeline/workitem thật, không sinh ID giả.
2. Review raw screenshot, loại bỏ thông báo/tài khoản/PII, xác minh quyền chia sẻ; lưu **bản dẫn xuất** hợp lệ (PNG/JPG/WebP) dưới `research/screenshots/`. Ghi nguồn và hash của bản raw/bản dẫn xuất vào hồ sơ thích hợp. Không copy nguyên ảnh đối thủ vào sản phẩm, không mô phỏng chính xác UI độc quyền; chỉ dùng để tham khảo tính năng và thiết kế original.
3. Agent cập nhật existing `research/report.json` với các bản ghi competitor và screens. Với screen có bằng chứng thật: `id` tương ứng `SCR-HOME`, status observed, `image` trỏ tới `research/screenshots/scr-home.png`, `evidenceIds`/`findingIds` đúng hồ sơ đã có; điền các trường required khác và tham chiếu feature. Nếu chỉ thiết kế đề xuất, dùng status proposed, không gán ảnh quan sát hay bằng chứng giả. JSON collectors không phải report.json.
4. Duyệt lệnh review và generate:

```bash
python3 skills/case-review/scripts/review_case.py work/my-app --verify-hashes --strict
python3 skills/html-report/scripts/generate.py --case-root work/my-app --validate-only
python3 skills/html-report/scripts/generate.py --case-root work/my-app --out work/my-app/report/html
```

Report giữ 8 tab hiện có và khả năng xem/zoom ảnh. Không publish hoặc chia sẻ APK, raw screenshot, hash/provenance nhạy cảm hay HTML chưa review. Không tự tạo PRD từ những màn chưa quan sát, không tự xác định đủ luồng từ một ảnh.

## 6. Kiểm thử

```bash
python3 -m unittest discover -s skills/product-research/tests -v
python3 -m unittest discover -s skills/html-report/tests -v
bash skills/scripts/test-routing.sh
```

Test mới dùng APK ZIP tổng hợp (manifest dạng text/binary UTF-8/UTF-16), PNG tổng hợp, ADB mock. Không kết nối thiết bị, cài ứng dụng, mạng hoặc dữ liệu người dùng. Thực hiện nghiệm thu trên emulator riêng đã được cấp phép sau khi xác nhận scope.
