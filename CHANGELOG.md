# Changelog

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
