<img src="images/logo.svg" alt="Logo" width="96" align="right">

# TESmart HDMI Matrix for Home Assistant

[🇩🇪 Deutsche Version](README.md)

HACS integration that controls a **TESmart HDMI matrix** (4x4, built against the
**HMA0404A60** protocol) from Home Assistant over **RS232** (serial port, USB adapter,
host UART, **Home Assistant Connect AUX-2**) or **TCP** (the matrix's LAN port or a
ser2net bridge). Requires Home Assistant 2026.11 or newer.

The special part: the integration creates one **button per input → output pair**, so a
wall tablet or dashboard can show a "TV 1" / "TV 2" button right under each HDMI wall
socket that routes exactly that socket to that display.

## Entities and services

| Entity / service | Purpose |
|---|---|
| `select.<matrix>_<output>` | Pick the source for an output (input name or "Quad") |
| `button.<matrix>_<input>_<output>` | Route this input to this output ("Meeting room → TV 1") |
| `button.<matrix>_<input>_all_outputs` | Input to every output |
| `button.<matrix>_quad_<output>` | Quad multiviewer on this output (HMA0404A60) |
| `button.<matrix>_mirror` | 1→1, 2→2, 3→3, 4→4 |
| `button.<matrix>_refresh_status` | Re-query the routing |
| `tesmart_matrix.switch` | Service: input (number/name/`quad`) to output (number/name) |
| `tesmart_matrix.switch_all`, `mirror`, `quad` | More routing services |
| `tesmart_matrix.save_preset` / `load_preset` | Presets 1–8 (8x8 protocol command) |
| `tesmart_matrix.set_buzzer` | Key beep on/off (8x8 protocol command) |
| `tesmart_matrix.send_raw` | Send any ASCII command (debugging) |

Status is polled (default 30 s) and also picked up live when the matrix sends `LINK:`
frames on its own (e.g. after a front-panel key press).

## Installation

HACS → Integrations → ⋮ → *Custom repositories* → add
`https://github.com/Lexorius/hacs-tesmart-matrix` as **Integration**, install, restart.
Or copy `custom_components/tesmart_matrix/` from the release ZIP into your config.

## Dashboard card (crosspoint grid)

The integration ships the card `custom:tesmart-matrix-card` and registers it as a
dashboard resource on startup (Lovelace storage mode, the default). Rows are inputs,
columns are outputs, the active route is highlighted, clicking a cell routes that input
to that output.

```yaml
type: custom:tesmart-matrix-card
title: Meeting room
# optional:
# entities: [select.tesmart_hdmi_matrix_tv_1, select.tesmart_hdmi_matrix_tv_2]
# transpose: true   # outputs as rows
```

Without `entities` the card uses every select entity of the integration. With Lovelace
in YAML mode, add the resource `/tesmart_matrix/tesmart-matrix-card.js` (module) yourself.

## Setup

*Settings → Devices & services → Add integration → "TESmart HDMI Matrix"*

1. **Connection type** – serial or TCP
2. **Connection** – serial port picked from HA's list (local ports such as `/dev/ttyUSB0`,
   `/dev/serial/by-id/…`, `/dev/ttyAMA1`, and the RS-232 ports of a Home Assistant
   Connect AUX-2 serial proxy) at 9600 baud, or host/port. Note: the AUX-2 device
   page's "Control a device over serial" wizard only lists core integrations (a generated
   list in HA), never custom ones, so always start from *Add integration* (matrix LAN default `192.168.1.10:5000`, or your ser2net
   port). Number of inputs/outputs (default 4/4) and whether a quad multiviewer exists.
   The connection is tested immediately with a status request.
3. **Name the HDMI sockets** – e.g. inputs "Meeting room", "Lectern", "Laptop", "Camera"
   and outputs "TV 1", "TV 2", "Projector", "Hallway".

Names, polling interval and button creation can be changed later via *Configure*.

Serial parameters of the matrix: 9600 baud, 8 data bits, no parity, 1 stop bit, no flow
control.

## Protocol

See `custom_components/tesmart_matrix/protocol.py`. ASCII commands without line ending:
`MT00SWXXYYNT` (input XX → output YY), `MT00SWXX00NT` (input to all), `MT00SW0000NT`
(mirror), `MT00SW0Y0+NT` / `MT00SW000+NT` (quad multiviewer), `MT00RD0000NT` (status,
answered by one frame `LINK:O1I1;O2I+;O3I1;O4I+;END` covering all outputs, `+` = quad view).

## License

MIT
