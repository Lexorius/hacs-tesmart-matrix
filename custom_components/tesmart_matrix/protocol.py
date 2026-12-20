"""Reines Protokoll der TESmart-HDMI-Matrix (ohne Home-Assistant-Abhängigkeiten).

Quelle: TESmart "4X4 HDMI matrix communication protocol" sowie die
Befehlstabelle aus dem Handbuch der HMA0404A60.

Serielle Parameter: 9600 Baud, 8 Datenbits, keine Parität, 1 Stoppbit,
keine Flusskontrolle. LAN: TCP-Port 5000 (Standard-IP 192.168.1.10).

Befehle (PC → Matrix), alle ASCII, ohne Zeilenende:
    MT00SW0000NT   Spiegeln: Eingang 1→Ausgang 1, 2→2, ...
    MT00SWXX00NT   Eingang XX auf alle Ausgänge
    MT00SWXXYYNT   Eingang XX auf Ausgang YY (zweistellig, 01..)
    MT00RD0000NT   Status abfragen
    MT00SW0+0YNT   Ausgang Y in den Quad-Multiviewer-Modus (HMA0404A60)
    MT00SW0+00NT   Alle Ausgänge in den Quad-Multiviewer-Modus
    MT00RD01XXNT   Preset XX laden      (8x8-Protokoll)
    MT00SV00XXNT   Preset XX speichern  (8x8-Protokoll)
    MT00BZEN01NT   Buzzer stumm         (8x8-Protokoll)
    MT00BZEN00NT   Buzzer an            (8x8-Protokoll)
    MT00CTXXXXNT   LED-Anzeige-Timeout in Sekunden (0000 = nie)

Antwort (Matrix → PC), ein Frame je Ausgang, ohne Trenner:
    LINK:OYIX;END  Ausgang Y zeigt Eingang X; X kann "+" sein (Quad-Ansicht)
"""
from __future__ import annotations

import re
from typing import Final

QUAD: Final = "quad"
"""Interner Wert für die Quad-Multiviewer-Ansicht (im Protokoll: '+')."""

InputRef = int | str  # Eingangsnummer (1..n) oder QUAD

# Ein Frame enthält ein oder mehrere Paare: "LINK:O1I1;END" (8x8-Doku) oder
# "LINK:O1I1;O2I+;O3I1;O4I+;END" (HMA0404A60, am Gerät gemessen).
_LINK_RE: Final = re.compile(rb"LINK:((?:O\d{1,2}I(?:\d{1,2}|\+);)+)END")
_PAIR_RE: Final = re.compile(rb"O(\d{1,2})I(\d{1,2}|\+);")


class TesmartProtocolError(ValueError):
    """Ungültiger Parameter für einen Matrix-Befehl."""


def _check_port(value: int, maximum: int, what: str) -> int:
    if not isinstance(value, int) or value < 1 or value > maximum:
        raise TesmartProtocolError(f"{what} must be 1..{maximum}, got {value!r}")
    return value


def cmd_mirror() -> bytes:
    """Alle Ausgänge auf den gleichnamigen Eingang (1→1, 2→2, ...)."""
    return b"MT00SW0000NT"


def cmd_switch(input_no: int, output_no: int, max_ports: int = 16) -> bytes:
    """Eingang ``input_no`` auf Ausgang ``output_no`` schalten."""
    _check_port(input_no, max_ports, "input")
    _check_port(output_no, max_ports, "output")
    return f"MT00SW{input_no:02d}{output_no:02d}NT".encode("ascii")


def cmd_switch_all(input_no: int, max_ports: int = 16) -> bytes:
    """Eingang ``input_no`` auf alle Ausgänge schalten."""
    _check_port(input_no, max_ports, "input")
    return f"MT00SW{input_no:02d}00NT".encode("ascii")


def cmd_status() -> bytes:
    """Aktuelle Verbindungen abfragen (Antwort: LINK-Frames)."""
    return b"MT00RD0000NT"


def cmd_quad(output_no: int, max_ports: int = 9) -> bytes:
    """Ausgang ``output_no`` in den Quad-Multiviewer-Modus (HMA0404A60).

    Das Handbuch (HMA404-L23) nennt in Zeile 5 ``MT00SW0Y0+NT``, erlaubt aber in
    Zeile 3 ``+`` als Eingang XX. Nur die Form ``0+`` an der Eingangsposition
    passt zum Schaltbefehl und zur Statusantwort ``OYI+``; ``0Y0+`` ignoriert das Gerät.
    """
    _check_port(output_no, max_ports, "output")
    return f"MT00SW0+{output_no:02d}NT".encode("ascii")


def cmd_quad_all() -> bytes:
    """Alle Ausgänge in den Quad-Multiviewer-Modus (HMA0404A60)."""
    return b"MT00SW0+00NT"


def cmd_load_preset(preset_no: int) -> bytes:
    """Gespeicherte Verbindung ``preset_no`` (1..8) laden."""
    _check_port(preset_no, 8, "preset")
    return f"MT00RD01{preset_no:02d}NT".encode("ascii")


def cmd_save_preset(preset_no: int) -> bytes:
    """Aktuelle Verbindung als Preset ``preset_no`` (1..8) speichern."""
    _check_port(preset_no, 8, "preset")
    return f"MT00SV00{preset_no:02d}NT".encode("ascii")


def cmd_buzzer(enabled: bool) -> bytes:
    """Tastenton ein- (True) oder ausschalten (False)."""
    return b"MT00BZEN00NT" if enabled else b"MT00BZEN01NT"


def cmd_led_timeout(seconds: int) -> bytes:
    """Abschaltzeit der LED-Anzeige in Sekunden setzen (0 = nie)."""
    if not 0 <= seconds <= 9999:
        raise TesmartProtocolError(f"timeout must be 0..9999, got {seconds!r}")
    return f"MT00CT{seconds:04d}NT".encode("ascii")


def cmd_for_input(input_ref: InputRef, output_no: int | None, max_ports: int = 16) -> bytes:
    """Befehl für Eingang (Nummer oder QUAD) auf einen Ausgang bzw. alle."""
    if input_ref == QUAD:
        return cmd_quad_all() if output_no is None else cmd_quad(output_no)
    if not isinstance(input_ref, int):
        raise TesmartProtocolError(f"invalid input {input_ref!r}")
    if output_no is None:
        return cmd_switch_all(input_ref, max_ports)
    return cmd_switch(input_ref, output_no, max_ports)


def parse_link_frames(buffer: bytes) -> tuple[dict[int, InputRef], bytes]:
    """Alle vollständigen ``LINK:…;END``-Frames aus ``buffer`` lesen.

    Rückgabe: (Zuordnung Ausgang → Eingang, unverarbeiteter Rest).
    Datenmüll vor dem ersten Frame wird verworfen; ein unvollständiger
    Frame am Ende bleibt im Rest erhalten.
    """
    links: dict[int, InputRef] = {}
    last_end = 0
    for match in _LINK_RE.finditer(buffer):
        for output_raw, raw_input in _PAIR_RE.findall(match.group(1)):
            links[int(output_raw)] = QUAD if raw_input == b"+" else int(raw_input)
        last_end = match.end()

    rest = buffer[last_end:]
    # Alles vor einem möglichen angefangenen "LINK" verwerfen
    start = rest.rfind(b"LINK")
    if start > 0:
        rest = rest[start:]
    elif start < 0 and len(rest) > 64:
        rest = b""
    return links, rest
