#!/bin/bash
# Costruisce jwl-linux.flatpak: motore di APK Starter (versione fissata) + correzioni + avviatore per la sola JW Library.
# JW Library NON è inclusa: la scarica l'app da jw.org sul PC di chi la usa.
# Uso: flatpak/costruisci.sh [cartella di lavoro]
set -euo pipefail

ID=io.github.red_keycard.JwlLinux
VERSIONE=0.1.7
BASE=io.github.Jimbambuli.ApkStarter
BASE_COMMIT=65846efeac8edc0f8bac1919dfdf527f11ce6efeb7dbca7ba48f5ef21f05c2ea   # APK Starter 0.9.7
BASE_REF=https://jimbambuli.github.io/apk-starter/$BASE.flatpakref
ATL_COMMIT=2427ad4a3c83c96afd5a6ce98540f947cee5093d   # i sorgenti di quel motore, per le classi corrette
ATL_REPO=https://github.com/Jimbambuli/android_translation_layer.git
RUNTIME=org.gnome.Platform
RAMO=51
QUI=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
RADICE=$(dirname "$QUI")
LAVORO=$(mkdir -p "${1:-$RADICE/build}" && cd "${1:-$RADICE/build}" && pwd)
B=$LAVORO/app

errore() { echo "Errore: $*" >&2; exit 1; }

# il motore: da APK Starter se installato in quella versione, altrimenti scaricato in una cartella a parte
if [ "$(flatpak info --show-commit "$BASE" 2>/dev/null)" = "$BASE_COMMIT" ]; then
	MOTORE=$(flatpak info --show-location "$BASE")/files
else
	MOTORE=$LAVORO/motore/files
	if [ "$(cat "$LAVORO/motore/commit" 2>/dev/null)" != "$BASE_COMMIT" ]; then
		echo "Scarico il motore di APK Starter 0.9.7..."
		rm -rf "$LAVORO/motore" "$LAVORO/scarico"
		mkdir -p "$LAVORO/motore" "$LAVORO/scarico"
		(
			export FLATPAK_USER_DIR=$LAVORO/scarico
			flatpak install --user -y --noninteractive --no-deps --no-related "$BASE_REF"
			[ "$(flatpak info --user --show-commit "$BASE")" = "$BASE_COMMIT" ] ||
				flatpak update --user -y --noninteractive --no-deps --no-related --commit="$BASE_COMMIT" "$BASE"
			[ "$(flatpak info --user --show-commit "$BASE")" = "$BASE_COMMIT" ]
			cp -a "$(flatpak info --user --show-location "$BASE")/files" "$LAVORO/motore/files"
		) || errore "non riesco a ottenere APK Starter 0.9.7."
		echo "$BASE_COMMIT" > "$LAVORO/motore/commit"
		rm -rf "$LAVORO/scarico"
	fi
fi

if [ "$(git -C "$LAVORO/atl" rev-parse HEAD 2>/dev/null)" != "$ATL_COMMIT" ]; then
	echo "Scarico i sorgenti di Android Translation Layer..."
	rm -rf "$LAVORO/atl"
	git init -q "$LAVORO/atl"
	git -C "$LAVORO/atl" fetch -q --depth 1 "$ATL_REPO" "$ATL_COMMIT"
	git -C "$LAVORO/atl" checkout -q --detach FETCH_HEAD
fi

make -s -B -C "$RADICE"
rm -rf "$B" "$LAVORO/repo"
flatpak build-init "$B" "$ID" "$RUNTIME" "$RUNTIME" "$RAMO"
cp -a "$MOTORE/." "$B/files/"
cd "$B/files"
# solo il motore: niente finestra, voci di menu e metadati di APK Starter
rm -rf bin/apk-starter include lib/debug manifest.json share/app-info share/applications share/metainfo \
	share/icons share/locale share/runtime
"$RADICE/src/motore/compila.sh" "$LAVORO/atl" "$B/files" "$LAVORO/classi"
install -Dm755 "$QUI/jwl.py" bin/jwl-linux
install -Dm644 "$QUI/trasmetti.py" share/jwl-linux/trasmetti.py
install -Dm755 "$RADICE/jwlinux.so" lib/jwl-linux/jwlinux.so
install -Dm644 "$RADICE/jwl-linux-fonts.conf" share/jwl-linux/fonts.conf
install -Dm644 "$QUI/$ID.desktop" "share/applications/$ID.desktop"
install -Dm644 "$QUI/$ID.svg" "share/icons/hicolor/scalable/apps/$ID.svg"
install -Dm644 "$QUI/$ID.metainfo.xml" "share/metainfo/$ID.metainfo.xml"
install -Dm644 "$RADICE/LICENSE" "share/licenses/$ID/LICENSE"
install -Dm644 "$QUI/SORGENTI.md" "share/licenses/$ID/SORGENTI.md"
sed -i "s/<release version=\"[^\"]*\"/<release version=\"$VERSIONE\"/" "share/metainfo/$ID.metainfo.xml"

# permessi: quelli di APK Starter, senza sensori, Bluetooth, NFC, modem, impronte e cartelle personali
flatpak build-finish "$B" --command=jwl-linux \
	--share=network --share=ipc --socket=wayland --socket=fallback-x11 --socket=pulseaudio --device=dri \
	--filesystem=xdg-download \
	--filesystem=xdg-config/gtk-4.0:ro --filesystem=xdg-config/kdeglobals:ro --filesystem=xdg-config/kwinrc:ro \
	--filesystem=xdg-config/breezerc:ro --filesystem=xdg-config/gtk-3.0/assets:ro \
	--own-name='org.mpris.MediaPlayer2.*' --talk-name=org.freedesktop.secrets \
	--system-talk-name=org.freedesktop.NetworkManager
flatpak build-export --no-update-summary "$LAVORO/repo" "$B" stable
flatpak build-update-repo "$LAVORO/repo"
flatpak build-bundle --runtime-repo=https://dl.flathub.org/repo/flathub.flatpakrepo \
	"$LAVORO/repo" "$LAVORO/jwl-linux-$VERSIONE.flatpak" "$ID" stable
ls -lh "$LAVORO/jwl-linux-$VERSIONE.flatpak"
