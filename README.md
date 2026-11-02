# Điểm danh phòng thi bằng thiết bị IoT

ESP32 đọc thẻ sinh viên, QR thẻ sinh viên và QR trên CCCD, gửi qua MQTT tới server. Giáo viên quản lý sinh viên, phòng thi và thiết bị trên web, theo dõi điểm danh theo thời gian thực.

> **Đang xây dựng.** Hiện mới có khung server và web. Xem tiến độ trong [PLAN.md](PLAN.md). Bản nhắc lịch hẹn trước đây nằm ở commit `d36b9db` trên nhánh `main`.

| Thành phần | Công nghệ |
|---|---|
| [Kiosk_ESP32_Project3/](Kiosk_ESP32_Project3/) | ESP32, PlatformIO, RDM6300, MFRC522, QR MH-ET LIVE, OLED SH1106 |
| [server/](server/) | FastAPI, PostgreSQL, SQLAlchemy, paho-mqtt |
| [web_ui/](web_ui/) | React, Vite, Tailwind |

## Yêu cầu

- Python 3.11
- Node.js 24
- PostgreSQL 17

## 1. Chạy server

### Cài đặt

```powershell
cd server
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### Tạo database và file cấu hình

```powershell
.\.venv\Scripts\python.exe tools\setup_local_db.py
```

Script hỏi mật khẩu của user `postgres` rồi tự làm các việc sau:

- Tạo user `exam_app` và database `exam_attendance`.
- Sinh mật khẩu ngẫu nhiên cho `exam_app` và `JWT_SECRET_KEY`.
- Ghi các giá trị đó vào `server/.env`.

Mặc định script dùng cổng `4567`. Nếu PostgreSQL của bạn ở cổng khác, thêm `--port 5432`. Script không ghi đè `server/.env` đã có.

Không commit `server/.env`. Server sẽ từ chối khởi động nếu thiếu các giá trị bắt buộc.

### Khởi động

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Mở `http://127.0.0.1:8000/api/health`. Kết quả đúng là `{"status":"ok","database":"ok"}`.

Nếu thấy `"database":"unavailable"`, hãy kiểm tra lại `DATABASE_URL` và dịch vụ PostgreSQL.

### Chạy test

```powershell
.\.venv\Scripts\python.exe -m pytest
```

## 2. Chạy web

```powershell
cd web_ui
npm install
npm run dev
```

Mở `http://localhost:5173`. Góc trên bên phải phải hiện **Máy chủ hoạt động**.

Mặc định web chuyển tiếp `/api` tới `http://127.0.0.1:8000`. Muốn đổi địa chỉ, sao chép `web_ui/.env.example` thành `web_ui/.env`.

## 3. Nạp firmware

```powershell
cd Kiosk_ESP32_Project3
& "$env:USERPROFILE\.platformio\penv\Scripts\pio.exe" run -t upload --upload-port COM3
```

Sơ đồ đấu nối nằm trong [Kiosk_ESP32_Project3/WIRING.md](Kiosk_ESP32_Project3/WIRING.md). Firmware hiện vẫn là bản cũ và sẽ được cập nhật ở giai đoạn 6.
