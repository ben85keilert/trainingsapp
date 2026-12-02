"""Firefox fernsteuern (WebDriver BiDi): Fotos, Klicks, Konsole — das Gegenstück zu ``cdp.py``.

Aufruf: ``python bidi.py <bidi-port> <befehl> [werte] [<befehl> …]`` — mehrere hintereinander,
alle in **einer** Sitzung (Firefox nimmt nur eine zugleich an; am Ende wird sie beendet, der
nächste Aufruf bekommt eine neue). Firefox startet ``firefox.sh``.

- ``nav <url>``       Seite laden (wartet 12 s: Flutter braucht so lange; ein Pyodide-Build
                      länger — dahinter ``warten``). Beginnt eine neue Flet-Sitzung.
- ``klick <x> <y>``   Mauszeiger hin, drücken, loslassen, Zeiger an den Rand (kein Hover).
- ``tippen <text>``   Text ins Feld mit Fokus (vorher anklicken).
- ``warten <s>``
- ``foto <datei>``    PNG der Seite.
- ``js <ausdruck>``   auswerten und drucken; ein Promise wird abgewartet.
- ``konsole <datei>`` was die Seite seit dem Start dieses Aufrufs in die Konsole schrieb.

Die Breite (412 × 860, wie ``halten.py`` bei Chromium) setzt jeder Aufruf selbst — anders als
in Chromium bleibt sie in Firefox stehen. Fotokoordinaten sind Klickkoordinaten.

Ohne geckodriver und ohne Playwright: Firefox spricht BiDi selbst, sobald er mit
``--remote-debugging-port`` läuft (2.12.2026, Firefox 161 — damit war zu sehen, dass Firefox
Bilder aus rohen Bytes nicht anzeigt, `ui/components/bildquelle.py`).
"""

from __future__ import annotations

import asyncio
import base64
import itertools
import json
import sys
from pathlib import Path
from typing import Any

import websockets

BREITE, HOEHE = 412, 860


async def main(port: str, args: list[str]) -> None:
    nummern = itertools.count(1)
    offen: dict[int, asyncio.Future[dict[str, Any]]] = {}
    konsole: list[str] = []
    async with websockets.connect(f"ws://127.0.0.1:{port}/session", max_size=2**27) as ws:

        async def lesen() -> None:
            async for roh in ws:
                m = json.loads(roh)
                if m.get("id") in offen:
                    offen.pop(m["id"]).set_result(m)
                elif m.get("method") == "log.entryAdded":
                    p = m["params"]
                    konsole.append(f"[{p.get('level')}] {p.get('text')}")

        leser = asyncio.create_task(lesen())

        async def rufen(methode: str, **params: Any) -> dict[str, Any]:
            i = next(nummern)
            offen[i] = asyncio.get_running_loop().create_future()
            await ws.send(json.dumps({"id": i, "method": methode, "params": params}))
            m = await asyncio.wait_for(offen[i], 60)
            if m.get("type") == "error":
                raise RuntimeError(f"{methode}: {m.get('error')} — {m.get('message')}")
            return m.get("result", {})

        await rufen("session.new", capabilities={})
        try:
            await rufen("session.subscribe", events=["log.entryAdded"])
            ctx = (await rufen("browsingContext.getTree"))["contexts"][0]["context"]
            await rufen(
                "browsingContext.setViewport",
                context=ctx,
                viewport={"width": BREITE, "height": HOEHE},
            )
            i = 0
            while i < len(args):
                was = args[i]
                if was == "nav":
                    await rufen(
                        "browsingContext.navigate", context=ctx, url=args[i + 1], wait="complete"
                    )
                    await asyncio.sleep(12)
                    i += 2
                elif was == "klick":
                    x, y = int(args[i + 1]), int(args[i + 2])
                    maus = {"type": "pointer", "id": "maus", "parameters": {"pointerType": "mouse"}}
                    maus["actions"] = [
                        {"type": "pointerMove", "x": x, "y": y},
                        {"type": "pointerDown", "button": 0},
                        {"type": "pause", "duration": 80},
                        {"type": "pointerUp", "button": 0},
                        {"type": "pointerMove", "x": 2, "y": 2},
                    ]
                    await rufen("input.performActions", context=ctx, actions=[maus])
                    await asyncio.sleep(1.5)
                    i += 3
                elif was == "tippen":
                    tasten: list[dict[str, Any]] = []
                    for z in args[i + 1]:
                        tasten += [{"type": "keyDown", "value": z}, {"type": "keyUp", "value": z}]
                    await rufen(
                        "input.performActions",
                        context=ctx,
                        actions=[{"type": "key", "id": "tasten", "actions": tasten}],
                    )
                    i += 2
                elif was == "warten":
                    await asyncio.sleep(float(args[i + 1]))
                    i += 2
                elif was == "foto":
                    bild = await rufen("browsingContext.captureScreenshot", context=ctx)
                    Path(args[i + 1]).write_bytes(base64.b64decode(bild["data"]))
                    print(args[i + 1])
                    i += 2
                elif was == "js":
                    r = await rufen(
                        "script.evaluate",
                        expression=args[i + 1],
                        target={"context": ctx},
                        awaitPromise=True,
                    )
                    ergebnis = r.get("result", {})
                    print(ergebnis.get("value", ergebnis))
                    i += 2
                elif was == "konsole":
                    Path(args[i + 1]).write_text("\n".join(konsole) + "\n")
                    print(f"{args[i + 1]} ({len(konsole)} Zeilen)")
                    i += 2
                else:
                    sys.exit(f"unbekannter Befehl: {was}")
        finally:
            await rufen("session.end")
            leser.cancel()


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1], sys.argv[2:]))
