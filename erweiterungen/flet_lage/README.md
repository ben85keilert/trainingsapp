# flet_lage

Flet-Erweiterung der Trainingsapp: **wo liegt ein Control auf dem Bildschirm?**

Flet 1.0 meldet die Größe eines Controls (`on_size_change`), nicht seine Lage. Die Tutorials
der App brauchen sie für den Lichtkegel (`docs/plan_tutorials.md` §6): alles außer dem Ziel
wird abgedunkelt, eine Blase zeigt darauf.

Der Dienst `FletLage` hat eine Methode:

```python
lagen = await lage.messen([knopf, flaeche], zeigen=True)
# → [(x, y, breite, hoehe) | None, …] in logischen Pixeln des Fensters
```

- Die Dart-Seite sucht das Widget, das Flet für das Control gebaut hat (`ControlWidget`
  mit der ID des Controls), und rechnet sein Rechteck in Fensterkoordinaten um.
- `zeigen=True` rollt das **erste** Control vorher in den sichtbaren Bereich
  (`Scrollable.ensureVisible`).
- `None` steht für ein Control, das gerade nicht gebaut ist (andere Ansicht, nicht sichtbar).

Reines Dart ohne Plugin — läuft in der gebauten App und in der gebauten Web-Fassung. In der
Desktop-Vorschau (`flet run`) gibt es die Erweiterung nicht; die App zeichnet dann den Rahmen
statt des Lichtkegels.

Keine Zahl über 0xFFFFFFFF geht zwischen Dart und Python hin und her (IDs und Pixel).
