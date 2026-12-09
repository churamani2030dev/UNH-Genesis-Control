"""Test helper: start the real PyNMR GUI (unh branch) in a profile and press Lock + Run, so events stream without
manual clicks.   python pynmr_autorun.py /path/to/jlab_pynmr TestSim [delay_s]"""
import os, sys
repo, profile = os.path.abspath(sys.argv[1]), sys.argv[2]
delay = float(sys.argv[3]) if len(sys.argv) > 3 else 8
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
        rt.run_button.click(); print("[autorun] Run pressed", flush=True)
    else:
        print("[autorun] Run not enabled yet; retrying", flush=True); QTimer.singleShot(3000, press)
QTimer.singleShot(int(delay * 1000), press)
sys.exit(app.exec())
