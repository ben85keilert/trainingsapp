#!/usr/bin/env bash
# Startet ein kopfloses Firefox, das `bidi.py` fernsteuert (WebDriver BiDi, ohne geckodriver).
#   firefox.sh <arbeitsordner> [bidi-port]
# Profil in <arbeitsordner>/firefox (frisch: den Ordner vorher löschen). Die App kommt wie bei
# Chromium vom Server aus `starten.sh` (http://127.0.0.1:<app-port>/) oder, für den echten
# Pyodide-Build, aus `python3 -m http.server <port> --bind 127.0.0.1 --directory dist/web`.
# `beenden.sh` beendet Firefox mit.
set -euo pipefail
ORDNER=$(realpath -m "$1"); BIDI=${2:-9491}
mkdir -p "$ORDNER/firefox"
if ss -ltn | grep -q ":$BIDI "; then
  echo "Port $BIDI ist belegt — erst beenden.sh oder einen anderen Port." >&2
  exit 1
fi
setsid nohup firefox --headless --no-remote --profile "$ORDNER/firefox" \
  --remote-debugging-port "$BIDI" about:blank > "$ORDNER/firefox.log" 2>&1 &
for _ in $(seq 40); do ss -ltn | grep -q ":$BIDI " && break; sleep 0.5; done
ss -ltn | grep -q ":$BIDI " || { echo "Firefox kam nicht hoch:" >&2; tail -20 "$ORDNER/firefox.log" >&2; exit 1; }
echo "$BIDI" > "$ORDNER/ports_firefox"
echo "bereit: Firefox BiDi $BIDI ($(firefox --version 2>/dev/null))"
