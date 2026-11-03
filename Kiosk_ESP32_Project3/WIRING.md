# Sơ đồ đấu nối phần cứng — Kiosk Check-in

Board: **ESP32 DOIT DevKit V1** (module ESP32-WROOM-32). Firmware v2.2.

Mọi chân được định nghĩa tại [src/HardwareConfig.h](src/HardwareConfig.h). Muốn đổi chân thì chỉ sửa file đó, vì OLED (I2C), NFC (SPI), UART, còi và nút đều đọc chân từ đây. Mức điện áp trong tài liệu lấy theo loại module phổ biến; hãy đo lại trên module thực tế trước khi cấp nguồn.

## 1. Sơ đồ khối

```
                         ┌──────────────────────────────┐
   OLED SH1106  SDA ─────┤ GPIO21                GPIO16 ├───── TX  RDM6300 (qua cầu phân áp 5V→3.3V)
   (3V3)        SCL ─────┤ GPIO22                GPIO17 ├─ ─ ─ (để trống)
                         │                              │
   MFRC522      SDA/CS ──┤ GPIO5                 GPIO27 ├───── TX  QR MH-ET LIVE
   (3V3)        SCK ─────┤ GPIO18                GPIO33 ├───── RX  QR MH-ET LIVE
                MOSI ────┤ GPIO23                       │
                MISO ────┤ GPIO19                GPIO25 ├───── IN  Còi (active-high)
                RST ─────┤ GPIO32                GPIO4  ├───── Nút nhấn ──── GND
                         │                              │
                         │   ESP32 DOIT DevKit V1       │
                         │   3V3   VIN(5V)   GND        │
                         └────┬───────┬───────┬─────────┘
                              │       │       │
             OLED, MFRC522 ───┘       │       └─── GND chung cho TẤT CẢ module
             RDM6300, QR, Còi ────────┘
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
| | TX | **GPIO27** (RX1) | ← | UART1, 9600 baud | `QR_RX_PIN`. Đo mức TX trước (mục 4) |
| | RX | **GPIO33** (TX1) | → | UART1 | `QR_TX_PIN` |
| **Còi active (module)** | VCC | VIN (5V) hoặc 3V3 | — | — | Theo điện áp của module |
| | GND | GND | — | — | |
| | IN / S | **GPIO25** | → | GPIO | `BUZZER_PIN`. **HIGH = kêu** |
| **Nút nhấn** (cấu hình / mật khẩu) | Chân 1 | **GPIO4** | ← | GPIO | `CFG_BUTTON_PIN`, dùng `INPUT_PULLUP` |
| | Chân 2 | GND | — | — | Nhấn = LOW. Không cần điện trở ngoài |
| **LED trên board** | — | **GPIO2** | → | GPIO | `LED_BUILTIN`, có sẵn trên DevKit |
| USB debug | — | GPIO1 / GPIO3 | | UART0, 115200 | Dành cho `Serial`. **Không** nối ngoại vi |

> **Chú thích:** Sơ đồ module QR ở trên dùng cho **MH-ET LIVE Scanner V3.0**. Module này có nhiều cặp TX/RX: TX và RX trong sơ đồ là **S-TX** và **S-RX** trên board. Hãy đối chiếu với chữ in trên module trước khi nối.

Chân còn trống để mở rộng: **GPIO26** (vào/ra tự do) và **GPIO34–39** (chỉ dùng làm đầu vào, không có pull-up nội). Có thể dùng GPIO13/14 nhưng cần lưu ý: GPIO14 phát xung PWM lúc khởi động. Không dùng GPIO6–11 (nối với flash), GPIO0/12/15 (strapping) hoặc GPIO1/3 (USB).

## 3. Nguồn điện

| Module | VCC | Mức logic | Dòng (ước lượng) |
|---|---|---|---|
| ESP32 DevKit | 5V qua USB hoặc VIN | 3.3V | 80 mA, đỉnh 250–400 mA khi phát WiFi |
| OLED SH1106 | 3.3V | 3.3V | ~20 mA |
| MFRC522 | **chỉ 3.3V** | 3.3V | 13–26 mA |
| RDM6300 | **5V** (4.5–5.5V) | TX ra **5V** | ~50 mA |
| MH-ET LIVE QR | 5V | Cần đo | 100–150 mA khi bật đèn quét |
| Còi active | 3.3V hoặc 5V | — | 20–30 mA |

- **Tổng dòng đỉnh khoảng 600–700 mA**, vượt mức 500 mA của cổng USB 2.0. Khi chạy thật, dùng adapter **5V / 2A** cấp vào cổng USB hoặc chân VIN.
- Hàn tụ **100–470 µF** giữa 5V và GND, đặt gần RDM6300 và module QR, để chống sụt áp khi WiFi phát hoặc khi đèn quét bật.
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

**QR TX → GPIO27 (cần đo trước).** Cấp nguồn cho module QR, dùng đồng hồ đo điện áp chân TX lúc rảnh:
- Khoảng 3.3V: nối thẳng.
- Khoảng 5V: dùng cầu phân áp giống RDM6300.

Chiều ESP32 TX (GPIO33) → QR RX không cần chuyển mức, vì mức 3.3V vượt ngưỡng HIGH của logic 5V TTL.

## 5. Lưu ý về strapping pin và tương thích

| Chân | Vai trò lúc khởi động | Trạng thái trong thiết kế |
|---|---|---|
| GPIO12 (MTDI) | HIGH → flash 1.8V → `flash read err` | ✅ **Đã bỏ trống.** Còi chuyển sang GPIO25 từ bản này |
| GPIO5 | Phải ở mức HIGH lúc khởi động | ✅ Nối vào NSS của MFRC522 (là đầu vào, không kéo xuống) |
| GPIO2 | Phải LOW hoặc thả nổi khi nạp code | ✅ Chỉ có LED trên board. **Không** gắn pull-up ngoài |
| GPIO0 | Nút BOOT | ✅ Không sử dụng |

- **Còi phải là loại kích mức cao** (module dùng transistor NPN), vì firmware coi HIGH là kêu. Nếu dùng module "low level trigger" (PNP), còi sẽ kêu ngược logic.
- **GPIO16/17** trùng với PSRAM trên module **WROVER**. Nếu đổi sang board WROVER, phải chuyển RDM6300 sang chân khác trong `HardwareConfig.h`.

## 6. Kiểm tra sau khi lắp

1. Chưa cắm ESP32: cấp nguồn 5V rồi đo VCC của MFRC522 và OLED. Phải đọc được khoảng **3.3V**.
2. Đo tại GPIO16 (sau cầu phân áp) khi RDM6300 rảnh. Phải **≤ 3.4V**.
3. Nạp firmware, mở Serial Monitor ở 115200 baud. Log phải có dòng:
   `[NFC/MFRC522] Initialized on SPI bus (SCK:18, MISO:19, MOSI:23, CS:5, RST:32)`
4. Khởi động lại nhiều lần. Không được xuất hiện `flash read err`, và còi chỉ bíp một tiếng khi khởi động xong.
5. Mở khóa thiết bị (Double-click rồi Long-press 2 giây), sau đó lần lượt quét thẻ 125 kHz, thẻ NFC và mã QR. Mỗi lần quét phải nghe một tiếng bíp ngắn xác nhận.

Tôi đã tạo Kiosk_ESP32_Project3/WIRING.md theo cấu hình cuối cùng, trong đó còi đã chuyển sang GPIO25. File có 6 phần:

Sơ đồ khối ASCII: vị trí từng module quanh ESP32 và đường cấp nguồn 3V3 / 5V / GND.
Bảng đấu nối chi tiết: từng chân của module nối vào GPIO nào, kèm tên macro trong HardwareConfig.h và các chân phải để trống.
Nguồn điện: VCC và dòng tiêu thụ của từng module, khuyến nghị dùng adapter 5V/2A và tụ lọc.
Chuyển mức logic 5V → 3.3V: sơ đồ cầu phân áp 1 kΩ / 2 kΩ bắt buộc cho TX của RDM6300, và cách đo TX của module QR.
Strapping pin: GPIO12 đã được bỏ trống, ghi chú về GPIO5, GPIO2, GPIO0, yêu cầu còi loại kích mức cao, và lưu ý khi dùng board WROVER.
Checklist kiểm tra sau khi lắp: dòng log NFC mong đợi khớp với chuỗi printf trong firmware vừa sửa.