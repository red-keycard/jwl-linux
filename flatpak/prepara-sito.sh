#!/bin/bash
# Prepara l'archivio firmato da cui Flatpak prende gli aggiornamenti, e il pacchetto che vi si collega.
# Non pubblica nulla: il risultato è in <cartella di lavoro>/sito (ramo gh-pages) e jwl-linux-<versione>.flatpak.
# Prima: flatpak/costruisci.sh. Uso: CHIAVE=<impronta GPG> flatpak/prepara-sito.sh [cartella di lavoro]
set -euo pipefail

ID=io.github.red_keycard.JwlLinux
SITO_URL=${SITO_URL:-https://red-keycard.github.io/jwl-linux}
FLATHUB=https://dl.flathub.org/repo/flathub.flatpakrepo
QUI=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
LAVORO=$(cd "${1:-$(dirname "$QUI")/build}" && pwd)
VERSIONE=$(sed -n 's/^VERSIONE=//p' "$QUI/costruisci.sh")
SITO=$LAVORO/sito
REPO=$SITO/repo
PUBBLICA=$LAVORO/chiave-pubblica.gpg
: "${CHIAVE:?indica l\'impronta della chiave GPG del progetto}"

[ -d "$LAVORO/repo/objects" ] || { echo "Errore: esegui prima flatpak/costruisci.sh" >&2; exit 1; }
gpg --batch --yes --output "$PUBBLICA" --export "$CHIAVE"
[ -s "$PUBBLICA" ] || { echo "Errore: chiave non trovata" >&2; exit 1; }

mkdir -p "$SITO"
# git non conserva le cartelle vuote, ma l'archivio le vuole
mkdir -p "$REPO"/{extensions,objects,state,tmp/cache,refs/{heads,mirrors,remotes}}
[ -f "$REPO/config" ] || printf '[core]\nrepo_version=1\nmode=archive-z2\n' > "$REPO/config"
# stessi file del pacchetto appena costruito, accodati alla versione precedente e firmati
flatpak build-commit-from --no-update-summary --src-repo="$LAVORO/repo" --gpg-sign="$CHIAVE" \
	--subject="jwl-linux $VERSIONE" "$REPO" "app/$ID/x86_64/stable"
flatpak build-update-repo --title="jwl-linux" --homepage=https://github.com/red-keycard/jwl-linux \
	--default-branch=stable --gpg-sign="$CHIAVE" --prune --prune-depth=3 "$REPO"

touch "$SITO/.nojekyll"
cat > "$SITO/index.html" <<HTML
<!DOCTYPE html><html lang="it"><meta charset="utf-8"><title>jwl-linux</title>
<meta http-equiv="refresh" content="0; url=https://github.com/red-keycard/jwl-linux">
<a href="https://github.com/red-keycard/jwl-linux">jwl-linux</a></html>
HTML
cat > "$SITO/jwl-linux.flatpakref" <<REF
[Flatpak Ref]
Name=$ID
Branch=stable
Title=jwl-linux
Url=$SITO_URL/repo/
Homepage=https://github.com/red-keycard/jwl-linux
RuntimeRepo=$FLATHUB
IsRuntime=false
GPGKey=$(base64 -w0 "$PUBBLICA")
REF
flatpak build-bundle --repo-url="$SITO_URL/repo/" --gpg-keys="$PUBBLICA" --runtime-repo="$FLATHUB" \
	"$REPO" "$LAVORO/jwl-linux-$VERSIONE.flatpak" "$ID" stable
echo "Pronto: jwl-linux $VERSIONE, sito $(du -sh "$SITO" | cut -f1)"
