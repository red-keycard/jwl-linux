#!/bin/bash
# Aggiunge al motore le classi corrette di Android Translation Layer (atl.patch), davanti alle originali: la prima
# trovata vince, il resto di api-impl.jar resta identico.
# Uso: compila.sh SORGENTI_ATL CARTELLA_FILES_DEL_MOTORE CARTELLA_DI_LAVORO   (servono git, python3 e un JDK)
set -euo pipefail
QUI=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
ATL=$(realpath "$1"); FILES=$(realpath "$2"); L=$3
JAR=$FILES/lib/java/dex/android_translation_layer/api-impl.jar
rm -rf "$L"; mkdir -p "$L"/{src,annotazioni,classi,dex}; L=$(realpath "$L")
command -v javac >/dev/null || { echo "Errore: serve un JDK (pacchetto default-jdk-headless)." >&2; exit 1; }

# solo i file toccati dalla correzione; gli altri si leggono dai sorgenti originali
sed -n 's#^+++ b/src/api-impl/##p' "$QUI/atl.patch" | while read -r f; do
	install -D "$ATL/src/api-impl/$f" "$L/src/src/api-impl/$f"
done
(cd "$L/src" && patch -s -p1 --fuzz=0 < "$QUI/atl.patch")
python3 "$QUI/abbozzi.py" "$L/base.jar" "$FILES"/lib/java/dex/art/*.jar
opzioni=(-nowarn -proc:none -implicit:none -source 8 -target 8 -XDignore.symbol.file)
javac "${opzioni[@]}" -d "$L/annotazioni" "$QUI/UnsupportedAppUsage.java" 2>"$L/javac.log" || { cat "$L/javac.log" >&2; exit 1; }
find "$L/src" -name '*.java' -print0 | xargs -0 javac "${opzioni[@]}" -cp "$L/annotazioni:$L/base.jar" \
	-sourcepath "$L/src/src/api-impl:$ATL/src/api-impl" -d "$L/classi" 2>"$L/javac.log" || { cat "$L/javac.log" >&2; exit 1; }
(cd "$L/classi" && java -cp "$FILES/lib/java/dx.jar" com.android.dx.command.Main --dex --min-sdk-version=26 \
	--output="$L/dex/classes.dex" .)
python3 - "$JAR" "$L/dex/classes.dex" "$L/api-impl.jar" <<'P'
import re, sys, zipfile
vecchio, dex, nuovo = sys.argv[1:]
with zipfile.ZipFile(vecchio) as o, zipfile.ZipFile(nuovo, "w", zipfile.ZIP_DEFLATED) as n:
    def scrivi(nome, dati):
        n.writestr(zipfile.ZipInfo(nome, (2026, 1, 1, 0, 0, 0)), dati, zipfile.ZIP_DEFLATED)
    scrivi("classes.dex", open(dex, "rb").read())
    for i in o.infolist():
        m = re.fullmatch(r"classes(\d*)\.dex", i.filename)
        if not i.is_dir():
            scrivi(f"classes{int(m[1] or 1) + 1}.dex" if m else i.filename, o.read(i))
P
rm -f "$JAR"; install -m644 "$L/api-impl.jar" "$JAR"
echo "Motore: $(find "$L/classi" -name '*.class' | wc -l) classi corrette"
