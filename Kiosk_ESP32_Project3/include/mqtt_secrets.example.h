// Sao chép file này thành include/mqtt_secrets.h rồi điền thông tin broker.
// Không commit mqtt_secrets.h.
#ifndef MQTT_SECRETS_H
#define MQTT_SECRETS_H

// Địa chỉ broker. Khi dùng Mosquitto trên laptop, đây là IP LAN của laptop, ví dụ "192.168.1.10"
#define MQTT_SERVER "DIA_CHI_BROKER"
#define MQTT_PORT 1883
#define MQTT_USER "TEN_DANG_NHAP"
#define MQTT_PASS "MAT_KHAU"

// Không bắt buộc: khai báo để cố định Device ID, nếu không thì dùng Device ID đã lưu trong Flash.
// Chỉ gồm chữ, số, dấu gạch ngang, gạch dưới, tối đa 37 ký tự.
// #define MQTT_DEVICE_ID "toolhub_kiosk01"

#endif
