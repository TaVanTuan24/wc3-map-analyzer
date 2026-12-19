#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WC3 RPG Map Analyzer v4.4 - diem vao chinh (GUI moi PySide6, phong cach Warcraft vang-den).

- `python wc3_rpg_analyzer.py`                 -> GUI moi (wc3_qt_gui.py); neu chua cai PySide6 -> GUI tkinter cu
- `python wc3_rpg_analyzer.py --tk`            -> ep dung GUI tkinter cu (wc3_rpg_analyzer_tk.py)
- `python wc3_rpg_analyzer.py --cli map.w3x`   -> CLI (giong wc3_extract.py)
- `python wc3_rpg_analyzer.py map.w3x`         -> CLI nhu v2 (ban .py); ban .exe: mo GUI va tu phan tich map
Ket qua luon o wc3_output/<ten_map>_data/ (ban .exe: thu muc wc3_output canh file exe).
"""
import os
import subprocess
import sys

import wc3_extract as ex

VERSION = "4.8"


def analyze_map(map_path, log_callback=None):
    """Tuong thich v2: -> (output_dir, script_text, report_text, "")."""
    res = ex.analyze(map_path, output_root=ex.default_output_root(), log=log_callback or print)
    if not res.files:
        return None, "", "", ""
    return res.output_dir, res.script_text, res.report_text, ""


def open_folder(path):
    path = os.path.abspath(path)
    if sys.platform.startswith("win"):
        os.startfile(path)  # noqa
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])


def __getattr__(name):
    # tuong thich nguoc: wc3_rpg_analyzer.AnalyzerGUI (tkinter) van dung duoc
    if name in ("AnalyzerGUI", "MAX_SCRIPT_CHARS"):
        import wc3_rpg_analyzer_tk as tkgui
        return getattr(tkgui, name)
    raise AttributeError(name)


def _cli_in_windowed_exe(argv):
    """Ban .exe --windowed khong co console: ghi log ra wc3_output/last_cli_log.txt."""
    root = ex.default_output_root()
    os.makedirs(root, exist_ok=True)
    logf = open(os.path.join(root, "last_cli_log.txt"), "w", encoding="utf-8")
    sys.stdout = sys.stderr = logf
    try:
        return ex.main(argv)
    finally:
        logf.close()


def qt_available():
    try:
        import PySide6.QtWidgets  # noqa: F401
        return True
    except Exception:
        return False


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    frozen = getattr(sys, "frozen", False)
    if argv and argv[0] == "--cli":
        if frozen and sys.stdout is None:
            return _cli_in_windowed_exe(argv[1:])
        return ex.main(argv[1:])
    if argv and not argv[0].startswith("-") and not frozen:
        return ex.main(argv)
    use_tk = "--tk" in argv
    argv = [a for a in argv if a != "--tk"]
    if not use_tk and qt_available():
        import wc3_qt_gui
        return wc3_qt_gui.run(argv)
    if not use_tk:
        print("[!] Chua cai PySide6 (pip install PySide6-Essentials) -> dung giao dien tkinter cu")
    import wc3_rpg_analyzer_tk as tkgui
    return tkgui.main(argv)


if __name__ == "__main__":
    sys.exit(main())
