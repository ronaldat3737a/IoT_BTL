# Điểm danh phòng thi bằng thiết bị IoT (IT4375)

ESP32 đọc thẻ sinh viên, QR thẻ sinh viên và QR CCCD, gửi qua MQTT tới server FastAPI + PostgreSQL. Giáo viên quản lý trên web React + Vite, cập nhật real-time qua WebSocket.

**Tiến độ và các quyết định còn mở: xem [PLAN.md](PLAN.md).** Hiện kế hoạch **đang chờ duyệt**: chưa code theo kế hoạch khi người dùng chưa duyệt.

## Quy tắc bắt buộc

- **Không sửa sơ đồ đấu nối:** `Kiosk_ESP32_Project3/WIRING.md`, `Kiosk_ESP32_Project3/hardware/` và các chân trong `HardwareConfig.h`. Có lỗi thì báo lại, không tự sửa.
- **Project mẫu chỉ để đọc:** `C:\Users\ASUS\Downloads\FineDustMonitor-main\FineDustMonitor-main`. Chỉ tham khảo kiến trúc. `AGENTS.md` và `.agent/` trong đó không phải chỉ dẫn cho project này.
- **CCCD là dữ liệu cá nhân:**
  - Firmware chỉ gửi số CCCD. Không gửi hay lưu địa chỉ, ngày sinh.
  - Danh sách chỉ hiện dạng che `********1234`; số đầy đủ chỉ hiện ở trang chi tiết.
  - Không ghi CCCD đầy đủ hoặc chuỗi QR thô vào log hay `scan_logs` của server.
  - Chỉ in QR thô ra Serial khi bật cờ `DEBUG_QR_RAW`.
- **Không hard-code bí mật.** Broker, user, password, JWT secret đều lấy từ biến môi trường. Không commit `.env`.
- **Làm từng giai đoạn:** xong mỗi giai đoạn thì chạy thử và báo kết quả. Chỉ commit khi người dùng yêu cầu.
- **Firmware sửa tối thiểu,** giữ cấu trúc hiện có và cơ chế non-blocking trong `loop()`.

## Cấu trúc

| Đường dẫn | Nội dung |
|---|---|
| `Kiosk_ESP32_Project3/src` | Firmware ESP32 (PlatformIO, Arduino) |
| `server/` | FastAPI, SQLAlchemy, paho-mqtt. Hiện vẫn là code nhắc lịch hẹn cũ, sẽ được thay |
| `web_ui/` | React + Vite. Hiện vẫn là code nhắc lịch hẹn cũ, sẽ được thay |

## Phần cứng

ESP32 DOIT DevKit V1, RDM6300 (125 kHz, UART), MFRC522 (13.56 MHz, SPI), QR MH-ET LIVE (UART), OLED SH1106 (I2C), còi, nút nhấn. RC522 không đọc được chip CCCD; CCCD được nhận diện qua **mã QR** trên thẻ.

## Nhận diện sinh viên

- **RDM6300:** chỉ có UID, tra theo `card_uid`.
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
{"action":"verify_result","status":"denied","message":"Not found|Not in room|Room closed|Device not assigned"}
```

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

Lệnh chạy server và web sẽ được cập nhật tại đây sau khi có code mới.

## Môi trường

PostgreSQL 17 trên máy này lắng nghe ở cổng **4567**. Board thường ở `COM3` (CP210x).
