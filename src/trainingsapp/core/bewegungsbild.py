"""Das Bild der Bewegung an einer Übung (Taktgeber Teil 2 T6, `docs/plan_taktgeber.md` §5).

Ben (P125): „Evtl. erstelle ich GIFs für die Übungen (Kniebeugen), um die Bewegung anzuzeigen,
das geht aber auf die Übung, nicht den Timer.“ Das Bild ist ein **Medium** der Übung
(`core.models.Media`: ``kind = image``, ``source = local``, ``uri`` = der relative Pfad in der
Ablage ``Medien/Bewegung/``, ``title`` = `TITEL`), gezeigt neben der Takt-Anzeige im „Während“
des Timers — als Schleife (ein GIF hat sein eigenes Tempo), nicht synchron zum Takt. Wie die
eigenen Symbole (`data/uebungsbilder.py`) ist es app-privat: nie in Paket, Export oder Sync
(`core.pakete` lässt ``source = local`` weg).

Hier nur, was ohne Datenbank und Bildschirm geht: das Medium in der Liste finden
(`bewegungsbild`) und setzen (`mit_bewegungsbild`). Die Ablage liegt in
`data.uebungsbilder.BewegungsbildRepo`, die Anzeige in `ui/components/bewegungsbild.py`.

**Bildfolge** (Ben, 7.11.2026: „Vermutlich reicht der Hinweg und dann wird die Bewegung
vorwärts/rückwärts animiert“): ein PNG oder JPEG, dessen Breite ein Vielfaches seiner Höhe ist,
gilt als Folge quadratischer Bilder — der **Hinweg** der Bewegung (Stand → Hocke). Die App
zeigt je Takt-Lage ein Bild (`bild_fuer_lage`): in einer Phase „ab“/„ein“ vorwärts, „auf“/„aus“
rückwärts, „halten“ steht am Ende der vorigen Phase, „frei“ pendelt; ohne Takt pendelt sie mit
der Zeit (`bild_fuer_zeit`). Ein GIF bleibt eine Schleife mit eigenem Tempo. Mitgeliefert ist
die Folge **Kniebeuge** (`EINGEBAUT`, `ui/assets/bewegung/`, aus
`scripts/bewegung_kniebeuge.py`) — sie gilt für Übungen mit der Sensor-Vorlage „kniebeuge“,
die kein eigenes Bild haben.

**Bewegung aus dem Paket** (M1/M2, Ben 18.11.2026, `docs/plan_medienrollen.md` §3.3): ein
Medium mit ``rolle = "bewegung"`` und ``source = "paket"`` — eine Bildfolge, ein GIF oder ein
Bild. Eine Übung kann mehrere haben; `bewegungen` ordnet sie, der Fokus zeigt die erste und
blättert weiter. Ein Video als Bewegung zeigt die App noch nicht (Probe am Gerät, Stufe M4/M5).

**Laufart** (Ben, 30.11.2026, `docs/plan_bewegung_uhr.md` §2.1/§2.2, P236): Eine Bildfolge ist
entweder **hin und zurück** (die Bilder sind der Hinweg, zurück geht es denselben Weg — wie
bisher) oder ein **Umlauf** (``Media.lauf = "kreis"``: die Bilder sind eine geschlossene Runde,
nach dem letzten kommt wieder das erste). Beim Umlauf steht Bild ``Media.wende`` am Ende des
Hinwegs; danach führt ein eigener Rückweg zurück zu Bild 1 (Schulterkreisen, ein herabschauender
Hund mit anderem Rück- als Hinweg). Eine Regel für beide (`stelle`): „ab“/„ein“ führt vom ersten
Bild zum Wendepunkt, „auf“/„aus“ zurück; **„halten“ bleibt stehen, wo die vorige Phase aufgehört
hat**; „frei“ pendelt bzw. läuft einmal herum. Ein GIF kennt keine Laufart.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Final

from .models import BEWEGUNG, LAUF_KREIS, Media, MediaKind, MediaSource
from .takt import ART_AB, ART_AUF, ART_AUS, ART_EIN, ART_HALTEN, Lage, Takt

#: `Exercise.bewegung`: der Fokus zeigt keine Bewegung der Übung (Migration 075)
KEINE: Final[str] = "keine"
#: Richtungen auf dem Weg der Bewegung (`stelle`)
HIN: Final[str] = "hin"
ZURUECK: Final[str] = "zurueck"

#: Mitgelieferte Bildfolgen je Sensor-Vorlage (`core.zaehlen.VORLAGEN_ANGEBOT`): Datei unter
#: ``ui/assets/bewegung/`` — Teil des Pakets, kein Medium der Übung
EINGEBAUT: Final[dict[str, str]] = {"kniebeuge": "kniebeuge.png"}

#: Dauer eines Hin- oder Rückwegs ohne Takt (s)
PENDEL_S: Final[float] = 1.5


def png_masse(daten: bytes) -> tuple[int, int] | None:
    r"""Breite und Höhe eines PNG oder JPEG aus seinem Kopf — ``None`` bei anderem Inhalt.

    >>> png = b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\rIHDR" + (3072).to_bytes(4, "big")
    >>> png_masse(png + (256).to_bytes(4, "big")), png_masse(b"GIF89a"), png_masse(b"")
    ((3072, 256), None, None)
    >>> sof = b"\xff\xc0\x00\x11\x08" + (256).to_bytes(2, "big") + (1024).to_bytes(2, "big")
    >>> png_masse(b"\xff\xd8\xff\xe0\x00\x04\x00\x00" + sof)
    (1024, 256)
    """
    if daten.startswith(b"\x89PNG\r\n\x1a\n") and len(daten) >= 24 and daten[12:16] == b"IHDR":
        return int.from_bytes(daten[16:20], "big"), int.from_bytes(daten[20:24], "big")
    if daten.startswith(b"\xff\xd8"):
        i = 2
        while i + 9 <= len(daten) and daten[i] == 0xFF:
            marker = daten[i + 1]
            if marker in (0xC0, 0xC1, 0xC2):  # Start of Frame: Höhe, Breite
                return (
                    int.from_bytes(daten[i + 7 : i + 9], "big"),
                    int.from_bytes(daten[i + 5 : i + 7], "big"),
                )
            if marker == 0xD8 or 0xD0 <= marker <= 0xD7:
                i += 2
                continue
            i += 2 + int.from_bytes(daten[i + 2 : i + 4], "big")
    return None


def bilder_in(breite: int, hoehe: int) -> int:
    """Wie viele quadratische Bilder eine Folge hat — 1, wenn es kein Streifen ist.

    >>> bilder_in(3072, 256), bilder_in(512, 256), bilder_in(300, 256), bilder_in(256, 0)
    (12, 2, 1, 1)
    """
    if hoehe <= 0 or breite % hoehe or breite // hoehe < 2:
        return 1
    return breite // hoehe


def wendebild(n: int, lauf: str = "", wende: int = 0) -> int:
    """Das Bild (0 … n-1) am Ende des Hinwegs: bei „hin und zurück“ das letzte, beim Umlauf
    ``wende`` (Bildnummer ab 1), ohne brauchbare Angabe die Mitte (``n // 2``).

    >>> wendebild(12), wendebild(24, LAUF_KREIS), wendebild(24, LAUF_KREIS, 13)
    (11, 12, 12)
    >>> wendebild(24, LAUF_KREIS, 1), wendebild(24, LAUF_KREIS, 30), wendebild(1)
    (12, 12, 0)
    """
    if n < 2:
        return 0
    if lauf != LAUF_KREIS:
        return n - 1
    return wende - 1 if 2 <= wende <= n else n // 2


def _richtung(art: str) -> str | None:
    if art in (ART_AB, ART_EIN):
        return HIN
    if art in (ART_AUF, ART_AUS):
        return ZURUECK
    return None


def _auf_dem_weg(takt: Takt, index: int, anteil: float) -> tuple[str, float] | None:
    """Wie weit die Figur in Phase ``index`` (bei ``anteil``) auf ihrem Weg ist — mit dem
    **geteilten Weg** (Ben, 30.11.2026, P236 c, `docs/plan_bewegung_uhr.md` §2.2 Nr. 3): Folgen
    mehrere Phasen derselben Richtung aufeinander (Haltephasen dazwischen zählen nicht), teilen
    sie sich den Weg nach ihrer Dauer — „ab 2 · halten 1 · ab 1 · auf 2“ ist zwei Drittel
    hinunter, halten, das letzte Drittel, wieder hoch. Eine Runde ist eine Runde: über ihr Ende
    hinaus wird nicht geteilt."""
    phasen = takt.phasen
    richtung = _richtung(phasen[index].art)
    if richtung is None:
        return None

    def dazu(art: str) -> bool:
        return _richtung(art) == richtung or art == ART_HALTEN

    von = index
    while von > 0 and dazu(phasen[von - 1].art):
        von -= 1
    bis = index
    while bis < len(phasen) - 1 and dazu(phasen[bis + 1].art):
        bis += 1
    gruppe = [j for j in range(von, bis + 1) if _richtung(phasen[j].art) == richtung]
    ganz = sum(max(phasen[j].dauer_s, 0.0) for j in gruppe)
    if ganz <= 0:
        return richtung, min(max(anteil, 0.0), 1.0)
    vor = sum(max(phasen[j].dauer_s, 0.0) for j in gruppe if j < index)
    jetzt = min(max(anteil, 0.0), 1.0) * max(phasen[index].dauer_s, 0.0)
    return richtung, min((vor + jetzt) / ganz, 1.0)


def stelle(takt: Takt, lage: Lage) -> tuple[str, float] | None:
    """Wo die Figur auf ihrem Weg steht: (Richtung `HIN` oder `ZURUECK`, wie weit 0 … 1) —
    ``None`` in einer Phase „frei“ (dort pendelt die Folge über die Phase).

    „halten“ bleibt stehen, wo die vorige Phase aufgehört hat (Haltephasen davor übersprungen);
    vor einer „frei“ oder ganz ohne Richtung steht es am Anfang. Mehrere Phasen derselben
    Richtung teilen sich den Weg (`_auf_dem_weg`).

    >>> from .takt import Phase
    >>> t = Takt((Phase("ab", 2, ART_AB), Phase("halten", 1, ART_HALTEN), Phase("auf", 2, ART_AUF)))
    >>> def l(i, anteil):
    ...     return Lage(i, t.phasen[i], anteil, 1, 0.0, 0.0)
    >>> stelle(t, l(0, 0.25)), stelle(t, l(1, 0.5)), stelle(t, l(2, 0.5))
    (('hin', 0.25), ('hin', 1.0), ('zurueck', 0.5))
    >>> h = Takt((Phase("halten", 1, ART_HALTEN), Phase("ein", 4, ART_EIN),
    ...           Phase("aus", 4, ART_AUS), Phase("halten", 2, ART_HALTEN)))
    >>> stelle(h, Lage(0, h.phasen[0], 0.5, 1, 0.0, 0.0))  # nach „aus“: am Anfang
    ('zurueck', 1.0)
    >>> stelle(Takt((Phase("Schlag", 1),)), Lage(0, Phase("Schlag", 1), 0.5, 1, 0.0, 0.0)) is None
    True

    Der geteilte Weg: „ab 2 · halten 1 · ab 1 · auf 2“ — zwei Drittel, halten, der Rest.

    >>> g = Takt((Phase("ab", 2, ART_AB), Phase("halten", 1, ART_HALTEN),
    ...           Phase("ab", 1, ART_AB), Phase("auf", 2, ART_AUF)))
    >>> def m(i, anteil):
    ...     r, w = stelle(g, Lage(i, g.phasen[i], anteil, 1, 0.0, 0.0))
    ...     return r, round(w, 3)
    >>> m(0, 1), m(1, 0.5), m(2, 0), m(2, 1), m(3, 0.5)
    (('hin', 0.667), ('hin', 0.667), ('hin', 0.667), ('hin', 1.0), ('zurueck', 0.5))
    """
    phasen = takt.phasen
    if lage.phase.art == ART_HALTEN and phasen:
        for k in range(1, len(phasen) + 1):
            j = (lage.index - k) % len(phasen)
            vorige = phasen[j].art
            if _richtung(vorige) is not None:
                return _auf_dem_weg(takt, j, 1.0)
            if vorige != ART_HALTEN:
                break
        return ZURUECK, 1.0
    if not phasen or not 0 <= lage.index < len(phasen):
        richtung = _richtung(lage.phase.art)
        return None if richtung is None else (richtung, min(max(lage.anteil, 0.0), 1.0))
    return _auf_dem_weg(takt, lage.index, lage.anteil)


def bild_auf_dem_weg(n: int, richtung: str, weit: float, lauf: str = "", wende: int = 0) -> int:
    """Das Bild (0 … n-1) an dieser Stelle des Wegs. Hin: vom ersten Bild zum Wendepunkt.
    Zurück: bei „hin und zurück“ denselben Weg rückwärts, beim Umlauf über die Bilder nach dem
    Wendepunkt weiter bis wieder zum ersten.

    >>> [bild_auf_dem_weg(12, HIN, w) for w in (0, 0.5, 1)]
    [0, 6, 11]
    >>> [bild_auf_dem_weg(12, ZURUECK, w) for w in (0, 0.5, 1)]
    [11, 6, 0]
    >>> [bild_auf_dem_weg(24, HIN, w, LAUF_KREIS, 13) for w in (0, 0.5, 1)]
    [0, 6, 12]
    >>> [bild_auf_dem_weg(24, ZURUECK, w, LAUF_KREIS, 13) for w in (0, 0.5, 1)]
    [12, 18, 0]
    """
    if n < 2:
        return 0
    weit = min(max(weit, 0.0), 1.0)
    w = wendebild(n, lauf, wende)
    if richtung == HIN:
        return round(weit * w)
    if lauf == LAUF_KREIS:
        return (w + round(weit * (n - w))) % n
    return round((1 - weit) * w)


def bild_fuer_lage(n: int, takt: Takt, lage: Lage, lauf: str = "", wende: int = 0) -> int:
    """Welches Bild (0 … n-1) die Takt-Lage zeigt (`stelle`, `bild_auf_dem_weg`) — in einer
    Phase „frei“ ein Pendel über die Phase, beim Umlauf einmal herum.

    >>> from .takt import Phase, VORLAGEN
    >>> t = Takt((Phase("ab", 2, ART_AB), Phase("halten", 1, ART_HALTEN), Phase("auf", 2, ART_AUF)))
    >>> def l(i, anteil):
    ...     return Lage(i, t.phasen[i], anteil, 1, 0.0, 0.0)
    >>> [bild_fuer_lage(12, t, l(0, a)) for a in (0, 0.5, 1)], bild_fuer_lage(12, t, l(1, 0.3))
    ([0, 6, 11], 11)
    >>> [bild_fuer_lage(12, t, l(2, a)) for a in (0, 0.5, 1)]
    [11, 6, 0]
    >>> frei = Takt((Phase("Schlag", 2),))
    >>> [bild_fuer_lage(12, frei, Lage(0, frei.phasen[0], a, 1, 0.0, 0.0)) for a in (0, 0.5, 1)]
    [0, 11, 0]

    Ein Umlauf mit 24 Bildern, Wende bei Bild 13: „ab“ bis Bild 13, „halten“ bleibt dort,
    „auf“ weiter über Bild 19 zurück zu Bild 1; „frei“ läuft einmal herum.

    >>> [bild_fuer_lage(24, t, l(0, a), LAUF_KREIS, 13) + 1 for a in (0, 0.5, 1)]
    [1, 7, 13]
    >>> bild_fuer_lage(24, t, l(1, 0.5), LAUF_KREIS, 13) + 1
    13
    >>> [bild_fuer_lage(24, t, l(2, a), LAUF_KREIS, 13) + 1 for a in (0, 0.5, 1)]
    [13, 19, 1]
    >>> def f(a):
    ...     return Lage(0, frei.phasen[0], a, 1, 0.0, 0.0)
    >>> [bild_fuer_lage(24, frei, f(a), LAUF_KREIS) for a in (0, 0.5, 0.99)]
    [0, 12, 0]
    """
    if n < 2:
        return 0
    st = stelle(takt, lage) if takt.phasen else None
    if st is not None:
        return bild_auf_dem_weg(n, st[0], st[1], lauf, wende)
    anteil = min(max(lage.anteil, 0.0), 1.0)
    if lauf == LAUF_KREIS:
        return round(anteil * n) % n
    return _pendel(n, anteil)


def bild_fuer_zeit(
    n: int, t_s: float, periode_s: float = PENDEL_S, lauf: str = "", wende: int = 0
) -> int:
    """Ohne Takt: hin in ``periode_s``, zurück in ``periode_s`` — bei „hin und zurück“ ein
    Pendel, beim Umlauf einmal herum (bis zum Wendepunkt, dann über den Rückweg).

    >>> [bild_fuer_zeit(12, t, 1.5) for t in (0, 0.75, 1.5, 2.25, 3.0)]
    [0, 6, 11, 6, 0]
    >>> [bild_fuer_zeit(24, t, 1.5, LAUF_KREIS, 13) + 1 for t in (0, 0.75, 1.5, 2.25, 2.99)]
    [1, 7, 13, 19, 1]
    """
    if n < 2 or periode_s <= 0:
        return 0
    x = (max(t_s, 0.0) % (2 * periode_s)) / periode_s
    if x < 1:
        return bild_auf_dem_weg(n, HIN, x, lauf, wende)
    return bild_auf_dem_weg(n, ZURUECK, x - 1, lauf, wende)


def laufart_text(n: int, lauf: str = "", wende: int = 0) -> str:
    """Die Laufart in Worten, für die Karte „Bewegung“ (Bilder ab 1 gezählt).

    >>> laufart_text(12), laufart_text(24, LAUF_KREIS, 13), laufart_text(1)
    ('hin und zurück · 12 Bilder', 'Umlauf · Wende bei Bild 13 · 24 Bilder', 'Standbild')
    """
    if n < 2:
        return "Standbild"
    if lauf == LAUF_KREIS:
        return f"Umlauf · Wende bei Bild {wendebild(n, lauf, wende) + 1} · {n} Bilder"
    return f"hin und zurück · {n} Bilder"


def _pendel(n: int, anteil: float) -> int:
    """0 → 1 → 0 über ``anteil`` 0…1."""
    hin = anteil * 2 if anteil <= 0.5 else (1 - anteil) * 2
    return round(min(max(hin, 0.0), 1.0) * (n - 1))


#: Unterordner der Medien (`config.medienverzeichnis()`) und Titel des Mediums
ORDNER: Final[str] = "Bewegung"
TITEL: Final[str] = "Bewegung"


def ist_bewegungsbild(m: Media) -> bool:
    """Ob ein Medium das Bild der Bewegung ist: ein eigenes Bild aus der Ablage ``Bewegung/``.

    >>> ist_bewegungsbild(Media(kind=MediaKind.IMAGE, source=MediaSource.LOCAL,
    ...                         uri="Bewegung/bewegung_1.gif"))
    True
    >>> ist_bewegungsbild(Media(kind=MediaKind.IMAGE, source=MediaSource.LOCAL, uri="x.jpg"))
    False
    >>> ist_bewegungsbild(Media(kind=MediaKind.VIDEO, source=MediaSource.URL, uri="https://x"))
    False
    """
    return (
        m.kind == MediaKind.IMAGE
        and m.source == MediaSource.LOCAL
        and m.uri.startswith(ORDNER + "/")
    )


def bewegungsbild(media: Iterable[Media]) -> str | None:
    """Der relative Pfad des Bilds der Bewegung in der Ablage — ``None`` ohne.

    >>> bewegungsbild([Media(kind=MediaKind.IMAGE, source=MediaSource.LOCAL,
    ...                      uri="Bewegung/bewegung_1.gif")])
    'Bewegung/bewegung_1.gif'
    >>> bewegungsbild([]) is None
    True
    """
    return next((m.uri for m in media if ist_bewegungsbild(m)), None)


def ist_bewegung_aus_paket(m: Media) -> bool:
    """Ob ein Medium eine Bewegung aus einem Paket ist — ein Bild (Folge, GIF), kein Video.

    >>> ist_bewegung_aus_paket(Media(kind=MediaKind.IMAGE, source=MediaSource.PAKET,
    ...                              uri="medien/a.png", rolle="bewegung"))
    True
    >>> ist_bewegung_aus_paket(Media(kind=MediaKind.VIDEO, source=MediaSource.PAKET,
    ...                              uri="medien/a.mp4", rolle="bewegung"))
    False
    """
    return m.rolle == BEWEGUNG and m.source == MediaSource.PAKET and m.kind == MediaKind.IMAGE


def bewegungen(
    uebung: Iterable[Media], planuebung: Iterable[Media] = (), vorgabe: str = ""
) -> list[Media]:
    """Die Bewegungen einer Übung in der Reihenfolge, in der der Fokus sie zeigt — die erste ist
    die **Vorgabe**: die der Planübung (so stellt ein Kurs die Vorgabe um, P209 Nr. 4), dann
    die der Übung (`der_uebung`, mit ``vorgabe`` = `Exercise.bewegung` vorn). Dieselbe Datei
    nur einmal.

    >>> def paket(name):
    ...     return Media(kind=MediaKind.IMAGE, source=MediaSource.PAKET, uri=f"medien/{name}",
    ...                  rolle="bewegung")
    >>> eigen = Media(kind=MediaKind.IMAGE, source=MediaSource.LOCAL, uri="Bewegung/b.gif")
    >>> erklaerung = Media(kind=MediaKind.IMAGE, source=MediaSource.PAKET, uri="medien/e.png")
    >>> liste = [erklaerung, paket("seite.png"), eigen, paket("vorn.png")]
    >>> [m.uri for m in bewegungen(liste)]
    ['Bewegung/b.gif', 'medien/seite.png', 'medien/vorn.png']
    >>> [m.uri for m in bewegungen([paket("seite.png")], [paket("stufe.png"), paket("seite.png")])]
    ['medien/stufe.png', 'medien/seite.png']
    >>> [m.uri for m in bewegungen(liste, vorgabe="medien/vorn.png")]
    ['medien/vorn.png', 'Bewegung/b.gif', 'medien/seite.png']
    >>> bewegungen(liste, vorgabe=KEINE)
    []
    >>> [m.uri for m in bewegungen(liste, [paket("p.png")], KEINE)]
    ['medien/p.png']
    """
    plan = [m for m in planuebung if ist_bewegung_aus_paket(m)]
    out: list[Media] = []
    schon: set[str] = set()
    for m in (*plan, *der_uebung(uebung, vorgabe)):
        if m.uri not in schon:
            schon.add(m.uri)
            out.append(m)
    return out


def der_uebung(uebung: Iterable[Media], vorgabe: str = "") -> list[Media]:
    """Die Bewegungen der Übung selbst: das eigene Bild (die Person hat es gewählt), dann die aus
    dem Paket — die mit der Adresse ``vorgabe`` vorn; `KEINE` = keine. Eine Vorgabe, die es
    nicht mehr gibt, gilt nicht.

    >>> a = Media(kind=MediaKind.IMAGE, source=MediaSource.PAKET, uri="medien/a.png",
    ...           rolle="bewegung")
    >>> b = Media(kind=MediaKind.IMAGE, source=MediaSource.PAKET, uri="medien/b.png",
    ...           rolle="bewegung")
    >>> [m.uri for m in der_uebung([a, b], "medien/b.png")], der_uebung([a, b], KEINE)
    (['medien/b.png', 'medien/a.png'], [])
    >>> [m.uri for m in der_uebung([a, b], "medien/weg.png")]
    ['medien/a.png', 'medien/b.png']
    """
    if vorgabe == KEINE:
        return []
    liste = [m for m in uebung if ist_bewegungsbild(m)][:1]
    liste += [m for m in uebung if ist_bewegung_aus_paket(m)]
    gewaehlt = [m for m in liste if m.uri == vorgabe]
    return [*gewaehlt[:1], *(m for m in liste if m.uri != vorgabe)] if gewaehlt else liste


def vorgabe_normal(uebung: Iterable[Media], vorgabe: str) -> str:
    """Die Vorgabe, wie sie gespeichert wird: leer, wenn sie ohnehin vorn stünde (oder es sie
    nicht gibt), `KEINE` nur, wenn die Übung Bewegungen hat.

    >>> a = Media(kind=MediaKind.IMAGE, source=MediaSource.PAKET, uri="medien/a.png",
    ...           rolle="bewegung")
    >>> b = Media(kind=MediaKind.IMAGE, source=MediaSource.PAKET, uri="medien/b.png",
    ...           rolle="bewegung")
    >>> vorgabe_normal([a, b], "medien/a.png"), vorgabe_normal([a, b], "medien/b.png")
    ('', 'medien/b.png')
    >>> vorgabe_normal([a], KEINE), vorgabe_normal([], KEINE), vorgabe_normal([a], "x")
    ('keine', '', '')
    """
    liste = list(uebung)
    alle = der_uebung(liste)
    if vorgabe == KEINE:
        return KEINE if alle else ""
    if not alle or alle[0].uri == vorgabe or all(m.uri != vorgabe for m in alle):
        return ""
    return vorgabe


def vorgabe_nummer(uebung: Iterable[Media], vorgabe: str) -> int | bool | None:
    """Die Vorgabe für das Paket (Feld ``bewegung``): ``False`` = keine, die Nummer (ab 1) unter
    den Bewegungen aus dem Paket, ``None`` = nichts zu schreiben (keine Vorgabe oder das eigene
    Bild — das bleibt auf dem Gerät).

    >>> a = Media(kind=MediaKind.IMAGE, source=MediaSource.PAKET, uri="medien/a.png",
    ...           rolle="bewegung")
    >>> b = Media(kind=MediaKind.IMAGE, source=MediaSource.PAKET, uri="medien/b.png",
    ...           rolle="bewegung")
    >>> vorgabe_nummer([a, b], "medien/b.png"), vorgabe_nummer([a, b], KEINE)
    (2, False)
    >>> vorgabe_nummer([a, b], ""), vorgabe_nummer([a, b], "Bewegung/x.gif")
    (None, None)
    """
    if vorgabe == KEINE:
        return False
    uris = [m.uri for m in uebung if ist_bewegung_aus_paket(m)]
    return uris.index(vorgabe) + 1 if vorgabe in uris else None


def vorgabe_aus_nummer(uebung: Iterable[Media], roh: object) -> str:
    """Das Feld ``bewegung`` aus dem Paket als `Exercise.bewegung` — ``false`` (oder 0) = keine,
    eine Nummer ab 1 = diese Bewegung aus dem Paket; Unbrauchbares und eine Nummer über die
    Bewegungen hinaus gelten als „wie die Reihenfolge“.

    >>> a = Media(kind=MediaKind.IMAGE, source=MediaSource.PAKET, uri="medien/a.png",
    ...           rolle="bewegung")
    >>> b = Media(kind=MediaKind.IMAGE, source=MediaSource.PAKET, uri="medien/b.png",
    ...           rolle="bewegung")
    >>> [vorgabe_aus_nummer([a, b], x) for x in (2, False, 0, 3, "zwei", None, True)]
    ['medien/b.png', 'keine', 'keine', '', '', '', '']
    """
    if roh is False or (isinstance(roh, int) and not isinstance(roh, bool) and roh == 0):
        return KEINE
    if not isinstance(roh, int) or isinstance(roh, bool):
        return ""
    uris = [m.uri for m in uebung if ist_bewegung_aus_paket(m)]
    return uris[roh - 1] if 1 <= roh <= len(uris) else ""


def mit_bewegungsbild(
    media: Iterable[Media], pfad: str | None, lauf: str = "", wende: int = 0
) -> list[Media]:
    """Die Medienliste mit diesem Bild der Bewegung (``None`` = ohne) — ein vorhandenes wird
    ersetzt, die übrigen Medien (Videos, Links) bleiben in ihrer Reihenfolge.

    >>> video = Media(kind=MediaKind.VIDEO, source=MediaSource.URL, uri="https://x")
    >>> liste = mit_bewegungsbild([video], "Bewegung/bewegung_1.gif")
    >>> [(str(m.kind), m.uri, m.title) for m in liste]
    [('video', 'https://x', ''), ('image', 'Bewegung/bewegung_1.gif', 'Bewegung')]
    >>> [m.uri for m in mit_bewegungsbild(liste, None)]
    ['https://x']
    >>> [m.uri for m in mit_bewegungsbild(liste, "Bewegung/bewegung_2.jpg")]
    ['https://x', 'Bewegung/bewegung_2.jpg']
    """
    rest = [m for m in media if not ist_bewegungsbild(m)]
    if pfad:
        rest.append(
            Media(
                kind=MediaKind.IMAGE,
                source=MediaSource.LOCAL,
                uri=pfad,
                title=TITEL,
                lauf=lauf,
                wende=wende if lauf else 0,
            )
        )
    return rest


__all__ = [
    "EINGEBAUT",
    "HIN",
    "KEINE",
    "ORDNER",
    "PENDEL_S",
    "TITEL",
    "ZURUECK",
    "bewegungen",
    "bewegungsbild",
    "bild_auf_dem_weg",
    "bild_fuer_lage",
    "bild_fuer_zeit",
    "bilder_in",
    "der_uebung",
    "ist_bewegung_aus_paket",
    "ist_bewegungsbild",
    "laufart_text",
    "mit_bewegungsbild",
    "png_masse",
    "stelle",
    "vorgabe_aus_nummer",
    "vorgabe_normal",
    "vorgabe_nummer",
    "wendebild",
]
