"""Konstanten für die TESmart-HDMI-Matrix-Integration."""
from __future__ import annotations

from typing import Final

DOMAIN: Final = "tesmart_matrix"
MANUFACTURER: Final = "TESmart"
DEFAULT_MODEL: Final = "HMA0505A60"

# ── Verbindung ──────────────────────────────────────────────────────────────
CONF_CONNECTION_TYPE: Final = "connection_type"
CONNECTION_SERIAL: Final = "serial"
CONNECTION_TCP: Final = "tcp"

CONF_SERIAL_PORT: Final = "serial_port"
CONF_BAUDRATE: Final = "baudrate"
CONF_HOST: Final = "host"
CONF_PORT: Final = "port"

DEFAULT_BAUDRATE: Final = 9600
DEFAULT_TCP_PORT: Final = 5000

# ── Matrix-Geometrie ────────────────────────────────────────────────────────
CONF_INPUT_COUNT: Final = "input_count"
CONF_OUTPUT_COUNT: Final = "output_count"
CONF_MULTIVIEWER: Final = "multiviewer"
CONF_MODEL: Final = "model"

DEFAULT_INPUT_COUNT: Final = 4
DEFAULT_OUTPUT_COUNT: Final = 4
MAX_PORTS: Final = 16

# ── Optionen ────────────────────────────────────────────────────────────────
CONF_INPUT_NAMES: Final = "input_names"      # dict[str(index) -> name]
CONF_OUTPUT_NAMES: Final = "output_names"    # dict[str(index) -> name]
CONF_SCAN_INTERVAL: Final = "scan_interval"
CONF_ROUTE_BUTTONS: Final = "route_buttons"      # Input→Output-Buttons anlegen
CONF_ALL_BUTTONS: Final = "all_buttons"          # Input→Alle-Buttons anlegen

DEFAULT_SCAN_INTERVAL: Final = 30
MIN_SCAN_INTERVAL: Final = 5

# Schlüssel für die Options-Formulare (dynamisch pro Port)
INPUT_NAME_KEY: Final = "input_{index}"
OUTPUT_NAME_KEY: Final = "output_{index}"

# ── Quad-Multiviewer (HMA0505A60) ───────────────────────────────────────────
# Im Protokoll wird die Quad-Ansicht als Eingang "+" gemeldet.
QUAD_INPUT: Final = "quad"

# ── Services ────────────────────────────────────────────────────────────────
SERVICE_SWITCH: Final = "switch"
SERVICE_SWITCH_ALL: Final = "switch_all"
SERVICE_MIRROR: Final = "mirror"
SERVICE_QUAD: Final = "quad"
SERVICE_SAVE_PRESET: Final = "save_preset"
SERVICE_LOAD_PRESET: Final = "load_preset"
SERVICE_SET_BUZZER: Final = "set_buzzer"
SERVICE_SEND_RAW: Final = "send_raw"
SERVICE_REFRESH: Final = "refresh"

ATTR_DEVICE_ID: Final = "device_id"
ATTR_INPUT: Final = "input"
ATTR_OUTPUT: Final = "output"
ATTR_PRESET: Final = "preset"
ATTR_ENABLED: Final = "enabled"
ATTR_COMMAND: Final = "command"

# ── Quad-Anzeigename (änderbar in den Optionen) ─────────────────────────────
CONF_QUAD_NAME: Final = "quad_name"
DEFAULT_QUAD_NAME: Final = "Quad"
