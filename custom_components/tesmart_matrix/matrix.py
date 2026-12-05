"""Asynchroner Client für die TESmart-HDMI-Matrix (seriell oder TCP).

Die Verbindung läuft über pyserial(-asyncio-fast); als URL wird entweder ein
Geräte-Pfad (``/dev/ttyUSB0``) oder ``socket://host:port`` verwendet, damit
seriell und LAN denselben Code-Pfad nutzen.
"""
from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable

from .protocol import (
    QUAD,
    InputRef,
    cmd_buzzer,
    cmd_for_input,
    cmd_led_timeout,
    cmd_load_preset,
    cmd_mirror,
    cmd_save_preset,
    cmd_status,
    parse_link_frames,
)

_LOGGER = logging.getLogger(__name__)

CONNECT_TIMEOUT = 10.0
STATUS_TIMEOUT = 3.0
READ_CHUNK = 256
MAX_BUFFER = 4096
RX_DIAG_BYTES = 128  # so viele Rohbytes merken wir uns für Fehlermeldungen

StateCallback = Callable[[dict[int, InputRef]], None]


class TesmartError(Exception):
    """Basisfehler des Matrix-Clients."""


class TesmartConnectionError(TesmartError):
    """Verbindung konnte nicht aufgebaut werden oder ist abgebrochen."""


class TesmartTimeoutError(TesmartError):
    """Die Matrix hat nicht (vollständig) geantwortet."""


def build_url(serial_port: str | None, host: str | None, port: int | None) -> str:
    """pyserial-URL aus der Konfiguration bilden."""
    if serial_port:
        return serial_port
    if host and port:
        return f"socket://{host}:{port}"
    raise ValueError("Either serial_port or host/port must be given")


class TesmartMatrix:
    """Verbindung zu einer TESmart-Matrix mit Status-Tracking."""

    def __init__(
        self,
        url: str,
        *,
        baudrate: int = 9600,
        inputs: int = 4,
        outputs: int = 4,
    ) -> None:
        self._url = url
        self._baudrate = baudrate
        self.inputs = inputs
        self.outputs = outputs

        self._reader: asyncio.StreamReader | None = None
        self._writer: asyncio.StreamWriter | None = None
        self._read_task: asyncio.Task[None] | None = None
        self._write_lock = asyncio.Lock()

        self._state: dict[int, InputRef] = {}
        self._status_seen: set[int] = set()
        self._status_event = asyncio.Event()
        self._callbacks: list[StateCallback] = []
        # Rohdaten seit der letzten Statusabfrage (nur für die Diagnose).
        self._rx_diag = b""
        self._rx_count = 0

    # ── Eigenschaften ───────────────────────────────────────────────────────
    @property
    def url(self) -> str:
        """pyserial-URL der Verbindung."""
        return self._url

    @property
    def display_url(self) -> str:
        """URL ohne Query-String – ESPHome-Proxy-URLs tragen dort den API-Key."""
        return self._url.split("?", 1)[0]

    @property
    def connected(self) -> bool:
        """True, solange Reader/Writer offen sind."""
        return self._writer is not None and not self._writer.is_closing()

    @property
    def state(self) -> dict[int, InputRef]:
        """Letzte bekannte Zuordnung Ausgang → Eingang (1..n oder QUAD)."""
        return dict(self._state)

    def add_callback(self, callback: StateCallback) -> Callable[[], None]:
        """Callback für Statusänderungen registrieren; gibt Entferner zurück."""
        self._callbacks.append(callback)

        def _remove() -> None:
            if callback in self._callbacks:
                self._callbacks.remove(callback)

        return _remove

    # ── Verbindung ──────────────────────────────────────────────────────────
    async def connect(self) -> None:
        """Verbindung öffnen und Lese-Task starten."""
        if self.connected:
            return
        # Import hier, damit das reine Protokoll ohne serialx testbar bleibt.
        # serialx öffnet lokale Ports, socket://-URLs und ESPHome-Serial-Proxys
        # (Home Assistant Connect AUX-2, esphome-hass://…).
        import serialx

        _LOGGER.debug("Connecting to TESmart matrix at %s", self.display_url)
        try:
            self._reader, self._writer = await asyncio.wait_for(
                serialx.open_serial_connection(self._url, baudrate=self._baudrate),
                CONNECT_TIMEOUT,
            )
        except Exception as err:  # noqa: BLE001 — SerialException, OSError, Timeout, ValueError
            self._reader = self._writer = None
            raise TesmartConnectionError(f"Cannot open {self.display_url}: {err}") from err

        self._read_task = asyncio.create_task(self._read_loop(), name="tesmart_matrix_reader")

    async def disconnect(self) -> None:
        """Verbindung schließen."""
        task, self._read_task = self._read_task, None
        if task is not None:
            task.cancel()
            try:
                await task
            except (asyncio.CancelledError, Exception):  # noqa: BLE001
                pass
        writer, self._writer = self._writer, None
        self._reader = None
        if writer is not None:
            try:
                writer.close()
                await writer.wait_closed()
            except Exception:  # noqa: BLE001
                pass

    async def _read_loop(self) -> None:
        assert self._reader is not None
        buffer = b""
        try:
            while True:
                data = await self._reader.read(READ_CHUNK)
                if not data:
                    _LOGGER.warning("TESmart matrix %s: connection closed by peer", self.display_url)
                    break
                _LOGGER.debug("TESmart ← %r", data)
                self._rx_count += len(data)
                self._rx_diag = (self._rx_diag + data)[-RX_DIAG_BYTES:]
                buffer += data
                links, buffer = parse_link_frames(buffer)
                if len(buffer) > MAX_BUFFER:
                    buffer = b""
                if links:
                    self._apply_links(links)
        except asyncio.CancelledError:
            raise
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("TESmart matrix %s: read error: %s", self.display_url, err)
        finally:
            writer, self._writer = self._writer, None
            self._reader = None
            if writer is not None:
                try:
                    writer.close()
                except Exception:  # noqa: BLE001
                    pass
            self._status_event.set()

    def _apply_links(self, links: dict[int, InputRef]) -> None:
        changed = False
        for output_no, input_ref in links.items():
            if output_no < 1 or output_no > self.outputs:
                continue
            self._status_seen.add(output_no)
            if self._state.get(output_no) != input_ref:
                self._state[output_no] = input_ref
                changed = True
        if len(self._status_seen) >= self.outputs:
            self._status_event.set()
        if changed:
            _LOGGER.debug("TESmart matrix state: %s", self._state)
            for callback in list(self._callbacks):
                try:
                    callback(self.state)
                except Exception:  # noqa: BLE001
                    _LOGGER.exception("Error in TESmart matrix callback")

    # ── Senden ──────────────────────────────────────────────────────────────
    async def send_raw(self, command: bytes | str) -> None:
        """Rohbefehl senden (ASCII, ohne Zeilenende)."""
        if isinstance(command, str):
            command = command.strip().encode("ascii")
        if not self.connected or self._writer is None:
            raise TesmartConnectionError("Not connected")
        async with self._write_lock:
            _LOGGER.debug("TESmart → %s", command)
            try:
                self._writer.write(command)
                await self._writer.drain()
            except (OSError, ConnectionError) as err:
                raise TesmartConnectionError(f"Write failed: {err}") from err

    async def query_status(self, timeout: float = STATUS_TIMEOUT) -> dict[int, InputRef]:
        """Status abfragen und auf die Antwort für alle Ausgänge warten."""
        self._status_seen.clear()
        self._status_event.clear()
        self._rx_diag = b""
        self._rx_count = 0
        await self.send_raw(cmd_status())
        try:
            await asyncio.wait_for(self._status_event.wait(), timeout)
        except asyncio.TimeoutError as err:
            if not self._status_seen:
                if self._rx_count:
                    detail = f"received {self._rx_count} bytes without a LINK frame: {self._rx_diag!r}"
                else:
                    detail = "received no data at all"
                raise TesmartTimeoutError(f"No status reply from matrix ({detail})") from err
            _LOGGER.debug(
                "Partial status reply (%d of %d outputs)", len(self._status_seen), self.outputs
            )
        if not self.connected:
            raise TesmartConnectionError("Connection lost while waiting for status")
        return self.state

    def _check_input(self, input_ref: InputRef) -> None:
        if input_ref == QUAD:
            return
        if not isinstance(input_ref, int) or not 1 <= input_ref <= self.inputs:
            raise ValueError(f"input must be 1..{self.inputs} or quad, got {input_ref!r}")

    async def switch(self, input_ref: InputRef, output_no: int) -> None:
        """Eingang (Nummer oder QUAD) auf einen Ausgang schalten."""
        self._check_input(input_ref)
        if not 1 <= output_no <= self.outputs:
            raise ValueError(f"output must be 1..{self.outputs}, got {output_no!r}")
        await self.send_raw(cmd_for_input(input_ref, output_no))
        # Optimistisch übernehmen; die nächste Statusabfrage korrigiert bei Bedarf.
        self._apply_links({output_no: input_ref})

    async def switch_all(self, input_ref: InputRef) -> None:
        """Eingang (Nummer oder QUAD) auf alle Ausgänge schalten."""
        self._check_input(input_ref)
        await self.send_raw(cmd_for_input(input_ref, None))
        self._apply_links({out: input_ref for out in range(1, self.outputs + 1)})

    async def mirror(self) -> None:
        """1→1, 2→2, ... schalten."""
        await self.send_raw(cmd_mirror())
        self._apply_links({out: out for out in range(1, min(self.inputs, self.outputs) + 1)})

    async def save_preset(self, preset_no: int) -> None:
        """Aktuelle Verbindung als Preset speichern."""
        await self.send_raw(cmd_save_preset(preset_no))

    async def load_preset(self, preset_no: int) -> None:
        """Preset laden."""
        await self.send_raw(cmd_load_preset(preset_no))

    async def set_buzzer(self, enabled: bool) -> None:
        """Tastenton ein-/ausschalten."""
        await self.send_raw(cmd_buzzer(enabled))

    async def set_led_timeout(self, seconds: int) -> None:
        """LED-Anzeige-Timeout setzen."""
        await self.send_raw(cmd_led_timeout(seconds))

    def __repr__(self) -> str:  # pragma: no cover
        return f"<TesmartMatrix {self.display_url} {self.inputs}x{self.outputs} connected={self.connected}>"
