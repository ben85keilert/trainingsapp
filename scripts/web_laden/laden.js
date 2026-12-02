// Ladeanzeige der Web-Fassung (Ben, 2.12.2026: „das erstmalige Laden dauert etwas lange. Man
// sieht einen schwarzen Hintergrund und es passiert nichts“). `scripts/web_bauen.py` legt diese
// Datei neben index.html, setzt die Größen ein und stellt das Feld #laden an den Anfang von
// <body>, dieses Skript direkt dahinter — vor Flutter (`docs/plan_web.md` §1, „Ladeanzeige“).
//
// Die Seite lädt in zwei Abschnitten nacheinander (gemessen 2.12.2026, 20 Mbit/s: 8,5 s, dann 26 s
// eine leere, im dunklen Modus schwarze Fläche):
//   1. Oberfläche: main.dart.js und CanvasKit, bis Flutter `jsConnect` aus python.js aufruft;
//   2. Python: Pyodide und das App-Archiv im Worker, bis `jsConnect` fertig ist.
// Was der Worker lädt, sieht die Seite nicht. Der Balken schätzt es aus der Größe der Dateien und
// der Geschwindigkeit des ersten Abschnitts; das Ende eines Abschnitts erreicht er erst, wenn der
// Abschnitt wirklich fertig ist. Die Anzeige legt nichts im Browser ab und fragt nichts an.
(function () {
  "use strict";
  /** Bytes je Abschnitt — beim Bauen eingesetzt (`web_bauen.ladeanzeige_einlegen`). */
  var GROESSE = { oberflaeche: 0, python: 0 };

  var feld = document.getElementById("laden");
  if (!feld) return;
  var verbinden = window.jsConnect;
  if (typeof verbinden !== "function") {
    // Flet hat python.js umgebaut: Ohne den Haken verschwände die Anzeige nie — dann keine.
    feld.remove();
    return;
  }
  var balken = feld.querySelector(".balken");
  var fuellung = feld.querySelector(".balken div");
  var schritt = feld.querySelector(".schritt");
  var hinweis = feld.querySelector(".hinweis");

  var gesamt = GROESSE.oberflaeche + GROESSE.python || 1;
  var start = performance.now();
  var lauf = {
    beginn: start,
    von: 0,
    bis: GROESSE.oberflaeche / gesamt,
    erwartet: dauer(GROESSE.oberflaeche, 0),
  };

  /** Erwartete Dauer in ms; `rate` in Bytes je ms (0: aus navigator.connection, sonst 10 Mbit/s). */
  function dauer(bytes, rate) {
    if (!rate) {
      var mbit = (navigator.connection && navigator.connection.downlink) || 10;
      rate = (mbit * 1e6) / 8 / 1000;
    }
    return bytes / rate + 1500; // dazu Übersetzen und Starten
  }

  function setzen(wert) {
    var prozent = Math.round(wert * 100);
    fuellung.style.width = prozent + "%";
    balken.setAttribute("aria-valuenow", String(prozent));
  }

  /** Bis zur erwarteten Zeit gleichmäßig auf 90 % des Abschnitts, danach immer langsamer. */
  function takt() {
    if (!lauf) return;
    var t = performance.now() - lauf.beginn;
    var e = lauf.erwartet;
    var innen = t < e ? (0.9 * t) / e : 0.9 + 0.1 * (1 - Math.exp(-(t - e) / (e / 2)));
    setzen(lauf.von + (lauf.bis - lauf.von) * innen);
    if (performance.now() - start > 120000 && !hinweis.classList.contains("warnung")) {
      hinweis.classList.add("warnung");
      hinweis.textContent =
        "Das dauert ungewöhnlich lange. Bei einer langsamen Verbindung braucht es noch etwas " +
        "Geduld — sonst die Seite neu laden.";
    }
  }
  var uhr = setInterval(takt, 250);

  function schliessen() {
    if (!feld.isConnected || feld.classList.contains("fertig")) return;
    feld.classList.add("fertig");
    setTimeout(function () {
      feld.remove();
    }, 400);
  }

  function fehlgeschlagen() {
    lauf = null;
    clearInterval(uhr);
    schritt.textContent = "Die App konnte nicht starten.";
    hinweis.classList.add("warnung");
    hinweis.textContent = "Bitte die Seite neu laden.";
  }

  var gerufen = false;
  window.jsConnect = function (appId, args, dartOnMessage) {
    if (gerufen) return verbinden.apply(this, arguments);
    gerufen = true;
    var jetzt = performance.now();
    var von = GROESSE.oberflaeche / gesamt;
    lauf = {
      beginn: jetzt,
      von: von,
      bis: 0.97,
      erwartet: dauer(GROESSE.python, GROESSE.oberflaeche / Math.max(jetzt - start, 1)),
    };
    setzen(von);
    schritt.textContent = "Die App wird eingerichtet …";

    // Erst wenn Python die erste Ansicht geschickt hat und es kurz still ist, ist sie gezeichnet.
    var bereit = false;
    var ruhe = null;
    function nachricht() {
      if (!bereit) return;
      clearTimeout(ruhe);
      ruhe = setTimeout(schliessen, 300);
    }
    var ergebnis = verbinden.call(this, appId, args, function (daten) {
      nachricht();
      return dartOnMessage(daten);
    });
    Promise.resolve(ergebnis).then(
      function () {
        lauf = null;
        clearInterval(uhr);
        setzen(1);
        schritt.textContent = "Gleich geht es los …";
        bereit = true;
        nachricht();
        setTimeout(schliessen, 4000); // spätestens
      },
      fehlgeschlagen
    );
    return ergebnis;
  };
})();
