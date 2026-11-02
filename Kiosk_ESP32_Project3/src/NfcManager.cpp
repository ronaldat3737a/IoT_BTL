#include "NfcManager.h"

#if !defined(SPI_SCK_PIN) || !defined(SPI_MISO_PIN) || !defined(SPI_MOSI_PIN)
#error "NFC can SPI_SCK_PIN, SPI_MISO_PIN va SPI_MOSI_PIN trong HardwareConfig.h"
#endif

// Local MFRC522 instance
MFRC522 mfrc522(SS_PIN, RST_PIN);  

static String nfcBuffer = "";
static bool nfcTagReady = false;
static bool nfcUnsupportedCard = false;

// Cooldown to avoid reading the same card repeatedly when it is kept on the reader
static unsigned long lastTimeRead = 0;
static const unsigned long READ_COOLDOWN_MS = 2000; 

// [ĐÃ GỠ] Hàm nfc_is_rewritable_uid_card() trước đây phát hiện thẻ clone bằng cách GHI toàn số 0
// vào block 0: thẻ magic CUID/Gen2 dùng khoá mặc định bị xoá UID vĩnh viễn ngay lần chạm đầu.
// Đầu đọc nay CHỈ ĐỌC UID, tuyệt đối không ghi dữ liệu lên thẻ.

// UID 4 byte bắt đầu bằng 0x08 là UID ngẫu nhiên, mỗi lần chạm một khác nên không định danh được
static bool nfc_has_random_uid() {
  return mfrc522.uid.size == 4 && mfrc522.uid.uidByte[0] == 0x08;
}

static bool nfc_is_iso_14443_4() {
  return MFRC522::PICC_GetType(mfrc522.uid.sak) == MFRC522::PICC_TYPE_ISO_14443_4;
}

void nfc_init() {
  // Khởi tạo bus SPI với đúng chân trong HardwareConfig.h thay vì chân mặc định của board.
  // Tham số ss chỉ được lưu lại (không bật hardware CS): MFRC522 tự điều khiển CS bằng digitalWrite.
  // Phải là lần SPI.begin() đầu tiên: SPIClass::begin() bỏ qua các lần gọi sau.
  SPI.begin(SPI_SCK_PIN, SPI_MISO_PIN, SPI_MOSI_PIN, NFC_SS_PIN);
  mfrc522.PCD_Init();    // Initialize MFRC522 chip (CS/RST lấy từ constructor)
  Serial.printf("[NFC/MFRC522] Initialized on SPI bus (SCK:%d, MISO:%d, MOSI:%d, CS:%d, RST:%d)\n",
                SPI_SCK_PIN, SPI_MISO_PIN, SPI_MOSI_PIN, NFC_SS_PIN, NFC_RST_PIN);
}

void nfc_update() {
  // 1. Only check card when cooldown has passed
  if (millis() - lastTimeRead < READ_COOLDOWN_MS) {
      return; 
  }

  // 2. Look for a new card (returns true if there is a card present)
  if ( ! mfrc522.PICC_IsNewCardPresent()) {
    return;
  }

  // 3. Read card data (manufacturer UID)
  if ( ! mfrc522.PICC_ReadCardSerial()) {
    return;
  }

  // Thẻ không dùng được: không đọc UID ra, không gửi đi, chỉ báo để màn hình hướng dẫn quét QR
  if (nfc_has_random_uid() || nfc_is_iso_14443_4()) {
    Serial.println(F("[NFC/MFRC522] Bo qua the UID ngau nhien / ISO 14443-4"));
    nfcUnsupportedCard = true;
    lastTimeRead = millis();
    mfrc522.PICC_HaltA();
    mfrc522.PCD_StopCrypto1();
    return;
  }

  // 4. If UID read is successful -> convert to hex string (e.g. 4 bytes [A1 B2 C3 01] => "A1B2C301")
  String uidString = "";
  for (byte i = 0; i < mfrc522.uid.size; i++) {
    // Add leading '0' if current byte is < 0x10 to keep 2‑digit formatting
    if(mfrc522.uid.uidByte[i] < 0x10) {
        uidString += "0";
    }
    uidString += String(mfrc522.uid.uidByte[i], HEX);
  }
  
  uidString.toUpperCase();

  Serial.printf("[NFC/MFRC522] Detected card with UID: %s\n", uidString.c_str());

  // 5. Store UID in buffer for main loop to consume
  nfcBuffer = uidString;
  nfcTagReady = true;

  // 6. Update last read timestamp (start cooldown window)
  lastTimeRead = millis();

  // 7. Halt communication with the current card so the reader can serve others
  mfrc522.PICC_HaltA();
  mfrc522.PCD_StopCrypto1();
}

bool nfc_has_new_tag() {
  return nfcTagReady;
}

bool nfc_take_unsupported_card() {
  const bool found = nfcUnsupportedCard;
  nfcUnsupportedCard = false;
  return found;
}

String nfc_get_last_tag() {
  String tag = nfcBuffer;
  nfcBuffer = "";
  nfcTagReady = false;
  return tag; // Return UID in uppercase, e.g. 05A2B1BC
}
