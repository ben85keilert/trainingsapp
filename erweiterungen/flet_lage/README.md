# flet_lage

Flet-Erweiterung der Trainingsapp: **wo liegt ein Control auf dem Bildschirm?**

Flet 1.0 meldet die Größe eines Controls (`on_size_change`), nicht seine Lage. Die Tutorials
der App brauchen sie (`docs/plan_tutorials.md` §6): alles außer dem Ziel wird abgedunkelt und
gesperrt, eine Blase zeigt darauf.

Der Dienst `FletLage` misst:

```python
lagen = await lage.messen([knopf, flaeche], zeigen=True)
# → [(x, y, breite, hoehe) | None, …] in logischen Pixeln des Fensters
```

- Die Dart-Seite sucht das Widget, das Flet für das Control gebaut hat (`ControlWidget`
  mit der ID des Controls), und rechnet sein Rechteck in Fensterkoordinaten um.
- `zeigen=True` rollt das **erste** Control vorher in den sichtbaren Bereich
  (`Scrollable.ensureVisible`).
- `None` steht für ein Control, das gerade nicht gebaut ist (andere Ansicht, nicht sichtbar).

Und er sperrt:

```python
steht = await lage.sperren(ziel, blase, anteil=(0, 0, 1, 1), durchlass=False, radius=14)
await lage.entsperren()
```

- `sperren` legt eine Abdunklung über die **ganze** App (ein `OverlayEntry` im obersten
  Overlay — über Titelleiste, Navigationsleiste, Dialogen). Ausgespart sind ein Loch um
  `ziel` (`anteil`: ein Teil davon, je 0–1) und die Stelle von `blase`. Tipps kommen nur an der
  Blase an, mit `durchlass=True` auch am Ziel (dann mit Ring). Ein neuer Aufruf zieht um.
- **Ohne Blase sperrt die Schicht nichts**, und nach rund drei Sekunden ohne Blase nimmt sie
  sich selbst weg — die Knöpfe, die sie abbestellen, stehen in der Blase.
- `True`, wenn die Schicht steht und die Blase gefunden ist.

Tests der Sperrschicht: `src/flutter/flet_lage/test/sperrschicht_test.dart` (`flutter test`).

Reines Dart ohne Plugin — läuft in der gebauten App und in der gebauten Web-Fassung. In der
Desktop-Vorschau (`flet run`), am Flet-Web-Server und mit `flet run --android` gibt es die
Erweiterung nicht; die App zeichnet dann Rahmen und Textband, nichts ist gesperrt.

Keine Zahl über 0xFFFFFFFF geht zwischen Dart und Python hin und her (IDs und Pixel).
