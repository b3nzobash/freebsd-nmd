# libnmstub.so.0: libnm symbols plasma-nm links against that
# networkmanager-shim does not provide.
CFLAGS+=	-O2 -fPIC -Wall `pkg-config --cflags glib-2.0`
LIBS=		`pkg-config --libs glib-2.0`
PREFIX?=	/usr/local

libnmstub.so.0: libnm-stub.c
	${CC} ${CFLAGS} -shared -Wl,-soname,libnmstub.so.0 -o ${.TARGET} libnm-stub.c ${LIBS}

install: libnmstub.so.0
	install -m 755 libnmstub.so.0 ${PREFIX}/lib/libnmstub.so.0
	ln -sf libnmstub.so.0 ${PREFIX}/lib/libnmstub.so

clean:
	rm -f libnmstub.so.0
