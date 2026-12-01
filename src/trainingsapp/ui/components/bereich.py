"""Einen Bereich in der Rohkurve wählen — fürs Zuschneiden und für Abschnitte.

Wie in praxis_gui wählt man den Bereich **in der Kurve**, nicht mit einem
Regler darunter: „Anfang", „Ende" oder „Dauer" antippen, dann in die Kurve tippen
oder mit dem Finger ziehen — die gewählte Grenze folgt dem Finger, mit „Dauer“ der
ganze Bereich (sein Anfang an die Stelle, die Länge bleibt; Ben, 1.12.2026: „Nur ein
Ende wird gleichzeitig verschoben, außer unten ist die Dauer aktiviert/angewählt, dann
bleibt das gleich“). Solange der Editor offen ist, verschiebt Ziehen die Grenze statt
der Kurve; Zoom und Lage wechselt man über die Breitenknöpfe, und beim Umschalten
springt die Kurve zur Grenze.

**Drei Schreibweisen** (Ben, 1.12.2026, P237): Der Anfang steht als Messzeit und
Uhrzeit da, das Ende dazu als Länge — alles zugleich, und jeder Wert lässt sich
antippen und eintippen (`core.zeitangabe`). Die Schritte −1 min · −10 s · −1 s ·
+1 s · +10 s · +1 min stehen in einer Zeile, auch auf schmalen Handys (Zahl groß,
Einheit darunter).

Notizen sind **Rastpunkte** (`hrv_core.ausschnitte.einrasten`): Eine Grenze in
ihrer Nähe springt auf die Notiz. „An Notiz" setzt die Grenze direkt auf eine,
die Schritte justieren nach (ohne Einrasten). Die Pfeile setzen den Anfang an den
Beginn, das Ende an den Schluss der Messung (bzw. des Zuschnitts).
"""

from __future__ import annotations

import contextlib
from collections.abc import Callable, Sequence

import flet as ft
from hrv_core.ausschnitte import einrasten
from hrv_core.ereignisse import Zeitbezug

from trainingsapp.core.laufend import minuten
from trainingsapp.core.zeitangabe import DAUER as SCHREIB_DAUER
from trainingsapp.core.zeitangabe import (
    LAENGE,
    UHR,
    bis_lesen,
    dauer_lesen,
    dauer_text,
    stelle_lesen,
    stelle_text,
)
from trainingsapp.ui.components.kurve import Reihe
from trainingsapp.ui.components.notizen import senkrechte

ANFANG = "anfang"
ENDE = "ende"
#: Der ganze Bereich rückt, die Länge bleibt
DAUER = "dauer"
#: Schritte zum Nachjustieren (s) — eine Zeile (Ben, 1.12.2026)
SCHRITTE = (-60, -10, -1, 1, 10, 60)
#: Schmaler darf ein Bereich nicht werden (s)
MIN_BREITE_S = 5.0
#: Einrasten an Notizen: so viel der sichtbaren Breite, mindestens 1 s
RAST_ANTEIL = 0.03

#: Eine Schreibweise für alle Zeiten (abgeschnitten, nicht gerundet — wie die Achse; N26)
_uhr = minuten
_TITEL = {SCHREIB_DAUER: "Messzeit", UHR: "Uhrzeit", LAENGE: "Länge"}
_BEISPIEL = {SCHREIB_DAUER: "42:30", UHR: "14:35", LAENGE: "30:00"}


def schritt_beschriftung(sekunden: int) -> tuple[str, str]:
    """Zahl und Einheit eines Schrittknopfs — die Zahl groß, die Einheit darunter.

    >>> [schritt_beschriftung(s) for s in (-60, -10, 1)]
    [('−1', 'min'), ('−10', 's'), ('+1', 's')]
    """
    betrag = abs(sekunden)
    zahl, einheit = (betrag // 60, "min") if betrag % 60 == 0 else (betrag, "s")
    return ("−" if sekunden < 0 else "+") + str(zahl), einheit


def schritt_text(sekunden: int) -> str:
    """„−1 min“, „+10 s“ — der Name eines Schrittknopfs (``data``, Tooltip).

    >>> [schritt_text(s) for s in SCHRITTE]
    ['−1 min', '−10 s', '−1 s', '+1 s', '+10 s', '+1 min']
    """
    zahl, einheit = schritt_beschriftung(sekunden)
    return f"{zahl} {einheit}"


def schatten(x_von: float, x_bis: float, farbe: str) -> Reihe:
    """Fläche über die ganze Höhe zwischen ``x_von`` und ``x_bis`` — was nicht zählt."""
    return Reihe(
        [(x_von, 1e9), (x_bis, 1e9)],
        farbe=ft.Colors.TRANSPARENT,
        breite=0,
        skala=False,
        marke=True,
        flaeche=farbe,
    )


def band(x_von: float, x_bis: float, farbe: str, breite: float = 5) -> Reihe:
    """Farbiger Balken oben in der Kurve — wo ein Abschnitt liegt."""
    return Reihe(
        [(x_von, 1e9), (x_bis, 1e9)], farbe=farbe, breite=breite, skala=False, marke=True, band=True
    )


class BereichEditor:
    """Anfang und Ende eines Bereichs auf der Kurvenachse.

    Args:
        von, bis: Ausgangsbereich.
        anfang, ende: Grenzen der Messung (bzw. des Zuschnitts).
        notizen: (Zeit, Text) der Notizen — Rastpunkte und Ziele für „An Notiz".
        geaendert: Kurve und Felder neu zeichnen.
        zeigen: die Kurve auf eine Zeit rücken (beim Umschalten Anfang ↔ Ende).
        breite: sichtbare Breite (s) — bestimmt, wie weit das Einrasten greift.
        farbe: Farbe der Grenzen.
        schattieren: außerhalb grau (Zuschneiden) statt eines Balkens (Abschnitt).
        nur_anfang: Das Ende steht fest (ein Abschnitt, der live noch läuft) — nur der
            Anfang lässt sich wählen und verschieben.
        zeitbezug: Messzeit und Uhrzeit wie beim Eintippen (`core.zeitangabe`); ohne ihn
            nur die Stelle auf der Achse.
        live: Die Messzeit zählt seit dem Aufnahmestart (`stelle_text`).
        fest_anfang, fest_ende: Diese Grenze hat keine Notiz (gerechnet) — sie bleibt.
    """

    def __init__(
        self,
        *,
        von: float,
        bis: float,
        anfang: float,
        ende: float,
        notizen: Callable[[], Sequence[tuple[float, str]]],
        geaendert: Callable[[], None],
        zeigen: Callable[[float], None],
        breite: Callable[[], float],
        farbe: str = ft.Colors.PRIMARY,
        schattieren: bool = False,
        nur_anfang: bool = False,
        zeitbezug: Zeitbezug | None = None,
        live: bool = False,
        fest_anfang: bool = False,
        fest_ende: bool = False,
    ) -> None:
        self.nur_anfang = nur_anfang
        self.fest_anfang = fest_anfang
        self.fest_ende = fest_ende or nur_anfang
        self.anfang, self.ende = anfang, max(ende, anfang + MIN_BREITE_S)
        self.von = min(max(von, self.anfang), self.ende - MIN_BREITE_S)
        self.bis = max(min(bis, self.ende), self.von + MIN_BREITE_S)
        self.aktiv = ENDE if fest_anfang and not self.fest_ende else ANFANG
        self.farbe = farbe
        self.schattieren = schattieren
        self.zb = zeitbezug
        self.live = live
        #: An welcher Notiz die aktive Grenze zuletzt eingerastet ist
        self.rast = ""
        #: Was sich nicht lesen ließ (unter den Feldern)
        self.fehler = ""
        #: Welches Feld gerade getippt wird: (Grenze, Schreibweise)
        self.tippt: tuple[str, str] | None = None
        self._notizen = notizen
        self._geaendert = geaendert
        self._zeigen = zeigen
        self._breite = breite
        self._zeilen = {
            ANFANG: ft.Container(on_click=lambda: self.waehlen(ANFANG)),
            ENDE: ft.Container(on_click=lambda: self.waehlen(ENDE)),
            DAUER: ft.Container(on_click=lambda: self.waehlen(DAUER)),
        }
        self._felder: dict[tuple[str, str], ft.Container] = {}
        self._rast_text = ft.Text(size=11, opacity=0.7)
        self._dauer_text = ft.Text(size=13, weight=ft.FontWeight.W_600)
        self._dauer_hinweis = ft.Text(
            size=11, opacity=0.7, expand=True, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS
        )
        self.control = self._aufbauen()
        self._zeichnen()

    # -- Bedienung ---------------------------------------------------------------

    @property
    def grenze(self) -> float:
        return self.bis if self.aktiv == ENDE else self.von

    def waehlbar(self, welche: str) -> bool:
        """Lässt sich diese Grenze bewegen? „Dauer“ braucht beide."""
        if welche == ANFANG:
            return not self.fest_anfang
        if welche == ENDE:
            return not self.fest_ende
        return not (self.fest_anfang or self.fest_ende)

    def waehlen(self, welche: str) -> None:
        """Welche Grenze Tippen, Ziehen und Schritte bewegen — mit „Dauer“ der ganze
        Bereich. Die Kurve rückt zu ihr."""
        if not self.waehlbar(welche):
            return
        self.aktiv = welche
        self.rast = ""
        self._zeigen(self.grenze)
        self._aendern()

    def tippen(self, x: float) -> None:
        self._setzen(x)
        self._aendern()

    def ziehen(self, x: float) -> bool:
        """Der Finger zieht in der Kurve: die aktive Grenze folgt (verbraucht die Geste).

        Zeichnet die Kurve nicht selbst neu — das tut `zeitfenster.wischbar`
        gedrosselt und am Ende der Geste.
        """
        self._setzen(x)
        self._zeichnen()
        with contextlib.suppress(Exception):
            self.control.update()
        return True

    def schieben(self, delta_s: float) -> None:
        self._setzen(self.grenze + delta_s, rasten=False)
        self._aendern()

    def an_notiz(self, x: float, text: str) -> None:
        self._setzen(x, rasten=False)
        self.rast = text
        self._aendern()

    def an_rand(self, welche: str) -> None:
        """Anfang an den Beginn bzw. Ende an den Schluss — wählt die Grenze, die Kurve rückt mit."""
        if not self.waehlbar(welche):
            return
        self.aktiv = welche
        self._setzen(self.anfang if welche == ANFANG else self.ende, rasten=False)
        self._zeigen(self.grenze)
        self._aendern()

    def setzen(self, von: float | None = None, bis: float | None = None) -> None:
        """Getippte Werte übernehmen (ohne Einrasten) — was fest ist, bleibt."""
        if von is not None and not self.fest_anfang:
            self.von = min(max(von, self.anfang), self.ende - MIN_BREITE_S)
            if self.bis < self.von + MIN_BREITE_S:
                self.bis = min(self.von + MIN_BREITE_S, self.ende)
        if bis is not None and not self.fest_ende:
            self.bis = max(min(bis, self.ende), self.von + MIN_BREITE_S)
        self.rast = ""
        self._aendern()

    def _setzen(self, x: float, *, rasten: bool = True) -> None:
        x = min(max(x, self.anfang), self.ende)
        self.rast = ""
        if rasten:
            notizen = list(self._notizen())
            toleranz = max(1.0, RAST_ANTEIL * self._breite())
            neu = einrasten(x, [n for n, _ in notizen], toleranz)
            if neu != x or any(n == x for n, _ in notizen):
                self.rast = next((t for n, t in notizen if n == neu), "")
            x = neu
        if self.aktiv == ANFANG:
            self.von = min(x, self.bis - MIN_BREITE_S)
        elif self.aktiv == ENDE:
            self.bis = max(x, self.von + MIN_BREITE_S)
        else:  # Dauer: der Anfang an die Stelle, die Länge bleibt
            laenge = self.bis - self.von
            von = min(max(x, self.anfang), self.ende - laenge)
            self.von, self.bis = von, von + laenge

    def _aendern(self) -> None:
        self._zeichnen()
        with contextlib.suppress(Exception):
            self.control.update()
        self._geaendert()

    # -- Kurve -------------------------------------------------------------------

    def reihen(self, x_von: float, x_bis: float) -> list[Reihe]:
        """Was der Editor in die Rohkurve zeichnet: Grenzen und Schatten bzw. Balken."""
        out: list[Reihe] = []
        grau = ft.Colors.with_opacity(0.22, ft.Colors.ON_SURFACE)
        if self.schattieren:
            if self.von > x_von:
                out.append(schatten(x_von, min(self.von, x_bis), grau))
            if self.bis < x_bis:
                out.append(schatten(max(self.bis, x_von), x_bis, grau))
        elif self.bis > x_von and self.von < x_bis:
            out.append(band(max(self.von, x_von), min(self.bis, x_bis), self.farbe, 7))
        for x, aktiv in (
            (self.von, self.aktiv in (ANFANG, DAUER)),
            (self.bis, self.aktiv in (ENDE, DAUER)),
        ):
            if x_von <= x <= x_bis:
                dicke = 3.0 if aktiv else 1.5
                out.append(senkrechte([x], self.farbe, dicke, gestrichelt=not aktiv))
        return out

    # -- Schreibweisen -------------------------------------------------------------

    def _mit_uhr(self) -> bool:
        return self.zb is not None and self.zb.start_utc is not None

    def wert_text(self, welche: str, schreibweise: str) -> str:
        """Ein Wert, wie er im Feld steht — und wie man ihn eintippt."""
        if welche == ENDE and self.nur_anfang and schreibweise != LAENGE:
            return "läuft"
        if schreibweise == LAENGE:
            laenge = self.bis - self.von
            return dauer_text(laenge) if self.zb is not None else _uhr(laenge)
        x = self.von if welche == ANFANG else self.bis
        if self.zb is None:
            return _uhr(x)
        return stelle_text(self.zb, x, live=self.live, modus=schreibweise)

    def wert_lesen(self, welche: str, schreibweise: str, text: str) -> float | None:
        """Umkehrung von `wert_text`: die Stelle auf der Achse — ``None``, wenn unlesbar."""
        if schreibweise == LAENGE:
            if self.zb is not None:
                return bis_lesen(self.zb, text, self.von, live=self.live, modus=LAENGE)
            laenge = dauer_lesen(text)
            return None if laenge is None else self.von + laenge
        if self.zb is None:
            return dauer_lesen(text)
        return stelle_lesen(self.zb, text, live=self.live, modus=schreibweise)

    def tippen_beginnen(self, welche: str, schreibweise: str) -> None:
        """Ein Feld antippen: es wird ein Eingabefeld (und seine Grenze die gewählte)."""
        if not self.waehlbar(welche):
            return
        self.aktiv = welche
        self.tippt = (welche, schreibweise)
        self.fehler = ""
        self._zeichnen()
        with contextlib.suppress(Exception):
            self.control.update()

    def getippt(self, text: str) -> bool:
        """Den getippten Wert übernehmen — ``False``, wenn er sich nicht lesen ließ."""
        if self.tippt is None:
            return True
        welche, schreibweise = self.tippt
        x = self.wert_lesen(welche, schreibweise, text)
        self.tippt = None
        if x is None:
            self.fehler = (
                f"„{text.strip()}“ lässt sich nicht lesen — z. B. {_BEISPIEL[schreibweise]}"
            )
            self._aendern()
            return False
        if welche == ENDE and x <= self.von:
            self.fehler = "Das Ende liegt vor dem Anfang."
        elif x < self.anfang - 0.5 or x > self.ende + 0.5:
            self.fehler = "Das liegt außerhalb der Messung."
        if self.fehler:
            self._aendern()
            return False
        if welche == ANFANG and x >= self.bis - MIN_BREITE_S and not self.fest_ende:
            # Ein Anfang hinter dem bisherigen Ende (Nachtragen): das Ende rückt mit, die
            # Länge bleibt — erst Anfang, dann Ende tippen geht so in jeder Reihenfolge
            laenge = self.bis - self.von
            self.bis = min(x + laenge, self.ende)
            self.setzen(von=x)
        elif welche == ANFANG:
            self.setzen(von=x)
        else:
            self.setzen(bis=x)
        self._zeigen(self.grenze)
        return True

    # -- Felder ------------------------------------------------------------------

    def _feld(self, welche: str, schreibweise: str) -> ft.Container:
        knopf = ft.Container(
            expand=True,
            border_radius=8,
            padding=ft.Padding.symmetric(horizontal=6, vertical=3),
            on_click=lambda: self.tippen_beginnen(welche, schreibweise),
            data=f"{welche}:{schreibweise}",
            tooltip=f"{_TITEL[schreibweise]} eintippen",
        )
        self._felder[(welche, schreibweise)] = knopf
        return knopf

    def _feld_zeichnen(self, welche: str, schreibweise: str, knopf: ft.Container) -> None:
        titel = _TITEL[schreibweise]
        fest = not self.waehlbar(welche)
        knopf.border = ft.Border.all(1, ft.Colors.with_opacity(0.45, ft.Colors.OUTLINE))
        knopf.bgcolor = ft.Colors.SURFACE
        if self.tippt == (welche, schreibweise):
            knopf.content = ft.TextField(
                label=titel,
                value=self.wert_text(welche, schreibweise),
                dense=True,
                autofocus=True,
                text_size=15,
                keyboard_type=ft.KeyboardType.TEXT,
                content_padding=ft.Padding.symmetric(horizontal=4, vertical=4),
                on_submit=lambda e: self.getippt(str(e.control.value or "")),
                on_blur=lambda e: self.getippt(str(e.control.value or "")),
            )
            return
        knopf.content = ft.Column(
            spacing=0,
            tight=True,
            controls=[
                ft.Text(titel, size=10, opacity=0.7),
                ft.Text(
                    self.wert_text(welche, schreibweise),
                    size=15,
                    weight=ft.FontWeight.W_600,
                    opacity=0.55 if fest else 1.0,
                    max_lines=1,
                    no_wrap=True,
                ),
            ],
        )

    def _zeile_zeichnen(self, welche: str) -> None:
        zeile = self._zeilen[welche]
        an = welche == self.aktiv
        zeile.bgcolor = ft.Colors.with_opacity(0.14, self.farbe) if an else None
        zeile.border = ft.Border.all(2 if an else 1, self.farbe if an else ft.Colors.OUTLINE)
        zeile.border_radius = 10
        zeile.padding = ft.Padding.only(left=6, right=4, top=2, bottom=5)

    def _zeichnen(self) -> None:
        for welche in (ANFANG, ENDE, DAUER):
            self._zeile_zeichnen(welche)
        for (welche, schreibweise), knopf in self._felder.items():
            self._feld_zeichnen(welche, schreibweise, knopf)
        self._dauer_text.value = f"Dauer {self.wert_text(ENDE, LAENGE)}"
        self._dauer_hinweis.value = (
            "rückt als Ganzes" if self.aktiv == DAUER else "alles verschieben"
        )
        self._zeilen[DAUER].disabled = not self.waehlbar(DAUER)
        teile = [f"rastet an „{self.rast}“"] if self.rast else []
        if self.fehler:
            teile.append(self.fehler)
        self._rast_text.value = " · ".join(teile)
        self._rast_text.visible = bool(teile)
        self._rast_text.color = ft.Colors.ERROR if self.fehler else None

    def _schieber(self, delta_s: float) -> Callable[[], None]:
        return lambda: self.schieben(delta_s)

    def _an_notiz(self, x: float, text: str) -> Callable[[], None]:
        return lambda: self.an_notiz(x, text)

    def _pfeil(self, welche: str) -> ft.Control:
        return ft.IconButton(
            ft.Icons.FIRST_PAGE if welche == ANFANG else ft.Icons.LAST_PAGE,
            icon_size=20,
            visual_density=ft.VisualDensity.COMPACT,
            tooltip="Anfang an den Beginn der Messung"
            if welche == ANFANG
            else "Ende an den Schluss der Messung",
            on_click=lambda: self.an_rand(welche),
            visible=self.waehlbar(welche),
        )

    def _kopfzeile(self, welche: str, text: str) -> ft.Control:
        return ft.Row(
            spacing=4,
            height=30,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Text(text, size=12, weight=ft.FontWeight.W_600, expand=True),
                self._pfeil(welche),
            ],
        )

    def _schritt_knopf(self, sekunden: int) -> ft.Control:
        zahl, einheit = schritt_beschriftung(sekunden)
        return ft.Container(
            expand=True,
            height=44,
            border_radius=10,
            border=ft.Border.all(1, ft.Colors.OUTLINE),
            alignment=ft.Alignment.CENTER,
            tooltip=schritt_text(sekunden),
            data=schritt_text(sekunden),
            on_click=self._schieber(float(sekunden)),
            content=ft.Column(
                spacing=0,
                tight=True,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                alignment=ft.MainAxisAlignment.CENTER,
                controls=[
                    ft.Text(zahl, size=15, weight=ft.FontWeight.W_600, color=ft.Colors.PRIMARY),
                    ft.Text(einheit, size=10, color=ft.Colors.PRIMARY),
                ],
            ),
        )

    def _aufbauen(self) -> ft.Control:
        notizen = sorted(self._notizen())
        schreibweisen = [SCHREIB_DAUER, *([UHR] if self._mit_uhr() else [])]
        # „Anfang“ und „Ende“ stehen über ihren Feldern, nicht davor — so passen drei
        # Zeitfelder auch auf ein schmales Handy nebeneinander (Skizze B6)
        self._zeilen[ANFANG].content = ft.Column(
            spacing=2,
            tight=True,
            controls=[
                self._kopfzeile(ANFANG, "Anfang"),
                ft.Row(
                    spacing=5,
                    controls=[
                        *(self._feld(ANFANG, s) for s in schreibweisen),
                        ft.Container(expand=True),  # gleich breit wie die Felder des Endes
                    ],
                ),
            ],
        )
        self._zeilen[ENDE].content = ft.Column(
            spacing=2,
            tight=True,
            controls=[
                self._kopfzeile(ENDE, "Ende"),
                ft.Row(
                    spacing=5,
                    controls=[
                        *(self._feld(ENDE, s) for s in schreibweisen),
                        self._feld(ENDE, LAENGE),
                    ],
                ),
            ],
        )
        self._zeilen[DAUER].content = ft.Row(
            spacing=8,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[ft.Icon(ft.Icons.SWAP_HORIZ, size=16), self._dauer_text, self._dauer_hinweis],
        )
        menue: list[ft.Control] = []
        if notizen:
            menue.append(
                ft.PopupMenuButton(
                    icon=ft.Icons.PUSH_PIN_OUTLINED,
                    tooltip="Grenze auf eine Notiz setzen",
                    items=[
                        ft.PopupMenuItem(
                            content=f"{_uhr(x)}  {text[:40]}", on_click=self._an_notiz(x, text)
                        )
                        for x, text in notizen
                    ],
                )
            )
        return ft.Column(
            spacing=6,
            tight=True,
            controls=[
                self._zeilen[ANFANG],
                self._zeilen[ENDE],
                ft.Row(spacing=3, controls=[self._schritt_knopf(s) for s in SCHRITTE]),
                ft.Row(
                    spacing=4,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[ft.Container(expand=True, content=self._zeilen[DAUER]), *menue],
                ),
                self._rast_text,
            ],
        )


__all__ = [
    "ANFANG",
    "DAUER",
    "ENDE",
    "MIN_BREITE_S",
    "SCHRITTE",
    "BereichEditor",
    "band",
    "schatten",
    "schritt_beschriftung",
    "schritt_text",
]
