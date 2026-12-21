import 'package:flet/flet.dart';

import 'lage_service.dart';

class Extension extends FletExtension {
  @override
  FletService? createService(Control control) {
    switch (control.type) {
      case "FletLage":
        return FletLageService(control: control);
      default:
        return null;
    }
  }
}
