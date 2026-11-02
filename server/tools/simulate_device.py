"""Giả lập thiết bị ESP32 để thử server khi chưa cắm phần cứng.

Đọc thông tin broker từ server/.env. Chạy trong thư mục server:

    .\\.venv\\Scripts\\python.exe tools\\simulate_device.py --device-id toolhub_kiosk_sim heartbeat
    .\\.venv\\Scripts\\python.exe tools\\simulate_device.py --device-id toolhub_kiosk_sim rfid 0A1B2C3D4E5F
    .\\.venv\\Scripts\\python.exe tools\\simulate_device.py --device-id toolhub_kiosk_sim qr 20210001
    .\\.venv\\Scripts\\python.exe tools\\simulate_device.py --device-id toolhub_kiosk_sim cccd 001200000123

Giữ thiết bị online bằng cách gửi heartbeat mỗi 30 giây:

    .\\.venv\\Scripts\\python.exe tools\\simulate_device.py --device-id toolhub_kiosk_sim heartbeat --keep-alive

CHỈ DÙNG SỐ CCCD GIẢ khi broker là broker dùng chung.
"""
import argparse
import json
import random
import sys
import threading
import time
import uuid
from pathlib import Path

import paho.mqtt.client as mqtt
from dotenv import dotenv_values
from paho.mqtt.enums import CallbackAPIVersion

SERVER_DIR = Path(__file__).resolve().parents[1]
TOPIC_PREFIX = "monitor_student"
HEARTBEAT_INTERVAL_SECONDS = 30
# Firmware chờ phản hồi tối đa 5 giây
REPLY_TIMEOUT_SECONDS = 5
FIRMWARE_VERSION = "simulator"


def build_scan_message(command: str, value: str, req_id: int | None) -> tuple[str, dict]:
    """Trả về (channel, nội dung) giống bản tin firmware gửi."""
    field = {"rfid": "uid", "qr": "qr_data", "cccd": "cccd"}[command]
    body = {field: value}
    if req_id is not None:
        body["req_id"] = req_id
    return command, body


class SimulatedDevice:
    def __init__(self, device_id: str, config: dict) -> None:
        self.device_id = device_id
        self._connected = threading.Event()
        self._replied = threading.Event()
        self._reply_at = 0.0
        self.reply: dict | None = None
        self._host = config["MQTT_HOST"]
        self._port = int(config.get("MQTT_PORT") or 1883)
        self._client = mqtt.Client(
            CallbackAPIVersion.VERSION2, client_id=f"device-simulator-{uuid.uuid4().hex[:8]}"
        )
        if config.get("MQTT_USER"):
            self._client.username_pw_set(config["MQTT_USER"], config.get("MQTT_PASSWORD") or "")
        self._client.on_connect = self._on_connect
        self._client.on_message = self._on_message

    def _on_connect(self, client, userdata, flags, reason_code, properties) -> None:
        if not reason_code.is_failure:
            client.subscribe(f"{TOPIC_PREFIX}/{self.device_id}/cmd", qos=1)
            self._connected.set()

    def _on_message(self, client, userdata, message) -> None:
        self.reply = json.loads(message.payload.decode("utf-8"))
        self._reply_at = time.monotonic()
        self._replied.set()

    def connect(self, timeout: float = 10) -> bool:
        self._client.connect_async(self._host, self._port, keepalive=30)
        self._client.loop_start()
        return self._connected.wait(timeout)

    def close(self) -> None:
        self._client.disconnect()
        self._client.loop_stop()

    def publish(self, channel: str, body: dict) -> None:
        self._client.publish(
            f"{TOPIC_PREFIX}/{self.device_id}/{channel}", json.dumps(body), qos=0, retain=False
        ).wait_for_publish(5)

    def scan(self, channel: str, body: dict, timeout: float = REPLY_TIMEOUT_SECONDS) -> float | None:
        """Gửi lượt quét và chờ phản hồi. Trả về thời gian chờ (giây), None nếu quá hạn."""
        self.reply = None
        self._replied.clear()
        # Subscribe là bất đồng bộ, chờ một chút để không lỡ phản hồi đầu tiên
        time.sleep(0.3)
        started = time.monotonic()
        self.publish(channel, body)
        return self._reply_at - started if self._replied.wait(timeout) else None


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="Giả lập thiết bị ESP32")
    parser.add_argument("--device-id", required=True)
    parser.add_argument("--no-req-id", action="store_true", help="không gửi req_id")
    commands = parser.add_subparsers(dest="command", required=True)
    heartbeat = commands.add_parser("heartbeat", help="gửi heartbeat")
    heartbeat.add_argument("--keep-alive", action="store_true", help="gửi lặp lại mỗi 30 giây")
    for name, help_text in (
        ("rfid", "gửi UID thẻ"),
        ("qr", "gửi MSSV hoặc link thẻ HUST"),
        ("cccd", "gửi số CCCD (chỉ dùng số giả trên broker chung)"),
    ):
        commands.add_parser(name, help=help_text).add_argument("value")
    args = parser.parse_args(argv)

    config = dotenv_values(SERVER_DIR / ".env")
    if not config.get("MQTT_HOST"):
        print("Chưa có MQTT_HOST trong server/.env", file=sys.stderr)
        return 2

    device = SimulatedDevice(args.device_id, config)
    if not device.connect():
        print(f"Không kết nối được broker {config['MQTT_HOST']}", file=sys.stderr)
        return 2

    try:
        if args.command == "heartbeat":
            while True:
                device.publish("heartbeat", {"fw": FIRMWARE_VERSION})
                print(f"Đã gửi heartbeat từ {args.device_id}")
                if not args.keep_alive:
                    return 0
                time.sleep(HEARTBEAT_INTERVAL_SECONDS)

        req_id = None if args.no_req_id else random.randint(1, 2**32 - 1)
        channel, body = build_scan_message(args.command, args.value, req_id)
        elapsed = device.scan(channel, body)
        if elapsed is None:
            print(f"Không có phản hồi sau {REPLY_TIMEOUT_SECONDS} giây. Server có đang chạy không?")
            return 1
        print(f"Phản hồi sau {elapsed:.2f} giây: {json.dumps(device.reply, ensure_ascii=False)}")
        return 0
    except KeyboardInterrupt:
        return 0
    finally:
        device.close()


if __name__ == "__main__":
    sys.exit(main())
