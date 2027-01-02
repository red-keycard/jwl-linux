jwlinux.so: src/jwlinux.c src/proietta.inc
	gcc -O2 -Wall -shared -fPIC -Wl,-z,relro,-z,now -s -o $@ $< -ldl

src/proietta.inc: src/proietta.js
	od -An -v -tu1 $< | sed 's/[0-9]\+/&,/g;$$s/,$$//' > $@
