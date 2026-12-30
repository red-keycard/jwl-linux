jwlinux.so: src/jwlinux.c
	gcc -O2 -Wall -shared -fPIC -Wl,-z,relro,-z,now -s -o $@ $< -ldl
