# Điểm danh phòng thi bằng thiết bị IoT

ESP32 đọc thẻ sinh viên, QR thẻ sinh viên và QR trên CCCD, gửi qua MQTT tới server. Giáo viên quản lý sinh viên, phòng thi và thiết bị trên web, theo dõi điểm danh theo thời gian thực.

Bản nhắc lịch hẹn trước đây nằm ở commit `d36b9db` trên nhánh `main`. Tiến độ và các quyết định thiết kế nằm trong [PLAN.md](PLAN.md).

| Thành phần | Công nghệ |
|---|---|
| [Kiosk_ESP32_Project3/](Kiosk_ESP32_Project3/) | ESP32, PlatformIO, RDM6300, MFRC522, QR MH-ET LIVE, OLED SH1106 |
| [server/](server/) | FastAPI, PostgreSQL, SQLAlchemy, paho-mqtt |
| [web_ui/](web_ui/) | React, Vite, Tailwind |

## Yêu cầu

- Python 3.11
- Node.js 24
- PostgreSQL 17
- PlatformIO (để nạp firmware)
- Docker (để chạy broker riêng khi quét CCCD thật)

## Về CCCD thật

CCCD là dữ liệu cá nhân. Hãy giữ các quy tắc sau:

- **Không đưa CCCD thật lên broker dùng chung** `mqtt.toolhub.app`: broker này không mã hóa và ai có tài khoản `demo` đều đọc được. Dùng broker riêng ở [mục 5](#5-broker-riêng-mosquitto).
- **Không commit** số CCCD thật, `server/.env`, `include/mqtt_secrets.h`.
- **Không gửi log có chuỗi QR thô** cho người khác. Chuỗi này chứa địa chỉ và ngày sinh.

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
- Sinh ngẫu nhiên mật khẩu `exam_app`, `JWT_SECRET_KEY` và hai khóa CCCD.
- Ghi các giá trị đó vào `server/.env`.

Mặc định script dùng cổng `4567`. Nếu PostgreSQL của bạn ở cổng khác, thêm `--port 5432`. Script không ghi đè `server/.env` đã có.

Sau đó mở `server/.env` và điền phần MQTT:

| Biến | Giá trị khi thử với dữ liệu giả |
|---|---|
| `MQTT_HOST` | `mqtt.toolhub.app` |
| `MQTT_USER`, `MQTT_PASSWORD` | Tài khoản broker |
| `MQTT_DEVICE_ID_PREFIX` | `toolhub_kiosk` |

`MQTT_DEVICE_ID_PREFIX` giúp server chỉ xử lý thiết bị của bạn, để không trả lời nhầm thiết bị của người khác trên broker dùng chung. Device ID của kiosk phải bắt đầu bằng tiền tố này.

Không commit `server/.env`. Server sẽ từ chối khởi động nếu thiếu các giá trị bắt buộc.

### Sao lưu khóa CCCD

**Hãy sao lưu `CCCD_FERNET_KEY` và `CCCD_HMAC_KEY` trong `server/.env` ra nơi an toàn, ngoài thư mục project.**

| Mất khóa | Hậu quả |
|---|---|
| `CCCD_FERNET_KEY` | Không đọc lại được mọi số CCCD đã lưu. Không có cách khôi phục, phải nhập lại CCCD của từng sinh viên |
| `CCCD_HMAC_KEY` | Quét CCCD không còn nhận ra sinh viên, và không kiểm tra được trùng CCCD. Phải nhập lại CCCD |

Không tự ý đổi hai khóa này khi database đã có dữ liệu, vì việc đổi khóa có hậu quả giống như mất khóa.

### Tạo bảng và tài khoản giáo viên

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m app.cli create-user --email ban@example.com --name "Tên của bạn"
```

Không có trang đăng ký công khai. Tài khoản chỉ được tạo bằng lệnh trên. Quên mật khẩu thì dùng `reset-password`:

```powershell
.\.venv\Scripts\python.exe -m app.cli reset-password --email ban@example.com
```

### Khởi động

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Mở `http://127.0.0.1:8000/api/health`. Kết quả đúng có `"status":"ok"`, `"database":"ok"` và `"mqtt":"connected"`.

### Chạy test

```powershell
.\.venv\Scripts\python.exe -m pytest
```

Test chạy trên PostgreSQL thật, trong một schema tạm được xóa sau mỗi lần chạy, nên không đụng tới dữ liệu của bạn.

## 2. Chạy web

```powershell
cd web_ui
npm install
npm run dev
```

Mở `http://localhost:5173` và đăng nhập. Góc trên bên phải phải hiện **Máy chủ hoạt động**.

Mặc định web chuyển tiếp `/api` và `/ws` tới `http://127.0.0.1:8000`. Muốn đổi địa chỉ, sao chép `web_ui/.env.example` thành `web_ui/.env`.

### Trình tự sử dụng

1. **Sinh viên:** thêm từng người hoặc nhập từ file Excel/CSV.
2. **Phòng thi:** tạo phòng, mở chi tiết phòng và thêm danh sách MSSV.
3. **Thiết bị:** thêm theo Device ID của kiosk rồi gán vào phòng.
4. **Chi tiết phòng:** bấm **Mở điểm danh**. Phòng mới tạo luôn ở trạng thái đóng.

### Gắn thẻ cho sinh viên

Card UID phải đúng chuỗi đầu đọc gửi về, không phải dãy số in trên thẻ. Hãy quét thẻ một lần, xem UID ở trang **Nhật ký quét**, rồi nhập vào trang **Sinh viên**. Cùng một thẻ đọc ở RDM6300 và RC522 sẽ ra hai UID khác nhau, trong khi mỗi sinh viên chỉ lưu được một Card UID.

## 3. Thử khi chưa cắm phần cứng

Script giả lập thiết bị đọc thông tin broker từ `server/.env`. Trong thư mục `server`:

```powershell
$id = "toolhub_kiosk_sim"
.\.venv\Scripts\python.exe tools\simulate_device.py --device-id $id heartbeat
.\.venv\Scripts\python.exe tools\simulate_device.py --device-id $id rfid 0A1B2C3D4E5F
.\.venv\Scripts\python.exe tools\simulate_device.py --device-id $id qr 20210001
.\.venv\Scripts\python.exe tools\simulate_device.py --device-id $id qr "https://ctsv.hust.edu.vn/#/card/20210001/Nguyen_Van_An"
.\.venv\Scripts\python.exe tools\simulate_device.py --device-id $id cccd 001200000123
```

Thêm `--keep-alive` sau `heartbeat` để giữ thiết bị online. Chỉ dùng số CCCD giả.

## 4. Nạp firmware

Trong thư mục `Kiosk_ESP32_Project3`:

```powershell
Copy-Item include\mqtt_secrets.example.h include\mqtt_secrets.h
```

Mở `include/mqtt_secrets.h` và điền thông tin broker. File này không được commit. Sau đó nạp:

```powershell
& "$env:USERPROFILE\.platformio\penv\Scripts\pio.exe" run -t upload --upload-port COM3
& "$env:USERPROFILE\.platformio\penv\Scripts\pio.exe" device monitor --port COM3
```

Sơ đồ đấu nối nằm trong [Kiosk_ESP32_Project3/WIRING.md](Kiosk_ESP32_Project3/WIRING.md). Ảnh sơ đồ nguyên lý, PCB 2D và PCB 3D nằm trong [Kiosk_ESP32_Project3/hardware/](Kiosk_ESP32_Project3/hardware/README.md).

### Cấu hình WiFi và Device ID

1. Mở khóa thiết bị: bấm đúp nút, rồi giữ 2 giây.
2. Giữ nút thêm 2 giây để kiosk phát WiFi `Esp32_AP`, mật khẩu `12345678`.
3. Kết nối vào WiFi đó và mở link sau. WiFi phải là 2.4 GHz.

   ```text
   http://192.168.15.1/cgi/save?s=TEN_WIFI&p=MAT_KHAU&d=toolhub_kiosk01
   ```

4. Khi thấy `Saved!`, nhấn nút **EN** trên board.

Dấu cách trong tên WiFi hoặc mật khẩu phải viết thành `%20`. Device ID chỉ gồm chữ, số, `_`, `-`, tối đa 37 ký tự. Muốn cố định Device ID, khai báo `MQTT_DEVICE_ID` trong `mqtt_secrets.h`.

### Thiết bị hiện offline cho tới khi mở khóa

Firmware chỉ kết nối MQTT sau khi mở khóa bằng nút bấm, vì lúc đang kết nối thiết bị không đọc được nút. Do đó, **web hiện thiết bị offline cho tới khi bạn mở khóa thiết bị**. Sau khi mở khóa, trạng thái chuyển sang online trong vài giây.

### Kiểm tra QR trên thẻ thật

`platformio.ini` đang bật `DEBUG_QR_RAW=1`, nên mỗi lần quét, Serial Monitor in nguyên chuỗi QR ở dòng `[QR RAW]` và mã hex ở dòng `[QR HEX]`. Dùng dòng này để kiểm tra định dạng QR trên thẻ của bạn.

**Chuỗi này chứa địa chỉ và ngày sinh.** Khi đã kiểm tra xong, đổi thành `-DDEBUG_QR_RAW=0` rồi nạp lại.

### Thẻ căn cước đặt lên đầu đọc RC522

Thẻ có UID ngẫu nhiên hoặc thẻ ISO 14443-4 bị bỏ qua, không gửi lên server, và OLED hiện `Hay quet ma QR tren CCCD`. Nếu chip thẻ dùng chuẩn Type B, RC522 không phát hiện được thẻ nên OLED không đổi. Với căn cước, hãy quét mã QR trên thẻ bằng đầu đọc QR.

## 5. Broker riêng (Mosquitto)

Dùng khi quét CCCD thật. Cần bật Docker Desktop trước. Trong thư mục gốc của project, thay `MAT_KHAU_BROKER` bằng mật khẩu bạn chọn:

```powershell
docker run --rm -v "${PWD}/deploy/mosquitto:/mosquitto/config" eclipse-mosquitto:2 mosquitto_passwd -c -b /mosquitto/config/passwd exam_mqtt MAT_KHAU_BROKER
docker compose -f deploy/docker-compose.yml up -d
ipconfig
```

Lệnh `ipconfig` cho biết IP LAN của laptop, ví dụ `192.168.1.10`. Sau đó:

1. **Sửa `server/.env`:** `MQTT_HOST=127.0.0.1`, `MQTT_USER=exam_mqtt`, `MQTT_PASSWORD=MAT_KHAU_BROKER`, để trống `MQTT_DEVICE_ID_PREFIX`. Rồi khởi động lại server.
2. **Sửa `include/mqtt_secrets.h`:** `MQTT_SERVER` là IP LAN của laptop, `MQTT_USER` và `MQTT_PASS` như trên. Rồi nạp lại firmware.
3. **Mở tường lửa Windows** cho cổng TCP 1883 trên mạng riêng, để ESP32 kết nối được tới laptop.

Laptop và ESP32 phải ở cùng mạng WiFi. Nếu IP của laptop đổi, phải sửa `MQTT_SERVER` và nạp lại firmware. Kết nối này có mật khẩu nhưng chưa mã hóa, nên chỉ dùng trong mạng bạn tin tưởng.

## Khi có lỗi

| Hiện tượng | Nguyên nhân thường gặp |
|---|---|
| OLED báo `Het thoi gian!` | Server chưa chạy, server mất kết nối broker, hoặc WiFi yếu |
| OLED báo `Mat ket noi!` | Kiosk chưa kết nối được broker. Kiểm tra `mqtt_secrets.h` và WiFi |
| OLED báo `Chua gan phong` | Thiết bị chưa được thêm trên web, hoặc chưa gán phòng |
| OLED báo `Phong da dong` | Chưa bấm **Mở điểm danh** trên web |
| OLED báo `Khong tim thay SV` | UID, MSSV hoặc CCCD chưa có trong danh sách sinh viên. Xem UID ở Nhật ký quét |
| OLED báo `QR khong hop le` | Mã không phải QR CCCD, link thẻ HUST hay MSSV 6–10 chữ số |
| Web báo `Mất kết nối MQTT` | Kiểm tra `MQTT_HOST`, tài khoản broker, và Internet nếu dùng broker chung |
| Thiết bị luôn offline | Chưa mở khóa thiết bị, Device ID trên web khác trên kiosk, hoặc Device ID không khớp `MQTT_DEVICE_ID_PREFIX` |
| Build báo thiếu `mqtt_secrets.h` | Chưa sao chép từ `include/mqtt_secrets.example.h` |
| `flash read err`, khởi động lại liên tục | `D12` đang bị nối, cần tháo ra |
