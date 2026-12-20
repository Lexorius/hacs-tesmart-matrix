# Changelog

## [0.3.1] — 2026-12-20

### Behoben
- Quad-Multiviewer-Befehl: die Matrix ignoriert die im Handbuch (Zeile 5) abgedruckte Form
  `MT00SW0Y0+NT`. Gesendet wird jetzt `MT00SW0+0YNT` bzw. `MT00SW0+00NT`, also `+` an der
  Eingangsposition wie in Zeile 3 der Befehlstabelle und in der Statusantwort `OYI+`.

## [0.3.0] — 2026-12-20

### Hinzugefügt
- Lovelace-Karte `custom:tesmart-matrix-card`: Kreuzschiene Eingänge × Ausgänge als
  klickbare Tabelle, aktive Route markiert, Klick schaltet. Wird von der Integration
  mitgeliefert und automatisch als Dashboard-Ressource eingetragen (Storage-Modus).

## [0.2.2] — 2026-12-19

### Behoben
- Statusantwort der HMA0404A60 wird jetzt erkannt: das Gerät schickt alle Ausgänge in
  einem Frame (`LINK:O1I1;O2I+;O3I1;O4I+;END`) statt je Ausgang `LINK:OYIX;END`.
  Beide Formate werden verarbeitet. Am Gerät über Home Assistant Connect AUX-2 bestätigt.

## [0.2.1] — 2026-12-05

### Geändert
- Antwortet die Matrix beim Verbindungstest nicht, nennt die Warnung im Log jetzt, ob gar
  keine Daten ankamen oder welche Rohbytes ohne gültigen `LINK`-Frame empfangen wurden.
  Empfangene Datenblöcke stehen zusätzlich im Debug-Log.

## [0.2.0] — 2026-12-04

### Geändert
- Serielle Verbindung über `serialx` statt pyserial: damit funktionieren die RS-232-Ports
  des Home Assistant Connect AUX-2 (ESPHome-Serial-Proxy) und lokale Ports gleichermaßen.
- Portauswahl über den HA-eigenen Serial-Port-Selector (listet auch AUX-2-Ports).
- Manifest: `connectivity: ["serial"]` (Verbindungsfilter im Integrations-Dialog). Der
  AUX-2-Assistent „Ein Gerät über serielle Schnittstelle steuern“ listet grundsätzlich nur
  Core-Integrationen, Custom-Integrationen werden dort von HA ausgefiltert.
- Mindestversion Home Assistant 2026.11.
- Modellbezeichnung HMA0404A60 (vorher fälschlich HMA0505A60).

### Hinzugefügt
- Logo und Icons.

## [0.1.0] — 2025-12-01

### Hinzugefügt
- Erste Version: Steuerung einer TESmart-HDMI-Matrix (4x4, z. B. HMA0404A60) per RS232
  (serieller Port / USB-Adapter / UART) oder TCP (LAN-Port der Matrix, ser2net).
- Config-Flow mit Verbindungstest, Anzahl Ein-/Ausgänge und frei benennbaren HDMI-Buchsen.
- `select`-Entity je Ausgang (Quelle wählen), inkl. Quad-Multiviewer als Quelle.
- `button`-Entities: ein Knopf je Eingang→Ausgang („Besprechungsraum → TV 1“), Eingang→alle,
  Spiegeln (1→1, 2→2 …), Status aktualisieren.
- Services: `switch`, `switch_all`, `mirror`, `quad`, `save_preset`, `load_preset`,
  `set_buzzer`, `send_raw`, `refresh`.
- Options-Flow zum Umbenennen, Abfrageintervall und Button-Erzeugung.
- Übersetzungen Deutsch und Englisch.
