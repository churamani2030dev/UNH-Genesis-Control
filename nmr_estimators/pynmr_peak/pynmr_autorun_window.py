"""Test helper (as pynmr_autorun.py) that first sets PyNMR's NMR window, e.g. the UNH +-200 kHz:
    python pynmr_autorun_window.py /path/to/jlab_pynmr TestSim 200 [delay_s]"""
import os, sys
repo, profile, hw_khz = os.path.abspath(sys.argv[1]), sys.argv[2], float(sys.argv[3])
delay = float(sys.argv[4]) if len(sys.argv) > 4 else 8
os.chdir(repo); sys.path.insert(0, repo)
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer
from gui.main_window import MainWindow

app = QApplication(sys.argv)
gui = MainWindow("pynmr_config.yaml", profile=profile); gui.show()

def press():
    rt = gui.run_tab
    if not rt.run_button.isEnabled() and rt.lock_button.isEnabled():
        rt.lock_button.click(); print("[autorun] Lock pressed", flush=True)
    if rt.run_button.isEnabled():
        gui.set_window(gui.config.channel["cent_freq"], hw_khz)
        print(f"[autorun] window {gui.config.channel['cent_freq']} MHz +- {gui.config.channel['mod_freq']} kHz", flush=True)
        rt.run_button.click(); print("[autorun] Run pressed", flush=True)
    else:
        print("[autorun] Run not enabled yet; retrying", flush=True); QTimer.singleShot(3000, press)
QTimer.singleShot(int(delay * 1000), press)
sys.exit(app.exec())
