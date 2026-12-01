"""Der Editor für Abschnitte einer Messung — **einer** für live und Aufzeichnung, für jeden
Abschnitt (Ben, 1.12.2026, P237: „Gleiche die Live-Messung an den nachträglichen Edit bei
Messungen, halte das einheitlich aber bau den Abschnitts-Editor gleich insgesamt um“).

Rund um den `components.bereich.BereichEditor` (Anfang als Messzeit und Uhrzeit, Ende dazu als
Länge, Anfang · Ende · Dauer, Schritte in einer Zeile): der **Name** — die gemerkten Namen
öffnen sich aus dem Feld als Blatt (`components.namenwahl`) —, **Kopf · Endteil**, Löschen,
Abbrechen, Speichern. Das Blatt „Abschnitt“ mit zwei Zeiten ist darin aufgegangen (P237 (a)):
„+“ öffnet denselben Editor für einen neuen Abschnitt.

Was gespeichert wird, entscheidet der Aufrufer: Die Abschnitte ergeben sich aus den Notizen
(`core.ablauf_abschnitte`) — der Editor gibt Name, Grenzen und Ränder zurück.
"""

from __future__ import annotations

import contextlib
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

import flet as ft
from hrv_core.ereignisse import Zeitbezug

from trainingsapp.core.laufend import minuten
from trainingsapp.ui.components.abschnitte import rand_zeile
from trainingsapp.ui.components.bereich import BereichEditor
from trainingsapp.ui.components.blatt import blatt_spalte
from trainingsapp.ui.components.dialoge import Nachher, schliessen
from trainingsapp.ui.components.namenwahl import Namenwahl

_uhr = minuten


@dataclass
class Ergebnis:
    """Was der Editor beim Speichern zurückgibt. ``bis=None``: Der Abschnitt läuft noch."""

    name: str
    von: float
    bis: float | None
    kopf_s: float
    endteil_s: float


class MessAbschnittEditor:
    """Name, Zeiten, Kopf · Endteil und Knöpfe eines Abschnitts.

    Args:
        page: für die Blätter (Namen, Kopf · Endteil).
        name: der Name beim Öffnen; ``umbenennbar=False``: steht fest (km, Leistung).
        von, bis, anfang, ende, notizen, geaendert, zeigen, breite, farbe, nur_anfang,
        zeitbezug, live, fest_anfang, fest_ende: wie `BereichEditor`.
        kopf_s, endteil_s: die Ränder beim Öffnen.
        neu: ein neuer Abschnitt („+“) — Überschrift.
        herkunft: woher er kommt („Übung“, „Timer“) — im Kopf.
        namen: baut die `Namenwahl` mit den gemerkten Namen — ohne: nur das Feld.
        sichern: bekommt das `Ergebnis`.
        loeschen: ohne: kein „Löschen“.
        schliessen_: Abbrechen und ✕.
        hinweis: die Zeile über den Knöpfen (sonst die Bedienung in einem Satz).
    """

    def __init__(
        self,
        page: Any,
        *,
        name: str,
        von: float,
        bis: float,
        anfang: float,
        ende: float,
        notizen: Callable[[], Sequence[tuple[float, str]]],
        geaendert: Callable[[], None],
        zeigen: Callable[[float], None],
        breite: Callable[[], float],
        sichern: Callable[[Ergebnis], None],
        schliessen_: Callable[[], None],
        loeschen: Callable[[], None] | None = None,
        farbe: str = ft.Colors.PRIMARY,
        nur_anfang: bool = False,
        zeitbezug: Zeitbezug | None = None,
        live: bool = False,
        fest_anfang: bool = False,
        fest_ende: bool = False,
        kopf_s: float = 0.0,
        endteil_s: float = 0.0,
        neu: bool = False,
        umbenennbar: bool = True,
        herkunft: str = "",
        namen: Callable[[str], Namenwahl] | None = None,
        hinweis: str = "",
    ) -> None:
        self.page = page
        self._sichern = sichern
        self._namen = namen
        self.neu = neu
        self.raender = (kopf_s, endteil_s)
        self.editor = BereichEditor(
            von=von,
            bis=bis,
            anfang=anfang,
            ende=ende,
            notizen=notizen,
            geaendert=geaendert,
            zeigen=zeigen,
            breite=breite,
            farbe=farbe,
            nur_anfang=nur_anfang,
            zeitbezug=zeitbezug,
            live=live,
            fest_anfang=fest_anfang,
            fest_ende=fest_ende,
        )
        self._anfang = anfang
        self.name_feld = ft.TextField(
            label="Name" if umbenennbar else "Name (heißt nach seinen Notizen)",
            value=name,
            dense=True,
            expand=True,
            disabled=not umbenennbar,
            capitalization=ft.TextCapitalization.SENTENCES,
            data="abschnitt_name",
        )
        namen_knopf = ft.IconButton(
            ft.Icons.BOOKMARKS_OUTLINED,
            tooltip="Gemerkte Namen",
            visible=namen is not None and umbenennbar,
            on_click=lambda _e=None: self.namen_oeffnen(),
        )
        self._rand_box = ft.Container(
            visible=any(self.raender),
            content=rand_zeile(
                page,
                kopf=lambda: self.raender[0],
                endteil=lambda: self.raender[1],
                kopf_setzen=self._kopf_setzen,
                endteil_setzen=self._endteil_setzen,
                bereich_text=self._rechen_text,
            ),
        )
        knoepfe: list[ft.Control] = [
            ft.TextButton(
                "Kopf · Endteil",
                icon=ft.Icons.SWAP_HORIZ,
                tooltip="Rechenbereich über die Grenzen hinaus (+) oder innerhalb (−)",
                on_click=lambda _e=None: self._rand_umschalten(),
            ),
        ]
        if loeschen is not None:
            knoepfe.append(
                ft.TextButton(
                    "Löschen", icon=ft.Icons.DELETE_OUTLINE, on_click=lambda _e=None: loeschen()
                )
            )
        knoepfe += [
            ft.TextButton("Abbrechen", on_click=lambda _e=None: schliessen_()),
            ft.FilledButton(
                "Speichern",
                icon=ft.Icons.CHECK,
                data="abschnitt_speichern",
                on_click=lambda _e=None: self.speichern(),
            ),
        ]
        titel = "NEUER ABSCHNITT" if neu else "ABSCHNITT"
        kopf = ft.Row(
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Text(
                    titel + (f" · {herkunft.upper()}" if herkunft else ""),
                    size=11,
                    weight=ft.FontWeight.BOLD,
                    opacity=0.7,
                    expand=True,
                ),
                ft.IconButton(
                    ft.Icons.CLOSE,
                    icon_size=18,
                    tooltip="Schließen",
                    on_click=lambda _e=None: schliessen_(),
                ),
            ],
        )
        erklaerung = hinweis or (
            "Anfang, Ende oder Dauer wählen, dann in die Kurve tippen oder ziehen — oder einen "
            "Wert antippen und eintippen. Die Notizen an seinen Grenzen rücken mit."
        )
        self.control = ft.Container(
            border_radius=10,
            padding=ft.Padding.only(left=8, right=4, top=4, bottom=8),
            border=ft.Border.all(1, ft.Colors.with_opacity(0.4, farbe)),
            content=ft.Column(
                spacing=8,
                tight=True,
                controls=[
                    kopf,
                    ft.Row(
                        spacing=2,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[self.name_feld, namen_knopf],
                    ),
                    self.editor.control,
                    self._rand_box,
                    ft.Text(erklaerung, size=12, opacity=0.65),
                    ft.Row(
                        spacing=4, wrap=True, alignment=ft.MainAxisAlignment.END, controls=knoepfe
                    ),
                ],
            ),
        )

    # -- Kopf · Endteil ------------------------------------------------------------------

    def _rechen_text(self) -> str:
        kopf, endteil = self.raender
        e = self.editor
        von, bis = max(e.von - kopf, self._anfang), e.bis + endteil
        return f"{_uhr(von)}–{_uhr(bis)} · {_uhr(bis - von)}"

    def _kopf_setzen(self, s: float) -> None:
        self.raender = (s, self.raender[1])

    def _endteil_setzen(self, s: float) -> None:
        self.raender = (self.raender[0], s)

    def _rand_umschalten(self) -> None:
        self._rand_box.visible = not self._rand_box.visible
        with contextlib.suppress(Exception):
            self._rand_box.update()

    # -- Name ----------------------------------------------------------------------------

    @property
    def name(self) -> str:
        return str(self.name_feld.value or "").strip()

    def namen_oeffnen(self) -> None:
        """Die gemerkten Namen als Blatt — „Übernehmen“ schreibt den Namen ins Feld."""
        if self._namen is None:
            return
        wahl = self._namen(self.name)
        nachher = Nachher()
        blatt: ft.BottomSheet

        def nehmen() -> None:
            text = wahl.text
            if text:
                self.name_feld.value = text
                with contextlib.suppress(Exception):
                    self.name_feld.update()
            schliessen(blatt)

        blatt = ft.BottomSheet(
            show_drag_handle=True,
            scrollable=True,
            on_dismiss=nachher.bei_schliessen,
            content=blatt_spalte(
                [ft.Text("Name", size=18, weight=ft.FontWeight.W_600), wahl.control],
                [
                    ft.Row(
                        alignment=ft.MainAxisAlignment.END,
                        controls=[
                            ft.TextButton("Abbrechen", on_click=lambda _e=None: schliessen(blatt)),
                            ft.FilledButton("Übernehmen", on_click=lambda _e=None: nehmen()),
                        ],
                    )
                ],
            ),
        )
        self.page.show_dialog(blatt)

    # -- Speichern -----------------------------------------------------------------------

    def speichern(self) -> None:
        e = self.editor
        if e.tippt is not None:
            return  # erst das getippte Feld übernehmen (↵ oder daneben tippen)
        kopf, endteil = self.raender
        self._sichern(Ergebnis(self.name, e.von, None if e.nur_anfang else e.bis, kopf, endteil))


__all__ = ["Ergebnis", "MessAbschnittEditor"]
