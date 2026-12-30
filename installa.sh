#!/bin/bash
# Installa JW Library su Linux con APK Starter, le correzioni e il secondo schermo.
# Uso: ./installa.sh [JWLibrary.apk]
set -euo pipefail

APP=io.github.Jimbambuli.ApkStarter
RIF=https://jimbambuli.github.io/apk-starter/$APP.flatpakref
PACCHETTO=org.jw.jwlibrary.mobile
QUI=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
DATI=$HOME/.local/share
DEST=$DATI/jwl-linux
FONT=$DATI/fonts
APK=${1:-}

errore() { echo "Errore: $*" >&2; exit 1; }
passo() { printf '\n==> %s\n' "$*"; }

[ "$(id -u)" != 0 ] || errore "non usare sudo: l'installazione riguarda solo il tuo utente."
[ "$(uname -m)" = x86_64 ] || errore "è supportato solo x86_64."
[ -z "$APK" ] || [ -f "$APK" ] || errore "file non trovato: $APK"
command -v flatpak >/dev/null || errore "manca Flatpak. Su Ubuntu/Debian: sudo apt install flatpak"

passo "APK Starter"
if flatpak info "$APP" >/dev/null 2>&1; then
	echo "Già installato."
else
	flatpak install --user "$RIF"
fi

passo "Correzioni e secondo schermo"
if command -v gcc >/dev/null && command -v make >/dev/null; then
	make -s -B -C "$QUI" || echo "Compilazione non riuscita: uso il modulo già pronto."
fi
[ -f "$QUI/jwlinux.so" ] || errore "manca jwlinux.so: installa gcc e make e riprova."
mkdir -p "$DEST" "$FONT"
# copia e rinomina: l'app può essere aperta e avere in uso il file vecchio
cp "$QUI/jwlinux.so" "$DEST/.jwlinux.nuovo" && mv "$DEST/.jwlinux.nuovo" "$DEST/jwlinux.so"
cp "$QUI/jwl-linux-fonts.conf" "$FONT/"
OPZIONI=(--filesystem=xdg-data/jwl-linux:ro
         --env=LD_PRELOAD="$DEST/jwlinux.so"
         --env=FONTCONFIG_FILE=/run/host/user-fonts/jwl-linux-fonts.conf)
if [ -e /proc/driver/nvidia/version ]; then
	echo "Scheda NVIDIA: i video saranno decodificati dal processore, per evitare un crash."
	OPZIONI+=(--env=LIBVA_DRIVER_NAME=nessuno)
fi
flatpak override --user "${OPZIONI[@]}" "$APP"

passo "JW Library"
if [ -n "$APK" ]; then
	# la sandbox non vede tutte le cartelle: passa dalla sua cache
	TMP=$HOME/.var/app/$APP/cache/jwl-linux
	mkdir -p "$TMP"
	trap 'rm -rf "$TMP"' EXIT
	cp "$APK" "$TMP/JWLibrary.${APK##*.}"
	flatpak run --command=apk-starter "$APP" --install "$TMP/JWLibrary.${APK##*.}"
elif flatpak run --command=apk-starter "$APP" --list 2>/dev/null | grep -q "$PACCHETTO"; then
	echo "Già installata."
else
	echo "Manca l'app. Scarica l'APK ufficiale (vedi README) e poi esegui:"
	echo "  ./installa.sh /percorso/JWLibrary.apk"
	exit 0
fi

passo "Fatto. Chiudi JW Library se è aperta e avviala dal menu delle applicazioni."
