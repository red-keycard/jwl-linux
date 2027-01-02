jwlinux.so: src/jwlinux.c src/proietta.inc src/scaricati.inc
	gcc -O2 -Wall -shared -fPIC -Wl,-z,relro,-z,now -s -o $@ $< -ldl

src/%.inc: src/%.js
	od -An -v -tu1 $< | sed 's/[0-9]\+/&,/g;$$s/,$$//' > $@
