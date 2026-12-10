# Deutsche Meldungen. Schlüssel wie in lang/en.sh.
# Jeder Text ist ein printf-Format: %s ist ein Platzhalter, %% ein Prozentzeichen.

# install.sh / uninstall.sh / calibrate.sh
T[run_install]='Bitte so starten: sudo bash install.sh'
T[run_uninstall]='Bitte so starten: sudo bash uninstall.sh [--purge]'
T[build_deps]='Bitte zuerst einen C-Compiler, pkg-config, die Entwicklungsdateien von SANE und libusb sowie sane-utils installieren.
Debian/Ubuntu: sudo apt install build-essential pkg-config libsane-dev libusb-1.0-0-dev sane-utils'
T[data_ok]='Python und die Scanner-Programmdaten sind in Ordnung.'
T[installed]='Installiert. Einmal mit einem weißen A4-Blatt kalibrieren:
  Menüeintrag „HP Scanjet 200 kalibrieren“  oder  sudo hp200-calibrate all'
T[reconnect]='War der Scanner während der Installation angeschlossen, ihn bitte einmal aus- und wieder einstecken.'
T[profiles_kept]='Die Kalibrierprofile bleiben in /var/lib/hp200-sane erhalten (--purge entfernt sie).'
T[removed]='Der Treiber hp200 wurde entfernt. Andere SANE-Backends bleiben unberührt.'
T[install_first]='Bitte zuerst das Backend installieren: sudo bash install.sh'

# hp200-calibrate
T[usage]='Aufruf: sudo hp200-calibrate [--yes] [300|600|1200|all]...
  300 dpi gilt auch für 75-200 dpi. Standard: 300.'
T[need_root]='Dafür sind Administratorrechte nötig: sudo hp200-calibrate'
T[place_sheet]='Ein sauberes, leeres, weißes A4-Blatt auf das Glas legen und den Deckel schließen.'
T[close_apps]='Andere Scanprogramme schließen. Je Auflösung folgen zwei kurze Durchläufe (%s dpi).'
T[press_enter]='Enter drücken, sobald alles bereit ist (Strg+C bricht ab): '
T[calibrating]='Kalibrierung für %s dpi ...'
T[cal_done]='Kalibrierung gespeichert (%s dpi). Jetzt kann gescannt werden, z. B. mit Skanlite, XSane oder Simple Scan.'

# hp200-calibrate-gui (Menüeintrag)
T[title]='HP Scanjet 200 kalibrieren'
T[choose]='Welche Auflösung soll kalibriert werden?'
T[resolution]='Auflösung'
T[choice_all]='Alle: 300, 600 und 1200 dpi'
T[choice_300]='300 dpi (gilt auch für 75-200 dpi)'
T[choice_600]='600 dpi'
T[choice_1200]='1200 dpi'
T[time_one]='etwa 1 Minute'
T[time_all]='etwa 3 Minuten'
T[prepare]='Kalibrierung für %s dpi (%s)

Vorbereitung:
  1.  Ein sauberes, leeres, weißes A4-Blatt auf das Glas legen.
  2.  Den Deckel schließen und bis zum Ende geschlossen lassen.
  3.  Andere Scanprogramme (z. B. Skanlite, XSane) beenden.

Nach dem Start wird das Administrator-Passwort abgefragt.'
T[start]='Kalibrierung starten'
T[cancel]='Abbrechen'
T[waiting]='Warte auf das Administrator-Passwort ...'
T[progress]='Kalibrierung für %s dpi läuft, der Schlitten fährt zweimal ...'
T[failed]='Die Kalibrierung ist fehlgeschlagen:'
T[close_window]='Enter drücken, um das Fenster zu schließen.'
