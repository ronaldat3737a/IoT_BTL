#pragma once

#include <Arduino.h>
#include "HardwareConfig.h"

// 1: in nguyên chuỗi QR ra Serial để kiểm tra với thẻ thật.
// QR trên CCCD chứa địa chỉ và ngày sinh, nên hãy tắt (0) khi dùng thực tế.
#ifndef DEBUG_QR_RAW
#define DEBUG_QR_RAW 0
#endif

// Khởi tạo UART cho module QR scanner
void qr_init();

// Gọi thường xuyên trong loop để cập nhật dữ liệu từ QR scanner
void qr_update();

// Trả về true nếu vừa đọc được một QR payload hoàn chỉnh
bool qr_has_new_payload();

// Lấy payload vừa đọc và reset cờ dữ liệu mới
String qr_get_last_payload();
