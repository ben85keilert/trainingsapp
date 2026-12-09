"""Das Titelbild eines Mediums und seine Eckdaten in einem Satz (Ben, 27.11.2026,
`docs/plan_kurs_medien_ansicht.md` §3 und §4.1).

Ein Medium zeigt sich als Karte im Format 16:9: mit einem **Bild** (aus dem Video gewählt oder
ein eigenes), mit dem Bild, das beim Hinzufügen von selbst entstand, oder — wo es keins gibt —
als **Titelkarte**: eine Fläche mit der Aufschrift. Die Aufschrift liegt über dem Bild, nie
darin (`Media.titelbild_text`), damit sie sich ändern lässt.

Hier steht nur die Rechnung: was gilt, wie die Datei des automatischen Bildes heißt, was auf
der Karte und in der Zeile des Editors steht. Dateien schreibt `data/titelbilder.py`, gezeichnet
wird in `ui/components/medienkarte.py`. Nichts kommt aus dem Netz (P231 d).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from trainingsapp.core.models import TITELBILD_GANZ, Media, MediaKind, titelbild_lage_lesen
from trainingsapp.core.paketmedien import dateiname, groesse_text, ist_paketmedium

#: `Media.titelbild`: nur die Aufschrift, kein Bild
NUR_TEXT: Final = "text"
#: Was die Karte zeigt (`Wahl.art`)
BILD: Final = "bild"
AUTO: Final = "auto"
TEXT: Final = "text"

#: Die Fläche eines **Bildes** mit gesetztem Ausschnitt — und eines, dessen Maße sich nicht
#: lesen lassen (Breite : Höhe)
BILD_FORMAT: Final = 4 / 3
#: Ein Bild steht ganz in der Karte, die Fläche nimmt sein Format an — bis zu diesen Grenzen:
#: so hoch (ein Hochkantbild füllt dann gerade einen Bildschirm) und so flach (ein Streifen
#: bleibt antippbar). Darüber hinaus steht es mit Rand in der Fläche, weiter ganz
BILD_HOCH: Final = 1 / 2
BILD_FLACH: Final = 8.0
#: Was im Kapitel über und unter einem Bild auf dem Bildschirm steht — Titelleiste, die
#: Knopfzeile „Weiter“, die Leisten des Geräts und etwas Luft. So viel bleibt frei, wenn ein
#: Bild in der Höhe an den Bildschirm angepasst wird (`bild_hoechstbreite`)
BILD_DRUMHERUM: Final = 200.0
#: … und so hoch darf es immer werden, auch in einem niedrigen Fenster
BILD_MINDESTHOEHE: Final = 200.0

#: Das Wort für die Art eines Stücks — auf dem Etikett der Karte in Großbuchstaben
WORTE: Final[dict[MediaKind, str]] = {
    MediaKind.VIDEO: "Video",
    MediaKind.IMAGE: "Bild",
    MediaKind.AUDIO: "Ton",
    MediaKind.PDF: "PDF",
}


def art_wort(medium: Media, *, linkvideo: bool = False) -> str:
    """„Video“, „Bild“, „Ton“, „PDF“ — oder „Link“ für eine Adresse, die im Browser aufgeht
    (``linkvideo``: Die Adresse ist eine Videodatei, die die App selbst spielt).

    >>> from trainingsapp.core.models import MediaSource
    >>> ton = Media(uri="medien/" + "a" * 64 + ".m4a", kind=MediaKind.AUDIO)
    >>> ton.source = MediaSource.PAKET
    >>> art_wort(ton)
    'Ton'
    >>> art_wort(Media(uri="https://example.org/seite"))
    'Link'
    >>> art_wort(Media(uri="https://example.org/v.mp4"), linkvideo=True)
    'Video'
    """
    if not ist_paketmedium(medium) and not linkvideo:
        return "Link"
    return WORTE.get(medium.kind, "Datei")


def dauer_kurz(sekunden: float | None) -> str:
    """„0:42“, „12:05“, „1:02:03“ — leer ohne Dauer.

    >>> dauer_kurz(42.4), dauer_kurz(725), dauer_kurz(3723), dauer_kurz(None), dauer_kurz(0)
    ('0:42', '12:05', '1:02:03', '', '')
    """
    if not sekunden or sekunden <= 0:
        return ""
    s = round(sekunden)
    stunden, rest = divmod(s, 3600)
    minuten, sek = divmod(rest, 60)
    return f"{stunden}:{minuten:02d}:{sek:02d}" if stunden else f"{minuten}:{sek:02d}"


def eckdaten(
    medium: Media,
    *,
    dauer_s: float | None = None,
    groesse: int | None = None,
    server: str = "",
    fehlt: bool = False,
    linkvideo: bool = False,
) -> str:
    """Die zweite Zeile im Editor und unter der Karte: Art und was man über das Stück weiß.

    >>> from trainingsapp.core.models import MediaSource
    >>> film = Media(uri="medien/" + "a" * 64 + ".mp4", source=MediaSource.PAKET)
    >>> eckdaten(film, dauer_s=42, groesse=3_250_000)
    'Video · 0:42 · 3 MB'
    >>> eckdaten(Media(uri="https://example.org/seite"), server="example.org")
    'Link · example.org'
    >>> eckdaten(film, fehlt=True)
    'Video · Datei fehlt'
    """
    teile = [art_wort(medium, linkvideo=linkvideo)]
    if fehlt:
        teile.append("Datei fehlt")
    else:
        if dauer_kurz(dauer_s):
            teile.append(dauer_kurz(dauer_s))
        if groesse:
            teile.append(groesse_text(groesse))
        if server:
            teile.append(server)
    return " · ".join(teile)


@dataclass(frozen=True, slots=True)
class Wahl:
    """Was als Titelbild gilt: ``art`` (`BILD` · `AUTO` · `TEXT`) und bei `BILD` die Datei."""

    art: str
    datei: str = ""


def wahl(medium: Media) -> Wahl:
    """Was am Medium gewählt ist.

    >>> wahl(Media(uri="x")).art, wahl(Media(uri="x", titelbild="text")).art
    ('auto', 'text')
    >>> wahl(Media(uri="x", titelbild="medien/" + "b" * 64 + ".jpg")).art
    'bild'
    >>> wahl(Media(uri="x", titelbild="medien/kaputt")).art
    'auto'
    """
    if medium.titelbild == NUR_TEXT:
        return Wahl(TEXT)
    if medium.titelbild and dateiname(medium.titelbild) is not None:
        return Wahl(BILD, medium.titelbild)
    return Wahl(AUTO)


def auto_name(uri: str) -> str | None:
    """Der Dateiname des Bildes, das zu einer Paketdatei von selbst entsteht — ``None`` für
    alles, was keine Datei der Ablage ist.

    >>> auto_name("medien/" + "a" * 64 + ".mp4") == "a" * 64 + ".jpg"
    True
    >>> auto_name("https://example.org/v.mp4") is None
    True
    """
    name = dateiname(uri)
    return name.rsplit(".", 1)[0] + ".jpg" if name else None


def aufschrift(medium: Media, *, mit_bild: bool) -> str:
    """Was auf der Fläche steht: die eigene Aufschrift — ohne Bild sonst der Titel (eine
    Titelkarte ist nie leer), mit Bild sonst nichts.

    >>> m = Media(uri="x", title="So geht der Seitstütz")
    >>> aufschrift(m, mit_bild=False), aufschrift(m, mit_bild=True)
    ('So geht der Seitstütz', '')
    >>> aufschrift(Media(uri="x", title="T", titelbild_text="Hüfte hoch"), mit_bild=True)
    'Hüfte hoch'
    """
    eigen = medium.titelbild_text.strip()
    if eigen or mit_bild:
        return eigen
    return medium.title.strip()


def bildformat(masse: tuple[int, int] | None, lage: object = None) -> tuple[float, bool]:
    """``(Format der Fläche, ganz?)`` für ein **Bild** in der Karte (Ben, 7.12.2026:
    „Hochkantbilder und Querformatsbilder. Wenn möglich das ganze Bild darstellen“).

    Ohne gesetzten Ausschnitt (`Media.titelbild_lage`) steht das Bild **ganz** da: Die Fläche
    nimmt sein Format an (``masse`` = Breite, Höhe, wie man es sieht), hochkant wie quer —
    begrenzt auf `BILD_HOCH` bis `BILD_FLACH`; was darüber hinausgeht, steht mit Rand in der
    Fläche. Lassen sich die Maße nicht lesen, ist die Fläche 4:3 und das Bild steht mit Rand
    darin. Mit Ausschnitt gilt er wie bisher: Fläche 4:3, das Bild füllt sie.

    >>> bildformat((800, 600)), bildformat((600, 800)), bildformat((824, 180))
    ((1.3333333333333333, True), (0.75, True), (4.5777777777777775, True))
    >>> bildformat((824, 2136)), bildformat((4000, 100)), bildformat(None), bildformat((0, 5))
    ((0.5, True), (8.0, True), (1.3333333333333333, True), (1.3333333333333333, True))
    >>> bildformat((600, 800), [2, 0, -1]), bildformat((600, 800), (1.0, 0.0, 0.0))
    ((1.3333333333333333, False), (0.75, True))
    """
    if titelbild_lage_lesen(lage) != TITELBILD_GANZ:
        return BILD_FORMAT, False
    if masse is None or masse[0] <= 0 or masse[1] <= 0:
        return BILD_FORMAT, True
    return min(max(masse[0] / masse[1], BILD_HOCH), BILD_FLACH), True


def bild_hoechstbreite(format_: float, bildschirmhoehe: float | None) -> float | None:
    """Wie breit die Fläche eines Bildes höchstens wird, damit es **ganz auf den Bildschirm
    passt** (Ben, 9.12.2026: „in voller Breite/Höhe dargestellt … angepasst an den Screen des
    Telefons“): Ein Bild nimmt die volle Breite — es sei denn, es würde dabei höher als der
    Platz zwischen Titelleiste und Knopfzeile (`BILD_DRUMHERUM`); dann gibt die Höhe das Maß
    vor und die Fläche wird schmaler. ``format_``: Breite : Höhe der Fläche (`bildformat`).
    ``None``: Die Höhe des Bildschirms ist nicht bekannt — das Bild nimmt die volle Breite.

    >>> bild_hoechstbreite(0.5, 860), bild_hoechstbreite(864 / 1486, 860) > 380
    (330.0, True)
    >>> bild_hoechstbreite(4.0, 860), bild_hoechstbreite(0.5, 300)  # flach; niedriges Fenster
    (2640.0, 100.0)
    >>> bild_hoechstbreite(0.5, None), bild_hoechstbreite(0.5, 0), bild_hoechstbreite(0, 860)
    (None, None, None)
    """
    if not bildschirmhoehe or bildschirmhoehe <= 0 or format_ <= 0:
        return None
    return max(BILD_MINDESTHOEHE, bildschirmhoehe - BILD_DRUMHERUM) * format_


__all__ = [
    "AUTO",
    "BILD",
    "BILD_DRUMHERUM",
    "BILD_FLACH",
    "BILD_FORMAT",
    "BILD_HOCH",
    "BILD_MINDESTHOEHE",
    "NUR_TEXT",
    "TEXT",
    "WORTE",
    "Wahl",
    "art_wort",
    "aufschrift",
    "auto_name",
    "bild_hoechstbreite",
    "bildformat",
    "dauer_kurz",
    "eckdaten",
    "wahl",
]
