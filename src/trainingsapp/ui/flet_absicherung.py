"""Absicherungen gegen Eigenheiten von Flet und msgpack — an einer Stelle, damit sie beim nächsten
Flet-Wechsel auffallen (`tests/test_ui_flet_absicherung.py`).

**Antwort auf einen Methodenaufruf für ein ersetztes Control** (18.10.2026 im Flet-Web
nachgestellt): `scroll_to` (Scrollposition merken, „Weiter“ im Plan) geht an eine Liste,
die kurz darauf ein Neuaufbau ersetzt — etwa beim Start eines Plan-Ablaufs, der zweimal
neu zeichnet. Kommt die Antwort des Clients danach an, wirft
`Session.handle_invoke_method_results` („Control with ID … is not registered“). Im Browser
und über den Socket (``flet run``) beendet das die Empfangsschleife: Die App reagiert auf
nichts mehr. Hier wird die Antwort trotzdem dem Wartenden zugestellt (wie Flet es für
bekannte Controls tut) und nicht geworfen.

**Graue Meldungen, die stehen bleiben** (Ben, 22.10.2026: „beim Anklicken einer Übung in
Heute kommt unten ein grauer Infobalken, der nicht mehr verschwindet … die grauen Balken
sollen nach 5 Sekunden verschwinden“): Eine `ft.SnackBar` mit ``action`` („Rückgängig“)
bleibt seit Flutter 3.35 stehen, solange ``persist`` nicht ausdrücklich ``False`` ist —
Flets Vorgabe ist ``None``, und das heißt „mit Aktion: bleiben“. Solange sie steht, warten
alle weiteren Meldungen dahinter. Einzelne Stellen nachzuziehen reichte nicht (über 100
Meldungen, jede neue wäre wieder eine Falle); `snackbars_absichern` gibt darum jeder
SnackBar beim Zeigen ``persist=False`` und eine eigene Dauer statt Flets 4 s — was eine Stelle
ausdrücklich setzt, bleibt.

**Meldungen, die die unterste Zeile verdecken** (Ben, 9.12.2026: „die Infofenster verdecken oft
die unterste Zeile. Entweder geht die Info schneller wieder weg, nach 2 Sekunden oder ist etwas
transparent“): Eine Meldung **ohne Knopf** steht `MELDUNG_KURZ_MS` (2 s); ist ihr Text länger
als `MELDUNG_KURZ_ZEICHEN`, je Zeichen `MELDUNG_JE_ZEICHEN_MS` mehr, höchstens `MELDUNG_MS`
(`meldung_ms`) — ein Satz von 70 Zeichen ist in 2 s nicht gelesen. Eine Meldung **mit Knopf**
(„Rückgängig“, „Eintragen“) bleibt bei `MELDUNG_MS`, damit man ihn trifft. Durchscheinend ist
sie nicht: Was unter ihr liegt, ließe sich lesen, aber nicht antippen.

**msgpack vor 1.2.3 entpackt in reinem Python** (Ben, 13.11.2026): Die C-Erweiterung gibt
Speicher nicht frei, wenn eine Nachricht einen ungültigen Schlüssel trägt (GitHub-Meldung
zu msgpack, behoben in 1.2.3). In der APK steckt 1.1.2 — neuere Android-Pakete bietet
pypi.flet.dev nicht, über ``uv.lock`` lässt sich das nicht heben (`docs/dependabot.md`).
Der reine Python-Teil hat den Fehler nicht. `msgpack_absichern` stellt darum nur das
**Entpacken** um: Was von der Flutter-Seite kommt, ist klein (Tipp, Eingabe); das Packen der
großen Ansichten bleibt in C. Ab 1.2.3 tut die Funktion nichts.
"""

from __future__ import annotations

import contextlib
import logging
from typing import Any

log = logging.getLogger(__name__)

#: So lange steht eine Meldung mit Knopf unten (ms), und länger keine — Ben, 22.10.2026: „nach
#: 5 Sekunden verschwinden“
MELDUNG_MS = 5000
#: So lange steht eine kurze Meldung ohne Knopf (ms) — Ben, 9.12.2026: „nach 2 Sekunden“
MELDUNG_KURZ_MS = 2000
#: Bis zu dieser Länge gilt ein Text als kurz („Plan geändert — er steht auf „Heute““: 36)
MELDUNG_KURZ_ZEICHEN = 40
#: Je Zeichen darüber so viel länger (ms) — rund 20 Zeichen je Sekunde Lesezeit
MELDUNG_JE_ZEICHEN_MS = 50
#: Flets Vorgabe für ``SnackBar.duration`` (ms)
FLET_MELDUNG_MS = 4000


#: Ab dieser Version ist das Leck der C-Erweiterung beim Entpacken behoben
MSGPACK_REPARIERT = (1, 2, 3)


def msgpack_absichern() -> bool:
    """Lässt ``msgpack.unpackb`` in reinem Python laufen, solange die installierte Version
    vor `MSGPACK_REPARIERT` liegt. Flet ruft ``msgpack.unpackb`` bei jeder eingehenden
    Nachricht über das Modul auf — darum genügt es, den Namen dort umzuhängen. Mehrfach
    aufrufbar; ``True``, wenn in reinem Python entpackt wird, ``False``, wenn es nicht nötig
    ist (oder msgpack fehlt)."""
    try:
        import msgpack
        from msgpack import fallback
    except ImportError:
        return False
    if msgpack.unpackb is fallback.unpackb:
        return True
    if tuple(msgpack.version) >= MSGPACK_REPARIERT:
        return False
    msgpack.unpackb = fallback.unpackb
    return True


def methodenantworten_absichern() -> bool:
    """Ersetzt `Session.handle_invoke_method_results` durch eine Fassung, die bei einem
    unbekannten Control nicht wirft. Mehrfach aufrufbar; ``False``, wenn es die Stelle in
    dieser Flet-Version nicht gibt (dann bleibt alles, wie es ist)."""
    try:
        from flet.messaging.session import Session
    except ImportError:
        return False
    original = getattr(Session, "handle_invoke_method_results", None)
    if original is None:
        return False
    if getattr(original, "abgesichert", False):
        return True

    def handle_invoke_method_results(
        self: Any, control_id: int, call_id: str, result: Any, error: str | None
    ) -> None:
        try:
            original(self, control_id, call_id, result, error)
        except RuntimeError:
            antwort_zustellen(self, call_id, result, error)
            log.debug("Antwort für ersetztes Control %s zugestellt (%s)", control_id, call_id)

    handle_invoke_method_results.abgesichert = True  # type: ignore[attr-defined]
    handle_invoke_method_results.original = original  # type: ignore[attr-defined]
    Session.handle_invoke_method_results = handle_invoke_method_results  # type: ignore[method-assign]
    return True


def antwort_zustellen(session: Any, call_id: str, result: Any, error: str | None) -> None:
    """Was Flet für ein bekanntes Control tut: das Ergebnis ablegen und den Wartenden
    wecken (`flet.messaging.session.Session.handle_invoke_method_results`). Fehlen die
    Felder (andere Flet-Version), geschieht nichts — der Aufruf läuft dann in seine
    Zeitgrenze, die App aber weiter."""
    aufrufe = getattr(session, "_Session__method_calls", None)
    ergebnisse = getattr(session, "_Session__method_call_results", None)
    if not isinstance(aufrufe, dict) or not isinstance(ergebnisse, dict):
        return
    evt = aufrufe.pop(call_id, None)
    if evt is None:
        return
    ergebnisse[evt] = (result, error)
    with contextlib.suppress(Exception):
        evt.set()


def _millisekunden(wert: Any) -> int | None:
    """``SnackBar.duration`` in ms — eine Zahl (ms) oder ein `ft.Duration`."""
    if isinstance(wert, int | float):
        return int(wert)
    return getattr(wert, "in_milliseconds", None)


def meldung_ms(text: str | None, mit_knopf: bool = False) -> int:
    """Wie lange eine Meldung steht (ms, Moduldocstring): mit Knopf `MELDUNG_MS`; ohne
    `MELDUNG_KURZ_MS`, bei längerem Text je Zeichen mehr, höchstens `MELDUNG_MS`. ``None``:
    Der Text ist nicht bekannt (ein eigenes Control) — dann die volle Zeit.

    >>> meldung_ms("Gespeichert"), meldung_ms("Gespeichert", mit_knopf=True), meldung_ms(None)
    (2000, 5000, 5000)
    >>> meldung_ms("x" * 40), meldung_ms("x" * 70), meldung_ms("x" * 300)
    (2000, 3500, 5000)
    """
    if mit_knopf or text is None:
        return MELDUNG_MS
    mehr = max(0, len(text.strip()) - MELDUNG_KURZ_ZEICHEN) * MELDUNG_JE_ZEICHEN_MS
    return min(MELDUNG_MS, MELDUNG_KURZ_MS + mehr)


def _meldungstext(inhalt: Any) -> str | None:
    """Der Text einer Meldung — ``None``, wenn ihr Inhalt kein Text ist (eine Zeile mit
    Symbol, eine Spalte): Seine Länge ist dann nicht bekannt.

    >>> from types import SimpleNamespace
    >>> _meldungstext("Gespeichert"), _meldungstext(SimpleNamespace(value="Gelöscht"))
    ('Gespeichert', 'Gelöscht')
    >>> _meldungstext(SimpleNamespace(controls=[])) is None
    True
    """
    if isinstance(inhalt, str):
        return inhalt
    wert = getattr(inhalt, "value", None)
    return wert if isinstance(wert, str) else None


def meldung_vorgaben(snackbar: Any) -> None:
    """Was jede Meldung bekommt (Moduldocstring): ``persist=False``, wenn nichts gesetzt ist,
    und die Dauer aus `meldung_ms` statt Flets 4 s. Ausdrücklich Gesetztes bleibt."""
    if getattr(snackbar, "persist", False) is None:
        snackbar.persist = False
    if _millisekunden(getattr(snackbar, "duration", None)) == FLET_MELDUNG_MS:
        snackbar.duration = meldung_ms(
            _meldungstext(getattr(snackbar, "content", None)),
            mit_knopf=getattr(snackbar, "action", None) is not None,
        )


def snackbars_absichern() -> bool:
    """Ersetzt ``show_dialog`` der Seite durch eine Fassung, die jede SnackBar vorher mit
    `meldung_vorgaben` versieht. Mehrfach aufrufbar; ``False``, wenn es die Stelle in dieser
    Flet-Version nicht gibt (dann bleibt alles, wie es ist)."""
    try:
        from flet.controls.base_page import BasePage
        from flet.controls.material.snack_bar import SnackBar
    except ImportError:
        return False
    original = getattr(BasePage, "show_dialog", None)
    if original is None:
        return False
    if getattr(original, "abgesichert", False):
        return True

    def show_dialog(self: Any, dialog: Any) -> None:
        if isinstance(dialog, SnackBar):
            meldung_vorgaben(dialog)
        original(self, dialog)

    show_dialog.abgesichert = True  # type: ignore[attr-defined]
    show_dialog.original = original  # type: ignore[attr-defined]
    BasePage.show_dialog = show_dialog  # type: ignore[method-assign]
    return True


__all__ = [
    "FLET_MELDUNG_MS",
    "MELDUNG_JE_ZEICHEN_MS",
    "MELDUNG_KURZ_MS",
    "MELDUNG_KURZ_ZEICHEN",
    "MELDUNG_MS",
    "MSGPACK_REPARIERT",
    "antwort_zustellen",
    "meldung_ms",
    "meldung_vorgaben",
    "methodenantworten_absichern",
    "msgpack_absichern",
    "snackbars_absichern",
]
