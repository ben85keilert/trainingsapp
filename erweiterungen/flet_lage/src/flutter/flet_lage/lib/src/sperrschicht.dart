import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/rendering.dart';

/// Was die Sperrschicht gerade zeigt: das Loch um das Ziel und die Stelle der
/// Blase, beide in Fensterkoordinaten.
///
/// **Ohne Blase sperrt die Schicht nichts** und zeichnet nichts: Die Knöpfe
/// des Tutorials stehen in der Blase — eine Abdunklung ohne erreichbare Blase
/// wäre eine App, aus der man nicht mehr herauskommt.
@immutable
class Sperrbild {
  const Sperrbild({
    this.ziel,
    this.blase,
    this.durchlass = false,
    this.radius = 14,
  });

  /// Das Loch (schon mit Luft um das Ziel) — `null`: kein Ziel, nur die Blase
  final Rect? ziel;
  final Rect? blase;

  /// Lässt das Loch den Tipp durch (geführter Schritt)?
  final bool durchlass;
  final double radius;

  bool get sperrt => blase != null;

  /// Kommt ein Tipp an dieser Stelle bei der App an?
  bool laesstDurch(Offset stelle) {
    final b = blase;
    if (b == null || b.contains(stelle)) return true;
    return durchlass && (ziel?.contains(stelle) ?? false);
  }

  @override
  bool operator ==(Object other) =>
      other is Sperrbild &&
      other.ziel == ziel &&
      other.blase == blase &&
      other.durchlass == durchlass &&
      other.radius == radius;

  @override
  int get hashCode => Object.hash(ziel, blase, durchlass, radius);
}

/// Die Abdunklung über der ganzen App mit Loch um das Ziel.
///
/// Liegt als eigener Eintrag im obersten `Overlay` — über Titelleiste,
/// Navigationsleiste und rundem Knopf, die Flets `page.overlay` nicht
/// erreicht. Gezeichnet wird der Schleier mit zwei Aussparungen (Ziel, Blase),
/// bei `durchlass` ein Ring um das Ziel und die Spitze der Blase, wenn sie am
/// Ziel steht. Tipps außerhalb der Aussparungen verschluckt die Schicht.
class Sperrschicht extends LeafRenderObjectWidget {
  const Sperrschicht({
    super.key,
    required this.bild,
    required this.schleier,
    required this.ring,
    required this.blasenfarbe,
  });

  final Sperrbild bild;
  final Color schleier;
  final Color ring;
  final Color blasenfarbe;

  @override
  RenderSperrschicht createRenderObject(BuildContext context) =>
      RenderSperrschicht(bild, schleier, ring, blasenfarbe);

  @override
  void updateRenderObject(
      BuildContext context, RenderSperrschicht renderObject) {
    renderObject
      ..bild = bild
      ..schleier = schleier
      ..ring = ring
      ..blasenfarbe = blasenfarbe;
  }
}

class RenderSperrschicht extends RenderBox {
  RenderSperrschicht(
      this._bild, this._schleier, this._ring, this._blasenfarbe);

  /// Rundung der Blase, wie sie Python zeichnet (`ui/tutorial.py`)
  static const double blasenRadius = 16;

  Sperrbild _bild;
  set bild(Sperrbild wert) {
    if (wert == _bild) return;
    _bild = wert;
    markNeedsPaint();
  }

  Color _schleier;
  set schleier(Color wert) {
    if (wert == _schleier) return;
    _schleier = wert;
    markNeedsPaint();
  }

  Color _ring;
  set ring(Color wert) {
    if (wert == _ring) return;
    _ring = wert;
    markNeedsPaint();
  }

  Color _blasenfarbe;
  set blasenfarbe(Color wert) {
    if (wert == _blasenfarbe) return;
    _blasenfarbe = wert;
    markNeedsPaint();
  }

  @override
  bool get sizedByParent => true;

  @override
  Size computeDryLayout(BoxConstraints constraints) => constraints.biggest;

  @override
  bool hitTest(BoxHitTestResult result, {required Offset position}) {
    if (!size.contains(position)) return false;
    if (_bild.laesstDurch(localToGlobal(position))) return false;
    result.add(BoxHitTestEntry(this, position));
    return true;
  }

  Rect _lokal(Rect global, Offset offset) =>
      (globalToLocal(global.topLeft) + offset) & global.size;

  @override
  void paint(PaintingContext context, Offset offset) {
    final bild = _bild;
    if (!bild.sperrt) return;
    final canvas = context.canvas;
    final blase = _lokal(bild.blase!, offset);
    final ziel = bild.ziel == null ? null : _lokal(bild.ziel!, offset);
    final blasenform = Path()
      ..addRRect(RRect.fromRectAndRadius(
          blase, const Radius.circular(blasenRadius)));
    RRect? loch;
    var frei = blasenform;
    if (ziel != null && ziel.width >= 8 && ziel.height >= 8) {
      loch = RRect.fromRectAndRadius(ziel, Radius.circular(bild.radius));
      // Vereinigt, nicht „evenOdd“: Liegt die Blase über dem Ziel, bliebe
      // sonst ihre Schnittfläche abgedunkelt
      frei = Path.combine(
          PathOperation.union, blasenform, Path()..addRRect(loch));
    }
    final ganz = Path()..addRect(offset & size);
    canvas.drawPath(
      Path.combine(PathOperation.difference, ganz, frei),
      Paint()..color = _schleier,
    );
    if (loch == null || ziel == null) return;
    if (bild.durchlass) {
      // Der Ring gehört zum Ziel — nie über die Blase gemalt
      canvas.save();
      canvas.clipPath(
          Path.combine(PathOperation.difference, ganz, blasenform));
      canvas.drawRRect(
        loch.deflate(1.5),
        Paint()
          ..style = PaintingStyle.stroke
          ..strokeWidth = 3
          ..color = _ring,
      );
      canvas.restore();
    }
    // Die Spitze der Blase — nur, wenn sie direkt am Ziel steht
    final x = ziel.center.dx
        .clamp(blase.left + 24, blase.right - 24)
        .toDouble();
    final farbe = Paint()..color = _blasenfarbe;
    final unter = blase.top - ziel.bottom;
    final ueber = ziel.top - blase.bottom;
    if (unter >= 4 && unter <= 32) {
      canvas.drawPath(
        Path()
          ..moveTo(x - 9, blase.top + 0.5)
          ..lineTo(x, blase.top - 8)
          ..lineTo(x + 9, blase.top + 0.5)
          ..close(),
        farbe,
      );
    } else if (ueber >= 4 && ueber <= 32) {
      canvas.drawPath(
        Path()
          ..moveTo(x - 9, blase.bottom - 0.5)
          ..lineTo(x, blase.bottom + 8)
          ..lineTo(x + 9, blase.bottom - 0.5)
          ..close(),
        farbe,
      );
    }
  }
}

/// Sucht zu IDs die Elemente, die gerade im Baum stehen.
typedef Elementsuche = Map<int, Element> Function(Set<int> ids);

/// Hält die Sperrschicht im obersten `Overlay` und zieht sie dem Ziel und der
/// Blase nach.
///
/// Gemessen wird nach jedem Bild, das ohnehin entsteht (ein Bild wird dafür
/// nie erzwungen); ist ein Element aus dem Baum gefallen (die Ansicht wurde
/// neu gebaut), wird neu gesucht. **Die Schicht gibt von selbst auf:** Findet
/// sie die Blase länger als [geduld] nicht — die Python-Seite hat neu
/// gezeichnet und sich nicht mehr gemeldet —, nimmt sie sich weg. Ohne Blase
/// sperrt sie ohnehin nichts ([Sperrbild.sperrt]).
class Sperre {
  Sperre({
    required this.suchen,
    this.schleier = const Color(0xC2061411),
    this.ring = const Color(0xFFE8710A),
    this.geduld = const Duration(seconds: 3),
  });

  final Elementsuche suchen;
  final Color schleier;
  final Color ring;
  final Duration geduld;

  /// Luft um das Ziel (px) — dieselbe Zahl steht in `core/tutorial.py` (LUFT)
  static const double luft = 6;
  static const Duration _takt = Duration(milliseconds: 500);

  final ValueNotifier<Sperrbild> bild = ValueNotifier(const Sperrbild());
  OverlayEntry? _eintrag;
  Timer? _waechter;
  int? _zielId;
  int? _blaseId;
  List<double> _anteil = const [0, 0, 1, 1];
  bool _durchlass = false;
  double _radius = 14;
  Element? _zielElement;
  Element? _blaseElement;
  /// Halbe Sekunden, in denen die Blase fehlt (gezählt vom Wächter)
  int _blaseFehlt = 0;

  /// Seit etwas fehlt, ist der Baum schon einmal abgesucht worden
  bool _gesucht = false;
  bool _bildBestellt = false;
  bool _weg = false;

  /// Steht die Schicht gerade im Overlay?
  bool get aktiv => _eintrag != null;

  static OverlayState? oberstesOverlay() {
    OverlayState? fund;
    void besuchen(Element element) {
      if (fund != null) return;
      if (element is StatefulElement && element.state is OverlayState) {
        fund = element.state as OverlayState;
        return;
      }
      element.visitChildElements(besuchen);
    }

    WidgetsBinding.instance.rootElement?.visitChildElements(besuchen);
    return fund;
  }

  /// Rechteck eines Elements in Fensterkoordinaten — `null`, wenn es nicht
  /// (mehr) gebaut ist.
  static Rect? rechteck(Element? element) {
    if (element == null || !element.mounted) return null;
    final render = element.findRenderObject();
    if (render is! RenderBox || !render.attached || !render.hasSize) {
      return null;
    }
    final ecke = render.localToGlobal(Offset.zero);
    if (!ecke.dx.isFinite || !ecke.dy.isFinite) return null;
    return ecke & render.size;
  }

  /// Legt die Schicht auf (oder zieht sie um). `true`, wenn sie steht und die
  /// Blase gefunden ist — sonst sperrt sie nichts.
  bool sperren({
    int? ziel,
    required int? blase,
    List<double>? anteil,
    bool durchlass = false,
    double radius = 14,
  }) {
    if (_weg) return false;
    _zielId = ziel;
    _blaseId = blase;
    _anteil = (anteil != null && anteil.length == 4)
        ? anteil
        : const [0, 0, 1, 1];
    _durchlass = durchlass;
    _radius = radius;
    _zielElement = null;
    _blaseElement = null;
    _blaseFehlt = 0;
    if (_eintrag == null) {
      final overlay = oberstesOverlay();
      if (overlay == null) return false;
      final eintrag = OverlayEntry(
        builder: (context) => ValueListenableBuilder<Sperrbild>(
          valueListenable: bild,
          builder: (context, wert, _) => Sperrschicht(
            bild: wert,
            schleier: schleier,
            ring: ring,
            blasenfarbe: Theme.of(context).colorScheme.surface,
          ),
        ),
      );
      overlay.insert(eintrag);
      _eintrag = eintrag;
      // Steht das Bild still, misst niemand — die Frist läuft trotzdem
      _waechter = Timer.periodic(
          _takt, (_) => _nachmessen(vomWaechter: true));
    }
    _nachmessen(neuSuchen: true);
    return _eintrag != null && bild.value.sperrt;
  }

  void entsperren() {
    _waechter?.cancel();
    _waechter = null;
    _eintrag?.remove();
    _eintrag = null;
    _zielId = null;
    _blaseId = null;
    _zielElement = null;
    _blaseElement = null;
    _blaseFehlt = 0;
    if (!_weg) bild.value = const Sperrbild();
  }

  void dispose() {
    if (_weg) return;
    entsperren();
    _weg = true;
    bild.dispose();
  }

  bool _lebt(Element? element) => element != null && element.mounted;

  void _nachmessen({bool neuSuchen = false, bool vomWaechter = false}) {
    if (_weg || _eintrag == null) return;
    final fehlt = (_blaseId != null && !_lebt(_blaseElement)) ||
        (_zielId != null && !_lebt(_zielElement));
    if (!fehlt) _gesucht = false;
    // Den ganzen Baum abgehen: sofort, wenn etwas aus ihm gefallen ist (die
    // Ansicht wurde neu gebaut) — danach nur noch im Takt des Wächters
    if (neuSuchen || (fehlt && (!_gesucht || vomWaechter))) {
      _gesucht = true;
      final funde = suchen({
        if (_zielId != null) _zielId!,
        if (_blaseId != null) _blaseId!,
      });
      _zielElement = funde[_zielId];
      _blaseElement = funde[_blaseId];
    }
    final blase = rechteck(_blaseElement);
    var ziel = rechteck(_zielElement);
    if (ziel != null) {
      ziel = Rect.fromLTWH(
        ziel.left + ziel.width * _anteil[0],
        ziel.top + ziel.height * _anteil[1],
        ziel.width * _anteil[2],
        ziel.height * _anteil[3],
      ).inflate(luft);
    }
    bild.value = Sperrbild(
        ziel: ziel, blase: blase, durchlass: _durchlass, radius: _radius);
    if (blase != null) {
      _blaseFehlt = 0;
    } else if (vomWaechter) {
      _blaseFehlt += 1;
      if (_takt * _blaseFehlt > geduld) {
        debugPrint("Sperre: Blase fehlt — die Sperrschicht gibt auf");
        entsperren();
        return;
      }
    }
    // Nach dem nächsten Bild wieder — bestellt wird das Bild dafür nicht
    if (!_bildBestellt) {
      _bildBestellt = true;
      WidgetsBinding.instance.addPostFrameCallback((_) {
        _bildBestellt = false;
        _nachmessen();
      });
    }
  }
}
