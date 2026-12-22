import 'package:flet/flet.dart';
import 'package:flutter/material.dart';

import 'sperrschicht.dart';

/// Flet-Service „FletLage": wo liegt ein Control auf dem Bildschirm — und die
/// Sperrschicht der Tutorials.
///
/// Methoden (Python → Dart):
///
/// - `messen` {ids: [int], zeigen: bool} → je ID `[x, y, breite, hoehe]` in
///   logischen Pixeln des Fensters oder `null`, wenn Flet für das Control
///   gerade kein Widget gebaut hat.
/// - `sperren` {ziel: int?, blase: int, anteil: [4 × double], durchlass: bool,
///   radius: double} → `true`, wenn die Sperrschicht steht **und** die Blase
///   gefunden ist. Legt die Abdunklung über die ganze App (`sperrschicht.dart`)
///   mit Loch um das Ziel; `anteil` nimmt einen Teil des Ziels (ein Reiter
///   einer Leiste). Ziel und Blase werden mit jedem Bild nachgemessen.
/// - `entsperren` {} → nimmt die Schicht weg.
///
/// Flet baut jedes Control über ein `ControlWidget`, das sein `Control` (mit
/// der ID) trägt. Der Dienst geht den Element-Baum ab der Wurzel durch, bis er
/// die gesuchten IDs gefunden hat, und rechnet das Rechteck des Render-Objekts
/// in Fensterkoordinaten um. `zeigen` rollt das erste Control vorher in den
/// sichtbaren Bereich (`Scrollable.ensureVisible`) — dann wird erst nach dem
/// nächsten Bild gemessen.
///
/// Steht dieselbe ID mehrfach im Baum (die alte Ansicht unter der neuen), gilt
/// der letzte Fund: Der Navigator baut die oberste Route zuletzt.
///
/// **Die Sperrschicht gibt von selbst auf:** Findet sie die Blase länger als
/// [Sperre.geduld] nicht (Python hat neu gezeichnet und sich nicht mehr gemeldet),
/// nimmt sie sich weg. Ohne Blase sperrt sie ohnehin nichts.
class FletLageService extends FletService {
  FletLageService({required super.control});

  late final Sperre _sperre = Sperre(suchen: _suchen);

  /// Zählt `sperren` und `entsperren` — ein `sperren`, das noch auf sein Bild
  /// wartet, gilt nicht mehr, wenn inzwischen ein neuer Auftrag kam
  int _auftrag = 0;
  bool _weg = false;

  @override
  void init() {
    super.init();
    debugPrint("FletLageService(${control.id}).init");
    control.addInvokeMethodListener(_invoke);
  }

  Map<int, Element> _suchen(Set<int> ids) {
    final funde = <int, Element>{};
    void besuchen(Element element) {
      final widget = element.widget;
      if (widget is ControlWidget && ids.contains(widget.control.id)) {
        funde[widget.control.id] = element;
      }
      element.visitChildElements(besuchen);
    }

    WidgetsBinding.instance.rootElement?.visitChildElements(besuchen);
    return funde;
  }

  List<double>? _rechteck(Element? element) {
    final r = Sperre.rechteck(element);
    return r == null ? null : [r.left, r.top, r.width, r.height];
  }

  Future<dynamic> _invoke(String name, dynamic args) async {
    final a = (args as Map?) ?? const {};
    switch (name) {
      case "messen":
        final ids = ((a["ids"] as List?) ?? const [])
            .map((e) => (e as num).toInt())
            .toList();
        if (ids.isEmpty) return <dynamic>[];
        var funde = _suchen(ids.toSet());
        if (a["zeigen"] == true) {
          final erstes = funde[ids.first];
          if (erstes != null && erstes.mounted) {
            try {
              await Scrollable.ensureVisible(
                erstes,
                alignment: 0.35,
                duration: const Duration(milliseconds: 200),
                curve: Curves.easeOut,
              );
            } catch (e) {
              debugPrint("FletLage: ensureVisible: $e");
            }
            // Erst nach dem nächsten Bild liegt alles am neuen Platz
            await WidgetsBinding.instance.endOfFrame;
            funde = _suchen(ids.toSet());
          }
        }
        return ids.map((id) => _rechteck(funde[id])).toList();
      case "sperren":
        final auftrag = ++_auftrag;
        // Was Python eben geändert hat (die Blase an ihrem Platz), steht erst
        // nach dem nächsten Bild
        WidgetsBinding.instance.scheduleFrame();
        await WidgetsBinding.instance.endOfFrame;
        if (_weg || auftrag != _auftrag) return false;
        final anteil = ((a["anteil"] as List?) ?? const [])
            .map((e) => (e as num).toDouble())
            .toList();
        return _sperre.sperren(
          ziel: (a["ziel"] as num?)?.toInt(),
          blase: (a["blase"] as num?)?.toInt(),
          anteil: anteil,
          durchlass: a["durchlass"] == true,
          radius: (a["radius"] as num?)?.toDouble() ?? 14,
        );
      case "entsperren":
        ++_auftrag;
        _sperre.entsperren();
        return true;
      default:
        throw Exception("Unbekannte Methode: $name");
    }
  }

  @override
  void dispose() {
    debugPrint("FletLageService(${control.id}).dispose");
    _weg = true;
    _sperre.dispose();
    control.removeInvokeMethodListener(_invoke);
    super.dispose();
  }
}
