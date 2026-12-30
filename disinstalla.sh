#!/bin/bash
# Toglie le correzioni e il secondo schermo. APK Starter, JW Library e i suoi dati restano.
set -euo pipefail
APP=io.github.Jimbambuli.ApkStarter
DATI=$HOME/.local/share
OPZIONI=(--nofilesystem=xdg-data/jwl-linux)
ATTUALI=$(flatpak override --user --show "$APP")
grep -q '^LD_PRELOAD=.*/jwl-linux/' <<<"$ATTUALI" && OPZIONI+=(--unset-env=LD_PRELOAD)
grep -q '^FONTCONFIG_FILE=.*/jwl-linux-fonts.conf' <<<"$ATTUALI" && OPZIONI+=(--unset-env=FONTCONFIG_FILE)
grep -q '^LIBVA_DRIVER_NAME=nessuno$' <<<"$ATTUALI" && OPZIONI+=(--unset-env=LIBVA_DRIVER_NAME)
flatpak override --user "${OPZIONI[@]}" "$APP"
rm -f "$DATI/jwl-linux/jwlinux.so" "$DATI/fonts/jwl-linux-fonts.conf"
rmdir "$DATI/jwl-linux" 2>/dev/null || true
echo "Correzioni rimosse. APK Starter, JW Library e i tuoi dati non sono stati toccati."
