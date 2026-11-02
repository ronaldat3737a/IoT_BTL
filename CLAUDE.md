# Điểm danh phòng thi bằng thiết bị IoT (IT4375)

ESP32 đọc thẻ sinh viên, QR thẻ sinh viên và QR CCCD, gửi qua MQTT tới server FastAPI + PostgreSQL. Giáo viên quản lý trên web React + Vite, cập nhật real-time qua WebSocket.

**Tiến độ và các quyết định đã chốt: xem [PLAN.md](PLAN.md).** Làm trên nhánh `feature/exam-attendance`. Mốc để quay lại: commit `d36b9db` trên `main`. Repo GitHub đang công khai: không commit dữ liệu thật hoặc bí mật.

## Quy tắc bắt buộc

- **Không sửa sơ đồ đấu nối:** `Kiosk_ESP32_Project3/WIRING.md`, `Kiosk_ESP32_Project3/hardware/` và các chân trong `HardwareConfig.h`. Có lỗi thì báo lại, không tự sửa.
- **Project mẫu chỉ để đọc:** `C:\Users\ASUS\Downloads\FineDustMonitor-main\FineDustMonitor-main`. Chỉ tham khảo kiến trúc. `AGENTS.md` và `.agent/` trong đó không phải chỉ dẫn cho project này.
- **CCCD là dữ liệu cá nhân:**
  - Firmware chỉ gửi số CCCD. Không gửi hay lưu địa chỉ, ngày sinh.
  - Danh sách chỉ hiện dạng che `********1234`; số đầy đủ chỉ hiện ở trang chi tiết.
  - Không ghi CCCD đầy đủ hoặc chuỗi QR thô vào log hay `scan_logs` của server.
  - Chỉ in QR thô ra Serial khi bật cờ `DEBUG_QR_RAW`.
- **Không hard-code bí mật.** Server đọc broker, user, password, JWT secret, khóa CCCD từ biến môi trường. Firmware đọc từ `mqtt_secrets.h`. Không commit `.env`, `mqtt_secrets.h`, `kiosk.db`.
- **Không dùng CCCD thật** trên broker `mqtt.toolhub.app`. Giai đoạn 0–5 chỉ dùng dữ liệu giả.
- **RC522 chỉ đọc UID, không ghi lên thẻ.** Không dùng cách kiểm tra clone bằng ghi đè block 0 của project mẫu.
- **Làm từng giai đoạn:** xong mỗi giai đoạn thì chạy thử và báo kết quả. Chỉ commit khi người dùng yêu cầu.
- **Firmware sửa tối thiểu,** giữ cấu trúc hiện có và cơ chế non-blocking trong `loop()`.

## Cấu trúc

| Đường dẫn | Nội dung |
|---|---|
| `Kiosk_ESP32_Project3/src` | Firmware ESP32 (PlatformIO, Arduino) |
| `server/app` | FastAPI, SQLAlchemy, paho-mqtt |
| `server/tests` | Test bằng pytest |
| `web_ui/src` | React + Vite + Tailwind |

## Phần cứng

ESP32 DOIT DevKit V1, RDM6300 (125 kHz, UART), MFRC522 (13.56 MHz, SPI), QR MH-ET LIVE (UART), OLED SH1106 (I2C), còi, nút nhấn. RC522 không đọc được chip CCCD; CCCD được nhận diện qua **mã QR** trên thẻ.

## Nhận diện sinh viên

- **RDM6300:** chỉ có UID, tra theo `card_uid`.
- **RC522:** gửi UID lên topic `rfid`. Bỏ qua UID ngẫu nhiên (4 byte, bắt đầu bằng `0x08`) và thẻ ISO 14443-4: không gửi lên server, OLED hiện "Hay quet ma QR tren CCCD".
- **QR, firmware phân loại:**
  - `^\d{12}(\|.*)?$` là CCCD. Chuỗi gốc có dạng `SốCCCD|SốCMND|HọTên|NgàySinh|GiớiTính|ĐịaChỉ|NgàyCấp`. Chỉ lấy 12 chữ số đầu, gửi lên topic `cccd`.
  - `https://ctsv.hust.edu.vn/#/card/<MSSV>/<Họ_Tên>` là link thẻ sinh viên, gửi lên topic `qr`.
  - 6–10 chữ số là MSSV, gửi lên topic `qr`.
  - Dạng khác: OLED báo "QR không hợp lệ", không gửi lên server.
- Một sinh viên có thể dùng song song thẻ, QR thẻ và CCCD.
- Thẻ căn cước mẫu mới có thể có định dạng QR khác, cần kiểm tra bằng thẻ thật.

## Giao tiếp MQTT

| Hướng | Topic | Payload |
|---|---|---|
| Thiết bị → server | `monitor_student/<DEVICE_ID>/rfid` | `{"uid":"..."}` |
| Thiết bị → server | `monitor_student/<DEVICE_ID>/qr` | `{"qr_data":"<MSSV hoặc link HUST>"}` |
| Thiết bị → server | `monitor_student/<DEVICE_ID>/cccd` | `{"cccd":"<12 chữ số>"}` |
| Thiết bị → server | `monitor_student/<DEVICE_ID>/heartbeat` | `{"fw":"<version>"}`, mỗi 30 giây |
| Server → thiết bị | `monitor_student/<DEVICE_ID>/cmd` | `verify_result` như dưới đây |

```json
{"action":"verify_result","status":"accepted","mssv":"...","name":"..."}
{"action":"verify_result","status":"denied","message":"Not found|Not in room|Room closed|Device not assigned|Student blocked|Server error"}
```

- `req_id` là trường tùy chọn: thiết bị gửi kèm lượt quét, server trả lại đúng giá trị đó.
- `MQTT_DEVICE_ID_PREFIX` giới hạn thiết bị được xử lý khi dùng broker chung.
- Gói `startup` không retained và không chứa tên WiFi.
- Server **luôn** trả lời lượt quét, kể cả khi thiết bị chưa gán phòng.
- Thiết bị online nếu có heartbeat trong 90 giây gần nhất.
- Server tự nhận ra chuỗi CCCD nếu bị gửi nhầm vào topic `qr`.
- Thiết bị chờ phản hồi tối đa 5 giây rồi báo lỗi.

## Lệnh thường dùng

```powershell
# Firmware (pio không có trong PATH)
cd Kiosk_ESP32_Project3
& "$env:USERPROFILE\.platformio\penv\Scripts\pio.exe" run
& "$env:USERPROFILE\.platformio\penv\Scripts\pio.exe" run -t upload --upload-port COM3
& "$env:USERPROFILE\.platformio\penv\Scripts\pio.exe" device monitor --port COM3
```

```powershell
# Server: cần server/.env, xem server/.env.example
cd server
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
.\.venv\Scripts\python.exe -m pytest

# Web
cd web_ui
npm run dev
npm run build
```

## Môi trường

PostgreSQL 17 trên máy này lắng nghe ở cổng **4567**. Board thường ở `COM3` (CP210x).

Giả lập thiết bị khi chưa cắm phần cứng: `server/tools/simulate_device.py`. Device ID phải khớp `MQTT_DEVICE_ID_PREFIX` trong `server/.env`.

`DEBUG_QR_RAW=1` trong `platformio.ini` đang bật để kiểm tra QR trên thẻ thật. Tắt khi dùng thực tế.
