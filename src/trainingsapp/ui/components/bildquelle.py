"""Woraus `ft.Image` ein Bild aus einer Datei der App liest (Ben, 23.11.2026,
`docs/plan_web_pakete.md` Stufe 5).

In der App ist das der Pfad der Datei — Flutter liest sie selbst. In der Web-Fassung liegt die
Datei im Dateisystem des Pythons im Browser (Pyodide), an das Flutter nicht herankommt: Es
fragte den Pfad beim Server an (``GET /home/pyodide/.trainingsapp/Medien/…`` → 404, gemessen
23.11.2026), das Bild blieb leer. Dort bekommt `ft.Image` darum den Inhalt der Datei.

**Als Base64-Text, nicht als Bytes** (Ben, 2.12.2026: „In Chrome … scheint es zu klappen. In
Firefox … nicht“): Rohe Bytes zeigt Firefox nicht an — weder am Laptop noch Firefox Nightly am
Telefon, Chrome und Chromium schon. Gemessen am 2.12.2026 mit Firefox 161 (kopflos, Skill
`web-fotos`, `scripts/bidi.py`): dasselbe Bild erschien als Adresse und als Base64-Text, als
Bytes blieb die Fläche leer — auch ein kleines Bild von 256 × 256 px, die Konsole meldete
nichts. Flet dekodiert den Text selbst und gibt die Bytes an dieselbe Stelle (``Image.memory``,
`flet/lib/src/utils/images.dart`); schief geht also der Weg der rohen Bytes von Python zu
Flutter. Ein Base64-Text enthält keinen Punkt und beginnt nicht mit ``http`` — Flet hält ihn
darum nicht für eine Adresse oder einen Asset-Pfad. Der Text ist ein Drittel größer als die
Datei, einmal je Bild.

Benutzt für Bilder **aus Paketen** (Erklärbild, Bewegung, Symbol). Fotos und Anhänge der Person
gehen in der Web-Fassung weiter über den Pfad — Aufnahmen gibt es dort noch nicht verlässlich
(`docs/plan_web.md` §4).
"""

from __future__ import annotations

import base64
import sys
from pathlib import Path


def bildquelle(pfad: str | Path) -> str:
    """Der Pfad — im Browser der Inhalt der Datei als Base64-Text (lässt sie sich nicht lesen,
    der Pfad: Das Bild bleibt dann leer wie zuvor, die Ansicht steht).

    >>> bildquelle("/tmp/gibt/es/nicht.png")
    '/tmp/gibt/es/nicht.png'
    """
    if sys.platform != "emscripten":
        return str(pfad)
    try:
        return base64.b64encode(Path(pfad).read_bytes()).decode("ascii")
    except OSError:
        return str(pfad)


__all__ = ["bildquelle"]
