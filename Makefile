# HP Scanjet 200 SANE backend.
#   make && sudo make install                     (PREFIX=/usr/local)
#   make PREFIX=/usr && make install PREFIX=/usr DESTDIR=pkg UDEVDIR=/usr/lib/udev/rules.d
# Paths that the system fixes (SANE backends, SANE configuration, polkit) do
# not follow PREFIX: SANE and polkit only look there.
CC ?= cc
CFLAGS ?= -O2 -Wall -Wextra
PREFIX ?= /usr/local
BINDIR ?= $(PREFIX)/bin
DATADIR ?= $(PREFIX)/share/hp200-sane
APPDIR ?= $(PREFIX)/share/applications
STATEDIR ?= /var/lib/hp200-sane
PYTHON ?= /usr/bin/python3
SANE_CONFDIR ?= /etc/sane.d
UDEVDIR ?= /etc/udev/rules.d
POLKITDIR ?= /usr/share/polkit-1/actions
# Directory SANE loads backends from, e.g. /usr/lib/x86_64-linux-gnu/sane,
# /usr/lib64/sane or /usr/lib/sane.
SANE_LIBDIR ?= $(shell d=$$(pkg-config --variable=libdir sane-backends 2>/dev/null); \
  if [ -z "$$d" ]; then m=$$($(CC) -print-multiarch 2>/dev/null); \
    if [ -n "$$m" ] && [ -d /usr/lib/$$m/sane ]; then d=/usr/lib/$$m; \
    elif [ -d /usr/lib64/sane ]; then d=/usr/lib64; else d=/usr/lib; fi; fi; echo $$d/sane)

SUBST = sed -e 's|@DATADIR@|$(DATADIR)|g' -e 's|@BINDIR@|$(BINDIR)|g' \
  -e 's|@STATEDIR@|$(STATEDIR)|g' -e 's|@PYTHON@|$(PYTHON)|g'
CONFIG = $(PYTHON) $(DATADIR)

all: libsane-hp200.so.1

# Rebuild when the compiled-in paths change.
.build-config: FORCE
	@echo '$(CONFIG)' | cmp -s - $@ || echo '$(CONFIG)' > $@

libsane-hp200.so.1: hp200.c .build-config
	$(CC) $(CFLAGS) -std=c99 -fPIC -shared '-DHP200_BRIDGE="$(DATADIR)/sane_bridge.py"' \
	  '-DHP200_PYTHON="$(PYTHON)"' $(LDFLAGS) -o $@ $< -Wl,-soname,libsane-hp200.so.1 -lusb-1.0

install: all
	install -d -m 755 $(DESTDIR)$(DATADIR)/data $(DESTDIR)$(DATADIR)/lang $(DESTDIR)$(BINDIR) $(DESTDIR)$(APPDIR) \
	  $(DESTDIR)$(SANE_LIBDIR) $(DESTDIR)$(SANE_CONFDIR)/dll.d $(DESTDIR)$(UDEVDIR) \
	  $(DESTDIR)$(POLKITDIR) $(DESTDIR)$(STATEDIR)
	install -m 644 driver/scanjet200.py driver/sane_bridge.py lang.sh LICENSE UPSTREAM.txt \
	  $(DESTDIR)$(DATADIR)/
	install -m 644 lang/*.sh $(DESTDIR)$(DATADIR)/lang/
	install -m 644 driver/data/boot.json driver/data/hp_*.txt driver/data/hp_*.bin \
	  $(DESTDIR)$(DATADIR)/data/
	install -m 755 libsane-hp200.so.1 $(DESTDIR)$(SANE_LIBDIR)/
	ln -sf libsane-hp200.so.1 $(DESTDIR)$(SANE_LIBDIR)/libsane-hp200.so
	printf 'hp200\n' > $(DESTDIR)$(SANE_CONFDIR)/dll.d/hp200
	chmod 644 $(DESTDIR)$(SANE_CONFDIR)/dll.d/hp200
	install -m 644 70-hp200-sane.rules $(DESTDIR)$(UDEVDIR)/
	$(SUBST) scripts/hp200-calibrate.in > $(DESTDIR)$(BINDIR)/hp200-calibrate
	$(SUBST) scripts/hp200-calibrate-gui.in > $(DESTDIR)$(BINDIR)/hp200-calibrate-gui
	chmod 755 $(DESTDIR)$(BINDIR)/hp200-calibrate $(DESTDIR)$(BINDIR)/hp200-calibrate-gui
	$(SUBST) desktop/hp200-calibrate.desktop.in > $(DESTDIR)$(APPDIR)/hp200-calibrate.desktop
	$(SUBST) desktop/io.github.hp200sane.calibrate.policy.in \
	  > $(DESTDIR)$(POLKITDIR)/io.github.hp200sane.calibrate.policy
	chmod 644 $(DESTDIR)$(APPDIR)/hp200-calibrate.desktop \
	  $(DESTDIR)$(POLKITDIR)/io.github.hp200sane.calibrate.policy

# Calibration profiles in STATEDIR are kept: they belong to the scanner.
uninstall:
	rm -f $(DESTDIR)$(SANE_LIBDIR)/libsane-hp200.so.1 $(DESTDIR)$(SANE_LIBDIR)/libsane-hp200.so \
	  $(DESTDIR)$(SANE_CONFDIR)/dll.d/hp200 $(DESTDIR)$(UDEVDIR)/70-hp200-sane.rules \
	  $(DESTDIR)$(BINDIR)/hp200-calibrate $(DESTDIR)$(BINDIR)/hp200-calibrate-gui \
	  $(DESTDIR)$(APPDIR)/hp200-calibrate.desktop \
	  $(DESTDIR)$(POLKITDIR)/io.github.hp200sane.calibrate.policy
	rm -f $(DESTDIR)$(DATADIR)/scanjet200.py $(DESTDIR)$(DATADIR)/sane_bridge.py \
	  $(DESTDIR)$(DATADIR)/lang.sh $(DESTDIR)$(DATADIR)/LICENSE $(DESTDIR)$(DATADIR)/UPSTREAM.txt \
	  $(DESTDIR)$(DATADIR)/data/boot.json $(DESTDIR)$(DATADIR)/data/hp_*.txt \
	  $(DESTDIR)$(DATADIR)/data/hp_*.bin $(DESTDIR)$(DATADIR)/lang/*.sh
	rm -f $(DESTDIR)$(DATADIR)/__pycache__/scanjet200.*.pyc $(DESTDIR)$(DATADIR)/__pycache__/sane_bridge.*.pyc
	-rmdir $(DESTDIR)$(DATADIR)/__pycache__ $(DESTDIR)$(DATADIR)/data \
	  $(DESTDIR)$(DATADIR)/lang $(DESTDIR)$(DATADIR) 2>/dev/null

clean:
	rm -f libsane-hp200.so.1 .build-config tests/backend-test.so

test: tests/backend-test.so
	python3 -m unittest discover -s tests -p 'test_backend.py' -v
tests/backend-test.so: hp200.c
	$(CC) $(CFLAGS) -std=c99 -fPIC -shared -DHP200_TEST '-DHP200_BRIDGE="$(CURDIR)/tests/fixture.py"' -o $@ $<

.PHONY: all install uninstall clean test FORCE
