"""Tests fuer orte.py. Die Beispiele in orte_beispiele.txt prueft auch core PoiKindsTest.kt."""

import os
import unittest

import kodierung
import orte

HERE = os.path.dirname(os.path.abspath(__file__))


def beispiele():
    rows = []
    with open(os.path.join(HERE, "orte_beispiele.txt"), encoding="utf-8") as source:
        for line in source:
            line = line.rstrip("\n")
            if not line.strip() or line.startswith("#"):
                continue
            rows.append(line.split("\t"))
    return rows


def angaben(text):
    tags = {}
    for part in text.split(" | "):
        key, value = part.split("=", 1)
        tags[key] = value
    return tags


class OrteTest(unittest.TestCase):
    def test_gemeinsame_beispiele(self):
        rows = beispiele()
        self.assertGreaterEqual(len(rows), 20)
        for row in rows:
            self.assertEqual(len(row), 4, row)
            tags = angaben(row[0])
            kind = orte.classify(tags)
            self.assertEqual(kind, None if row[1] == "-" else row[1], row[0])
            if kind is not None:
                self.assertEqual(orte.name(kind, tags), row[2], row[0])
                self.assertEqual(orte.info(kind, tags), row[3].replace("\\n", "\n"), row[0])

    def test_alle_arten_kommen_vor(self):
        found = {row[1] for row in beispiele()}
        for kind in orte.KINDS:
            self.assertIn(kind, found)

    def test_lange_texte(self):
        tags = {"amenity": "pharmacy", "name": "A\nB " + "x" * 300}
        result = orte.name(orte.PHARMACY, tags)
        self.assertLessEqual(len(result), orte.MAX_TEXT)
        self.assertTrue(result.startswith("A B "))

    def test_zeile(self):
        tags = {"amenity": "toilets", "fee": "no"}
        row = orte.poi_row(50.26120001, 10.96270004, orte.TOILETS, tags)
        self.assertEqual(row, (kodierung.cell_key(50.2612, 10.9627), 50.2612, 10.9627, "toilets", "", "fee=no"))

    def test_neue_arten_aendern_bekannte_nicht(self):
        # Punkte 39/44: Was schon eine Art hatte, behaelt sie (aeltere Apps wuerden es sonst verlieren).
        self.assertEqual(orte.classify({"amenity": "hospital", "emergency": "yes"}), orte.HOSPITAL)
        self.assertEqual(orte.classify({"amenity": "toilets", "internet_access": "wlan", "internet_access:fee": "no"}),
                         orte.TOILETS)
        self.assertEqual(orte.classify({"amenity": "shelter", "tourism": "picnic_site"}), orte.SHELTER)
        self.assertEqual(orte.classify({"emergency": "defibrillator", "emergency_ward": "x"}), orte.DEFIBRILLATOR)
        self.assertEqual(orte.classify({"leisure": "pitch", "sport": "soccer;skateboard"}), orte.SKATEPARK)
        self.assertIsNone(orte.classify({"leisure": "swimming_pool", "access": "private", "name": "Pool"}))

    def test_hundekotbeutel_nur_im_automaten_filter(self):
        # Punkt 46: keine eigene Art, nur ein Automat mit dem Zusatz "Hundekotbeutel" (Haken im Filter der App).
        self.assertNotIn("excrement_bags", orte.KINDS)
        self.assertFalse(any("hund" in kind or "dog" in kind for kind in orte.KINDS))
        tags = {"amenity": "vending_machine", "vending": "excrement_bags"}
        self.assertEqual((orte.classify(tags), orte.info(orte.VENDING, tags)), (orte.VENDING, "z=Hundekotbeutel"))

    def test_filter_schluessel_decken_alle_regeln(self):
        # Jede Regel in classify braucht einen dieser Schluessel, sonst kaeme das Objekt nie bei Python an.
        for row in beispiele():
            if row[1] != "-":
                self.assertTrue(any(key in angaben(row[0]) for key in orte.KEYS), row[0])


class UmgebungTest(unittest.TestCase):
    # Quadrat 50.000..50.001 / 10.000..10.001 als Bahnhof, darin ein kleineres Einkaufszentrum
    BAHNHOF = ([50.0, 50.0, 50.001, 50.001, 50.0], [10.0, 10.001, 10.001, 10.0, 10.0])
    CENTER = ([50.0004, 50.0004, 50.0006, 50.0006, 50.0004], [10.0004, 10.0006, 10.0006, 10.0004, 10.0004])

    def test_regeln(self):
        self.assertEqual(orte.umgebung({"railway": "station", "name": "Hbf"}), ("im Bahnhof", orte.TRANSIT_STOP))
        self.assertEqual(orte.umgebung({"shop": "mall"}), ("im Einkaufszentrum", None))
        self.assertIsNone(orte.umgebung({"building": "yes"}))

    def test_kleinster_umriss_gewinnt(self):
        around = orte.Umgebung()
        around.add(orte.umgebung({"railway": "station"}), *self.BAHNHOF)
        around.add(orte.umgebung({"shop": "mall"}), *self.CENTER)
        self.assertEqual(around.text(50.0005, 10.0005, orte.TOILETS), "im Einkaufszentrum")
        self.assertEqual(around.text(50.0002, 10.0002, orte.TOILETS), "im Bahnhof")
        self.assertIsNone(around.text(50.0002, 10.0002, orte.TRANSIT_STOP))
        self.assertIsNone(around.text(50.002, 10.0002, orte.TOILETS))

    def test_nicht_im_dreieck(self):
        around = orte.Umgebung()
        around.add(orte.umgebung({"amenity": "hospital"}), [50.0, 50.0, 50.001, 50.0], [10.0, 10.001, 10.0, 10.0])
        self.assertEqual(around.text(50.0002, 10.0002, orte.TOILETS), "im Krankenhaus")
        self.assertIsNone(around.text(50.0009, 10.0009, orte.TOILETS))
        self.assertIsNone(around.text(50.0002, 10.0002, orte.HOSPITAL))

    def test_riesige_umrisse_zaehlen_nicht(self):
        around = orte.Umgebung()
        around.add(orte.umgebung({"railway": "station"}), [50.0, 50.0, 50.2, 50.2, 50.0], [10.0, 10.2, 10.2, 10.0, 10.0])
        self.assertEqual(len(around), 0)

    def test_lage_davor(self):
        self.assertEqual(orte.mit_umgebung("", "im Bahnhof"), "l=im Bahnhof")
        self.assertEqual(orte.mit_umgebung("fee=no", "im Bahnhof"), "fee=no\nl=im Bahnhof")
        self.assertEqual(orte.mit_umgebung("fee=no\nl=1. Stock", "im Bahnhof"), "fee=no\nl=im Bahnhof, 1. Stock")
        self.assertEqual(orte.mit_umgebung("l=im Bahnhof", "im Bahnhof"), "l=im Bahnhof")


if __name__ == "__main__":
    unittest.main()
