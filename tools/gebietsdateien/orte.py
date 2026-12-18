"""Orte auf der Karte (Apotheke, WC, Spielplatz ...): Erkennen aus den Angaben von OpenStreetMap.

1:1 nachgebaut aus core/src/main/kotlin/de/gpsstandort/core/PoiKinds.kt (classify, name, info).
Wer dort etwas aendert, muss es hier genauso aendern (und umgekehrt). Beide Seiten pruefen dieselben
Beispiele aus orte_beispiele.txt (test_orte.py und PoiKindsTest.kt).

Die Funktionen lesen die Angaben nur mit tags.get(...): Das geht mit einem dict und direkt mit der
Angabenliste von osmium, ohne sie vorher umzubauen (das spart beim Lesen ganzer Laender viel Zeit).
"""

import re

import kodierung

# Schluessel der Arten (PoiKinds.kt). Polizei fehlt hier: Sie kommt aus der festen Liste der App.
HOSPITAL = "hospital"
PHARMACY = "pharmacy"
DEFIBRILLATOR = "defibrillator"
EMERGENCY_POINT = "emergency_point"
FUEL = "fuel"
CHARGING_CAR = "charging_car"
CHARGING_BIKE = "charging_bike"
BICYCLE_REPAIR = "bicycle_repair"
TRANSIT_STOP = "transit_stop"
TOILETS = "toilets"
DRINKING_WATER = "drinking_water"
SHELTER = "shelter"
VENDING = "vending"
SKATEPARK = "skatepark"
FITNESS = "fitness"
PLAYGROUND = "playground"

KINDS = (
    HOSPITAL, PHARMACY, DEFIBRILLATOR, EMERGENCY_POINT, FUEL, CHARGING_CAR, CHARGING_BIKE, BICYCLE_REPAIR,
    TRANSIT_STOP, TOILETS, DRINKING_WATER, SHELTER, VENDING, SKATEPARK, FITNESS, PLAYGROUND,
)

# Nur Objekte mit einer dieser Angaben koennen ein Ort sein (fuer den Filter beim Lesen). "shop" kam fuer die
# Automatenshops dazu, "aeroway" nur fuer die Umgebung (Flughafen-Terminal, siehe UMGEBUNG).
KEYS = ("amenity", "emergency", "leisure", "highway", "railway", "public_transport", "shop", "aeroway")

_AMENITY = {
    "hospital": HOSPITAL,
    "pharmacy": PHARMACY,
    "fuel": FUEL,
    "bicycle_repair_station": BICYCLE_REPAIR,
    "toilets": TOILETS,
    "drinking_water": DRINKING_WATER,
    "vending_machine": VENDING,
    # Geldautomaten (Auftrag 18.12. Punkt 6) laufen als Automat mit eigener Filter-Gruppe in der App.
    "atm": VENDING,
}
_TRANSIT_RAILWAY = ("station", "halt", "tram_stop")
_LEISURE = {"skatepark": SKATEPARK, "fitness_station": FITNESS, "playground": PLAYGROUND}

# PoiKinds.MAX_TEXT
MAX_TEXT = 120

VENDING_NAMES = {
    "drinks": "Getränke",
    "coffee": "Kaffee",
    "cigarettes": "Zigaretten",
    "sweets": "Süßigkeiten",
    "food": "Essen",
    "snacks": "Snacks",
    "water": "Wasser",
    "milk": "Milch",
    "eggs": "Eier",
    "bread": "Brot",
    "ice_cream": "Eis",
    "parking_tickets": "Parkscheine",
    "public_transport_tickets": "Fahrkarten",
    "condoms": "Kondome",
    "excrement_bags": "Hundekotbeutel",
    "bicycle_tube": "Fahrradschläuche",
    "newspapers": "Zeitungen",
    "stamps": "Briefmarken",
    "cash": "Geld",
    "money": "Geld",
}


def classify(tags):
    """Art eines Objekts oder None. Spiegelt PoiKinds.classify (die Reihenfolge der Pruefungen zaehlt)."""
    access = tags.get("access")
    if access == "private" or access == "no":
        return None
    if tags.get("emergency") == "defibrillator":
        return DEFIBRILLATOR
    amenity = tags.get("amenity")
    if amenity is not None:
        found = _AMENITY.get(amenity)
        if found is not None:
            return found
        if amenity == "charging_station":
            if tags.get("bicycle") == "yes" and tags.get("motorcar") != "yes":
                return CHARGING_BIKE
            return CHARGING_CAR
        # Wartehaeuschen an Haltestellen sind keine Schutzhuetten; die Haltestelle prueft der naechste Schritt.
        if amenity == "shelter" and tags.get("shelter_type") != "public_transport":
            return SHELTER
        if amenity == "bank" and tags.get("atm") == "yes":
            return VENDING
    highway = tags.get("highway")
    if highway == "emergency_access_point":
        return EMERGENCY_POINT
    if highway == "bus_stop" or tags.get("railway") in _TRANSIT_RAILWAY or tags.get("public_transport") == "station":
        return TRANSIT_STOP
    leisure = tags.get("leisure")
    if leisure is not None:
        found = _LEISURE.get(leisure)
        if found is not None:
            return found
        if leisure == "pitch" and any(s.strip() == "skateboard" for s in (tags.get("sport") or "").split(";")):
            return SKATEPARK
    if _is_automat_shop(tags):
        return VENDING
    return None


def _is_automat_shop(tags):
    """24-Stunden-Automatenshop, spiegelt PoiKinds.isAutomatShop.

    shop=vending_machine oder shop=vending; "automat" im Namen (nicht "Spielautomat"); oder ein Laden mit
    opening_hours=24/7 ohne Personal (automated=yes, self_service=only oder self_checkout=only).
    """
    shop = tags.get("shop")
    if shop is None:
        return False
    if shop in ("vending_machine", "vending"):
        return True
    shop_name = (tags.get("name") or "").lower()
    if "automat" in shop_name and "spielautomat" not in shop_name:
        return True
    return tags.get("opening_hours") == "24/7" and (
        tags.get("automated") == "yes" or tags.get("self_service") == "only" or tags.get("self_checkout") == "only"
    )


def _is_atm(tags):
    amenity = tags.get("amenity")
    return amenity == "atm" or (amenity == "bank" and tags.get("atm") == "yes")


def _clean(value):
    """Spiegelt PoiKinds.clean: ohne Zeilenumbrueche und Raender, hoechstens MAX_TEXT Zeichen."""
    if value is None:
        return ""
    flat = value.replace("\r", " ").replace("\n", " ").strip()
    return flat[:MAX_TEXT].strip() if len(flat) > MAX_TEXT else flat


def _first(tags, *keys):
    for key in keys:
        value = tags.get(key)
        if value is not None:
            return value
    return None


def name(kind, tags):
    """Spiegelt PoiKinds.name: beim Rettungspunkt die Nummer (ref), sonst name oder Marke, beim Geldautomaten
    zuletzt der Betreiber."""
    if kind == EMERGENCY_POINT:
        return _clean(_first(tags, "ref", "name"))
    if _is_atm(tags):
        return _clean(_first(tags, "name", "brand", "operator"))
    return _clean(_first(tags, "name", "brand"))


def _extra(kind, tags):
    if kind == HOSPITAL:
        return "mit Notaufnahme" if tags.get("emergency") == "yes" else ""
    if kind == DEFIBRILLATOR:
        where = _clean(tags.get("defibrillator:location"))
        if where:
            return where
        return "im Gebäude" if tags.get("indoor") == "yes" else ""
    if kind == TRANSIT_STOP:
        railway = tags.get("railway")
        if railway == "station":
            return "Bahnhof"
        if railway == "halt":
            return "Bahnhalt"
        if railway == "tram_stop":
            return "Straßenbahn"
        if tags.get("highway") == "bus_stop":
            return "Bus"
        return "Station"
    if kind == VENDING:
        amenity = tags.get("amenity")
        if amenity == "atm":
            return "Geldautomat mit Einzahlung" if tags.get("cash_in") == "yes" else "Geldautomat"
        if amenity == "bank":
            return "Geldautomat in der Bank"
        if amenity != "vending_machine" and tags.get("shop") is not None:
            return "Automatenshop"
        parts = [p.strip() for p in (tags.get("vending") or "").split(";")]
        return _clean(", ".join(VENDING_NAMES.get(p, p.replace("_", " ")) for p in parts if p))
    return ""


_INTEGER = re.compile(r"^[+-]?[0-9]{1,9}$")

_LOCATION = {
    "indoor": "im Gebäude",
    "underground": "unterirdisch",
    "outdoor": "draußen",
    "roof": "auf dem Dach",
    "rooftop": "auf dem Dach",
    "platform": "am Bahnsteig",
}


def _level_text(level):
    """Spiegelt PoiKinds.levelText."""
    if not level:
        return None
    # Wie Kotlin toIntOrNull: nur eine reine Ganzzahl, sonst der Text selbst ("0;1", "1.5").
    if not _INTEGER.match(level):
        return "Ebene " + level
    n = int(level)
    if n == 0:
        return "Erdgeschoss"
    if n > 0:
        return "%d. Stock" % n
    if n == -1:
        return "Untergeschoss"
    return "%d. Untergeschoss" % -n


def lage(tags, extra=""):
    """Spiegelt PoiKinds.lage: Gebaeudename, Stockwerk, drinnen/draussen aus den Angaben des Orts selbst."""
    parts = []
    house = _clean(tags.get("addr:housename"))
    if house and house != _clean(tags.get("name")):
        parts.append(house)
    level = _level_text(_clean(tags.get("level")))
    if level:
        parts.append(level)
    where = _LOCATION.get(tags.get("location"))
    if where is None and tags.get("indoor") == "yes":
        where = "im Gebäude"
    if where is not None and not (where == "im Gebäude" and extra == "im Gebäude"):
        parts.append(where)
    return _clean(", ".join(parts))


def info(kind, tags):
    """Spiegelt PoiKinds.info und PoiInfo.encode: Zeilen "Schluessel=Wert", leere fehlen."""
    extra = _extra(kind, tags)
    fields = (
        ("z", extra),
        # Bei einer Bank gelten die Zeiten fuer den Schalter, nicht fuer den Automaten.
        ("oh", "" if tags.get("amenity") == "bank" else _clean(tags.get("opening_hours"))),
        ("tel", _clean(_first(tags, "phone", "contact:phone"))),
        ("fee", _clean(tags.get("fee"))),
        ("wc", _clean(tags.get("wheelchair"))),
        ("l", lage(tags, extra)),
    )
    return "\n".join(f"{key}={value}" for key, value in fields if value)


def poi_row(latitude, longitude, kind, tags):
    """Zeile fuer die Tabelle poi: (cell, lat, lon, kind, name, info). Fach wie bei den Adressen (auf 7 Stellen)."""
    lat = round(latitude, 7)
    lon = round(longitude, 7)
    return (kodierung.cell_key(lat, lon), lat, lon, kind, name(kind, tags), info(kind, tags))


# ---- Umgebung: in welchem Gebaeude ein Ort liegt ("WC im Bahnhof") ---------------------------------------------
#
# Nur die Gebietsdateien koennen das: Sie kennen die Umrisse der Bahnhoefe, Einkaufszentren usw. und pruefen, ob der
# Ort darin liegt. Die App (PoiKinds.lage, Abfrage im Internet) kennt nur die Angaben am Ort selbst. Darum steht das
# nicht in den gemeinsamen Beispielen, sondern hat eigene Tests (test_orte.py, UmgebungTest).

# Umriss (geschlossene Linie) mit dieser Angabe -> Text fuer die Lage, und die Art, die darin nicht genannt wird
# (der Bahnhof selbst ist keine Haltestelle "im Bahnhof").
UMGEBUNG = (
    (("railway", "station"), "im Bahnhof", TRANSIT_STOP),
    (("public_transport", "station"), "im Bahnhof", TRANSIT_STOP),
    (("building", "train_station"), "im Bahnhof", TRANSIT_STOP),
    (("shop", "mall"), "im Einkaufszentrum", None),
    (("aeroway", "terminal"), "im Flughafen", None),
    (("amenity", "hospital"), "im Krankenhaus", HOSPITAL),
)

# Groesste Umrisse, die beachtet werden (Grad); groessere sind fast immer Fehler oder ganze Gelaende.
_UMGEBUNG_MAX_GRAD = 0.05
_UMGEBUNG_FACH = 0.01


def umgebung(tags):
    """(Text, ausgenommene Art) fuer einen Umriss mit diesen Angaben, sonst None."""
    for (key, value), text, skip in UMGEBUNG:
        if tags.get(key) == value:
            return text, skip
    return None


def _inside(lat, lon, lats, lons):
    """Liegt der Punkt im Umriss? (Strahl-Verfahren; Rand zaehlt beliebig.)"""
    inside = False
    j = len(lats) - 1
    for i in range(len(lats)):
        if (lats[i] > lat) != (lats[j] > lat):
            cross = lons[i] + (lat - lats[i]) * (lons[j] - lons[i]) / (lats[j] - lats[i])
            if lon < cross:
                inside = not inside
        j = i
    return inside


class Umgebung:
    """Sammelt Umrisse (Bahnhof, Einkaufszentrum ...) und findet den kleinsten, in dem ein Ort liegt."""

    def __init__(self):
        self.areas = []
        self.grid = {}

    def add(self, found, lats, lons):
        """found = umgebung(tags); lats/lons in Grad, geschlossener Umriss."""
        if found is None or len(lats) < 4:
            return
        south, north, west, east = min(lats), max(lats), min(lons), max(lons)
        if north - south > _UMGEBUNG_MAX_GRAD or east - west > _UMGEBUNG_MAX_GRAD:
            return
        index = len(self.areas)
        self.areas.append((found[0], found[1], south, west, north, east, (north - south) * (east - west), lats, lons))
        for row in range(int(south // _UMGEBUNG_FACH), int(north // _UMGEBUNG_FACH) + 1):
            for col in range(int(west // _UMGEBUNG_FACH), int(east // _UMGEBUNG_FACH) + 1):
                self.grid.setdefault((row, col), []).append(index)

    def __len__(self):
        return len(self.areas)

    def text(self, lat, lon, kind):
        """Lage-Text fuer einen Ort der Art kind an lat/lon ("im Bahnhof"), sonst None."""
        best = None
        for index in self.grid.get((int(lat // _UMGEBUNG_FACH), int(lon // _UMGEBUNG_FACH)), ()):
            text, skip, south, west, north, east, size, lats, lons = self.areas[index]
            if kind == skip or not (south <= lat <= north and west <= lon <= east):
                continue
            if (best is None or size < best[0]) and _inside(lat, lon, lats, lons):
                best = (size, text)
        return None if best is None else best[1]


def mit_umgebung(info_text, text):
    """info mit der Umgebung vorn in der Lage: "l=1. Stock" -> "l=im Bahnhof, 1. Stock"."""
    lines = info_text.split("\n") if info_text else []
    for i, line in enumerate(lines):
        if line.startswith("l="):
            old = line[2:]
            if text in old:
                return info_text
            lines[i] = "l=" + _clean(text + ", " + old)
            return "\n".join(lines)
    lines.append("l=" + text)
    return "\n".join(lines)
