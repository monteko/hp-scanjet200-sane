# English messages (reference for all languages).
# Each text is a printf format: %s is a placeholder, write %% for a percent sign.

# install.sh / uninstall.sh / calibrate.sh
T[run_install]='Please start it like this: sudo bash install.sh'
T[run_uninstall]='Please start it like this: sudo bash uninstall.sh [--purge]'
T[build_deps]='Please install a C compiler, pkg-config, the SANE and libusb development files and sane-utils first.
Debian/Ubuntu: sudo apt install build-essential pkg-config libsane-dev libusb-1.0-0-dev sane-utils'
T[data_ok]='Python and captured scanner programs are OK.'
T[installed]='Installed. Calibrate once with a white A4 sheet:
  menu entry "Calibrate HP Scanjet 200"  or  sudo hp200-calibrate all'
T[reconnect]='If the scanner was connected during the installation, unplug it and connect it again.'
T[profiles_kept]='The calibration profiles stay in /var/lib/hp200-sane (--purge removes them).'
T[removed]='The hp200 driver has been removed. Other SANE backends are not affected.'
T[install_first]='Please install the backend first: sudo bash install.sh'

# hp200-calibrate
T[usage]='Usage: sudo hp200-calibrate [--yes] [300|600|1200|all]...
  300 dpi is also used for 75-200 dpi. Default: 300.'
T[need_root]='Administrator rights are needed: sudo hp200-calibrate'
T[place_sheet]='Place a clean, blank, white A4 sheet on the glass and close the lid.'
T[close_apps]='Close other scanning programs. Two short passes run per resolution (%s dpi).'
T[press_enter]='Press Enter when ready (Ctrl+C cancels): '
T[calibrating]='Calibrating %s dpi ...'
T[cal_done]='Calibration saved (%s dpi). You can scan now, e.g. with Skanlite, XSane or Simple Scan.'

# hp200-calibrate-gui (menu entry)
T[title]='Calibrate HP Scanjet 200'
T[choose]='Which resolution should be calibrated?'
T[resolution]='Resolution'
T[choice_all]='All: 300, 600 and 1200 dpi'
T[choice_300]='300 dpi (also used for 75-200 dpi)'
T[choice_600]='600 dpi'
T[choice_1200]='1200 dpi'
T[time_one]='about 1 minute'
T[time_all]='about 3 minutes'
T[prepare]='Calibration of %s dpi (%s)

Preparation:
  1.  Place a clean, blank, white A4 sheet on the glass.
  2.  Close the lid and keep it closed until the end.
  3.  Close other scanning programs (e.g. Skanlite, XSane).

After the start the administrator password is requested.'
T[start]='Start calibration'
T[cancel]='Cancel'
T[waiting]='Waiting for the administrator password ...'
T[progress]='Calibrating %s dpi, the carriage moves twice ...'
T[failed]='The calibration failed:'
T[close_window]='Press Enter to close the window.'
