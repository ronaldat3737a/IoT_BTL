"""Nhận tin từ thiết bị qua MQTT và trả kết quả về topic cmd.

Chạy trong thread nền của paho-mqtt, xử lý lần lượt từng tin. Subscribe bằng wildcard nên
thiết bị chưa đăng ký vẫn được trả lời. Không ghi nội dung tin nhắn vào log vì có thể chứa CCCD.
"""
import json
import logging
import re
import uuid
from collections.abc import Callable

import paho.mqtt.client as mqtt
from paho.mqtt.enums import CallbackAPIVersion
from sqlalchemy.orm import Session, sessionmaker

from .config import Settings
from .scan_service import (
    REASON_SERVER_ERROR,
    SCAN_CHANNELS,
    denied_reply,
    handle_heartbeat,
    handle_scan,
    valid_req_id,
)

log = logging.getLogger(__name__)

TOPIC_PREFIX = "monitor_student"
CHANNEL_HEARTBEAT = "heartbeat"
CHANNEL_CMD = "cmd"
QOS = 1
# Chuỗi QR dài nhất firmware gửi là 512 ký tự, phần còn lại của tin là JSON
MAX_PAYLOAD_BYTES = 2048
# Buffer topic của firmware là 64 byte: "monitor_student/" + DEVICE_ID + "/heartbeat"
DEVICE_ID_REGEX = re.compile(r"[A-Za-z0-9_-]{1,37}")


def parse_topic(topic: str) -> tuple[str, str] | None:
    """Tách topic thành (device_id, channel). None nếu không phải topic của hệ thống."""
    parts = topic.split("/")
    if len(parts) != 3 or parts[0] != TOPIC_PREFIX or not DEVICE_ID_REGEX.fullmatch(parts[1]):
        return None
    return parts[1], parts[2]


def parse_payload(payload: bytes) -> dict | None:
    if len(payload) > MAX_PAYLOAD_BYTES:
        return None
    try:
        data = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return None
    return data if isinstance(data, dict) else None


class MqttService:
    def __init__(
        self,
        settings: Settings,
        session_factory: sessionmaker[Session],
        publish_event: Callable[[dict], None] = lambda event: None,
    ) -> None:
        self._host = settings.mqtt_host
        self._port = settings.mqtt_port
        self._device_id_prefix = settings.mqtt_device_id_prefix
        self._session_factory = session_factory
        self._publish_event = publish_event
        self._client = mqtt.Client(
            CallbackAPIVersion.VERSION2,
            client_id=f"exam-attendance-server-{uuid.uuid4().hex[:8]}",
        )
        if settings.mqtt_user:
            self._client.username_pw_set(settings.mqtt_user, settings.mqtt_password)
        self._client.reconnect_delay_set(min_delay=1, max_delay=30)
        self._client.on_connect = self._on_connect
        self._client.on_disconnect = self._on_disconnect
        self._client.on_message = self._on_message

    @property
    def connected(self) -> bool:
        return self._client.is_connected()

    def start(self) -> None:
        # connect_async không chặn: broker chưa sẵn sàng thì thread nền tự thử lại
        self._client.connect_async(self._host, self._port, keepalive=30)
        self._client.loop_start()

    def stop(self) -> None:
        self._client.disconnect()
        self._client.loop_stop()

    def _on_connect(self, client, userdata, flags, reason_code, properties) -> None:
        if reason_code.is_failure:
            log.error("Broker MQTT tu choi ket noi: %s", reason_code)
            return
        channels = (*SCAN_CHANNELS, CHANNEL_HEARTBEAT)
        client.subscribe([(f"{TOPIC_PREFIX}/+/{channel}", QOS) for channel in channels])
        log.info("Da ket noi broker MQTT %s:%s", self._host, self._port)

    def _on_disconnect(self, client, userdata, flags, reason_code, properties) -> None:
        log.warning("Mat ket noi broker MQTT: %s", reason_code)

    def _on_message(self, client, userdata, message) -> None:
        parsed = parse_topic(message.topic)
        # Tin retained là tin cũ từ trước, không phải lượt quét đang diễn ra
        if parsed is None or message.retain:
            return
        device_id, channel = parsed
        if self._device_id_prefix and not device_id.startswith(self._device_id_prefix):
            return

        data = parse_payload(message.payload)
        if channel == CHANNEL_HEARTBEAT:
            self._process_heartbeat(device_id, data)
        elif channel in SCAN_CHANNELS:
            client.publish(
                f"{TOPIC_PREFIX}/{device_id}/{CHANNEL_CMD}",
                json.dumps(self._process_scan(device_id, channel, data), ensure_ascii=False),
                qos=QOS,
                retain=False,
            )

    def _process_scan(self, device_id: str, channel: str, data: dict | None) -> dict:
        try:
            with self._session_factory() as db:
                outcome = handle_scan(db, device_id, channel, data)
        except Exception as exc:
            # Vẫn phải trả lời, nếu không thiết bị chỉ báo hết thời gian chờ
            log.error("Loi xu ly luot quet tu %s: %s", device_id, type(exc).__name__)
            return denied_reply(REASON_SERVER_ERROR, valid_req_id(data))
        for event in outcome.events:
            self._publish_event(event)
        return outcome.reply

    def _process_heartbeat(self, device_id: str, data: dict | None) -> None:
        try:
            with self._session_factory() as db:
                handle_heartbeat(db, device_id, data)
        except Exception as exc:
            log.error("Loi xu ly heartbeat tu %s: %s", device_id, type(exc).__name__)
