import 'package:flet_lage/src/sperrschicht.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

/// Die Sperrschicht über einer Fläche mit zwei Knöpfen: „Ziel“ oben, „Daneben“
/// unten. Geprüft wird, welcher Tipp bei der App ankommt.
void main() {
  const ziel = Rect.fromLTWH(20, 20, 120, 60);
  const blase = Rect.fromLTWH(20, 300, 300, 120);

  Future<List<String>> aufbauen(WidgetTester tester, Sperrbild bild) async {
    final getippt = <String>[];
    await tester.pumpWidget(MaterialApp(
      home: Stack(children: [
        Positioned.fromRect(
          rect: ziel,
          child: GestureDetector(
            behavior: HitTestBehavior.opaque,
            onTap: () => getippt.add("ziel"),
          ),
        ),
        Positioned.fromRect(
          rect: const Rect.fromLTWH(20, 150, 120, 60),
          child: GestureDetector(
            behavior: HitTestBehavior.opaque,
            onTap: () => getippt.add("daneben"),
          ),
        ),
        Positioned.fromRect(
          rect: blase,
          child: GestureDetector(
            behavior: HitTestBehavior.opaque,
            onTap: () => getippt.add("blase"),
          ),
        ),
        Positioned.fill(
          child: Sperrschicht(
            bild: bild,
            schleier: const Color(0xC2061411),
            ring: const Color(0xFFE8710A),
            blasenfarbe: Colors.white,
          ),
        ),
      ]),
    ));
    return getippt;
  }

  Future<void> tippen(WidgetTester tester) async {
    await tester.tapAt(ziel.center);
    await tester.tapAt(const Offset(80, 180));
    await tester.tapAt(blase.center);
    await tester.tapAt(const Offset(350, 700));
    await tester.pump();
  }

  testWidgets("Lichtkegel: nur die Blase nimmt Tipps an", (tester) async {
    final getippt =
        await aufbauen(tester, const Sperrbild(ziel: ziel, blase: blase));
    await tippen(tester);
    expect(getippt, ["blase"]);
  });

  testWidgets("geführt: das Ziel lässt den Tipp durch, daneben nichts",
      (tester) async {
    final getippt = await aufbauen(
        tester, const Sperrbild(ziel: ziel, blase: blase, durchlass: true));
    await tippen(tester);
    expect(getippt, ["ziel", "blase"]);
  });

  testWidgets("ohne Blase sperrt die Schicht nichts", (tester) async {
    final getippt = await aufbauen(
        tester, const Sperrbild(ziel: ziel, durchlass: false));
    await tippen(tester);
    expect(getippt, ["ziel", "daneben", "blase"]);
  });

  testWidgets("Ziel und Blase übereinander: gezeichnet wird ohne Fehler",
      (tester) async {
    await aufbauen(
        tester,
        const Sperrbild(
            ziel: Rect.fromLTWH(20, 280, 120, 60),
            blase: blase,
            durchlass: true));
    expect(tester.takeException(), isNull);
  });

  // ---- Sperre: Overlay, Nachmessen, Aufgeben ------------------------------

  /// Sucht Widgets über `ValueKey<int>` — in der App sucht der Dienst über
  /// die ID des Flet-Controls.
  Map<int, Element> suchen(Set<int> ids) {
    final funde = <int, Element>{};
    void besuchen(Element element) {
      final key = element.widget.key;
      if (key is ValueKey<int> && ids.contains(key.value)) {
        funde[key.value] = element;
      }
      element.visitChildElements(besuchen);
    }

    WidgetsBinding.instance.rootElement?.visitChildElements(besuchen);
    return funde;
  }

  Widget app(List<String> getippt, {double zielOben = 20, bool blase = true}) {
    Widget knopf(int id, String name, Rect r) => Positioned.fromRect(
          rect: r,
          child: GestureDetector(
            key: ValueKey<int>(id),
            behavior: HitTestBehavior.opaque,
            onTap: () => getippt.add(name),
            child: ColoredBox(
                color: id == 2 ? Colors.white : Colors.teal.shade200),
          ),
        );
    return MaterialApp(
      home: Scaffold(
        appBar: AppBar(title: const Text("App")),
        body: Stack(children: [
          knopf(1, "ziel", Rect.fromLTWH(20, zielOben, 200, 60)),
          knopf(3, "daneben", const Rect.fromLTWH(20, 400, 200, 60)),
          if (blase) knopf(2, "blase", Rect.fromLTWH(12, zielOben + 86, 300, 120)),
        ]),
      ),
    );
  }

  testWidgets("Sperre: Loch am Ziel, auch nach dem Verschieben", (tester) async {
    final getippt = <String>[];
    final sperre = Sperre(suchen: suchen);
    addTearDown(sperre.dispose);
    await tester.pumpWidget(app(getippt));
    expect(sperre.sperren(ziel: 1, blase: 2, durchlass: true), isTrue);
    await tester.pump();
    expect(find.byType(Sperrschicht), findsOneWidget);
    // Fensterkoordinaten: die Titelleiste (56) liegt über dem Körper
    expect(sperre.bild.value.ziel,
        const Rect.fromLTWH(20, 76, 200, 60).inflate(Sperre.luft));
    await tester.tapAt(const Offset(120, 106)); // Ziel
    await tester.tapAt(const Offset(120, 486)); // daneben
    await tester.tapAt(const Offset(28, 28)); // Titelleiste
    expect(getippt, ["ziel"]);

    // Die Ansicht baut das Ziel 100 px tiefer: nach dem Bild folgt das Loch
    await tester.pumpWidget(app(getippt, zielOben: 120));
    await tester.pump();
    expect(sperre.bild.value.ziel,
        const Rect.fromLTWH(20, 176, 200, 60).inflate(Sperre.luft));
    await tester.tapAt(const Offset(120, 106)); // dort war das Ziel
    await tester.tapAt(const Offset(120, 206)); // dort ist es jetzt
    expect(getippt, ["ziel", "ziel"]);

    // Ohne Durchlass (Lichtkegel) nimmt auch das Ziel nichts an
    expect(sperre.sperren(ziel: 1, blase: 2), isTrue);
    await tester.pump();
    await tester.tapAt(const Offset(120, 206));
    expect(getippt, ["ziel", "ziel"]);

    sperre.entsperren();
    await tester.pump();
    expect(find.byType(Sperrschicht), findsNothing);
    await tester.tapAt(const Offset(120, 486));
    expect(getippt, ["ziel", "ziel", "daneben"]);
  });

  testWidgets("Sperre: ein Teil des Ziels (Anteil)", (tester) async {
    final getippt = <String>[];
    final sperre = Sperre(suchen: suchen);
    addTearDown(sperre.dispose);
    await tester.pumpWidget(app(getippt));
    sperre.sperren(
        ziel: 1, blase: 2, durchlass: true, anteil: const [0.5, 0, 0.5, 1]);
    await tester.pump();
    expect(sperre.bild.value.ziel,
        const Rect.fromLTWH(120, 76, 100, 60).inflate(Sperre.luft));
    await tester.tapAt(const Offset(60, 106)); // linke Hälfte: gesperrt
    await tester.tapAt(const Offset(180, 106)); // rechte Hälfte: frei
    expect(getippt, ["ziel"]);
    sperre.dispose();
    await tester.pump();
  });

  testWidgets("Sperre: fehlt die Blase, sperrt nichts — und sie gibt auf",
      (tester) async {
    final getippt = <String>[];
    final sperre = Sperre(suchen: suchen);
    addTearDown(sperre.dispose);
    await tester.pumpWidget(app(getippt));
    expect(sperre.sperren(ziel: 1, blase: 2), isTrue);
    await tester.pump();
    await tester.tapAt(const Offset(120, 486));
    expect(getippt, isEmpty);

    // Die Ansicht wird ohne Blase neu gebaut, Python meldet sich nicht mehr
    await tester.pumpWidget(app(getippt, blase: false));
    await tester.pump(const Duration(milliseconds: 300));
    await tester.pump();
    expect(sperre.bild.value.sperrt, isFalse);
    await tester.tapAt(const Offset(120, 486));
    expect(getippt, ["daneben"]);
    expect(sperre.aktiv, isTrue);

    await tester.pump(const Duration(seconds: 2));
    await tester.pump(const Duration(seconds: 2));
    await tester.pump();
    expect(sperre.aktiv, isFalse);
    expect(find.byType(Sperrschicht), findsNothing);
  });

  testWidgets("Sperre: ohne gefundene Blase meldet sperren false",
      (tester) async {
    final sperre = Sperre(suchen: suchen);
    addTearDown(sperre.dispose);
    await tester.pumpWidget(app(<String>[], blase: false));
    expect(sperre.sperren(ziel: 1, blase: 2), isFalse);
    sperre.entsperren();
    await tester.pump();
  });
}
