# StayFound Daten

Fertige Dateien mit Adressen, Straßen und Orten (Apotheke, WC, Spielplatz ...) ganzer Länder und Bundesländer für die App StayFound.
Die App lädt sie von hier, damit Adresssuche, Navigator und die Orte auf der Karte ohne Internet funktionieren.

- Die Dateien liegen unter [Releases, Marke `gebietsdateien`](../../releases/tag/gebietsdateien), die Liste in `index.json`.
- Erzeugt werden sie mit dem Werkzeug in `tools/gebietsdateien` über den Workflow "Gebietsdateien erzeugen" (von Hand starten, Regionen angeben; `deutschland` steht für alle 16 Bundesländer einzeln).

Daten: © OpenStreetMap-Mitwirkende, Lizenz [ODbL](https://opendatacommons.org/licenses/odbl/). Auszüge von download.geofabrik.de.

## Prüfsummen

- Zu jeder Gebietsdatei liegt `<region>.sqlite.gz.sha256` daneben (SHA-256, Form von `sha256sum`). Der Workflow prüft sie vor dem Hochladen, die Summe steht auch in `index.json`. Die App lädt ein Gebiet nur, wenn es eine Prüfsumme dazu gibt, und verwirft eine Datei, deren Summe nicht stimmt.
- `karten-pruefsummen.json` enthält die Summen der Mapsforge-Kartendateien (`pfad`, `bytes`, `sha256`). Mapsforge selbst bietet keine an; der Workflow "Pruefsummen der Kartendateien" lädt die Karten und rechnet sie aus. Die App prüft eine Karte damit, wenn Pfad und Größe passen; sonst (neuer Stand bei Mapsforge) prüft sie wie bisher Länge und Aufbau und sagt das.

## Geldautomaten, Automatenshops, Lage

- Unter "Automaten" kommen dazu: `amenity=atm`, `amenity=bank` mit `atm=yes` (Geldautomat in der Bank), `amenity=vending_machine` mit `vending=cash|money`, Läden mit `shop=vending_machine|vending`, Läden mit "Automat" im Namen (nicht "Spielautomat") und Läden mit `opening_hours=24/7` und `automated=yes` oder `self_service=only` oder `self_checkout=only` (24-h-Automatenshops).
- Jeder Ort bekommt, wenn bekannt, seine Lage (`l=` in der Info): Stockwerk (`level`), `location`, `indoor`, `addr:housename` und das umgebende Gebäude aus OSM-Flächen (im Bahnhof, im Einkaufszentrum, im Flughafen, im Krankenhaus).
- Neu erzeugte Gebiete enthalten das; schon geladene Gebiete bekommen es erst beim Neuladen.
