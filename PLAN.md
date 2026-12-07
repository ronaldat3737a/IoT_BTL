# Kế hoạch: Hệ thống điểm danh phòng thi bằng thiết bị IoT

**Trạng thái:** đã duyệt. Làm trên nhánh `feature/exam-attendance`, xem tiến độ ở mục 8.

**Mốc để quay lại:** commit `d36b9db` trên `main` (bản nhắc lịch hẹn).

## 1. Mục tiêu và phạm vi

Thay hệ thống nhắc lịch hẹn hiện tại bằng hệ thống điểm danh phòng thi: giáo viên tạo phòng, thêm sinh viên, gán thiết bị và mở điểm danh; sinh viên quét thẻ sinh viên, QR thẻ sinh viên hoặc QR trên CCCD; web cập nhật theo thời gian thực.

**Không làm:**
- Không sửa sơ đồ đấu nối và tài liệu đấu nối (`WIRING.md`; sơ đồ nguyên lý và PCB lưu trên EasyEDA, ảnh xuất ra nằm trong `Kiosk_ESP32_Project3/hardware/`). Lỗi tìm thấy chỉ được báo lại.
- Không sửa project mẫu (`Downloads\FineDustMonitor-main`). Chỉ tham khảo kiến trúc, không chép nguyên file.
- Không dùng Google Sheets và EmailJS như project mẫu, vì yêu cầu là import bằng file Excel/CSV.

**Đường dẫn thực tế** (yêu cầu ghi `firmware/` và `reference/`, nhưng repo không có hai thư mục này):

| Trong yêu cầu | Thực tế |
|---|---|
| `firmware/` | `Kiosk_ESP32_Project3/src` |
| `reference/` | `C:\Users\ASUS\Downloads\FineDustMonitor-main\FineDustMonitor-main` |

## 2. Kiến trúc

```text
ESP32 (RDM6300, RC522, QR, OLED, còi)
   │  publish: rfid, qr, cccd, heartbeat
   │  subscribe: cmd
   ▼
MQTT broker
   ▲
   │  paho-mqtt (thread nền, subscribe wildcard)
   ▼
FastAPI ── SQLAlchemy ── PostgreSQL
   │
   ├─ REST (JWT)
   └─ WebSocket (thời gian thực)
   ▼
React + Vite (web giáo viên)
```

### Luồng xử lý một lượt quét

1. Firmware phân loại dữ liệu quét, QR sai định dạng thì báo ngay và không gửi đi.
2. Server nhận tin, xác định định danh, rồi kiểm tra theo thứ tự:

   | Thứ tự | Điều kiện | Kết quả |
   |---|---|---|
   | 1 | Thiết bị chưa đăng ký hoặc chưa gán phòng | `Device not assigned` |
   | 2 | Phòng đang đóng | `Room closed` |
   | 3 | Không tìm thấy sinh viên, hoặc dữ liệu sai định dạng | `Not found` |
   | 4 | Sinh viên bị chặn (`status`) | `Student blocked` |
   | 5 | Sinh viên không thuộc phòng | `Not in room` |
   | 6 | Hợp lệ | `accepted` |

3. Server ghi nhật ký quét, **luôn trả lời** trên topic `cmd`, rồi đẩy sự kiện qua WebSocket.
4. Firmware hiển thị kết quả, hoặc báo lỗi nếu quá 5 giây không có phản hồi.

Quét lại khi đã điểm danh vẫn trả `accepted`, nhưng giữ nguyên thời điểm điểm danh đầu tiên.

### Điều chỉnh so với project mẫu

| Project mẫu | Bản mới |
|---|---|
| Chỉ subscribe thiết bị đã gán phòng, nên thiết bị chưa gán không được trả lời | Subscribe `monitor_student/+/<kênh>`, luôn trả lời |
| Không có heartbeat, `is_online` không bao giờ được cập nhật | Có topic heartbeat, online được tính từ `last_seen` trong 90 giây; tác vụ nền báo khi thiết bị chuyển offline |
| Broker, user, mật khẩu hard-code | Lấy từ biến môi trường |
| Ghi toàn bộ dữ liệu quét vào log và `scan_data` | Không ghi chuỗi QR thô; CCCD chỉ ghi dạng che |
| WebSocket không xác thực | WebSocket bắt buộc có JWT |
| Có `JWT_SECRET_KEY` mặc định | Server từ chối khởi động nếu thiếu secret |
| CORS `*` kèm credentials | Chỉ cho phép origin khai báo trong `.env` |
| Quét lại ghi đè thời điểm điểm danh | Giữ thời điểm đầu tiên |

## 3. Giao tiếp MQTT

| Hướng | Topic | Payload |
|---|---|---|
| Lên | `monitor_student/<DEVICE_ID>/rfid` | `{"uid":"..."}` |
| Lên | `monitor_student/<DEVICE_ID>/qr` | `{"qr_data":"<MSSV hoặc link HUST>"}` |
| Lên | `monitor_student/<DEVICE_ID>/cccd` | `{"cccd":"<12 chữ số>"}` |
| Lên | `monitor_student/<DEVICE_ID>/heartbeat` | `{"fw":"<version>"}`, mỗi 30 giây |
| Xuống | `monitor_student/<DEVICE_ID>/cmd` | Xem bên dưới |

```json
{"action":"verify_result","status":"accepted","mssv":"...","name":"..."}
{"action":"verify_result","status":"denied","message":"Not found|Not in room|Room closed|Device not assigned|Student blocked"}
```

- `req_id` là trường tùy chọn: firmware gửi kèm lượt quét, server trả lại đúng giá trị đó để firmware bỏ qua phản hồi đến muộn.
- Khi server gặp lỗi nội bộ (ví dụ mất database), phản hồi là `denied` với `message` = `Server error`, để thiết bị không phải chờ hết 5 giây. Giá trị này được thêm vì yêu cầu "luôn phải trả lời".
- Trên broker dùng chung, biến `MQTT_DEVICE_ID_PREFIX` giới hạn các thiết bị được xử lý, để server không trả lời nhầm thiết bị của người khác.
- `DEVICE_ID` chỉ gồm chữ, số, `_`, `-`, tối đa 37 ký tự, vì buffer topic của firmware là 64 byte.
- Server nhận ra chuỗi CCCD trên topic `qr` (12 chữ số, có thể kèm phần sau dấu `|`), chỉ giữ số CCCD và xử lý như một lượt quét `cccd`.

### Nhận diện QR

| Dạng | Quy tắc | Xử lý |
|---|---|---|
| CCCD | `^\d{12}(\|.*)?$` | Chỉ gửi 12 chữ số lên topic `cccd` |
| Link HUST | `https://ctsv.hust.edu.vn/#/card/<MSSV>/<Họ_Tên>` | Tách MSSV, gửi lên topic `qr` |
| MSSV | 6–10 chữ số | Gửi lên topic `qr` |
| Khác | | OLED báo "QR không hợp lệ", không gửi |

Thẻ căn cước mẫu mới có thể có định dạng khác. Quy tắc sẽ được chỉnh lại sau khi thử với thẻ thật.

## 4. Dữ liệu

| Bảng | Cột chính |
|---|---|
| `users` | `id`, `email` (unique), `password_hash`, `full_name` |
| `students` | `id`, `mssv` (unique), `full_name`, `card_uid` (unique, có thể trống), CCCD, `email`, `faculty`, `class_name`, `course_year`, `status` |
| `exam_rooms` | `id`, `room_name`, `subject`, `exam_date`, `start_time`, `end_time`, `is_open` (mặc định đóng), `created_by` |
| `exam_room_students` | `room_id`, `student_id` (unique theo cặp), `attendance_status`, `checked_in_at`, `check_in_device_id`, `check_in_method` |
| `devices` | `id`, `device_id` (unique), `name`, `assigned_room_id`, `last_seen`, `fw_version` |
| `scan_logs` | `id`, `device_id`, `room_id`, `scan_type` (`rfid`, `qr`, `cccd`), `identifier_masked`, `student_id`, `result`, `reason`, `scanned_at` |

- Một phòng có thể có nhiều thiết bị; mỗi thiết bị chỉ thuộc một phòng.
- `attendance_status` gồm `PENDING` và `PRESENT`. Không tự tính trạng thái đi muộn.
- `card_uid` được chuẩn hóa thành chữ hoa, bỏ dấu cách. RDM6300 gửi 12 ký tự hex gồm cả checksum, nên phải import đúng chuỗi đầu đọc nhận được, không phải dãy số in trên thẻ.
- Thời gian lưu dạng `timestamptz`, hiển thị theo giờ Việt Nam.
- Dùng Alembic để quản lý thay đổi cấu trúc bảng.

### Bảo vệ CCCD

- Danh sách và bảng chỉ trả về dạng che `********1234`.
- Số đầy đủ chỉ lấy qua API chi tiết riêng, khi giáo viên đã đăng nhập bấm xem. Mỗi lần xem đều được ghi log (không kèm số CCCD).
- Không ghi địa chỉ, ngày sinh, chuỗi QR thô vào database hay log của server.
- Lưu bằng mã hóa Fernet, kèm giá trị HMAC để tra cứu và kiểm tra trùng. Khóa nằm trong `.env`. README phải nhắc sao lưu khóa và nêu hậu quả khi mất khóa: không đọc lại được CCCD đã lưu.

### Import Excel/CSV

- Nhận `.xlsx` và `.csv`, ánh xạ theo tên tiêu đề, không phân biệt hoa thường và dấu. Ví dụ `MSSV`, `Card UID`, `Họ tên` / `Họ và tên`, `CCCD`, `Email`, `Khoa` / `Trường/Viện`, `Lớp`, `Khóa`, `Trạng thái`.
- Bắt buộc có cột MSSV và Họ tên.
- Trùng MSSV thì cập nhật. Ô trống không xóa dữ liệu đang có.
- Dòng lỗi không làm hỏng cả file; kết quả báo số dòng thêm, cập nhật, lỗi và lý do từng dòng. Có bước xem trước khi lưu.
- **Excel làm mất số 0 đầu:** CCCD lưu dạng số sẽ mất số 0 đầu. Với ô kiểu số dài dưới 12 chữ số, hệ thống tự thêm số 0 và cảnh báo ở phần xem trước. Có file mẫu để tải về, với cột CCCD ở dạng văn bản.

## 5. API và WebSocket

| Nhóm | Endpoint |
|---|---|
| Đăng nhập | `POST /api/auth/login`, `GET /api/auth/me` |
| Sinh viên | CRUD `/api/students`, `GET /api/students/{mssv}/cccd`, `POST /api/students/import`, `GET /api/students/import-template` |
| Phòng thi | CRUD `/api/exam-rooms`, `POST .../open`, `POST .../close`, thêm và xóa sinh viên trong `/api/exam-rooms/{id}/students` |
| Thiết bị | CRUD `/api/devices`, `PUT /api/devices/{id}/room` |
| Nhật ký | `GET /api/scan-logs` (lọc theo phòng, thiết bị, loại, kết quả, thời gian; có phân trang) |
| Dashboard | `GET /api/dashboard/stats` |
| Thời gian thực | `WS /ws/rooms/{id}`, `WS /ws/dashboard` (tin đầu tiên là JWT, không đưa token lên URL) |

## 6. Cấu trúc thư mục

```text
IoT-IT4375/
├── CLAUDE.md, PLAN.md, README.md
├── Kiosk_ESP32_Project3/        firmware (giữ cấu trúc hiện có)
├── server/
│   ├── app/
│   │   ├── main.py, config.py, database.py, models.py, schemas.py
│   │   ├── security.py          JWT, băm mật khẩu
│   │   ├── pii.py               che và bảo vệ CCCD
│   │   ├── identifiers.py       phân loại UID, MSSV, link HUST, CCCD
│   │   ├── scan_service.py      logic điểm danh
│   │   ├── mqtt_service.py, ws_manager.py, import_service.py
│   │   └── routers/             auth, students, rooms, devices, scans, dashboard, ws
│   ├── migrations/, tests/
│   ├── tools/simulate_device.py giả lập rfid, qr, cccd, heartbeat
│   └── requirements.txt, .env.example
└── web_ui/
    ├── src/api/, contexts/, components/
    ├── src/pages/               login, dashboard, students, exam-rooms, room-detail, devices, scan-logs
    └── .env.example
```

## 7. Thay đổi firmware (tối thiểu)

| File | Thay đổi |
|---|---|
| `MqttManager.h/.cpp` | Thêm topic `cccd`, `heartbeat`; hàm `publishCccd`, `publishHeartbeat`; JSON đúng giao tiếp; đọc `message`; gói `startup` không retained và không chứa tên WiFi |
| `mqtt_secrets.h` (không commit), `mqtt_secrets.example.h` | Thông tin broker thay cho giá trị hard-code. `DEVICE_ID` lấy từ đây hoặc từ cấu hình hiện có |
| `NfcManager.cpp` | RC522 gửi UID lên topic `rfid`. Bỏ qua UID ngẫu nhiên (4 byte, bắt đầu bằng `0x08`) và thẻ ISO 14443-4: không gửi lên server, OLED hiện "Hay quet ma QR tren CCCD". Không ghi dữ liệu lên thẻ, không dùng cách kiểm tra clone bằng ghi đè block 0 của project mẫu |
| `QrManager.cpp` | Giữ lại byte thô để in Serial, vì bộ lọc `isPrintable` hiện tại làm mất tiếng Việt |
| `main.cpp` | Phân loại QR 3 dạng; "QR không hợp lệ" trên OLED (hiện chỉ in Serial); gửi heartbeat mỗi 30 giây trong `loop()`; hiển thị kết quả điểm danh |
| `OledBackdrop.h/.cpp` | Màn hình chấp nhận (họ tên, MSSV) và từ chối theo từng lý do. Tiêu đề `Khong co lich hen!` được thay thế |
| `HardwareConfig.h` | Tăng `FIRMWARE_VERSION`, bỏ hai define broker không dùng. **Không đổi chân** |

- **Đã có sẵn:** chờ phản hồi 5 giây, state machine non-blocking, hàng chờ, chống quét lặp, font tiếng Việt UTF-8.
- **Bộ đệm MQTT:** hiện đã là **1024 byte**, lớn hơn mức 512 yêu cầu, nên giữ nguyên thay vì giảm xuống.
- **In QR thô:** chuỗi này chứa địa chỉ và ngày sinh, nên nằm sau cờ `DEBUG_QR_RAW`. Bật khi thử với thẻ thật, tắt khi dùng thực tế.

## 8. Các giai đoạn

Mỗi giai đoạn đều chạy thử và báo kết quả trước khi sang giai đoạn sau.

| # | Nội dung | Cách kiểm tra | Trạng thái |
|---|---|---|---|
| 0 | Chốt mốc code hiện tại, dựng khung server/web, `.env.example` | Server và web khởi động được | Xong |
| 1 | Models, migration, đăng nhập, lệnh tạo tài khoản, CRUD sinh viên, bảo vệ CCCD | Test API trên PostgreSQL | Xong |
| 2 | MQTT, logic điểm danh, heartbeat, script giả lập | Test đủ 6 kết quả và 3 loại quét bằng script giả lập | Xong |
| 3 | Phòng thi, thiết bị, nhật ký, WebSocket, dashboard | Test API, kiểm tra sự kiện WebSocket | Xong |
| 4 | Import Excel/CSV | Test file đổi thứ tự cột, thiếu cột, trùng dữ liệu, mất số 0 đầu | Xong |
| 5 | Web UI đầy đủ | Build và chạy thử cùng script giả lập | Xong |
| 6 | Firmware | Build, sau đó bạn nạp vào board | Xong. Luồng chính đã chạy trên board thật với thẻ 125 kHz. Đầu đọc QR, RC522 và màn hình kết quả mới chỉ kiểm chứng bằng giả lập. Ngày 24/11/2026 nâng lên firmware 4.0 theo sơ đồ ver4, không đổi chân |
| 7 | Dựng Mosquitto có mật khẩu bằng Docker (ESP32 nối qua IP LAN của laptop), thử toàn hệ thống với phần cứng thật, kiểm tra QR CCCD thật, hoàn thiện README tiếng Việt | Theo checklist trong README | Chưa làm. README và `deploy/` đã có cấu hình Mosquitto nhưng chưa chạy thử |

**Sơ đồ đấu nối bản chốt (24/11/2026):** sheet `Kiosk_Checkin_Carrier ver4` trên EasyEDA, mô tả trong `WIRING.md`, ảnh xuất ra trong `Kiosk_ESP32_Project3/hardware/`. So với bản trước: còi active 3V nối thẳng GPIO25 thay cho module còi 5V; bỏ R3/R4, TX của QR nối thẳng GPIO27; module nối bằng đầu nối JST XH; thêm tụ 100 nF C2–C5. Không đổi chân GPIO nào.

**Dữ liệu khi thử:** giai đoạn 0–5 dùng `mqtt.toolhub.app` với dữ liệu **giả**. Không đưa CCCD thật lên broker này.

## 9. Điều kiện môi trường

| Thành phần | Hiện trạng trên máy |
|---|---|
| PostgreSQL 17 | Đang chạy, lắng nghe ở cổng **4567** (không phải 5432) |
| Python 3.11, Node 24, PlatformIO 6.2 | Có sẵn |
| Docker | Đã cài, dịch vụ đang tắt |
| Mosquitto (broker riêng) | Chưa thấy cài |

**Bạn cần tự làm ở giai đoạn 1:** tạo database và điền mật khẩu vào `server/.env`. Không cần gửi mật khẩu qua chat.

## 10. Rủi ro đã phát hiện

1. **CCCD đi qua broker dùng chung, không mã hóa.** `mqtt.toolhub.app:1883` dùng tài khoản `demo` và không có TLS. Vì vậy chỉ dùng dữ liệu giả cho tới khi có Mosquitto riêng ở giai đoạn 7.
2. **Lệnh `reboot` không xác thực.** Bất kỳ ai publish được vào topic `cmd` đều khởi động lại được thiết bị. Mosquitto có mật khẩu sẽ hạn chế việc này.
3. **Thiết bị chưa mở khóa sẽ hiện offline.** Firmware hoãn kết nối MQTT tới khi nhập mật khẩu nút bấm. README phải ghi chú điều này.
4. **Tín hiệu WiFi yếu** (`rssi` -79 đến -81 trong lần thử trước) có thể gây lỗi quá 5 giây. Đây là vấn đề lắp đặt, không phải lỗi code.
5. **Repo GitHub đang để Private nhưng từng công khai.** Không commit dữ liệu thật hoặc bí mật. Lịch sử git đã có `server/kiosk.db` (dữ liệu mẫu) và `.venv`.
6. **Giá trị mặc định trong code:** `MqttManager.h` có `demo`/`demo` (bỏ ở giai đoạn 6), `WiFiSelfEnroll.h` có mật khẩu WiFi cấu hình `12345678`.

## 11. Các quyết định đã chốt

| # | Vấn đề | Quyết định |
|---|---|---|
| Q1 | Broker | Giai đoạn 0–5 dùng `mqtt.toolhub.app` với dữ liệu giả. Trước giai đoạn 7 dựng Mosquitto có mật khẩu bằng Docker, ESP32 nối qua IP LAN của laptop, có hướng dẫn trong README. Với mọi broker: gói `startup` không retained và không chứa tên WiFi |
| Q2 | Lưu CCCD | Fernet + HMAC. README nhắc sao lưu khóa và hậu quả khi mất khóa |
| Q3 | RC522 | Giữ hoạt động, gửi UID lên topic `rfid`. Bỏ qua UID ngẫu nhiên và thẻ ISO 14443-4, hiện "Hay quet ma QR tren CCCD". Không chép đoạn kiểm tra clone ghi đè block 0 của project mẫu |
| Q4 | `req_id` | Trường tùy chọn |
| Q5 | Sinh viên bị chặn | Từ chối với lý do `Student blocked` |
| Q6 | Tài khoản giáo viên | Không mở đăng ký công khai, tạo bằng lệnh quản trị |
| Q7 | Code cũ | Thay thế tại chỗ trên nhánh `feature/exam-attendance`, sau khi đã có commit mốc. `kiosk.db` giữ nguyên, nằm trong `.gitignore` |
| Q8 | MQTT khi chưa mở khóa | Giữ như hiện tại. README ghi chú web hiện offline cho tới khi mở khóa thiết bị |
| Q9 | Thông tin broker của firmware | `mqtt_secrets.h` (không commit) và `mqtt_secrets.example.h`. `DEVICE_ID` lấy từ đây hoặc từ cấu hình hiện có |
