# Lutech Reverse Skill — Hướng dẫn sử dụng

**Phiên bản:** v0.3.0 · **Đối tượng:** PO, Android/iOS, Backend, UI/UX, QA · **Ví dụ lệnh:** Ubuntu/Linux/macOS.

Bộ công cụ hỗ trợ nghiên cứu ứng dụng Android từ mẫu APK được phép, xây dựng PRD, đề xuất Backend API, Analytics, luồng người dùng, kế hoạch triển khai và báo cáo HTML tiếng Việt. AI agent tổng hợp bằng chứng và đề xuất sản phẩm; script thực hiện các tác vụ cụ thể. Đây không phải công cụ tự động khôi phục toàn bộ mã nguồn hoặc business logic của đối thủ.

> **Phạm vi bắt buộc:** chỉ phân tích mẫu, thiết bị, hoạt động và dữ liệu đã được cấp phép cụ thể. Không tự tải APK của bên thứ ba, cài ứng dụng chưa được duyệt, lấy dữ liệu cá nhân, trích xuất credential, bypass login/paywall/FLAG_SECURE hoặc truy cập máy chủ ngoài phạm vi. Agent phải trình bày lệnh, mục đích, nơi lưu và xin xác nhận trước khi thực thi script theo AGENTS.md/RULES.md.

## 1. Bắt đầu nhanh

### 1.1. Chuẩn bị môi trường

| Công cụ | Khi nào cần |
|---|---|
| Git | Clone hoặc cập nhật repository |
| Python 3.10+ | Analyzer, collector, generator |
| Bash | Routing và quản lý case trên Linux/macOS |
| jsonschema 4.x | Kiểm tra dữ liệu và tạo báo cáo HTML |
| Claude Code hoặc Codex | AI agent nghiên cứu và tổng hợp PRD |
| Android SDK Platform Tools (ADB) | Chỉ khi thu thập APK/screenshot từ thiết bị |
| Android Studio Emulator | Chỉ khi quan sát UI và chụp screenshot |
| JADX / Apktool | Tùy chọn cho phân tích tĩnh chuyên sâu, không cần cho inventory v0.3 |

Không cần NestJS, database, Node.js hoặc Java chỉ để chạy inventory và xem báo cáo demo.

Clone repo riêng của team (thay `YOUR_GITHUB_ORG` bằng tên thật):

```bash
git clone https://github.com/YOUR_GITHUB_ORG/lutech-reverse-skill.git
cd lutech-reverse-skill

python3 --version
git --version
```

Hoặc giải nén bản ZIP đã nhận và mở thư mục repo. Tất cả các lệnh bên dưới được chạy từ **repo root**; trên Ubuntu hoặc macOS dùng Bash. Windows cần các script .ps1 tương ứng cho quy trình upstream.

### 1.2. Cài thư viện cho HTML Report

Nếu Python chưa có jsonschema 4.x, tạo môi trường ảo riêng ngoài repo. Chỉ làm khi đã được phép cài dependency:

```bash
mkdir -p "$HOME/.venvs"
python3 -m venv "$HOME/.venvs/lutech-reverse-skill"
source "$HOME/.venvs/lutech-reverse-skill/bin/activate"

python3 -m pip install -r skills/html-report/requirements.txt
```

Ubuntu có thể cần gói python3-venv nếu Python không tạo được venv. Không cài toolchain reverse hàng loạt nếu chưa cần thiết; ba module Android Collection chỉ cần Python standard library.

### 1.3. Xem báo cáo mẫu

Mở `demo/lutech-report/index.html` bằng trình duyệt. File này đã có sẵn; dữ liệu là giả định minh họa, **không phải bằng chứng từ APK thật**.

Nếu muốn tạo lại demo sau khi duyệt lệnh:

```bash
python3 skills/html-report/scripts/generate.py --demo --out demo/lutech-report
```

Tùy chọn mở bằng web server giới hạn trong máy local:

```bash
python3 -m http.server 8089 --bind 127.0.0.1 --directory demo/lutech-report
```

Truy cập http://127.0.0.1:8089 và Ctrl+C để dừng server. Không cần public server hoặc upload báo cáo lên dịch vụ ngoài.

## 2. Chọn cách nghiên cứu ứng dụng

| Trường hợp | Cách làm |
|---|---|
| Đã có một APK hoặc bộ base + split APK | Đặt trong samples/, sử dụng Split APK Analyzer offline (mục 4). |
| Có app đã cài hợp lệ trên thiết bị lab được phép | Dùng APK Collector trên USB/emulator local (mục 5). |
| Cần nghiên cứu UI | Quan sát thủ công app được phép trên emulator lab, dùng Screenshot Collector (mục 6). |
| Chỉ cần chỉnh PRD hoặc báo cáo cũ | Sửa research/report.json và generate lại (mục 8). |
| Chưa có APK, muốn lên ý tưởng sản phẩm | Tạo proposal/DRAFT, không khẳng định hành vi đối thủ (mục 8). |

### Cấu trúc thư mục

```text
lutech-reverse-skill/
├── samples/                      # APK local được phép; không commit
│   └── com.example.app/
│       └── 1.0/
│           ├── base.apk
│           └── split_config.en.apk
├── skills/
│   ├── product-research/
│   │   ├── SKILL.md
│   │   ├── scripts/
│   │   └── references/
│   └── html-report/
├── demo/lutech-report/index.html
├── work/                         # sinh khi tạo case; private
│   └── my-app/
│       ├── scope.md
│       ├── timeline.md
│       ├── workitems.md
│       ├── evidence/
│       │   ├── apks/
│       │   ├── split-analysis/
│       │   ├── screenshots/
│       │   └── E-*.md
│       ├── research/
│       │   ├── report.json
│       │   └── screenshots/
│       └── report/
│           ├── analysis.md
│           └── html/index.html
├── AGENTS.md
├── CLAUDE.md
└── README_LUTECH.md
```

Mỗi case có thể nghiên cứu một app hoặc nhiều mẫu riêng biệt; không trộn các APK khác package/version vào cùng một bộ. Tách mẫu theo package và version; không đặt APK thực vào repo Git.

## 3. Khởi tạo case (bắt buộc trước khi phân tích)

Sau khi đã chọn mẫu/thiết bị được phép, duyệt lệnh:

```bash
bash skills/scripts/master-route.sh --hint "APK product research"
bash skills/scripts/case-init.sh --hint "APK product research" --case-name my-app
```

Mở `work/my-app/scope.md`. Khai báo người cấp quyền, căn cứ/tài liệu ủy quyền, phạm vi đúng thiết bị hoặc thư mục, hoạt động, giới hạn mạng, và signoff. Giữ các mục còn lại của template. Không dùng wildcard hay tự khai quyền nếu chưa được duyệt.

**Ví dụ A — offline, mẫu có sẵn:** thay đường dẫn bằng kết quả `realpath samples/com.example.app/1.0` (thư mục mẫu phải tồn tại). Đây là ví dụ cấu trúc, không phải ủy quyền thực tế; placeholder phải được thay, và chỉ đặt granted/true sau khi xác minh quyền.

```markdown
## auth
- status: granted
- basis: own_system
- evidence_of_auth: REPLACE_WITH_ACTUAL_APPROVAL_REFERENCE

## in_scope
- assets:
  - apk-dir:/absolute/path/to/repo/samples/com.example.app/1.0
- surfaces: [mobile]
- activities: [split_analyze]

## out_of_scope
- assets: []
- activities: [dos, phishing_real_users, unrestricted_exfil]

## network_profile
- mode: offline

## signoff
- ready_for_act: true
```

Ví dụ basis: own_system với mẫu do team sở hữu, lab_only với lab thực sự được cấp phép, written_contract nếu phù hợp với hồ sơ thật. Không dùng basis không đúng hoàn cảnh.

**Ví dụ B — emulator lab:** thay các mục assets/activities và network mode bằng giá trị thực. Với bộ APK sắp thu ở `work/my-app/evidence/apks/sample-01`, chỉ thêm đường dẫn đích vào scope khi hoạt động kiểm kê thư mục đó cũng được phép.

```markdown
## in_scope
- assets:
  - adb:emulator-5554
  - package:com.example.app
  - apk-dir:/absolute/path/to/repo/work/my-app/evidence/apks/sample-01
- surfaces: [mobile]
- activities: [apk_collect, split_analyze, screenshot_collect]

## network_profile
- mode: lab_only
```

Giữ các mục auth/out_of_scope/signoff và các mục khác của case; cập nhật theo quyền thật. Serial, package và apk-dir phải khớp chính xác. Chỉ cho phép collector chạy với network mode lab_only hoặc authorized_target_only. Không bật kết nối ngoài phạm vi.

Kiểm tra:

```bash
bash skills/scripts/case-guard.sh --case-root work/my-app
```

Nếu báo NOT READY, dừng lại và hoàn thiện scope thật; không dùng --force để vượt gate. Các script mới cũng kiểm tra scope riêng.

## 4. Luồng A — Phân tích APK local (Split APK Analyzer)

Đặt bộ APK đã được phép vào:

```text
samples/com.example.app/1.0/
  base.apk
  split_config.arm64_v8a.apk
  split_config.en.apk
```

Một base APK độc lập cũng có thể phân tích; split APK phải cùng bộ ứng dụng/phiên bản. Module chỉ đọc file .apk trực tiếp trong thư mục, không tự mở container .apks/.xapk/.aab.

Sau khi scope và lệnh đã được duyệt:

```bash
python3 skills/product-research/scripts/split_apk_analyzer.py \
  --case-root work/my-app \
  --apk-dir samples/com.example.app/1.0 \
  --capture-id local-analysis-01
```

Kết quả:

```text
work/my-app/evidence/split-analysis/local-analysis-01/
  inventory.json
  analysis.json
```

Đọc inventory và phân biệt:

- packageName, versionCode, versionName, minSdk, targetSdk, base/split identity.
- Quyền khai báo, component counts, DEX, ABI, native libs, assets, file size, SHA-256.
- `consistent_metadata`: metadata nhất quán, không phát hiện dependency khai báo bị thiếu; không chứng minh đủ mọi module hay chữ ký hợp lệ.
- `partial`: thiếu dependency khai báo; xem missingDeclaredSplits.
- Nếu trộn package/version, thiếu base hoặc trùng split, script trả lỗi. Không trộn hay tự merge/re-sign để chữa lỗi.

Inventory không phải source code hoàn chỉnh, không chứng minh quyền thực sự được cấp hoặc tính năng chạy trên server. Nếu cần đọc tĩnh sâu hơn, agent kiểm tra công cụ JADX/Apktool **đã cài**, phạm vi phân tích và kế hoạch trước khi chạy; không tự bootstrap.

## 5. Luồng B — APK Collector qua ADB

Điều kiện: app đã được cài hợp lệ trên emulator lab hoặc thiết bị USB đã được phép; ADB có sẵn; phạm vi thực sự bao gồm quyền thu thập APK của ứng dụng. Sở hữu thiết bị không đồng nghĩa sở hữu mọi APK cài trên thiết bị.

```bash
adb version
adb devices -l
```

Dùng serial local đúng thiết bị lab. Ví dụ emulator-5554. Package ID lấy từ metadata/tài liệu của mẫu được phép (không thu tất cả ứng dụng).

Khi đã duyệt đúng scope B tại mục 3:

```bash
python3 skills/product-research/scripts/apk_collector.py \
  --case-root work/my-app \
  --serial emulator-5554 \
  --package com.example.app \
  --capture-id sample-01
```

Kết quả tự động:

```text
work/my-app/evidence/apks/sample-01/
  base.apk                    # hoặc tên base thực tế
  split_*.apk                 # nếu đang được cài
  collection.json
  inventory.json
```

Collector đã chạy inventory trên bộ thu được. Nếu muốn kiểm kê lại bằng analyzer, và đường dẫn thư mục này cũng được cấp phép:

```bash
python3 skills/product-research/scripts/split_apk_analyzer.py \
  --case-root work/my-app \
  --apk-dir work/my-app/evidence/apks/sample-01 \
  --capture-id adb-analysis-01
```

Chỉ thu APK đang cài cho user 0 trong /data/app và từ một package. Không tự tải app từ Play Store, không root, không remote ADB, không pull app data/private storage. Nếu ADB hoặc hệ thống từ chối đọc APK, dừng lại và yêu cầu mẫu hợp lệ. Module on-demand chưa được cài có thể không xuất hiện trong bộ thu.

## 6. Screenshot Collector

Dùng **emulator local** đã được cấp phép. Tự mở app và chuyển đến màn hình cần quan sát; dùng tài khoản thử nghiệm, không lưu thông báo hay thông tin cá nhân, không bypass màn bị bảo vệ.

```bash
python3 skills/product-research/scripts/screenshot_collector.py \
  --case-root work/my-app \
  --serial emulator-5554 \
  --package com.example.app \
  --capture-id home-01 \
  --screen-id SCR-HOME \
  --label "Home"
```

Kết quả nằm tại:

```text
work/my-app/evidence/screenshots/home-01/
  screenshot.png
  capture.json
```

Lặp lại cho mỗi màn/luồng được phép bằng capture ID riêng (ví dụ onboarding-01, settings-01). Screen ID dùng tiền tố SCR-. Script kiểm tra foreground trước/sau, nhưng ảnh vẫn có thể chứa overlay/thông tin nhạy cảm hoặc bị đen. Không tự tap/crawler hoặc vượt FLAG_SECURE. Không ghi đè capture cũ.

**Đưa screenshot vào HTML:** review bằng mắt, che PII và xác minh quyền chia sẻ, tạo bản dẫn xuất vào `work/my-app/research/screenshots/` (PNG/JPG/WebP). Ghi lại bằng chứng và provenance/hash đúng thực tế; agent liên kết `screens[].image`, Evidence/Finding ID tương ứng. Ví dụ đường dẫn case-relative `research/screenshots/scr-home.png`. Không đưa raw screenshot vào HTML tự động.

## 7. Sử dụng với Claude Code hoặc Codex

Mở repo root trong client AI đã cài. Claude Code dùng CLAUDE.md, Codex dùng AGENTS.md. Không cần đăng ký slash command global. Dùng prompt dưới đây, thay tên case, package, đường dẫn và yêu cầu thực tế.

### Prompt 1 — Nghiên cứu một app

```text
Kích hoạt Lutech Product Research v0.3 từ repo hiện tại.
Đọc AGENTS.md, CLAUDE.md, RULES.md, skills/product-research/SKILL.md
và hướng dẫn Android Collection. Case: my-app.
Mẫu APK được phép: samples/com.example.app/1.0.

Trước khi chạy script: trình bày plan, tool availability, scope,
mục đích lệnh, file output và xin xác nhận của tôi.
Chỉ nghiên cứu mẫu/hoạt động đã được phép; mặc định offline.

Sau khi được duyệt:
1. Kiểm kê base/split APK và metadata thực.
2. Phân tích tính năng, quy tắc, trạng thái, giới hạn từ bằng chứng.
3. Nếu tôi cho phép emulator lab, thu screenshot tại các màn tôi mở;
   review/redact trước khi đưa vào báo cáo.
4. Đề xuất MVP original: tính năng, user flow, screen spec/acceptance
   criteria, backend API, Firebase Analytics và estimate theo PO,
   UI/UX, Android, iOS, Backend, QA.
5. Tạo evidence E-*, analysis.md (Finding/Path), research/report.json
   schema 2.0. Không nhầm đề xuất API với backend thật.
6. Review theo strict case review; generate báo cáo HTML tiếng Việt
   trong work/my-app/report/html. Liệt kê hạn chế, câu hỏi mở,
   bằng chứng và lỗi xác minh nếu có.
Không tự cài tool/app, không tự truy cập mạng, không copy code/UI
độc quyền và không bịa bằng chứng. Không sửa generator để bỏ gate.
```

### Prompt 2 — So sánh nhiều ứng dụng

```text
Nghiên cứu các mẫu APK đã được cấp phép trong các thư mục riêng
samples/app-a/1.0 và samples/app-b/2.0. Lập scope và xin xác nhận
trước khi chạy. Kiểm kê từng bộ độc lập, so sánh feature, flow,
business model quan sát được; ghi unknown khi chưa đủ bằng chứng.
Đề xuất tính năng MVP original theo Keep/Adapt/Drop/New và P0/P1/P2.
Lập PRD và HTML tiếng Việt với evidence liên kết.
```

### Prompt 3 — Chỉ cập nhật tài liệu cho team

```text
Report-only update: đọc work/my-app/research/report.json, evidence
và report/analysis.md. Không reverse lại APK, không ADB. Cập nhật
PRD theo yêu cầu mới của PO; giữ nguyên ID và finding/evidence
lịch sử, kiểm tra liên kết feature/screen/flow/API/event/estimate.
Xin xác nhận lệnh review và generate. Tạo lại HTML, nêu các thay đổi.
```

## 8. Xuất báo cáo HTML và bàn giao

Canonical data: `work/my-app/research/report.json`. Tham khảo schema và ví dụ trong `skills/html-report/`, nhưng không dùng dữ liệu demo làm fact.

| Status | Ý nghĩa |
|---|---|
| observed | Quan sát thực tế, có Evidence/Finding |
| static | Bằng chứng tĩnh, có Evidence/Finding |
| inferred | Suy luận từ căn cứ, có nêu giới hạn |
| unknown | Chưa xác định |
| proposed | Đề xuất của team, chưa được xác nhận là hành vi thật |
| tbd | Chờ quyết định/chưa hoàn thiện |

Agent phải tạo và review hồ sơ Evidence/Finding/Path thật. JSON inventory không tự trở thành report.json. Sau khi người dùng duyệt lệnh:

```bash
python3 skills/case-review/scripts/review_case.py work/my-app --verify-hashes --strict

python3 skills/html-report/scripts/generate.py \
  --case-root work/my-app --validate-only

python3 skills/html-report/scripts/generate.py \
  --case-root work/my-app --out work/my-app/report/html
```

Nếu review lỗi, khắc phục bằng chứng hoặc tham chiếu sai; không bỏ strict review. PASS chỉ xác nhận cấu trúc, truy vết và hash theo hồ sơ, không bảo đảm mọi kết luận sản phẩm là đúng. Mở `work/my-app/report/html/index.html` trực tiếp trong trình duyệt.

Báo cáo hiện tại có 8 tab: Tổng quan, Đối thủ, Tính năng, Sơ đồ luồng, PRD/Wireframe, Firebase Analytics, Kế hoạch dự án, Tài nguyên & Link. Có global search, filter, screenshot zoom và xuất CSV với dữ liệu phù hợp. Backend API được ghi trong mô hình PRD/report, không phải một dịch vụ NestJS đã xây sẵn.

Nếu chưa có bằng chứng, tạo DRAFT riêng với dữ liệu đề xuất (không thêm ảnh quan sát hoặc Evidence/Finding giả):

```bash
python3 skills/html-report/scripts/generate.py \
  --case-root work/my-app --draft --out work/my-app/report/draft
```

Report HTML là file offline tự chứa; kiểm tra nội dung/hình ảnh và quyền chia sẻ trước khi gửi. Không push work/, raw APK hay raw evidence lên Git. Nếu có họp review, PO chốt scope/priority, UI/UX thiết kế UI original, mobile/BE xác nhận tính khả thi và contract, QA viết test case/edge case.

## 9. Lỗi thường gặp

| Lỗi / hiện tượng | Cách xử lý |
|---|---|
| ADB not found | Kiểm tra Platform Tools đã được cài đúng và PATH; không tự tải/cài. |
| Device unauthorized/offline | Kiểm tra emulator/USB lab, xác nhận quyền kết nối trên thiết bị được phép. |
| Scope not ready / asset missing | Chỉnh scope theo ủy quyền thật, exact serial/package/absolute apk-dir, duyệt lệnh. Không bypass. |
| APK version/package không khớp | Tách mẫu về đúng thư mục theo phiên bản; lấy bộ hợp lệ. |
| Capture ID already exists | Dùng ID mới, giữ lịch sử. |
| Không xác minh được foreground | Tự mở đúng app trên emulator lab, tắt overlay nếu phù hợp, đợi UI ổn định; không vượt bảo vệ. |
| Screenshot quá lớn / ảnh đen | Review và tạo bản được phép, resize dưới giới hạn 8 MiB/ảnh cho HTML; không bypass FLAG_SECURE. |
| ModuleNotFoundError: jsonschema | Activate venv, kiểm tra dependency đã cài với sự đồng ý. |
| Strict review / schema lỗi | Kiểm tra E-/F-/P- ID, link workitems, hash, các field bắt buộc; sửa căn cứ thật. |
| Browser smoke test skipped | Bản test môi trường thiếu Chromium; không ảnh hưởng tự mở file demo, cần nghiệm thu browser thật. |

## 10. Quản lý GitHub và cập nhật phiên bản

Khuyến nghị repo Private, giữ LICENSE và attribution upstream. Chỉ commit source/docs được phép; .gitignore v0.3 đã bỏ qua samples APK, work/, reports/, các package .apk/.apks/.xapk/.aab. Luôn kiểm tra staged changes; không lưu token, .env, private key, file keystore hay raw report vào Git kể cả khi dùng repo private.

Nếu repo đã tạo và đã push v0.3, đặt file hướng dẫn này vào repo root rồi:

```bash
git status --short
git add USER_GUIDE_VI.md
git diff --cached --stat
git diff --cached
git commit -m "docs: add Vietnamese usage guide for v0.3"
git push origin main
```

Nếu chưa push lần đầu, thêm file này cùng source theo quy trình tạo repo; kiểm tra staged files trước commit. Không dùng force push để ghi đè lịch sử của team. Khi có repo sẵn, clone một lần, sau đó dùng pull theo quy trình branch của team. Các lệnh push cần tài khoản có quyền ghi đúng repository.

## 11. Checklist nghiệm thu

- [ ] Mẫu/thiết bị/phạm vi có ủy quyền đúng thực tế; duyệt plan/lệnh.
- [ ] APK và raw captures nằm ngoài Git; inventory đúng package/version.
- [ ] Screenshots đã review/redact; ảnh gửi đúng đối tượng được phép.
- [ ] Phân biệt observed/static/inferred/proposed/unknown/tbd.
- [ ] Evidence/Finding/Path và cross-reference đúng; không sinh claim giả.
- [ ] PRD, business rules, QA cases, API proposal, analytics, estimate có giả định/giới hạn.
- [ ] Strict review và validation PASS trước xuất HTML chính thức.
- [ ] PO, Dev và QA kiểm tra báo cáo; kiểm tra quyền chia sẻ.
- [ ] Không commit APK, credential, PII, raw logs, case nội bộ hay HTML chưa duyệt.

## 12. Kết quả kiểm thử và giới hạn v0.3

- 23/23 test Product Research PASS với APK/PNG tổng hợp và mock ADB.
- 221/221 routing cases PASS, default-root regression PASS.
- HTML Report: 21 PASS, 1 SKIP (thiếu Chromium).
- Chưa nghiệm thu trên thiết bị thật. Parser không xác thực chữ ký, mức độ đầy đủ split hoặc runtime/server logic; không tự tìm toàn bộ tính năng.
- Screenshot Collector chỉ emulator local, điều hướng thủ công. Tích hợp ảnh qua review có chủ đích, không auto-import.
- 44 PRIMARY routes, schema 2.0 và HTML generator v0.2 được giữ nguyên.

Các lệnh kiểm thử cục bộ, chỉ chạy sau khi thống nhất:

```bash
python3 -m unittest discover -s skills/product-research/tests -v
python3 -m unittest discover -s skills/html-report/tests -v
bash skills/scripts/test-routing.sh
```

## 13. Đọc thêm trong repo

- [README_LUTECH.md](README_LUTECH.md): quick start và quy trình gốc của bản mở rộng.
- [Android Collection](skills/product-research/references/android-collection.md): chi tiết scope, lệnh, output, giới hạn và mapping screenshot.
- [Product Research](skills/product-research/SKILL.md): instruction cho agent.
- [HTML Report](skills/html-report/SKILL.md): schema/review/output.
- [Evidence/Finding/Path](skills/ops/evidence-finding-path.md): hợp đồng bằng chứng.
- [Changelog v0.3](CHANGELOG_LUTECH_V0.3.md): thay đổi, kết quả kiểm thử trước phát hành.

---

Nền tảng upstream: reverse-skill v1.0.1. Xem LICENSE và README.md để ghi nhận nguồn. Hướng dẫn này dành cho bản mở rộng Lutech v0.3, không thay thế RULES.md hoặc AGENTS.md.
