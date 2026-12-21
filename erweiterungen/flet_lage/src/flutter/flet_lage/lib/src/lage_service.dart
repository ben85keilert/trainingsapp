import 'package:flet/flet.dart';
import 'package:flutter/widgets.dart';

/// Flet-Service „FletLage": wo liegt ein Control auf dem Bildschirm?
///
/// Methode (Python → Dart): `messen` {ids: [int], zeigen: bool} →
/// je ID `[x, y, breite, hoehe]` in logischen Pixeln des Fensters oder `null`,
/// wenn Flet für das Control gerade kein Widget gebaut hat.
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
class FletLageService extends FletService {
  FletLageService({required super.control});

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
    if (element == null || !element.mounted) return null;
    final render = element.findRenderObject();
    if (render is! RenderBox || !render.attached || !render.hasSize) {
      return null;
    }
    final ecke = render.localToGlobal(Offset.zero);
    final groesse = render.size;
    if (!ecke.dx.isFinite || !ecke.dy.isFinite) return null;
    return [ecke.dx, ecke.dy, groesse.width, groesse.height];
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
      default:
        throw Exception("Unbekannte Methode: $name");
    }
  }

  @override
  void dispose() {
    debugPrint("FletLageService(${control.id}).dispose");
    control.removeInvokeMethodListener(_invoke);
    super.dispose();
  }
}
