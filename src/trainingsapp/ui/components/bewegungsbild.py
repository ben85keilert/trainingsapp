"""Das Bild der Bewegung einer Übung — Anzeige und Blatt (Taktgeber Teil 2 T6,
`docs/plan_taktgeber.md` §5; Kern `core/bewegungsbild.py`, Ablage
`data.uebungsbilder.BewegungsbildRepo`).

- `bewegungsbild_control` — das Bild als Schleife neben der Takt-Anzeige im „Während“ des
  Timers: ``ft.Image`` (Flutter spielt ein GIF von selbst, als Schleife — nicht synchron zum
  Takt); ``None``, wenn die Übung keins hat oder die Datei fehlt (anderes Gerät).
- `Bildfolge` und `bewegung_im_fokus` (7.11.2026) — im Fokus: ein Streifen quadratischer Bilder
  (der Hinweg, `core.bewegungsbild`) läuft im Takt vor und zurück, ein GIF als Schleife; ohne
  eigenes Bild die mitgelieferte Folge zur Sensor-Vorlage (`ASSETS`, Kniebeuge).
- `Bewegungswahl` (M2, 18.11.2026) — mehrere Bewegungen (Planübung, eigenes Bild, Paket): eine
  ist zu sehen, „1/2 ›“ blättert weiter.
- `bewegungsbild_blatt` — das Blatt „Bild der Bewegung“ in „Übung bearbeiten“: „Foto
  hochladen“ und „Foto aufnehmen“ (dieselben Wege wie beim Symbol, `Ziel.fuer_bewegung`), die
  **Ablage** ``Medien/Bewegung/`` als Kacheln (Tipp wählt, ✕ löscht — Rückfrage, wenn eine andere
  Übung es trägt), „Kein Bild“. Was gewählt ist, hält der Aufrufer (das Formular) — gespeichert
  wird mit ihm als Medium der Übung.
"""

from __future__ import annotations

import contextlib
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import flet as ft

from trainingsapp.core import zaehlen as zl
from trainingsapp.core.bewegungsbild import (
    EINGEBAUT,
    KEINE,
    PENDEL_S,
    bewegungen,
    bewegungsbild,
    bild_fuer_lage,
    bild_fuer_zeit,
    bilder_in,
    png_masse,
)
from trainingsapp.core.models import Exercise, Media, MediaSource, PlanItem
from trainingsapp.core.takt import Lage, Takt
from trainingsapp.data.uebungsbilder import Uebungsbild
from trainingsapp.ui.components.bildquelle import bildquelle
from trainingsapp.ui.components.blatt import blatt_spalte
from trainingsapp.ui.components.dialoge import schliessen
from trainingsapp.ui.components.hilfe import hilfe_knopf
from trainingsapp.ui.state import AppState

#: Kantenlänge der Kacheln (px) und Höhe des Bilds im „Während“
KACHEL = 72
HOEHE_WAEHREND = 180
#: Im Fokus steht die Bewegung klein rechts neben der Zeit, auf der Höhe des Takts (Ben,
#: 29.11.2026: „die Simulation wird dezenter … Takt und Simulation ungefähr auf gleicher Höhe“,
#: P235); ein Tipp zeigt sie groß (`bewegung_gross`)
HOEHE_NEBEN_DER_ZEIT = 80
HOEHE_GROSS = 240


@dataclass(frozen=True, slots=True)
class Folge:
    """Eine Datei, die der Fokus als Bewegung spielt, mit ihrer Laufart (`Media.lauf`,
    `Media.wende` — Ben, 30.11.2026, `docs/plan_bewegung_uhr.md` §2.1)."""

    pfad: str
    lauf: str = ""
    wende: int = 0


def bewegungsbild_pfad(state: AppState, uebung: Exercise) -> str | None:
    """Der absolute Pfad des Bilds der Bewegung — ``None`` ohne Bild oder ohne Datei."""
    rel = bewegungsbild(uebung.media)
    if not rel or not state.bewegungsbilder.vorhanden(rel):
        return None
    return str(state.bewegungsbilder.datei(rel))


def bewegungsbild_control(
    state: AppState, uebung: Exercise, *, hoehe: float = HOEHE_WAEHREND
) -> ft.Control | None:
    """Das Bild der Bewegung als Schleife (GIF läuft von selbst) — ``None`` ohne."""
    pfad = bewegungsbild_pfad(state, uebung)
    if pfad is None:
        return None
    return ft.Container(
        height=hoehe,
        border_radius=16,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        content=ft.Image(
            src=bildquelle(pfad), height=hoehe, fit=ft.BoxFit.CONTAIN, gapless_playback=True
        ),
    )


#: Wo die mitgelieferten Bildfolgen liegen (`core.bewegungsbild.EINGEBAUT`)
ASSETS = Path(__file__).resolve().parent.parent / "assets" / "bewegung"


class Bildfolge:
    """Eine Bildfolge im Fokus — ein Bild des Streifens ist zu sehen, `nachziehen` wählt es je
    Takt-Lage (`core.bewegungsbild.bild_fuer_lage`) oder, ohne Takt, über die Zeit; ``lauf`` und
    ``wende``: hin und zurück oder ein Umlauf. Einmal gebaut; je Tick ändert sich nur ``left``
    des Streifens."""

    def __init__(
        self,
        pfad: str,
        anzahl: int,
        *,
        hoehe: float = HOEHE_WAEHREND,
        lauf: str = "",
        wende: int = 0,
    ) -> None:
        self.anzahl, self.hoehe = max(anzahl, 1), hoehe
        self.lauf, self.wende = lauf, wende
        self.bild = ft.Image(
            src=bildquelle(pfad),
            width=hoehe * self.anzahl,
            height=hoehe,
            fit=ft.BoxFit.FILL,
            gapless_playback=True,
            left=0,
            top=0,
        )
        self.index = 0
        self.control = ft.Container(
            width=hoehe,
            height=hoehe,
            border_radius=16,
            clip_behavior=ft.ClipBehavior.HARD_EDGE,
            content=ft.Stack(width=hoehe, height=hoehe, controls=[self.bild]),
        )

    def zeigen(self, index: int) -> None:
        index = min(max(index, 0), self.anzahl - 1)
        if index == self.index:
            return
        self.index = index
        self.bild.left = -index * self.hoehe
        with contextlib.suppress(Exception):  # vor dem ersten Anzeigen
            self.bild.update()

    def nachziehen(self, takt: Takt | None, lage: Lage | None, t_s: float) -> None:
        if takt is not None and lage is not None:
            self.zeigen(bild_fuer_lage(self.anzahl, takt, lage, self.lauf, self.wende))
        else:
            self.zeigen(
                bild_fuer_zeit(self.anzahl, t_s, PENDEL_S, lauf=self.lauf, wende=self.wende)
            )


def bilder_der_datei(pfad: str | Path) -> int:
    """Wie viele Bilder die Datei als Bildfolge hat — 1, wenn sie kein Streifen ist (auch ein
    GIF, ein Standbild) oder sich nicht lesen lässt."""
    with contextlib.suppress(OSError):
        with open(pfad, "rb") as f:
            masse = png_masse(f.read(64 * 1024))
        if masse is not None:
            return bilder_in(*masse)
    return 1


def _bewegung_control(
    folge: Folge, hoehe: float, breite: float | None = None
) -> tuple[ft.Control, Bildfolge | None]:
    """Eine Datei als Bewegung: ein Streifen als `Bildfolge`, sonst das Bild (ein GIF läuft von
    selbst als Schleife). ``breite``: ein Bild, das kein Streifen ist, bleibt in dieser Breite
    (neben der Zeit nähme ein breites GIF ihr sonst den Platz)."""
    pfad = folge.pfad
    anzahl = bilder_der_datei(pfad)
    if anzahl >= 2:
        bilder = Bildfolge(pfad, anzahl, hoehe=hoehe, lauf=folge.lauf, wende=folge.wende)
        return bilder.control, bilder
    return (
        ft.Container(
            width=breite,
            height=hoehe,
            border_radius=16,
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            content=ft.Image(
                src=bildquelle(pfad),
                width=breite,
                height=hoehe,
                fit=ft.BoxFit.CONTAIN,
                gapless_playback=True,
            ),
        ),
        None,
    )


class Bewegungswahl:
    """Die Bewegungen einer Übung im Fokus (M2, Ben 18.11.2026): zu sehen ist eine — die erste
    ist die Vorgabe (`core.bewegungsbild.bewegungen`); mit mehreren blättert „1/2 ›“ unten
    rechts weiter. `nachziehen` geht an die Bildfolge, die gerade zu sehen ist.

    ``blaettern=False``: ohne den Knopf und quadratisch (die kleine Fassung neben der Zeit —
    dort blättert die große); ``on_click``: ein Tipp auf das Bild; ``on_wechsel``: nach jedem
    Blättern, mit der neuen Nummer. ``pfade``: die Dateien, jede als Pfad (hin und zurück) oder
    als `Folge` mit ihrer Laufart."""

    def __init__(
        self,
        pfade: Sequence[str | Folge],
        *,
        hoehe: float = HOEHE_WAEHREND,
        blaettern: bool = True,
        on_click: Callable[[], Any] | None = None,
        on_wechsel: Callable[[int], Any] | None = None,
        index: int = 0,
    ) -> None:
        self.folgen = [f if isinstance(f, Folge) else Folge(f) for f in pfade]
        self.pfade = [f.pfad for f in self.folgen]
        self.hoehe, self.blaettern = hoehe, blaettern
        self.index = index % len(self.folgen)
        self.on_wechsel = on_wechsel
        self.folge: Bildfolge | None = None
        self.platz = ft.Container()
        if on_click is not None:
            self.platz.on_click = lambda _e=None: on_click()
            self.platz.border_radius = 16
            self.platz.tooltip = "Bewegung groß zeigen"
            self.platz.data = "bewegung_gross"
        self.zaehler = ft.Text(size=11, weight=ft.FontWeight.W_500)
        self.knopf = ft.Container(
            content=ft.Row(
                [self.zaehler, ft.Icon(ft.Icons.CHEVRON_RIGHT, size=14)],
                spacing=0,
                tight=True,
            ),
            padding=ft.Padding.only(left=8, right=4, top=2, bottom=2),
            border_radius=10,
            bgcolor=ft.Colors.with_opacity(0.85, ft.Colors.SURFACE_CONTAINER_HIGHEST),
            on_click=self.weiter,
            tooltip="Nächste Bewegung",
            visible=blaettern and len(pfade) > 1,
            data="bewegung_weiter",
        )
        self.control = ft.Stack(
            controls=[self.platz, ft.Container(content=self.knopf, right=6, bottom=6)]
        )
        self._zeigen()

    def _zeigen(self) -> None:
        self.platz.content, self.folge = _bewegung_control(
            self.folgen[self.index], self.hoehe, None if self.blaettern else self.hoehe
        )
        self.zaehler.value = f"{self.index + 1}/{len(self.pfade)}"

    def weiter(self, _e: Any = None) -> None:
        self.gehe_zu(self.index + 1)
        if self.on_wechsel is not None:
            self.on_wechsel(self.index)

    def gehe_zu(self, index: int) -> None:
        """Die Bewegung mit dieser Nummer zeigen (über das Ende hinaus von vorn)."""
        index %= len(self.pfade)
        if index == self.index:
            return
        self.index = index
        self._zeigen()
        with contextlib.suppress(Exception):  # vor dem ersten Anzeigen
            self.control.update()

    def nachziehen(self, takt: Takt | None, lage: Lage | None, t_s: float) -> None:
        if self.folge is not None:
            self.folge.nachziehen(takt, lage, t_s)


def medium_datei(state: AppState, m: Media) -> Path | None:
    """Wo die Datei einer Bewegung auf dem Gerät liegt — ``None``, wenn sie fehlt (das eigene
    Bild in der Ablage ``Medien/Bewegung/``, eine Paketdatei in der Ablage der Pakete)."""
    if m.source == MediaSource.LOCAL:
        return (
            state.bewegungsbilder.datei(m.uri) if state.bewegungsbilder.vorhanden(m.uri) else None
        )
    ablage = state.pakete.ablage
    datei = ablage.pfad(m.uri) if ablage is not None else None
    return datei if datei is not None and datei.is_file() else None


def bewegungspfade(state: AppState, uebung: Exercise, item: PlanItem | None = None) -> list[Folge]:
    """Die Bewegungen dieser Übung (in dieser Planübung), deren Datei auf dem Gerät liegt — in
    der Reihenfolge von `core.bewegungsbild.bewegungen`, jede mit ihrer Laufart."""
    folgen: list[Folge] = []
    planuebung = item.media if item is not None else ()
    for m in bewegungen(uebung.media, planuebung, uebung.bewegung):
        if (datei := medium_datei(state, m)) is not None:
            folgen.append(Folge(str(datei), m.lauf, m.wende))
    return folgen


def bewegung_im_fokus(
    state: AppState,
    uebung: Exercise,
    item: PlanItem | None = None,
    *,
    hoehe: float = HOEHE_WAEHREND,
    blaettern: bool = True,
    on_click: Callable[[], Any] | None = None,
) -> tuple[ft.Control, Bewegungswahl] | None:
    """Was der Fokus als Bewegung zeigt: die Bewegungen der Übung (`bewegungspfade` — aus der
    Planübung, das eigene Bild, aus dem Paket), sonst die mitgelieferte Folge zur Sensor-Vorlage
    (Kniebeuge) — ``None`` ohne alles. Eine Bildfolge läuft im Takt, ein GIF als Schleife.
    ``blaettern``, ``on_click``: wie bei `Bewegungswahl`."""
    pfade = bewegungspfade(state, uebung, item)
    if not pfade:
        if uebung.bewegung == KEINE:  # „Kein Bild“ gewählt — auch keine mitgelieferte Folge
            return None
        vorlage = zl.wirksame_wahl(uebung, item).vorlage
        datei = EINGEBAUT.get(vorlage)
        if datei is None or not (ASSETS / datei).is_file():
            return None
        pfade = [Folge(str(ASSETS / datei))]
    wahl = Bewegungswahl(pfade, hoehe=hoehe, blaettern=blaettern, on_click=on_click)
    return wahl.control, wahl


def erste_bildfolge(
    state: AppState, uebung: Exercise | None, item: PlanItem | None = None
) -> Folge | None:
    """Die Bewegung, die der Fokus zuerst zeigt, wenn sie eine Bildfolge ist (kein GIF, kein
    Standbild) — für die Vorschau im Takt-Blatt (P236, `docs/plan_bewegung_uhr.md` §2.4)."""
    if uebung is None:
        return None
    folgen = bewegungspfade(state, uebung, item)
    if not folgen and uebung.bewegung != KEINE:
        datei = EINGEBAUT.get(zl.wirksame_wahl(uebung, item).vorlage)
        if datei is not None and (ASSETS / datei).is_file():
            folgen = [Folge(str(ASSETS / datei))]
    if folgen and bilder_der_datei(folgen[0].pfad) >= 2:
        return folgen[0]
    return None


def bewegung_gross(page: Any, state: AppState, wahl: Bewegungswahl, lauf: Any) -> None:
    """Die Bewegung groß (ein Tipp auf die kleine neben der Zeit, wie `takt_gross`): ein Dialog,
    der mit dem Ticker nachzieht und sich beim Schließen abmeldet. Hier wird geblättert
    („1/2 ›“) — die kleine folgt."""
    gross = Bewegungswahl(wahl.folgen, hoehe=HOEHE_GROSS, index=wahl.index, on_wechsel=wahl.gehe_zu)

    def nachziehen() -> None:
        lage = lauf.takt_lage()
        stand = lauf.stand()
        gross.nachziehen(
            lauf.takt_effektiv() if lage else None, lage, stand.abschnitt_s - stand.rest_s
        )

    def zu(_e: object = None) -> None:
        state.timer_beobachter.pop("bewegung_gross", None)

    nachziehen()
    state.timer_beobachter["bewegung_gross"] = nachziehen
    dialog: ft.AlertDialog = ft.AlertDialog(
        on_dismiss=zu,
        content=ft.Container(
            width=300, height=HOEHE_GROSS, content=gross.control, alignment=ft.Alignment.CENTER
        ),
        actions=[ft.TextButton("Schließen", on_click=lambda: schliessen(dialog))],
    )
    page.show_dialog(dialog)


def bewegungsbild_blatt(
    page: Any,
    state: AppState,
    *,
    uebung_id: str | None,
    bild: str | None,
    waehlen: Callable[[str | None], None],
    hochladen: Callable[[], Awaitable[None]] | None,
    aufnehmen: Callable[[], Awaitable[None]] | None,
) -> ft.BottomSheet:
    """``waehlen(bild)`` bekommt die Wahl: ein Bild der Ablage oder ``None`` („Kein Bild“).
    ``hochladen``/``aufnehmen`` führen zur Fotoauswahl bzw. Kamera (``None`` = hier nicht
    möglich)."""
    blatt: ft.BottomSheet
    ablage = ft.Column(spacing=8, tight=True)
    stand: dict[str, Any] = {"bild": bild}

    def fertig(neues_bild: str | None) -> None:
        stand["bild"] = neues_bild
        schliessen(blatt)
        waehlen(neues_bild)

    def bild_waehler(b: Uebungsbild) -> Callable[[], None]:
        return lambda: fertig(b.pfad)

    def loeschen(b: Uebungsbild) -> None:
        state.bewegungsbilder.loeschen(b.pfad)
        if stand["bild"] == b.pfad:
            stand["bild"] = None
            waehlen(None)
        ablage_zeichnen()
        with contextlib.suppress(Exception):
            ablage.update()

    def loescher(b: Uebungsbild) -> Callable[[], None]:
        def fragen() -> None:
            andere = [n for i, n in b.uebungen if i != uebung_id]
            if not andere:
                loeschen(b)
                return

            def ja() -> None:
                schliessen(frage)
                loeschen(b)

            frage: ft.AlertDialog = ft.AlertDialog(
                modal=True,
                title=ft.Text("Bild aus der Ablage löschen?"),
                content=ft.Text(
                    "Es ist das Bild der Bewegung von: "
                    + ", ".join(andere)
                    + ". Diese Übungen zeigen danach keins mehr."
                ),
                actions=[
                    ft.TextButton("Abbrechen", on_click=lambda: schliessen(frage)),
                    ft.FilledButton("Löschen", on_click=ja),
                ],
            )
            page.show_dialog(frage)

        return fragen

    def bild_kachel(b: Uebungsbild) -> ft.Control:
        gewaehlt = b.pfad == stand["bild"]
        return ft.Stack(
            width=KACHEL + 10,
            height=KACHEL + 10,
            controls=[
                ft.Container(
                    left=0,
                    top=10,
                    width=KACHEL,
                    height=KACHEL,
                    border_radius=12,
                    clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                    border=ft.Border.all(
                        3, ft.Colors.PRIMARY if gewaehlt else ft.Colors.TRANSPARENT
                    ),
                    ink=True,
                    tooltip=", ".join(n for _, n in b.uebungen) or "ungenutzt",
                    on_click=bild_waehler(b),
                    content=ft.Image(
                        src=bildquelle(state.bewegungsbilder.datei(b.pfad)),
                        width=KACHEL,
                        height=KACHEL,
                        fit=ft.BoxFit.COVER,
                    ),
                ),
                ft.Container(
                    right=0,
                    top=0,
                    width=22,
                    height=22,
                    border_radius=11,
                    bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                    alignment=ft.Alignment.CENTER,
                    ink=True,
                    tooltip="Aus der Ablage löschen",
                    on_click=loescher(b),
                    content=ft.Icon(ft.Icons.CLOSE, size=14),
                ),
            ],
        )

    def ablage_zeichnen() -> None:
        bilder = state.bewegungsbilder.alle()
        if not bilder:
            ablage.controls = [
                ft.Text(
                    "Noch keine Bilder — hochladen oder aufnehmen (auch ein GIF, es läuft als "
                    "Schleife).",
                    size=12,
                    opacity=0.6,
                )
            ]
            return
        ablage.controls = [
            ft.Row(wrap=True, spacing=6, run_spacing=6, controls=[bild_kachel(b) for b in bilder])
        ]

    ablage_zeichnen()
    wege: list[ft.Control] = []
    if hochladen is not None:
        wege.append(
            ft.OutlinedButton(
                "Foto hochladen", icon=ft.Icons.PHOTO_LIBRARY_OUTLINED, on_click=hochladen
            )
        )
    if aufnehmen is not None:
        wege.append(
            ft.OutlinedButton(
                "Foto aufnehmen", icon=ft.Icons.CAMERA_ALT_OUTLINED, on_click=aufnehmen
            )
        )
    blatt = ft.BottomSheet(
        scrollable=True,
        content=blatt_spalte(
            [
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Text("Bild der Bewegung", size=16, weight=ft.FontWeight.W_600),
                        hilfe_knopf(page, thema="takt"),
                    ],
                ),
                ft.Text(
                    "Steht im Fokus rechts neben der Zeit. Eine Bildfolge läuft im Takt, ein GIF "
                    "als Schleife. App-privat: nie in Paket, Export oder Sync.",
                    size=12,
                    opacity=0.7,
                ),
                *([ft.Row(wrap=True, spacing=8, run_spacing=6, controls=wege)] if wege else []),
                ft.Text("ABLAGE", size=11, weight=ft.FontWeight.BOLD, opacity=0.6),
                ablage,
            ],
            [
                ft.Row(
                    alignment=ft.MainAxisAlignment.END,
                    controls=[
                        ft.TextButton(
                            "Kein Bild", icon=ft.Icons.CLOSE, on_click=lambda: fertig(None)
                        ),
                        ft.TextButton("Schließen", on_click=lambda: schliessen(blatt)),
                    ],
                )
            ],
        ),
    )
    return blatt


__all__ = [
    "HOEHE_GROSS",
    "HOEHE_NEBEN_DER_ZEIT",
    "HOEHE_WAEHREND",
    "KACHEL",
    "Bewegungswahl",
    "Bildfolge",
    "Folge",
    "bewegung_gross",
    "bewegung_im_fokus",
    "bewegungsbild_blatt",
    "bewegungsbild_control",
    "bewegungsbild_pfad",
    "bewegungspfade",
    "bilder_der_datei",
    "erste_bildfolge",
    "medium_datei",
]
