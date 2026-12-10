# České zprávy. Klíče jako v lang/en.sh.
# Každý text je formát printf: %s je zástupný symbol, %% znak procenta.

# install.sh / uninstall.sh / calibrate.sh
T[run_install]='Spusťte prosím takto: sudo bash install.sh'
T[run_uninstall]='Spusťte prosím takto: sudo bash uninstall.sh [--purge]'
T[build_deps]='Nejprve prosím nainstalujte překladač C, pkg-config, vývojové soubory SANE a libusb a sane-utils.
Debian/Ubuntu: sudo apt install build-essential pkg-config libsane-dev libusb-1.0-0-dev sane-utils'
T[data_ok]='Python a programová data skeneru jsou v pořádku.'
T[installed]='Nainstalováno. Jednou proveďte kalibraci s bílým listem A4:
  položka nabídky „Kalibrovat HP Scanjet 200“  nebo  sudo hp200-calibrate all'
T[reconnect]='Pokud byl skener během instalace připojen, odpojte ho prosím a znovu připojte.'
T[profiles_kept]='Kalibrační profily zůstávají v /var/lib/hp200-sane (--purge je odstraní).'
T[removed]='Ovladač hp200 byl odstraněn. Ostatní backendy SANE zůstávají beze změny.'
T[install_first]='Nejprve prosím nainstalujte backend: sudo bash install.sh'

# hp200-calibrate
T[usage]='Použití: sudo hp200-calibrate [--yes] [300|600|1200|all]...
  300 dpi platí i pro 75-200 dpi. Výchozí: 300.'
T[need_root]='Jsou potřeba práva správce: sudo hp200-calibrate'
T[place_sheet]='Položte na sklo čistý, prázdný, bílý list A4 a zavřete víko.'
T[close_apps]='Zavřete jiné skenovací programy. Pro každé rozlišení proběhnou dva krátké průchody (%s dpi).'
T[press_enter]='Až budete připraveni, stiskněte Enter (Ctrl+C zruší): '
T[calibrating]='Kalibrace pro %s dpi ...'
T[cal_done]='Kalibrace uložena (%s dpi). Nyní můžete skenovat, např. v Skanlite, XSane nebo Simple Scan.'

# hp200-calibrate-gui (položka nabídky)
T[title]='Kalibrovat HP Scanjet 200'
T[choose]='Které rozlišení se má kalibrovat?'
T[resolution]='Rozlišení'
T[choice_all]='Vše: 300, 600 a 1200 dpi'
T[choice_300]='300 dpi (platí i pro 75-200 dpi)'
T[choice_600]='600 dpi'
T[choice_1200]='1200 dpi'
T[time_one]='asi 1 minuta'
T[time_all]='asi 3 minuty'
T[prepare]='Kalibrace pro %s dpi (%s)

Příprava:
  1.  Položte na sklo čistý, prázdný, bílý list A4.
  2.  Zavřete víko a nechte ho zavřené až do konce.
  3.  Ukončete jiné skenovací programy (např. Skanlite, XSane).

Po spuštění bude vyžádáno heslo správce.'
T[start]='Spustit kalibraci'
T[cancel]='Zrušit'
T[waiting]='Čekám na heslo správce ...'
T[progress]='Probíhá kalibrace pro %s dpi, vozík projede dvakrát ...'
T[failed]='Kalibrace selhala:'
T[close_window]='Stisknutím Enter zavřete okno.'
