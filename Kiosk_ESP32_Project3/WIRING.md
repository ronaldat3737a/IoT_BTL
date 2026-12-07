# Sơ đồ đấu nối phần cứng — Kiosk Check-in

Board: **ESP32 DOIT DevKit V1** (module ESP32-WROOM-32). Firmware v4.0.

Sơ đồ nguyên lý bản chốt với giảng viên (24/11/2026) và PCB được lưu trên EasyEDA: project `Kiosk_Checkin_PCB ver2`, sheet `Kiosk_Checkin_Carrier ver4`. Tài liệu này mô tả đúng sơ đồ đó. Ảnh xuất từ EasyEDA (sơ đồ nguyên lý, PCB 2D, PCB 3D) nằm trong [hardware/](hardware/README.md).

Mọi chân được định nghĩa tại [src/HardwareConfig.h](src/HardwareConfig.h). Muốn đổi chân thì chỉ sửa file đó, vì OLED (I2C), NFC (SPI), UART, còi và nút đều đọc chân từ đây. Mức điện áp trong tài liệu lấy theo loại module phổ biến; hãy đo lại trên module thực tế trước khi cấp nguồn.

## 1. Sơ đồ khối

```
                         ┌──────────────────────────────┐
   OLED SH1106  SDA ─────┤ GPIO21                GPIO16 ├───── TX  RDM6300 (qua cầu phân áp 5V→3.3V)
   (3V3)        SCL ─────┤ GPIO22                GPIO17 ├─ ─ ─ (để trống)
                         │                              │
   MFRC522      SDA/CS ──┤ GPIO5                 GPIO27 ├───── TX  QR MH-ET LIVE (nối thẳng)
   (3V3)        SCK ─────┤ GPIO18                GPIO33 ├───── RX  QR MH-ET LIVE
                MOSI ────┤ GPIO23                       │
                MISO ────┤ GPIO19                GPIO25 ├───── +   Còi active 3V (BZ1)
                RST ─────┤ GPIO32                GPIO4  ├───── Nút nhấn ──── GND
                         │                              │
                         │   ESP32 DOIT DevKit V1       │
                         │   3V3   VIN(5V)   GND        │
                         └────┬───────┬───────┬─────────┘
                              │       │       │
             OLED, MFRC522 ───┘       │       └─── GND chung cho TẤT CẢ module
             RDM6300, QR ─────────────┘
```

## 2. Bảng đấu nối chi tiết

| Module | Chân module | ESP32 | Hướng | Giao tiếp | Ghi chú |
|---|---|---|---|---|---|
| **OLED SH1106 1.3"** (I2C 0x3C) | VCC | 3V3 | — | — | |
| | GND | GND | — | — | |
| | SDA | **GPIO21** | ↔ | I2C | `I2C_SDA_PIN` |
| | SCL | **GPIO22** | → | I2C | `I2C_SCL_PIN` |
| **MFRC522** (NFC 13.56 MHz) | 3.3V | 3V3 | — | — | **Không cấp 5V** |
| | GND | GND | — | — | |
| | SDA (NSS/CS) | **GPIO5** | → | SPI (VSPI) | `NFC_SS_PIN` |
| | SCK | **GPIO18** | → | SPI | `SPI_SCK_PIN` |
| | MOSI | **GPIO23** | → | SPI | `SPI_MOSI_PIN` |
| | MISO | **GPIO19** | ← | SPI | `SPI_MISO_PIN` |
| | RST | **GPIO32** | → | GPIO | `NFC_RST_PIN` |
| | IRQ | — | — | — | Không dùng, để trống |
| **RDM6300** (RFID 125 kHz) | +5V | VIN (5V) | — | — | |
| | GND | GND | — | — | |
| | TX | **GPIO16** (RX2) | ← | UART2, 9600 baud | `RFID_RX_PIN`. **Bắt buộc qua cầu phân áp** (mục 4) |
| | RX | — | — | — | Để trống. GPIO17 (`RFID_TX_PIN`) không nối |
| | ANT1/ANT2 | Cuộn ăng-ten | — | — | Đi kèm module |
| **QR Scanner MH-ET LIVE** | VCC | VIN (5V) | — | — | |
| | GND | GND | — | — | |
| | TX | **GPIO27** (RX1) | ← | UART1, 9600 baud | `QR_RX_PIN`. Nối thẳng, không qua điện trở (mục 4) |
| | RX | **GPIO33** (TX1) | → | UART1 | `QR_TX_PIN` |
| **Còi active 3V** (BZ1, TMB12A03, Ø12 mm, hàn trên board) | + | **GPIO25** | → | GPIO | `BUZZER_PIN`. **HIGH = kêu**. Nối thẳng, không qua transistor |
| | − | GND | — | — | |
| **Nút nhấn** (cấu hình / mật khẩu) | Chân 1 | **GPIO4** | ← | GPIO | `CFG_BUTTON_PIN`, dùng `INPUT_PULLUP` |
| | Chân 2 | GND | — | — | Nhấn = LOW. Không cần điện trở ngoài |
| **LED trên board** | — | **GPIO2** | → | GPIO | `LED_BUILTIN`, có sẵn trên DevKit |
| USB debug | — | GPIO1 / GPIO3 | | UART0, 115200 | Dành cho `Serial`. **Không** nối ngoại vi |

> **Chú thích:** Sơ đồ module QR ở trên dùng cho **MH-ET LIVE Scanner V3.0**. Module này có nhiều cặp TX/RX: TX và RX trong sơ đồ là **S-TX** và **S-RX** trên board. Hãy đối chiếu với chữ in trên module trước khi nối. Khi nối với ESP32, phải **tháo jumper** trên module QR.

**Đầu nối trên board.** Các module nối vào board bằng đầu nối JST XH (bước 2.5 mm), trừ ESP32 cắm trên 2 header cái 1x15 (J3, J4). Đầu nối XH không in tên chân, nên phải bấm dây đúng thứ tự dưới đây:

| Đầu nối | Module | Chân 1 → chân cuối |
|---|---|---|
| U2 (XH 4 chân) | OLED | GND, 3V3, SCL, SDA |
| U3 (XH 8 chân) | MFRC522 | SDA (CS), SCK, MOSI, MISO, IRQ (để trống), GND, RST, 3V3 |
| U4 (XH 5 chân) | RDM6300 (cụm P1) | TX, RX (để trống), NC, GND, +5V |
| U5 (XH 4 chân) | QR | 5V, GND, S-TX, S-RX |
| CN1 (XH 2 chân) | Nút nhấn | GND, GPIO4 |
| J1 (cầu đấu KF128, 5.08 mm) | Nguồn 5V / 2A | +5V, GND |

Chân còn trống để mở rộng: **GPIO26** (vào/ra tự do) và **GPIO34–39** (chỉ dùng làm đầu vào, không có pull-up nội). Có thể dùng GPIO13/14 nhưng cần lưu ý: GPIO14 phát xung PWM lúc khởi động. Không dùng GPIO6–11 (nối với flash), GPIO0/12/15 (strapping) hoặc GPIO1/3 (USB).

## 3. Nguồn điện

| Module | VCC | Mức logic | Dòng (ước lượng) |
|---|---|---|---|
| ESP32 DevKit | 5V qua USB hoặc VIN | 3.3V | 80 mA, đỉnh 250–400 mA khi phát WiFi |
| OLED SH1106 | 3.3V | 3.3V | ~20 mA |
| MFRC522 | **chỉ 3.3V** | 3.3V | 13–26 mA |
| RDM6300 | **5V** (4.5–5.5V) | TX ra **5V** | ~50 mA |
| MH-ET LIVE QR | 5V | S-TX đo được **3.3V** | 100–150 mA khi bật đèn quét |
| Còi active TMB12A03 | 3.3V, lấy trực tiếp từ GPIO25 | — | Tới khoảng 30 mA (theo datasheet phổ biến, cần đo) |

- **Tổng dòng đỉnh khoảng 600–700 mA**, vượt mức 500 mA của cổng USB 2.0. Khi chạy thật, dùng adapter **5V / 2A** cấp vào cầu đấu J1, cổng USB hoặc chân VIN.
- **C1 470 µF** (tụ hóa, cắm) đặt sát VIN/GND của J3, để chống sụt áp khi WiFi phát hoặc khi đèn quét bật. Nguồn đi J1 → C1 → các nhánh.
- **C2–C5 100 nF** (dán 1206) đặt sát từng đầu nối: C2 cho U2 (3V3), C3 cho U3 (3V3), C4 cho U4 (5V), C5 cho U5 (5V).
- Tất cả module phải **chung GND** với ESP32.

## 4. Chuyển mức logic 5V → 3.3V

Chân ESP32 **không chịu được 5V**. Mọi tín hiệu đi **vào** ESP32 từ module chạy 5V phải được hạ áp.

**RDM6300 TX → GPIO16 (bắt buộc).** Dùng cầu phân áp:

```
RDM6300 TX ──[ 1 kΩ ]──┬── GPIO16
                       │
                    [ 2 kΩ ]
                       │
                      GND          5V × 2/(1+2) ≈ 3.33V
```

Có thể thay bằng cặp 10 kΩ / 20 kΩ, hoặc dùng mạch chuyển mức logic 2 chiều (BSS138).

**QR TX → GPIO27 (nối thẳng).** Đã đo trên module đang dùng: S-TX khoảng **3.3V**, nên nối thẳng vào GPIO27 qua net `QR_TXD_3V3`. Bản ver4 đã bỏ R3/R4, nên PCB không còn chỗ lắp cầu phân áp cho đường này.

Nếu thay module QR khác, cấp nguồn cho module rồi đo điện áp S-TX so với GND lúc rảnh trước khi nối. Nếu đo được khoảng 5V, **không được nối thẳng**: phải thêm mạch hạ áp ở ngoài board, ví dụ cầu phân áp 1 kΩ / 2 kΩ trên dây nối như của RDM6300.

Chiều ESP32 TX (GPIO33) → QR RX không cần chuyển mức, vì mức 3.3V vượt ngưỡng HIGH của logic 5V TTL.

## 5. Lưu ý về strapping pin và tương thích

| Chân | Vai trò lúc khởi động | Trạng thái trong thiết kế |
|---|---|---|
| GPIO12 (MTDI) | HIGH → flash 1.8V → `flash read err` | ✅ **Đã bỏ trống.** Còi chuyển sang GPIO25 từ bản này |
| GPIO5 | Phải ở mức HIGH lúc khởi động | ✅ Nối vào NSS của MFRC522 (là đầu vào, không kéo xuống) |
| GPIO2 | Phải LOW hoặc thả nổi khi nạp code | ✅ Chỉ có LED trên board. **Không** gắn pull-up ngoài |
| GPIO0 | Nút BOOT | ✅ Không sử dụng |

- **Còi BZ1 là còi active 3V** (có sẵn mạch dao động bên trong), nối thẳng: chân **+** vào GPIO25, chân **−** xuống GND. Firmware coi HIGH là kêu, nên phải hàn đúng cực. Không thay bằng còi passive, vì firmware chỉ bật/tắt mức chứ không phát xung.
- **Dòng của còi:** theo datasheet phổ biến, TMB12A03 tiêu thụ tới khoảng 30 mA, cao hơn mức dòng mặc định của một chân GPIO ESP32 (khoảng 20 mA). Nên đo dòng và điện áp tại GPIO25 khi còi kêu trong lần lắp đầu tiên.
- **GPIO16/17** trùng với PSRAM trên module **WROVER**. Nếu đổi sang board WROVER, phải chuyển RDM6300 sang chân khác trong `HardwareConfig.h`.

## 6. Kiểm tra sau khi lắp

1. Cắm ESP32 rồi cấp nguồn 5V, đo VCC của MFRC522 và OLED. Phải đọc được khoảng **3.3V**, vì nguồn này lấy từ chân 3V3 của board ESP32.
2. Đo tại GPIO16 (sau cầu phân áp) khi RDM6300 rảnh. Phải **≤ 3.4V**.
3. Nạp firmware, mở Serial Monitor ở 115200 baud. Log phải có dòng:
   `[NFC/MFRC522] Initialized on SPI bus (SCK:18, MISO:19, MOSI:23, CS:5, RST:32)`
4. Khởi động lại nhiều lần. Không được xuất hiện `flash read err`, và còi chỉ bíp một tiếng khi khởi động xong.
5. Mở khóa thiết bị (Double-click rồi Long-press 2 giây), sau đó lần lượt quét thẻ 125 kHz, thẻ NFC và mã QR. Mỗi lần quét phải nghe một tiếng bíp ngắn xác nhận.
