<img src="images/logo.svg" alt="Logo" width="96" align="right">

# TESmart HDMI Matrix für Home Assistant

[🇬🇧 English version](README.en.md)

HACS-Integration zur Steuerung einer **TESmart HDMI-Matrix** aus Home Assistant – per
**RS232** (serieller Port, USB-Adapter, UART des Hosts, **Home Assistant Connect AUX-2**)
oder per **TCP** (LAN-Port der Matrix oder ser2net). Am Gerät getestet mit der
**HMA0404A60** (4x4 mit Quad-Multiviewer) über den RS-232-Port eines Connect AUX-2.
Benötigt Home Assistant 2026.11 oder neuer.

Die Besonderheit: Für jede Kombination **Eingang → Ausgang** legt die Integration einen
eigenen **Button** an. Damit kann unter jeder HDMI-Dose im Raum ein Knopf liegen
(Wandtablet, Dashboard, physischer Taster per Automation), der genau diese Dose auf
„TV 1“ oder „TV 2“ schaltet.

## Funktionen

| Entity / Service | Beschreibung |
|---|---|
| `select.<matrix>_<ausgang>` | Quelle je Ausgang auswählen (Eingangsname oder „Quad“) |
| `button.<matrix>_<eingang>_<ausgang>` | Schaltet genau diesen Eingang auf diesen Ausgang („Besprechungsraum → TV 1“) |
| `button.<matrix>_<eingang>_alle_ausgange` | Eingang auf alle Ausgänge |
| `button.<matrix>_quad_<ausgang>` | Quad-Multiviewer auf diesem Ausgang (HMA0404A60) |
| `button.<matrix>_spiegeln` | 1→1, 2→2, 3→3, 4→4 |
| `button.<matrix>_status_aktualisieren` | Routing neu abfragen |
| `tesmart_matrix.switch` | Service: Eingang (Nummer/Name/`quad`) auf Ausgang (Nummer/Name) |
| `tesmart_matrix.switch_all`, `mirror`, `quad` | Weitere Routing-Services |
| `tesmart_matrix.save_preset` / `load_preset` | Presets 1–8 (Befehl aus dem 8x8-Protokoll) |
| `tesmart_matrix.set_buzzer` | Tastenton an/aus (Befehl aus dem 8x8-Protokoll) |
| `tesmart_matrix.send_raw` | Beliebigen ASCII-Befehl senden (Debugging) |

Der Status wird zyklisch abgefragt (Standard 30 s) und zusätzlich live übernommen, wenn
die Matrix von sich aus `LINK:`-Frames sendet (z. B. nach Tastendruck am Gerät).

**Am Gerät bestätigt** (HMA0404A60): Schalten, Eingang auf alle, Statusabfrage,
Quad-Multiviewer je Ausgang. **Nicht bestätigt:** Presets und Buzzer – die Befehle
stammen aus dem 8x8-Protokoll und sind deshalb nur als Services vorhanden.

## Installation

### HACS (empfohlen)

1. HACS → Integrationen → ⋮ → *Benutzerdefinierte Repositories*
2. `https://github.com/Lexorius/hacs-tesmart-matrix` als Kategorie **Integration** hinzufügen
3. „TESmart HDMI Matrix“ installieren, Home Assistant neu starten

### Manuell

`custom_components/tesmart_matrix/` aus dem Release-ZIP nach
`<config>/custom_components/tesmart_matrix/` kopieren und neu starten.

## Dashboard-Karte (Kreuzschiene)

Die Integration bringt die Karte `custom:tesmart-matrix-card` mit und trägt sie beim
Start selbst als Dashboard-Ressource ein (Lovelace im Storage-Modus, Standard). Zeilen
sind die Eingänge, Spalten die Ausgänge, die aktive Route ist markiert, ein Klick auf
eine Zelle schaltet den Eingang auf den Ausgang.

```yaml
type: custom:tesmart-matrix-card
title: Besprechungsraum
# optional:
# entities: [select.tesmart_hdmi_matrix_tv_1, select.tesmart_hdmi_matrix_tv_2]
# transpose: true   # Ausgänge als Zeilen
```

Ohne `entities` nimmt die Karte alle Select-Entities der Integration. Bei Lovelace im
YAML-Modus die Ressource `/tesmart_matrix/tesmart-matrix-card.js` (Typ Modul) selbst
eintragen.

## Einrichtung

*Einstellungen → Geräte & Dienste → Integration hinzufügen → „TESmart HDMI Matrix“*

1. **Verbindungsart** – Seriell oder TCP
2. **Verbindung**
   - Seriell: Port aus der HA-Liste wählen – lokale Ports (`/dev/ttyUSB0`,
     `/dev/serial/by-id/usb-…`, UART z. B. `/dev/ttyAMA1`) und die RS-232-Ports eines
     Home Assistant Connect AUX-2 (ESPHome-Serial-Proxy) –, Baudrate 9600.
     Hinweis: Der Assistent „Ein Gerät über serielle Schnittstelle steuern“ auf der
     AUX-2-Geräteseite listet nur Core-Integrationen (fest generierte Liste in HA),
     Custom-Integrationen nie. Deshalb immer über *Integration hinzufügen* gehen;
     der AUX-2-Port steht dann in der Portliste.
   - TCP: Host/IP und Port (LAN-Port der Matrix: Standard `192.168.1.10:5000`;
     ser2net-Bridge: deren Port)
   - Anzahl Ein-/Ausgänge (Standard 4/4), Quad-Multiviewer ja/nein
   - Die Verbindung wird sofort getestet (Statusabfrage `MT00RD0000NT`).
3. **HDMI-Buchsen benennen** – z. B. Eingänge „Besprechungsraum“, „Rednerpult“, „Laptop“,
   „Kamera“ und Ausgänge „TV 1“, „TV 2“, „Beamer“, „Flur“.

Namen, Abfrageintervall und Button-Erzeugung lassen sich später unter *Konfigurieren*
ändern; die Integration lädt danach neu.

### Serielle Verkabelung

Die Matrix hat einen RS232-Anschluss (DB9 bei der HMA0404A60, bei anderen Modellen
auch 3-polige Phoenix-Klemme): 9600 Baud, 8 Datenbits, keine Parität, 1 Stoppbit,
keine Flusskontrolle. Ein USB-RS232-Adapter am HA-Host reicht. Bei Home Assistant OS
den Adapter bevorzugt über `/dev/serial/by-id/…` ansprechen, damit der Pfad nach einem
Neustart stabil bleibt.

**Home Assistant Connect AUX-2:** Die beiden RS-232-Buchsen des AUX-2 sind
3,5-mm-Klinke. Bewährte Belegung Klinke → DB9 der Matrix:

| Klinke | DB9 |
|---|---|
| Tip | Pin 2 |
| Ring | Pin 3 |
| Sleeve | Pin 5 (GND) |

Antwortet die Matrix nicht, den TX/RX-Schalter neben der AUX-2-Buchse umlegen; damit
sind beide Belegungen abgedeckt, ohne das Kabel zu ändern. Der AUX-2-Port erscheint
in der Portauswahl der Integration als ESPHome-Serial-Proxy.

Liegt die Matrix an einem anderen Rechner, lässt sich der Port mit **ser2net** ins
Netz bringen und per TCP einbinden:

```
connection: &tesmart
  accepter: tcp,5000
  connector: serialdev,/dev/ttyUSB0,9600n81,local
```

## Beispiel: Knopf unter der HDMI-Dose

Dashboard-Karte für die Dose „Besprechungsraum“ mit zwei Zielen:

```yaml
type: horizontal-stack
cards:
  - type: button
    entity: button.tesmart_hdmi_matrix_besprechungsraum_tv_1
    name: TV 1
    icon: mdi:television
    tap_action:
      action: perform-action
      perform_action: button.press
      target:
        entity_id: button.tesmart_hdmi_matrix_besprechungsraum_tv_1
  - type: button
    entity: button.tesmart_hdmi_matrix_besprechungsraum_tv_2
    name: TV 2
    icon: mdi:television
```

Automation mit physischem Taster (z. B. Zigbee):

```yaml
triggers:
  - trigger: device
    # … Taster „Einzelklick“ …
actions:
  - action: tesmart_matrix.switch
    data:
      input: Besprechungsraum
      output: TV 1
```

Jeder Routing-Button hat das Attribut `active: true`, wenn genau dieses Routing gerade
anliegt – praktisch zum Einfärben der Karte.

## Protokoll

Siehe `custom_components/tesmart_matrix/protocol.py`. Kurzfassung (ASCII, ohne Zeilenende):

| Befehl | Bedeutung |
|---|---|
| `MT00SWXXYYNT` | Eingang XX → Ausgang YY (zweistellig) |
| `MT00SWXX00NT` | Eingang XX → alle Ausgänge |
| `MT00SW0000NT` | Spiegeln 1→1, 2→2 … |
| `MT00SW0+0YNT` | Ausgang Y → Quad-Multiviewer (HMA0404A60) |
| `MT00SW0+00NT` | Alle Ausgänge → Quad-Multiviewer |
| `MT00RD0000NT` | Status abfragen → Antwort `LINK:O1I1;O2I+;O3I1;O4I+;END` (ein Frame für alle Ausgänge, `+` = Quad) |

Hinweis zu Quad: Das TESmart-Handbuch (HMA404-L23) druckt zusätzlich die Form
`MT00SW0Y0+NT` / `MT00SW000+NT` ab. Diese ignoriert das Gerät; nur `+` an der
Eingangsposition schaltet (am Gerät geprüft). Am Frontpanel wird Quad als Eingang „0“
angezeigt.

Presets (`MT00RD01XXNT` / `MT00SV00XXNT`) und Buzzer (`MT00BZEN0xNT`) stammen aus dem
8x8-Protokoll und sind nicht für jedes 4x4-Modell dokumentiert.

## Entwicklung

```bash
./scripts/build.sh            # ruff --fix → dist/tesmart_matrix.zip
./scripts/check-manifest.sh   # hassfest-ähnlicher Manifest-Check
./scripts/bump-version.sh patch --release
```

Änderungen je Version stehen in [CHANGELOG.md](CHANGELOG.md).

## Lizenz

MIT
