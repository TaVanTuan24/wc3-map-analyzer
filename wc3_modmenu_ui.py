# -*- coding: utf-8 -*-
"""wc3_modmenu_ui.py - Tab "🎮 Mod Menu" (PySide6): chon phien ban WC3, phim tat, xem truoc so item/unit, xuat map."""
import os
import traceback

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFileDialog, QFrame, QGridLayout, QHBoxLayout,
                               QLabel, QLineEdit, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget)

import wc3_modmenu as mm

HELP_1311 = (
    "1.31.1 (Frame UI): bấm phím tắt (mặc định F7) hoặc gõ -mod để bật/tắt cửa sổ Mod Menu.\n"
    "• Tab Chỉ số (unit đang chọn): HP tối đa, Mana tối đa, Sát thương cơ bản, Tốc độ đánh (hồi đòn), Giáp, "
    "Tốc độ chạy, STR/AGI/INT/Level (chỉ Hero) - nút -/+ theo Bước hoặc nhập số rồi Đặt/Enter.\n"
    "• Tab Item / Unit: toàn bộ item/unit của map, 10 dòng/trang, ô lọc theo tên hoặc rawcode; bấm 1 dòng để tạo "
    "tại vị trí unit đang chọn (Unit: chọn chủ Người chơi / Neutral Hostile / Neutral Passive).\n"
    "• Chat: -mod item <từ khóa> · -mod unit <từ khóa> · -mod str/agi/int/lvl/ms/hp/mp/dmg/cd/armor <số>")
HELP_127 = (
    "1.27 DZ (Dialog): bấm ESC hoặc gõ -mod để mở menu Dialog.\n"
    "• Chỉ số (1.27 làm được): STR/AGI/INT/Level (Hero), Tốc độ chạy, hồi đầy HP & Mana; chat -mod hp/mp <số> "
    "đặt HP/Mana hiện tại. (HP/Mana tối đa, sát thương, tốc độ đánh, giáp cần native Blz* của 1.31.1.)\n"
    "• Item / Unit: 7 dòng/trang; lọc bằng chat -mod item <từ khóa> / -mod unit <từ khóa>; bấm để tạo tại unit đang chọn.")


class _ExportWorker(QThread):
    done = Signal(object)
    failed = Signal(str)
    logline = Signal(str)

    def __init__(self, kwargs, parent=None):
        super().__init__(parent)
        self.kwargs = kwargs

    def run(self):
        try:
            rep = mm.export(log=self.logline.emit, **self.kwargs)
            self.done.emit(rep)
        except mm.ModMenuError as e:
            self.failed.emit(str(e))
        except Exception as e:  # noqa: BLE001
            self.failed.emit("%s\n%s" % (e, traceback.format_exc()))


class ModMenuTab(QWidget):
    def __init__(self, main=None):
        super().__init__()
        self.main = main
        self.map_path = None
        self.res = None
        self.worker = None
        self.last_report = None
        self.script_error = None
        self._out_auto = True
        self.setStyleSheet("QLabel { color: #e9dcbc; } QLabel#mmTitle { color: #f0c860; font-size: 18px; "
                           "font-weight: 600; } QLabel#mmCounts { color: #f4e4b0; font-weight: 600; }")
        v = QVBoxLayout(self)
        v.setContentsMargins(22, 14, 22, 12)
        v.setSpacing(10)
        title = QLabel("Mod Menu trong game")
        title.setObjectName("mmTitle")
        v.addWidget(title)
        sub = QLabel("Nhúng menu sửa chỉ số unit đang chọn + tạo item/unit vào bản sao của map (map gốc không bị sửa). "
                     "Chỉ dành cho chơi solo / test map JASS đọc được war3map.j.")
        sub.setWordWrap(True)
        v.addWidget(sub)

        box = QFrame()
        g = QGridLayout(box)
        g.setContentsMargins(0, 4, 0, 4)
        g.setHorizontalSpacing(10)
        g.setVerticalSpacing(8)
        self.ver = QComboBox()
        for key in ("1311", "127"):
            self.ver.addItem(mm.VERSIONS[key]["label"], key)
        self.hotkey = QComboBox()
        for k in mm.HOTKEYS:
            self.hotkey.addItem(k, k)
        self.hotkey.setCurrentIndex(list(mm.HOTKEYS).index(mm.DEFAULT_HOTKEY))
        self.hk_note = QLabel("")
        self.builtin = QCheckBox("Thêm item/unit gốc của WC3 (không chỉ object của map)")
        self.ascii = QCheckBox("Chữ trong menu không dấu (nếu font game không hiện được tiếng Việt)")
        self.counts = QLabel("Chưa mở map")
        self.counts.setObjectName("mmCounts")
        self.out = QLineEdit()
        self.out.setPlaceholderText("<thư mục output>/<tên map>_MOD_1311.w3x")
        self.out.textEdited.connect(self._out_edited)
        self.browse = QPushButton("Chọn…")
        self.browse.clicked.connect(self._browse)
        g.addWidget(QLabel("Phiên bản WC3"), 0, 0)
        g.addWidget(self.ver, 0, 1)
        g.addWidget(QLabel("Phím tắt bật/tắt"), 1, 0)
        hk = QHBoxLayout()
        hk.addWidget(self.hotkey)
        hk.addWidget(self.hk_note, 1)
        g.addLayout(hk, 1, 1)
        g.addWidget(self.builtin, 2, 1)
        g.addWidget(self.ascii, 3, 1)
        g.addWidget(QLabel("Danh mục"), 4, 0)
        g.addWidget(self.counts, 4, 1)
        g.addWidget(QLabel("Map xuất ra"), 5, 0)
        oh = QHBoxLayout()
        oh.addWidget(self.out, 1)
        oh.addWidget(self.browse)
        g.addLayout(oh, 5, 1)
        g.setColumnStretch(1, 1)
        v.addWidget(box)

        bh = QHBoxLayout()
        self.export_btn = QPushButton("Xuất map có Mod Menu")
        self.export_btn.setObjectName("primary")
        self.export_btn.clicked.connect(lambda: self.do_export())
        self.open_btn = QPushButton("Mở thư mục")
        self.open_btn.setEnabled(False)
        self.open_btn.clicked.connect(self._open_folder)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        bh.addWidget(self.export_btn)
        bh.addWidget(self.open_btn)
        bh.addWidget(self.status, 1)
        v.addLayout(bh)
        self.help = QLabel("")
        self.help.setWordWrap(True)
        self.help.setTextInteractionFlags(Qt.TextSelectableByMouse)
        v.addWidget(self.help)
        self.logv = QPlainTextEdit()
        self.logv.setReadOnly(True)
        self.logv.setPlaceholderText("Kết quả xuất map sẽ hiện ở đây")
        v.addWidget(self.logv, 1)

        self.ver.currentIndexChanged.connect(self._opts_changed)
        self.builtin.toggled.connect(lambda _on: self.refresh_counts())
        self._builtin_ok = mm._builtin_recs("item") is not None
        if not self._builtin_ok:
            self.builtin.setEnabled(False)
            self.builtin.setToolTip("Không có assets/wc3_builtin.zip")
        self._opts_changed()
        self._set_enabled(False)

    # ---- trang thai
    def version(self):
        return self.ver.currentData()

    def _set_enabled(self, on):
        for w in (self.export_btn, self.out, self.browse):
            w.setEnabled(bool(on))

    def _opts_changed(self, *_):
        is1311 = self.version() == "1311"
        self.hotkey.setEnabled(is1311)
        self.hk_note.setText("" if is1311 else "1.27: mở bằng ESC hoặc chat -mod")
        self.help.setText(HELP_1311 if is1311 else HELP_127)
        if self._out_auto and self.map_path:
            self.out.setText(self._default_out())
        self.refresh_counts()

    def _default_out(self):
        root = None
        od = getattr(self.res, "output_dir", None)
        if od:
            root = os.path.dirname(os.path.abspath(od))
        return mm.default_out_path(self.map_path, self.version(), root)

    def _out_edited(self, _t):
        self._out_auto = False

    def set_map(self, map_path, res, log=None):
        self.map_path = map_path
        self.res = res
        self._out_auto = True
        self.logv.clear()
        self.open_btn.setEnabled(False)
        try:
            mm.check_script(res)
            self.script_error = None
        except mm.ModMenuError as e:
            self.script_error = str(e)
        self.out.setText(self._default_out() if map_path else "")
        self.refresh_counts()
        if self.script_error:
            self._set_enabled(False)
            self.status.setText("✖ " + self.script_error)
        else:
            self._set_enabled(True)
            self.status.setText("")

    def refresh_counts(self):
        if self.res is None:
            self.counts.setText("Chưa mở map")
            return None
        try:
            cat = mm.build_catalog(self.res, include_builtin=self.builtin.isChecked(), version=self.version())
        except Exception as e:  # noqa: BLE001
            self.counts.setText("Lỗi đọc danh mục: %s" % e)
            return None
        c = cat["counts"]
        txt = "Item: %d · Unit: %d" % (len(cat["item"]), len(cat["unit"]))
        if cat["builtin_used"]:
            txt += "  (của map: %d item / %d unit; gốc WC3: %d item / %d unit)" % (
                c["item"]["map"], c["unit"]["map"], c["item"]["builtin"], c["unit"]["builtin"])
        if cat["warnings"]:
            txt += "\n" + "\n".join("⚠ " + w for w in cat["warnings"])
        self.counts.setText(txt)
        return cat

    # ---- xuat
    def _browse(self):
        p, _ = QFileDialog.getSaveFileName(self, "Lưu map có Mod Menu", self.out.text() or "",
                                           "Warcraft 3 Map (*.w3x *.w3m)")
        if p:
            self.out.setText(p)
            self._out_auto = False

    def export_kwargs(self):
        return dict(map_path=self.map_path, version=self.version(), hotkey=self.hotkey.currentData(),
                    include_builtin=self.builtin.isChecked() and self._builtin_ok, out_path=self.out.text().strip() or None,
                    ascii_ui=self.ascii.isChecked(), res=self.res)

    def do_export(self, sync=False):
        if not self.map_path or self.res is None or self.worker is not None:
            return None
        kw = self.export_kwargs()
        self.logv.clear()
        self.status.setText("Đang xuất…")
        self._set_enabled(False)
        if sync:
            try:
                rep = mm.export(log=self._log, **kw)
            except mm.ModMenuError as e:
                self._failed(str(e))
                return None
            self._done(rep)
            return rep
        self.worker = _ExportWorker(kw, self)
        self.worker.logline.connect(self._log)
        self.worker.done.connect(self._done)
        self.worker.failed.connect(self._failed)
        self.worker.finished.connect(self._worker_end)
        self.worker.start()
        return None

    def _worker_end(self):
        w, self.worker = self.worker, None
        if w is not None:
            w.deleteLater()

    def _log(self, msg):
        self.logv.appendPlainText(str(msg))

    def _done(self, rep):
        self.last_report = rep
        self._set_enabled(True)
        self.open_btn.setEnabled(True)
        self.logv.appendPlainText("")
        self.logv.appendPlainText(mm.format_report(rep))
        self.status.setText("✔ Đã xuất %s" % os.path.basename(rep["out_path"]))
        if self.main is not None and hasattr(self.main, "log"):
            try:
                self.main.log("[+] Mod Menu: %s" % rep["out_path"])
            except Exception:  # noqa: BLE001
                pass

    def _failed(self, msg):
        self._set_enabled(not getattr(self, "script_error", None))
        self.logv.appendPlainText("[!] " + msg)
        self.status.setText("✖ " + msg.splitlines()[0])

    def _open_folder(self):
        if self.last_report:
            d = os.path.dirname(os.path.abspath(self.last_report["out_path"]))
            try:
                import wc3_rpg_analyzer
                wc3_rpg_analyzer.open_folder(d)
            except Exception:  # noqa: BLE001
                pass

    def shutdown(self, timeout_ms=3000):
        if self.worker is not None and self.worker.isRunning():
            self.worker.wait(timeout_ms)


def _demo():  # pragma: no cover - chay tay: python wc3_modmenu_ui.py
    app = QApplication.instance() or QApplication([])
    w = ModMenuTab()
    w.resize(900, 640)
    w.show()
    app.exec()


if __name__ == "__main__":  # pragma: no cover
    _demo()
