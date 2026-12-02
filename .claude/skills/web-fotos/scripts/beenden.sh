#!/usr/bin/env bash
# Beendet Server, Chromium und Firefox eines Arbeitsordners — über die Ports, nie über Namen
# (pkill -f träfe die eigene Shell).
#   beenden.sh <arbeitsordner>
set -u
ORDNER=$(realpath -m "$1")
PORTS=()
if [ -f "$ORDNER/ports" ]; then
  read -r APP CDP < "$ORDNER/ports"
  PORTS+=("$CDP" "$APP")
fi
[ -f "$ORDNER/ports_firefox" ] && PORTS+=("$(cat "$ORDNER/ports_firefox")")
[ ${#PORTS[@]} -gt 0 ] || { echo "keine ports-Datei" >&2; exit 1; }
for p in "${PORTS[@]}"; do fuser -k "$p/tcp" > /dev/null 2>&1; done
sleep 1
MUSTER=$(IFS='|'; echo "${PORTS[*]}")
ss -ltn | grep -E ":($MUSTER) " && echo "läuft noch" >&2 || echo "beendet"
