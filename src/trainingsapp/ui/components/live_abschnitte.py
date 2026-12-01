"""Das Abschnittsfeld der Live-Karte und des Live-Vollbilds (Ben, 27./28.10.2026).

Ein Objekt für beide Orte: „Abschnitt: Start“ / „‹Name› · Ende“, die Chip-Zeile (Ganze
Messung · je Abschnitt — ein Chip rückt das Fenster auf den Abschnitt), die Liste mit dem
laufenden Abschnitt, der im Sekundentakt mitzählt. Hochkant steht es als Klappfeld unter der
Hauptkurve (`views/messung.py`), quer als Seitenleiste neben der Kurve
(`views/live_vollbild.py`, `views/hf_vollbild.py`). Vertrag: `docs/plan_abschnitte.md`.

**Jeder Abschnitt lässt sich live bearbeiten wie in der Aufzeichnung** (Ben, 1.12.2026, P237,
§9): Stift und ✕ an jeder Zeile — auch an denen eines Ablaufs (Übung, Timer, km). Der Stift
hält die Kurve an, zeigt den Abschnitt ganz und öffnet **denselben Editor wie in der
Aufzeichnung** (`components.messabschnitt_editor`): Anfang als Messzeit und Uhrzeit, Ende
dazu als Länge, Anfang · Ende · Dauer, in die Kurve tippen oder ziehen, Notizen rasten ein;
Name, Kopf · Endteil, Löschen. Läuft der Abschnitt noch, steht sein Ende auf „läuft“. „+“
öffnet denselben Editor für einen neuen (Vorgabe: die letzten fünf Minuten). Gespeichert wird
in den Notizen (`Messlauf.stueck_aendern`, `abschnitt_setzen`) — die Abschnitte ergeben sich
aus ihnen. Die Ansicht fragt `reihen` (Grenzen in der Kurve), `tippen` und `greifen` (Gesten).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import flet as ft

from trainingsapp.core import abschnitte as eigene_abschnitte
from trainingsapp.core.laufend import minuten
from trainingsapp.ui.components.abschnitte import Abschnittsfeld, abschnitt_chip, name_dialog
from trainingsapp.ui.components.bereich import BereichEditor
from trainingsapp.ui.components.dialoge import loeschen_rueckfrage, meldung
from trainingsapp.ui.components.kurve import Reihe
from trainingsapp.ui.components.messabschnitt_editor import Ergebnis, MessAbschnittEditor
from trainingsapp.ui.components.namenwahl import name_merken, namenwahl

#: So weit vor jetzt beginnt der Vorschlag für einen nachgetragenen Abschnitt (s)
NACHTRAG_VORGABE_S = 300.0

_uhr = minuten

#: Woher ein Abschnitt eines Ablaufs kommt — im Kopf des Editors
HERKUNFT = {
    "timer": "Uhr",
    "uebung": "Übung",
    "einheit": "Einheit",
    "workout": "Workout",
    "km": "Strecke",
    "kette": "aus Notizen",
}


class LiveAbschnitte:
    """Start/Ende, Chips und Liste der Abschnitte einer laufenden Messung.

    Args:
        fenster: das Zeitfenster der Kurve (`components.zeitfenster.Fenster`).
        anfang: der linke Rand des Puffers (s auf der Live-Achse).
        breite_gesetzt: bekommt die neue Fensterbreite, wenn ein Chip sie setzt
            (die Breitenknöpfe des Aufrufers folgen).
        notizen_auffrischen: das Notizfeld nach Start/Ende neu füllen.
        danach: die Ansicht neu zeichnen (``aktualisieren(erzwingen=True)``).
        offen: Klappzustand — ``None``: aus ``state.abschnitte_offen`` (Live-Karte);
            ``True``: immer offen (Seitenleiste im Vollbild).
    """

    def __init__(
        self,
        page: Any,
        state: Any,
        lauf: Any,
        *,
        fenster: Any,
        anfang: Callable[[], float],
        breite_gesetzt: Callable[[float], None],
        notizen_auffrischen: Callable[[], None],
        danach: Callable[[], None],
        offen: bool | None = None,
    ) -> None:
        self.page, self.state, self.lauf = page, state, lauf
        self.fenster, self.anfang = fenster, anfang
        self.breite_gesetzt = breite_gesetzt
        self.notizen_auffrischen, self.danach = notizen_auffrischen, danach
        self.stand: dict[str, Any] = {"schluessel": None, "gebunden": None}
        #: Die Zeitzeile des laufenden Abschnitts — sie zählt im Sekundentakt mit
        self.laufzeit: dict[str, ft.Text] = {}
        self.start_knopf = ft.TextButton("Abschnitt: Start", icon=ft.Icons.PLAY_ARROW)
        self.start_knopf.on_click = lambda _=None: self.knopf()
        self.marker_knopf = ft.IconButton(
            ft.Icons.FLAG_OUTLINED,
            tooltip="Marker setzen — teilt den laufenden Abschnitt",
            visible=False,
            on_click=lambda _=None: self.marker(),
        )
        self.nachtrag_knopf = ft.IconButton(
            ft.Icons.ADD,
            tooltip="Abschnitt nachtragen",
            on_click=lambda _=None: self.nachtragen(),
        )
        self.feld = Abschnittsfeld(
            offen=state.abschnitte_offen if offen is None else offen,
            offen_merken=(lambda o: setattr(state, "abschnitte_offen", o))
            if offen is None
            else (lambda _o: None),
            knoepfe=[self.start_knopf, self.marker_knopf, self.nachtrag_knopf],
            zeilen=lambda: state.hrv_einstellungen().notizen_zeilen,
        )
        #: Der offene Editor in der Kurve (P193) — ``None``: keiner
        self.editor: BereichEditor | None = None
        self.rahmen: MessAbschnittEditor | None = None
        self._editor_stand: dict[str, Any] = {}
        self.editor_box = ft.Container(visible=False, data="abschnitt_editor")
        self._control = ft.Column(
            spacing=6, tight=True, controls=[self.feld.control, self.editor_box]
        )

    @property
    def control(self) -> ft.Control:
        """Feld und Editor — der Editor steht direkt unter der Liste."""
        return self._control

    @property
    def gebunden(self) -> str | None:
        """Die Kennung des Abschnitts, auf den das Fenster gerückt ist — ``None``: ganze."""
        return self.stand["gebunden"]

    def _zeichnen_und_melden(self) -> None:
        self.neu(erzwingen=True)
        self.notizen_auffrischen()
        self.danach()

    def starten(self, name: str) -> None:
        self.lauf.abschnitt_starten(name)
        name_merken(self.state, name)
        self._zeichnen_und_melden()

    def marker(self) -> None:
        """„‹Name›: Marker“ bei jetzt — der laufende Abschnitt wird hier geteilt."""
        if self.lauf.abschnitt_marker():
            self._zeichnen_und_melden()

    def knopf(self) -> None:
        """„Abschnitt: Start“ fragt den Namen; „‹Name› · Ende“ beendet ihn."""
        lauf, state, page = self.lauf, self.state, self.page
        if lauf.aufnahme is None:
            page.show_dialog(ft.SnackBar(ft.Text("Erst die Aufnahme starten.")))
            return
        if lauf.offener_abschnitt() is not None:
            lauf.abschnitt_beenden()
            self._zeichnen_und_melden()
            return
        vorgabe = f"Abschnitt {len(lauf.abschnitte()) + 1}"
        page.show_dialog(
            name_dialog(
                page,
                wahl=namenwahl(state, wert=vorgabe),
                vorgabe=vorgabe,
                starten=self.starten,
            )
        )

    # -- In der Kurve bearbeiten (P193) ------------------------------------------------

    def _notiz_punkte(self) -> list[tuple[float, str]]:
        """Rastpunkte des Editors: die Notizen der Aufnahme auf der Live-Achse."""
        zb = self.lauf.notiz_zeitbezug()
        if zb is None:
            return []
        aus: list[tuple[float, str]] = []
        for e in self.lauf.ereignisse():
            x = zb.x(e)
            if x is not None:
                aus.append((float(x), str(e.get("text") or "")))
        return aus

    def _zeigen(self, x: float) -> None:
        """Die Kurve auf eine Zeit rücken und dort halten."""
        fenster, jetzt = self.fenster, self.lauf.jetzt_s()
        fenster.ende_s = min(x + fenster.breite_s / 2, jetzt - 1.0)
        self.danach()

    def _stueck(self, kennung: str) -> Any | None:
        return next((st for st in self.lauf.stuecke() if st.abschnitt.id == kennung), None)

    def bearbeiten(self, a: Any | None, laeuft: bool = False) -> None:
        """Der Stift (oder „+“ mit ``a=None``): Kurve anhalten, den Abschnitt ganz zeigen,
        Editor öffnen — für jeden Abschnitt, auch einen eines Ablaufs (P237)."""
        lauf, fenster, state = self.lauf, self.fenster, self.state
        zb = lauf.notiz_zeitbezug()
        if lauf.aufnahme is None or zb is None:
            return
        jetzt = lauf.jetzt_s()
        anfang = float(zb.wand_versatz or 0.0)
        st = self._stueck(a.id) if a is not None else None
        if a is not None and st is None:
            return  # inzwischen weg
        if a is None:
            von, bis = max(anfang, jetzt - NACHTRAG_VORGABE_S), jetzt
        else:
            von, bis = a.von_s, (jetzt if laeuft else a.bis_s)
        # Der ganze Abschnitt mit etwas Rand, angehalten (ein laufender bis kurz vor jetzt)
        fenster.breite_s = max(60.0, (bis - von) * 1.2)
        fenster.ende_s = min(bis + (bis - von) * 0.1, jetzt - 1.0)
        self.breite_gesetzt(fenster.breite_s)
        vorgabe = f"Abschnitt {len(lauf.abschnitte()) + 1}"
        self._editor_stand = {"a": a, "laeuft": laeuft, "stueck": st}
        eigen = st is None or st.eigen
        rahmen = MessAbschnittEditor(
            self.page,
            name=a.name if a is not None else vorgabe,
            von=von,
            bis=bis,
            anfang=anfang,
            ende=jetzt,
            notizen=self._notiz_punkte,
            geaendert=self.danach,
            zeigen=self._zeigen,
            breite=lambda: fenster.breite_s,
            sichern=self._gesichert,
            schliessen_=lambda: self.editor_schliessen(),
            loeschen=(lambda: self._loeschen_fragen(a)) if a is not None else None,
            farbe=a.farbe if a is not None else ft.Colors.PRIMARY,
            nur_anfang=laeuft,
            zeitbezug=zb,
            live=True,
            fest_anfang=st is not None and not st.eigen and st.start is None,
            fest_ende=st is not None and not st.eigen and st.ende is None and not laeuft,
            kopf_s=a.kopf_s if a is not None else 0.0,
            endteil_s=a.endteil_s if a is not None else 0.0,
            neu=a is None,
            umbenennbar=st is None or st.umbenennbar,
            herkunft="" if eigen or st is None else HERKUNFT.get(st.spur, ""),
            namen=lambda wert: namenwahl(state, wert=wert),
            hinweis=(
                "Anfang wählen, dann in die Kurve tippen oder ziehen — das Ende setzt "
                "„‹Name› · Ende“."
                if laeuft
                else ""
            ),
        )
        self.rahmen, self.editor = rahmen, rahmen.editor
        self.editor_box.content = rahmen.control
        self.editor_box.visible = True
        self.neu(erzwingen=True)
        self.danach()

    def _gesichert(self, e: Ergebnis) -> None:
        """Name, Grenzen, Kopf und Endteil in die Notizen — die Abschnitte folgen ihnen."""
        stand = self._editor_stand
        a, st = stand.get("a"), stand.get("stueck")
        lauf = self.lauf
        name = e.name or (a.name if a is not None else "")
        if a is None:
            lauf.abschnitt_setzen(None, name, e.von, e.bis, kopf_s=e.kopf_s, endteil_s=e.endteil_s)
        else:
            lauf.stueck_aendern(
                a.id,
                name=name,
                von_s=e.von,
                bis_s=e.bis,
                kopf_s=e.kopf_s,
                endteil_s=e.endteil_s,
            )
        self.editor_schliessen(zeichnen=False)
        if st is None or st.eigen:  # die Namen eines Ablaufs kommen nicht in die Liste
            name_merken(self.state, name)
        self._zeichnen_und_melden()

    def editor_sichern(self) -> None:
        """„Speichern“ (auch von außen, Tests)."""
        if self.rahmen is not None:
            self.rahmen.speichern()

    def editor_schliessen(self, *, zeichnen: bool = True) -> None:
        """Editor zu — die Kurve bleibt, wo sie steht („Live“ holt die Gegenwart zurück)."""
        self.editor, self.rahmen, self._editor_stand = None, None, {}
        self.editor_box.visible = False
        self.editor_box.content = None
        if zeichnen:
            self.neu(erzwingen=True)
            self.danach()

    def reihen(self, x_von: float, x_bis: float) -> list[Reihe]:
        """Was der offene Editor in die Kurve zeichnet (Grenzen, Balken) — sonst nichts."""
        return self.editor.reihen(x_von, x_bis) if self.editor is not None else []

    def tippen(self, x: float) -> bool:
        """Ein Tipp in die Kurve: Mit offenem Editor setzt er die gewählte Grenze."""
        if self.editor is None:
            return False
        self.editor.tippen(x)
        return True

    def greifen(self, x: float) -> bool:
        """Ein Zug in der Kurve: Mit offenem Editor folgt die gewählte Grenze dem Finger."""
        return self.editor.ziehen(x) if self.editor is not None else False

    def _loeschen_fragen(self, a: Any) -> None:
        """✕ (oder „Löschen“ im Editor): erst fragen, wie in der Aufzeichnung — die
        Rückfrage nennt die Notizen, die mitgehen (Ben, 19.11.2026)."""
        st = self._stueck(a.id)
        if st is None:
            return
        from trainingsapp.core.ablauf_abschnitte import geht_mit

        vorher = self.lauf.ereignisse()
        weg = [f"„{str(vorher[i].get('text') or '').strip()}“" for i in geht_mit(vorher, st)]
        mit = (
            f", mit der Notiz {weg[0]}"
            if len(weg) == 1
            else (f", mit den Notizen {' und '.join(weg)}" if weg else "")
        )
        self.page.show_dialog(
            loeschen_rueckfrage(
                "Abschnitt löschen?",
                f"„{a.name}“ wird gelöscht{mit}. Die Messung selbst bleibt unverändert.",
                lambda: self._loeschen(a),
            )
        )

    def _loeschen(self, a: Any) -> None:
        lauf, name = self.lauf, a.name
        if self.editor is not None:
            self.editor_schliessen(zeichnen=False)
        vorher = lauf.stueck_loeschen(a.id)
        if vorher is None:
            return
        if self.stand["gebunden"] == a.id:
            self.stand["gebunden"] = None
        self._zeichnen_und_melden()

        def zurueck() -> None:
            lauf.ereignisse_setzen(vorher)
            self._zeichnen_und_melden()

        self.page.show_dialog(meldung(f"„{name}“ gelöscht", zurueck))

    def nachtragen(self) -> None:
        """„+“: ein neuer Abschnitt im selben Editor (Vorgabe: die letzten fünf Minuten)."""
        if self.lauf.aufnahme is None:
            self.page.show_dialog(ft.SnackBar(ft.Text("Erst die Aufnahme starten.")))
            return
        self.bearbeiten(None)

    def binden(self, a: Any) -> None:
        """Ein Chip rückt das Fenster auf den Abschnitt (Breite = Dauer, mindestens 1 min);
        „Ganze Messung“ zeigt den ganzen Puffer. Ein laufender folgt der Gegenwart."""
        fenster, jetzt = self.fenster, self.lauf.jetzt_s()
        if a is None:
            fenster.breite_s = max(60.0, jetzt - self.anfang())
            fenster.ende_s = None
            self.stand["gebunden"] = None
        else:
            fenster.breite_s = max(60.0, a.dauer_s)
            fenster.ende_s = None if a.bis_s >= jetzt - 1.0 else a.bis_s
            self.stand["gebunden"] = a.id
        self.breite_gesetzt(fenster.breite_s)
        self.neu(erzwingen=True)
        self.danach()

    @staticmethod
    def zeit_text(a: Any, laeuft: bool) -> str:
        if laeuft:
            return f"seit {_uhr(a.von_s)} · läuft ({_uhr(a.dauer_s)})"
        return f"{_uhr(a.von_s)}–{_uhr(a.bis_s)} ({_uhr(a.dauer_s)})"

    def _binder(self, a: Any) -> Callable[[], None]:
        return lambda: self.binden(a)

    def _klein(self, symbol: Any, tooltip: str, data: str, klick: Callable[[], None]) -> ft.Control:
        # kein IconButton: der bräuchte 48 px, die Zeile hat 44
        return ft.Container(
            width=40,
            height=40,
            border_radius=20,
            ink=True,
            alignment=ft.Alignment.CENTER,
            tooltip=tooltip,
            data=data,
            on_click=lambda _=None: klick(),
            content=ft.Icon(symbol, size=18),
        )

    def _zeile(self, a: Any, laeuft: bool) -> ft.Control:
        zeit = ft.Text(self.zeit_text(a, laeuft), size=12, opacity=0.75)
        if laeuft:
            self.laufzeit[a.id] = zeit
        return ft.Container(
            height=44,
            padding=ft.Padding.only(top=2, bottom=2),
            on_click=lambda _=None: self.binden(a),
            content=ft.Row(
                spacing=4,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Container(width=4, height=36, border_radius=2, bgcolor=a.farbe),
                    ft.Column(
                        spacing=0,
                        tight=True,
                        expand=True,
                        controls=[
                            ft.Text(a.name, size=13, weight=ft.FontWeight.W_600, max_lines=1),
                            zeit,
                        ],
                    ),
                    self._klein(
                        ft.Icons.EDIT_OUTLINED,
                        "Abschnitt in der Kurve bearbeiten",
                        "abschnitt_stift",
                        lambda: self.bearbeiten(a, laeuft),
                    ),
                    self._klein(
                        ft.Icons.CLOSE,
                        "Abschnitt löschen",
                        "abschnitt_loeschen",
                        lambda: self._loeschen_fragen(a),
                    ),
                ],
            ),
        )

    def neu(self, erzwingen: bool = False) -> None:
        """Chips, Liste und Knopf aus den Abschnitten der Aufnahme — nur neu gebaut, wenn
        sich etwas ändert (im Sekundentakt gerufen); der laufende zählt seine Dauer mit."""
        lauf, start_knopf = self.lauf, self.start_knopf
        stuecke = lauf.stuecke()
        teile = [st.abschnitt for st in stuecke]
        offen = lauf.offener_abschnitt()
        laufend_id = (
            eigene_abschnitte.laufende_kennung(lauf.ereignisse(), lauf.notiz_zeitbezug().x)
            if offen
            else None
        )
        # Laufend: der offene eigene und das letzte Stück jeder offenen Kette eines Ablaufs
        laufende = {
            st.abschnitt.id
            for st in stuecke
            if st.abschnitt.id == laufend_id or (not st.eigen and st.ende is None)
        }
        schluessel = (
            tuple(
                (a.id, a.name, round(a.von_s), None if a.id in laufende else round(a.bis_s))
                for a in teile
            ),
            frozenset(laufende),
            self.stand["gebunden"],
            lauf.aufnahme is not None,
        )
        if not erzwingen and schluessel == self.stand["schluessel"]:
            for a in teile:  # nur die laufende Dauer zählt mit
                if a.id in laufende and (zeit := self.laufzeit.get(a.id)) is not None:
                    zeit.value = self.zeit_text(a, True)
            return
        self.stand["schluessel"] = schluessel
        self.laufzeit.clear()
        if offen is not None:
            start_knopf.content = f"{offen[1]} · Ende"
            start_knopf.icon = ft.Icons.STOP
        else:
            start_knopf.content = "Abschnitt: Start"
            start_knopf.icon = ft.Icons.PLAY_ARROW
        start_knopf.disabled = lauf.aufnahme is None
        self.marker_knopf.visible = offen is not None
        self.nachtrag_knopf.disabled = lauf.aufnahme is None
        gebunden = self.stand["gebunden"]
        chips: list[ft.Control] = [
            abschnitt_chip(None, gewaehlt=gebunden is None, on_click=self._binder(None)),
            *[
                abschnitt_chip(a, gewaehlt=a.id == gebunden, on_click=self._binder(a))
                for a in teile
            ],
        ]
        zeilen = [self._zeile(a, a.id in laufende) for a in teile]
        if not teile:
            zeilen = [
                ft.Text(
                    "Noch keine Abschnitte — „Abschnitt: Start“ setzt die Grenze bei jetzt, „+“ "
                    "trägt einen nach, Notizen „Name: Start“ und „Name: Ende“ "
                    "ergeben einen („Name: Marker“ teilt ihn), der Timer setzt seine von selbst."
                    if lauf.aufnahme is not None
                    else "Abschnitte gibt es in der Aufnahme.",
                    size=12,
                    opacity=0.7,
                )
            ]
        self.feld.fuellen(chips, zeilen, len(teile))


__all__ = ["HERKUNFT", "LiveAbschnitte"]
