# -*- coding: utf-8 -*-
"""WC3 RPG Map Analyzer v4.7 - hop "✦ Cài đặt AI" (mo tu ⚙ Tuỳ chọn) + dong model gon dung tren trang Dich AI va
hop Quet ghep do. Backend: wc3_ai_settings.py. Key chi hien 4 ky tu cuoi, khong ghi vao map / log / file cai dat."""
import html
import os

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFrame,
                               QGridLayout, QHBoxLayout, QHeaderView, QInputDialog, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QMenu, QMessageBox, QPushButton, QSizePolicy, QSpinBox, QTabWidget,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

import wc3_ai_settings as A

GOLD = "#f2cf6b"
GOLD2 = "#c9a24a"
LINE = "#4d3c1c"
TEXT = "#efe3c4"
MUTED = "#8f7f5c"
RED = "#e0675a"
GREEN = "#8fbf6a"
AMBER = "#e8a23a"
BLUE = "#7fb2e0"
F_LABEL = "Alegreya SC"
F_MONO = "IBM Plex Mono"
F_SYM = "WC3 Symbols"

QSS_AI = """
#aiDlg { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #211809, stop:1 #100c07); }
#aiTitle { font-family: "%(label)s", "%(sym)s"; font-size: 18px; font-weight: 700; color: %(gold)s; }
#aiSec { font-family: "%(label)s", "%(sym)s"; font-size: 14px; font-weight: 700; color: %(gold2)s; }
#aiSub { font-size: 12px; color: %(muted)s; }
#aiVal { font-family: "%(mono)s", "%(sym)s"; font-size: 13px; color: %(text)s; }
#aiTask { border: 1px solid #8a6b2c; border-radius: 5px; background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #1d160c, stop:1 #110d08); }
#aiTask QLabel, #aiLine QLabel { background: transparent; }
#aiTaskTitle { font-family: "%(label)s", "%(sym)s"; font-size: 16px; font-weight: 700; color: %(gold)s; }
#aiLine { border: 1px solid #8a6b2c; border-radius: 4px; background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #21180a, stop:1 #140f08); }
#aiLineK { font-family: "%(label)s", "%(sym)s"; font-size: 14px; font-weight: 700; color: #e0bb5c; }
#aiNote { border: 1px solid #2d5a8a; background: #0d1a28; color: #a9d2ff; border-radius: 4px; padding: 5px 9px; font-size: 12px; }
QListWidget#aiAcc { background: #0a0805; border: 1px solid %(line)s; font-size: 14px; outline: 0; }
QListWidget#aiAcc::item { padding: 6px 6px; border-bottom: 1px solid #241b0e; color: %(text)s; }
QListWidget#aiAcc::item:selected { background: #2a1f0d; color: %(gold)s; border-left: 3px solid %(gold)s; }
QTableWidget#aiModels { font-size: 13px; background: #0b0906; gridline-color: #2a2012; border: 1px solid %(line)s;
  selection-background-color: #3d2c12; selection-color: #fff3d6; }
QSpinBox, QDoubleSpinBox { background: #0a0805; border: 1px solid #5a4620; border-radius: 3px; padding: 3px 6px;
  color: %(text)s; font-family: "%(mono)s"; font-size: 13px; }
QSpinBox:focus, QDoubleSpinBox:focus { border-color: %(gold2)s; }
QSpinBox::up-button, QDoubleSpinBox::up-button, QSpinBox::down-button, QDoubleSpinBox::down-button { width: 14px; background: #1c150b; border: none; }
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow { image: none; border-left: 4px solid transparent; border-right: 4px solid transparent; border-bottom: 5px solid %(gold2)s; width: 0; height: 0; }
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow { image: none; border-left: 4px solid transparent; border-right: 4px solid transparent; border-top: 5px solid %(gold2)s; width: 0; height: 0; }
QSpinBox:disabled, QDoubleSpinBox:disabled { color: %(muted)s; background: #15110a; }
""" % dict(label=F_LABEL, sym=F_SYM, mono=F_MONO, gold=GOLD, gold2=GOLD2, line=LINE, muted=MUTED, text=TEXT)


def lbl(text="", obj=None, wrap=False, rich=False):
    w = QLabel(text)
    if obj:
        w.setObjectName(obj)
    if wrap:
        w.setWordWrap(True)
    if rich:
        w.setTextFormat(Qt.RichText)
    return w


def _btn(text, obj="small", slot=None):
    b = QPushButton(text)
    if obj:
        b.setObjectName(obj)
    if slot:
        b.clicked.connect(slot)
    return b


def _selftest():
    import sys
    return "--selftest" in " ".join(sys.argv)


class _Bus(QObject):
    changed = Signal()


_BUS = []


def bus():
    if not _BUS:
        _BUS.append(_Bus())
    return _BUS[0]


def open_dialog(parent=None, page=0, modal=True):
    """mo hop Cai dat AI. -> dialog (modal=False: tra ve ngay, de chup man hinh trong selftest)"""
    dlg = AiSettingsDialog(parent, page=page)
    if not modal:
        dlg.show()
        return dlg
    dlg.exec()
    return dlg


# ================================================================================================ dong model gon
class ModelLine(QFrame):
    """'✦ Model dịch: DeepSeek · model · key ••••c3d4 · giá … · dự phòng: …  [⚙ Đổi trong Cài đặt AI]  [mock]'"""
    changed = Signal()

    def __init__(self, task, parent=None, mock_text="Chế độ thử (mock)", compact=False):
        super().__init__(parent)
        self.task = task
        self.compact = compact
        self.setObjectName("aiLine")
        self.setStyleSheet(QSS_AI)
        self.keys = A.AccountKeys()
        t = A.TASKS[task]
        lay = QVBoxLayout(self) if compact else QHBoxLayout(self)
        lay.setContentsMargins(10, 5, 10, 5)
        lay.setSpacing(4 if compact else 10)
        self.k = lbl("%s Model %s" % (t["sym"], "dịch" if task == "translate" else "quét"), "aiLineK")
        self.v = lbl("", "aiVal", wrap=compact, rich=True)
        self.v.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.btn = _btn("⚙ Đổi trong Cài đặt AI", "small", self.open_settings)
        self.mock = QCheckBox(mock_text)
        if compact:
            top = QHBoxLayout()
            top.addWidget(self.k)
            top.addStretch(1)
            lay.addLayout(top)
            lay.addWidget(self.v)
            self.v.setStyleSheet("font-size: 12px;")
            self.v.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.MinimumExpanding)
            self.v.setMinimumWidth(200)
            bot = QHBoxLayout()
            bot.addWidget(self.btn)
            bot.addStretch(1)
            lay.addLayout(bot)
            lay.addWidget(self.mock)
        else:
            lay.addWidget(self.k)
            lay.addWidget(self.v, 1)
            lay.addWidget(self.btn)
            lay.addWidget(self.mock)
        bus().changed.connect(self.refresh)
        self.refresh()

    def settings(self):
        return A.AiSettings.load()

    def refresh(self):
        s = self.settings()
        d = s.describe(self.task, self.keys)
        p, f = d.get("primary"), d.get("fallback")
        if not p:
            self.v.setText("<span style='color:%s'>chưa chọn model</span>" % RED)
        else:
            kc = {"saved": GREEN, "nokey": GREEN, "none": RED, "bad": RED}.get(p["key_code"], MUTED)
            parts = ["<b style='color:%s'>%s</b> · <span style='color:%s'>%s</span>" % (TEXT, html.escape(p["label"]), GOLD,
                                                                                    html.escape(p["model"])),
                     "<span style='color:%s'>● %s</span>" % (kc, html.escape(p["key"]))]
            if not A.is_cli(p["type"]):
                parts.append("<span style='color:%s'>giá %s / %s USD·1M</span>" % (MUTED, A.fmt_usd(p["price_in"]),
                                                                                A.fmt_usd(p["price_out"])))
            parts.append("<span style='color:%s'>dự phòng: %s</span>" % (MUTED, html.escape("%s · %s" % (f["label"], f["model"]))
                                                                        if f else "không"))
            parts.append("<span style='color:%s'>trần mặc định %s USD</span>" % (MUTED, A.fmt_usd(s.cap(self.task))))
            if self.compact:      # cot hep (hop thoai quet ghep do): 3 dong ngan
                self.v.setText("<br>".join([parts[0], " · ".join(parts[1:-2]), parts[-2]]))   # tran: o "Tran lan nay" ben duoi
            else:
                self.v.setText(" &nbsp;·&nbsp; ".join(parts))
        self.v.setToolTip(A.line_text(d, self.task))
        self.changed.emit()

    def open_settings(self):
        open_dialog(self.window(), page=1)


# ================================================================================================ hop thoai
class AiSettingsDialog(QDialog):
    def __init__(self, parent=None, page=0):
        super().__init__(parent)
        self.setObjectName("aiDlg")
        self.setStyleSheet(QSS_AI)
        self.setWindowTitle("Cài đặt AI")
        par = parent.window() if parent is not None else None
        self.resize(min(1120, (par.width() - 40) if par else 1120), min(640, (par.height() - 40) if par else 640))
        self.s = A.AiSettings.load()
        self.keys = A.AccountKeys()
        self.added = []            # tai khoan them trong phien nay (huy -> xoa key da luu)
        self.removed = []
        self.cur_acc = None
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 10, 16, 12)
        root.setSpacing(8)
        hh = QHBoxLayout()
        hh.addWidget(lbl("✦ Cài đặt AI", "aiTitle"))
        hh.addWidget(lbl("lưu trong hồ sơ người dùng (%s) · dùng chung cho mọi map" % os.path.dirname(self.s.path), "aiSub"), 1)
        root.addLayout(hh)
        self.tabs = QTabWidget()
        self.tabs.addTab(self._page_acc(), "Nhà cung cấp && key")
        self.tabs.addTab(self._page_tasks(), "Model cho từng việc")
        self.tabs.addTab(self._page_adv(), "Nâng cao")
        root.addWidget(self.tabs, 1)
        foot = QHBoxLayout()
        foot.addWidget(lbl("Key lưu ngay khi bấm “Lưu key” (mã hoá DPAPI). Model, giá, trần chi phí lưu khi bấm “Lưu cài đặt”.",
                           "aiSub", wrap=True), 1)
        b_c = _btn("Huỷ", None, self.reject)
        b_s = _btn("Lưu cài đặt", "gold", self.save)
        foot.addWidget(b_c)
        foot.addWidget(b_s)
        root.addLayout(foot)
        self.fill_acc_list()
        self.tabs.setCurrentIndex(page)

    # ---------------------------------------------------------------- trang 1
    def _page_acc(self):
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(4, 10, 4, 4)
        h.setSpacing(14)
        lv = QVBoxLayout()
        lv.addWidget(lbl("◆ Nhà cung cấp đã lưu", "aiSec"))
        self.acc_list = QListWidget()
        self.acc_list.setObjectName("aiAcc")
        self.acc_list.setFixedWidth(270)
        self.acc_list.currentRowChanged.connect(self._acc_selected)
        lv.addWidget(self.acc_list, 1)
        bh = QHBoxLayout()
        self.b_add = _btn("＋ Thêm nhà cung cấp", None)
        m = QMenu(self.b_add)
        for kind, t in A.TYPES.items():
            if kind != "grok_cli":      # Codex CLI: them 1 lan (neu da co -> chon lai tai khoan do)
                m.addAction(t["label"], lambda k=kind: self.add_account(k))
        self.b_add.setMenu(m)
        self.b_del = _btn("− Xoá", None, self.remove_account)
        bh.addWidget(self.b_add, 1)
        bh.addWidget(self.b_del)
        lv.addLayout(bh)
        lv.addWidget(lbl("Mỗi tài khoản có key, địa chỉ, danh sách model riêng; có thể lưu nhiều tài khoản cùng loại. "
                         "Grok CLI có sẵn, không xoá được.", "aiSub", wrap=True))
        h.addLayout(lv)
        rv = QVBoxLayout()
        rv.setSpacing(7)
        self.f_title = lbl("", "aiSec")
        rv.addWidget(self.f_title)
        g = QGridLayout()
        g.setHorizontalSpacing(10)
        g.setVerticalSpacing(6)
        g.addWidget(lbl("Tên hiển thị", "aiSub"), 0, 0)
        self.f_name = QLineEdit()
        self.f_name.editingFinished.connect(self._name_changed)
        g.addWidget(self.f_name, 0, 1, 1, 3)
        g.addWidget(lbl("Loại", "aiSub"), 1, 0)
        self.f_type = lbl("", "aiVal")
        g.addWidget(self.f_type, 1, 1, 1, 3)
        self.l_url = lbl("Base URL", "aiSub")
        g.addWidget(self.l_url, 2, 0)
        self.f_url = QLineEdit()
        self.f_url.setPlaceholderText("https://…/v1")
        self.f_url.editingFinished.connect(self._url_changed)
        g.addWidget(self.f_url, 2, 1, 1, 2)
        self.b_url = _btn("Mặc định", "small", self._url_default)
        g.addWidget(self.b_url, 2, 3)
        self.l_key = lbl("API key", "aiSub")
        g.addWidget(self.l_key, 3, 0)
        self.f_key = QLineEdit()
        self.f_key.setEchoMode(QLineEdit.Password)
        g.addWidget(self.f_key, 3, 1)
        self.b_key = _btn("Lưu key", "small", self.save_key)
        self.b_keydel = _btn("Xoá key", "small", self.delete_key)
        g.addWidget(self.b_key, 3, 2)
        g.addWidget(self.b_keydel, 3, 3)
        g.setColumnStretch(1, 1)
        rv.addLayout(g)
        self.key_note = lbl("", "aiSub", wrap=True, rich=True)
        rv.addWidget(self.key_note)
        mh = QHBoxLayout()
        mh.addWidget(lbl("◆ Model", "aiSec"))
        mh.addWidget(lbl("tick = hiện trong ô chọn model · giá USD / 1 triệu token", "aiSub"), 1)
        self.b_fetch = _btn("⟳ Lấy danh sách từ máy chủ", "small", self.fetch_models)
        self.b_madd = _btn("＋ Nhập tên model", "small", self.add_model)
        self.b_mdel = _btn("− Xoá model", "small", self.del_model)
        for b in (self.b_fetch, self.b_madd, self.b_mdel):
            mh.addWidget(b)
        rv.addLayout(mh)
        self.mt = QTableWidget(0, 4)
        self.mt.setObjectName("aiModels")
        self.mt.setHorizontalHeaderLabels(["Tên model", "Giá vào", "Giá ra", "Đang dùng cho"])
        hh = self.mt.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.Stretch)
        for c, wd in ((1, 92), (2, 92), (3, 210)):
            hh.setSectionResizeMode(c, QHeaderView.Fixed)
            self.mt.setColumnWidth(c, wd)
        self.mt.verticalHeader().hide()
        self.mt.verticalHeader().setDefaultSectionSize(30)
        self.mt.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.mt.setSelectionMode(QAbstractItemView.SingleSelection)
        rv.addWidget(self.mt, 1)
        th = QHBoxLayout()
        self.b_test = _btn("⟳ Kiểm tra kết nối", None, self.test_conn)
        self.test_lbl = lbl("không tốn tiền: chỉ hỏi danh sách model / phiên bản", "aiSub", rich=True)
        th.addWidget(self.b_test)
        th.addWidget(self.test_lbl, 1)
        rv.addLayout(th)
        h.addLayout(rv, 1)
        return w

    def fill_acc_list(self, select=None):
        self.acc_list.blockSignals(True)
        self.acc_list.clear()
        sel = 0
        for i, a in enumerate(self.s.accounts):
            code, txt = self.keys.status(a)
            uses = self.s.uses(a["id"])
            u = ", ".join(sorted({A.TASKS[t]["label"] for t, _ in uses}))
            it = QListWidgetItem("%s\n%s%s" % (a["name"], ("✓ " if code in ("saved", "nokey") else "✕ ") + txt,
                                               ("  ·  " + u) if u else ""))
            it.setData(Qt.UserRole, a["id"])
            it.setToolTip("%s · %s" % (A.TYPES[a["type"]]["label"], a.get("base_url") or ("lệnh codex" if a["type"] == "codex_cli" else "lệnh grok")))
            self.acc_list.addItem(it)
            if a["id"] == (select or self.cur_acc):
                sel = i
        self.acc_list.blockSignals(False)
        self.acc_list.setCurrentRow(sel)
        self._acc_selected(sel)

    def _acc(self):
        return self.s.account(self.cur_acc)

    def _acc_selected(self, row):
        it = self.acc_list.item(row)
        if it is None:
            return
        self.cur_acc = it.data(Qt.UserRole)
        a = self._acc()
        api = not A.is_cli(a["type"])
        self.f_title.setText("◆ " + a["name"])
        self.f_name.setText(a["name"])
        self.f_name.setEnabled(api)
        self.f_type.setText(A.TYPES[a["type"]]["label"] + " · " + A.TYPES[a["type"]]["sub"])
        for wd in (self.l_url, self.f_url, self.b_url, self.l_key, self.f_key, self.b_key, self.b_keydel, self.b_fetch):
            wd.setVisible(api)
        self.f_url.setText(a.get("base_url") or "")
        self.b_del.setEnabled(a["id"] != A.GROK_ID)
        self._key_ui()
        self.fill_models()
        self.test_lbl.setText("không tốn tiền: chỉ hỏi danh sách model / phiên bản")

    def _key_ui(self):
        a = self._acc()
        code, txt = self.keys.status(a)
        self.f_key.clear()
        if A.is_cli(a["type"]):
            self.key_note.setText("<span style='color:%s'>●</span> Dùng lệnh <b>%s</b> đã đăng nhập sẵn (%s). Tool chỉ gọi lệnh, "
                                  "không đọc thông tin đăng nhập." % (GREEN if code == "nokey" else RED,
                                                                      "codex" if a["type"] == "codex_cli" else "grok", html.escape(txt)))
            return
        self.f_key.setPlaceholderText(("%s · dán key mới để đổi" % self.keys.masked(a["id"])) if code == "saved" else "dán API key…")
        self.b_key.setText("Đổi key" if code == "saved" else "Lưu key")
        self.b_keydel.setEnabled(code == "saved")
        if self.keys.backend == "dpapi":
            self.key_note.setText("<span style='color:%s'>🔒</span> Mã hoá bằng Windows DPAPI · chỉ hiện 4 ký tự cuối · không ghi "
                                  "vào map, log hay báo cáo." % GREEN)
        else:
            self.key_note.setText("<span style='color:%s'>⚠</span> Máy này không có Windows DPAPI: key lưu file thường (quyền 600) "
                                  "trong hồ sơ người dùng · chỉ hiện 4 ký tự cuối." % AMBER)

    def _name_changed(self):
        a = self._acc()
        if a and not A.is_cli(a["type"]) and self.f_name.text().strip():
            a["name"] = self.f_name.text().strip()
            self.fill_acc_list(a["id"])

    def _url_changed(self):
        a = self._acc()
        if a and not A.is_cli(a["type"]):
            a["base_url"] = self.f_url.text().strip()

    def _url_default(self):
        a = self._acc()
        a["base_url"] = A.T.PROVIDERS[a["type"]].get("base_url", "")
        self.f_url.setText(a["base_url"])

    def save_key(self):
        k = self.f_key.text().strip()
        if not k:
            return
        self.keys.set(self.cur_acc, k)
        self.f_key.clear()
        self.fill_acc_list(self.cur_acc)
        self.test_lbl.setText("Đã lưu key %s." % self.keys.masked(self.cur_acc))

    def delete_key(self):
        self.keys.delete(self.cur_acc)
        self.fill_acc_list(self.cur_acc)
        self.test_lbl.setText("Đã xoá key.")

    def add_account(self, kind):
        if kind == "codex_cli" and self.s.account(A.CODEX_ID):
            self.fill_acc_list(A.CODEX_ID)          # da co -> chon lai
            return self.s.account(A.CODEX_ID)
        a = self.s.add_account(kind)
        self.added.append(a["id"])
        self.fill_acc_list(a["id"])
        self._refresh_tasks()
        return a

    def remove_account(self):
        a = self._acc()
        if a is None or a["id"] == A.GROK_ID:
            return
        if not _selftest() and QMessageBox.question(self, "Xoá nhà cung cấp", "Xoá “%s” và key đã lưu của nó?" % a["name"]) \
                != QMessageBox.Yes:
            return
        self.s.remove_account(a["id"])
        self.removed.append(a["id"])
        self.cur_acc = A.GROK_ID
        self.fill_acc_list(A.GROK_ID)
        self._refresh_tasks()

    # ---- model
    def fill_models(self):
        a = self._acc()
        self.mt.blockSignals(True)
        if getattr(self, "_mt_conn", False):
            self.mt.itemChanged.disconnect(self._model_edited)
            self._mt_conn = False
        self.mt.setRowCount(0)
        for m in a["models"]:
            r = self.mt.rowCount()
            self.mt.insertRow(r)
            it = QTableWidgetItem(m["name"])
            it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if m.get("show", True) else Qt.Unchecked)
            self.mt.setItem(r, 0, it)
            for c, k in ((1, "price_in"), (2, "price_out")):
                sp = QDoubleSpinBox()
                sp.setRange(0, 1000)
                sp.setDecimals(2)
                sp.setSingleStep(0.1)
                sp.setValue(float(m.get(k) or 0))
                sp.valueChanged.connect(lambda v, n=m["name"], kk=k: self._price(n, kk, v))
                self.mt.setCellWidget(r, c, sp)
            uses = self.s.uses(a["id"], m["name"])
            u = QTableWidgetItem(", ".join("%s%s" % (A.TASKS[t]["label"], "" if sl == "primary" else " (dự phòng)") for t, sl in uses)
                                 or ("chưa có giá" if not (m["price_in"] or m["price_out"]) and not A.is_cli(a["type"]) else ""))
            u.setFlags(Qt.ItemIsEnabled)
            u.setForeground(Qt.cyan if uses else Qt.darkYellow)
            self.mt.setItem(r, 3, u)
        self.mt.blockSignals(False)
        self.mt.itemChanged.connect(self._model_edited)
        self._mt_conn = True

    def _model_edited(self, it):
        if it.column() == 0:
            self.s.set_model(self.cur_acc, it.text(), show=it.checkState() == Qt.Checked)
            self._refresh_tasks()

    def _price(self, name, k, v):
        self.s.set_model(self.cur_acc, name, **{k: v})

    def add_model(self, name=None):
        if not name:
            name, ok = QInputDialog.getText(self, "Nhập tên model", "Tên model (đúng như nhà cung cấp ghi):")
            if not ok:
                return
        if (name or "").strip():
            self.s.set_model(self.cur_acc, name.strip(), show=True)
            self.fill_models()
            self._refresh_tasks()

    def del_model(self):
        r = self.mt.currentRow()
        if r < 0:
            return
        name = self.mt.item(r, 0).text()
        if self.s.uses(self.cur_acc, name):
            QMessageBox.information(self, "Đang dùng", "Model này đang được chọn cho một việc – đổi ở tab “Model cho từng việc” trước.")
            return
        self.s.remove_model(self.cur_acc, name)
        self.fill_models()
        self._refresh_tasks()

    def fetch_models(self):
        a = self._acc()
        self.test_lbl.setText("Đang hỏi danh sách model… (không tốn tiền)")
        QApplication.processEvents()
        ok, res = A.fetch_models(a, self.keys.get(a["id"]))
        if ok:
            n = self.s.merge_models(a["id"], res)
            self.fill_models()
            self._refresh_tasks()
            self.test_lbl.setText("<span style='color:%s'>✓</span> %d model trên máy chủ · thêm %d (giá 0 → tự nhập, tick để hiện)"
                                  % (GREEN, len(res), n))
        else:
            self.test_lbl.setText("<span style='color:%s'>✕</span> %s" % (RED, html.escape(res)))

    def test_conn(self):
        a = self._acc()
        self.test_lbl.setText("Đang kiểm tra… (không tốn tiền)")
        QApplication.processEvents()
        ok, msg = A.test_account(a, self.keys.get(a["id"]))
        self.test_lbl.setText("<span style='color:%s'>%s</span> %s" % (GREEN if ok else RED, "✓" if ok else "✕", html.escape(msg)))

    # ---------------------------------------------------------------- trang 2
    def _page_tasks(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(4, 10, 4, 4)
        v.setSpacing(10)
        v.addWidget(lbl("ⓘ Mỗi việc chọn một model chính và (tuỳ chọn) một model dự phòng, có thể khác nhà cung cấp. Model chính "
                        "lỗi (hết hạn mức, bị giới hạn tốc độ, lỗi máy chủ / mạng, key sai) → tự chuyển sang dự phòng cho phần còn "
                        "lại; trần chi phí tính trên tổng cả hai.", "aiNote", wrap=True))
        h = QHBoxLayout()
        h.setSpacing(12)
        self.tw = {}
        for t, td in A.TASKS.items():
            f = QFrame()
            f.setObjectName("aiTask")
            g = QGridLayout(f)
            g.setContentsMargins(14, 10, 14, 10)
            g.setHorizontalSpacing(10)
            g.setVerticalSpacing(6)
            g.addWidget(lbl("%s %s" % (td["sym"], td["label"]), "aiTaskTitle"), 0, 0, 1, 3)
            g.addWidget(lbl(td["sub"], "aiSub", wrap=True), 1, 0, 1, 3)
            d = {}
            row = 2
            for slot, name in (("primary", "Model chính"), ("fallback", "Dự phòng")):
                g.addWidget(lbl(name, "aiSub"), row, 0)
                ca = QComboBox()
                cm = QComboBox()
                cm.setMinimumWidth(150)
                g.addWidget(ca, row, 1)
                g.addWidget(cm, row, 2)
                ca.currentIndexChanged.connect(lambda _i, t=t, slot=slot: self._acc_pick(t, slot))
                cm.currentIndexChanged.connect(lambda _i, t=t, slot=slot: self._model_pick(t, slot))
                d[slot] = (ca, cm)
                row += 1
            g.addWidget(lbl("Giá", "aiSub"), row, 0)
            d["price"] = lbl("", "aiVal", wrap=True)
            g.addWidget(d["price"], row, 1, 1, 2)
            row += 1
            g.addWidget(lbl("Trần mặc định", "aiSub"), row, 0)
            cap = QDoubleSpinBox()
            cap.setRange(0, 1000)
            cap.setDecimals(2)
            cap.setSingleStep(0.25)
            cap.setPrefix("$ ")
            cap.setValue(self.s.cap(t))
            cap.valueChanged.connect(lambda val, t=t: self.s.set_cap(t, val))
            g.addWidget(cap, row, 1)
            g.addWidget(lbl("mỗi lần chạy · 0 = không giới hạn · sửa được ngay trên trang", "aiSub", wrap=True), row, 2)
            d["cap"] = cap
            row += 1
            if t == "translate":
                g.addWidget(lbl("Song song", "aiSub"), row, 0)
                sp = QSpinBox()
                sp.setRange(1, 16)
                sp.setValue(int(self.s.task(t).get("concurrency") or 4))
                sp.setSuffix(" lô")
                sp.valueChanged.connect(lambda val, t=t: self.s.task(t).__setitem__("concurrency", int(val)))
                g.addWidget(sp, row, 1)
                d["extra"] = sp
            else:
                g.addWidget(lbl("Suy luận", "aiSub"), row, 0)
                cb = QComboBox()
                for r_ in A.REASONING:
                    cb.addItem(r_ or "mặc định", r_)
                cb.setCurrentIndex(max(0, cb.findData(self.s.task(t).get("reasoning") or "")))
                cb.currentIndexChanged.connect(lambda _i, t=t, cb=cb: self.s.task(t).__setitem__("reasoning", cb.currentData()))
                g.addWidget(cb, row, 1)
                g.addWidget(lbl("chỉ xAI / Grok CLI", "aiSub"), row, 2)
                d["extra"] = cb
            row += 1
            d["prob"] = lbl("", "aiSub", wrap=True, rich=True)
            g.addWidget(d["prob"], row, 0, 1, 3)
            g.setRowStretch(row + 1, 1)
            g.setColumnStretch(2, 1)
            self.tw[t] = d
            h.addWidget(f, 1)
        v.addLayout(h, 1)
        self.ask_cap = QCheckBox("Hỏi lại trước khi chạy nếu ước tính vượt trần")
        self.ask_cap.setChecked(bool(self.s.d.get("ask_over_cap", True)))
        self.ask_cap.toggled.connect(lambda on: self.s.d.__setitem__("ask_over_cap", bool(on)))
        bh = QHBoxLayout()
        bh.addWidget(self.ask_cap)
        bh.addStretch(1)
        bh.addWidget(lbl("Chế độ thử (mock) vẫn bật / tắt ngay trên từng trang.", "aiSub"))
        v.addLayout(bh)
        self._refresh_tasks()
        return w

    def _refresh_tasks(self):
        if not hasattr(self, "tw"):
            return
        self._busy = True
        for t, d in self.tw.items():
            for slot in ("primary", "fallback"):
                ca, cm = d[slot]
                cur = self.s.task(t)[slot]
                ca.blockSignals(True)
                ca.clear()
                if slot == "fallback":
                    ca.addItem("(không dùng)", "")
                for a in self.s.accounts:
                    ca.addItem(a["name"], a["id"])
                ca.setCurrentIndex(max(0, ca.findData(cur.get("account") or "")))
                ca.blockSignals(False)
                self._fill_model_combo(t, slot)
            self._task_info(t)
        self._busy = False

    def _fill_model_combo(self, t, slot):
        ca, cm = self.tw[t][slot]
        cur = self.s.task(t)[slot]
        cm.blockSignals(True)
        cm.clear()
        acc = ca.currentData()
        names = [m["name"] for m in self.s.models(acc, shown_only=True)] if acc else []
        if cur.get("model") and cur.get("account") == acc and cur["model"] not in names and self.s.model(acc, cur["model"]):
            names.append(cur["model"])
        for n in names:
            cm.addItem(n, n)
        cm.setEnabled(bool(acc))
        i = cm.findData(cur.get("model") or "") if cur.get("account") == acc else -1
        cm.setCurrentIndex(i if i >= 0 else (0 if names else -1))
        cm.blockSignals(False)

    def _acc_pick(self, t, slot):
        ca, cm = self.tw[t][slot]
        acc = ca.currentData()
        self.s.set_slot(t, slot, acc, "")
        self._fill_model_combo(t, slot)
        self.s.set_slot(t, slot, acc, cm.currentData() or "")
        self._task_info(t)

    def _model_pick(self, t, slot):
        ca, cm = self.tw[t][slot]
        self.s.set_slot(t, slot, ca.currentData(), cm.currentData() or "")
        self._task_info(t)

    def _task_info(self, t):
        d = self.tw[t]
        desc = self.s.describe(t, self.keys)
        ps = []
        for slot, nm in (("primary", "chính"), ("fallback", "dự phòng")):
            x = desc.get(slot)
            if x:
                ps.append("%s: vào %s · ra %s USD / 1M" % (nm, A.fmt_usd(x["price_in"]), A.fmt_usd(x["price_out"])))
        d["price"].setText("<br>".join(ps) or "—")
        d["price"].setTextFormat(Qt.RichText)
        pr = self.s.problems(t, self.keys)
        d["prob"].setText("<br>".join("<span style='color:%s'>%s %s</span>" % (RED if lv == "err" else AMBER,
                                                                               "✕" if lv == "err" else "⚠", html.escape(x))
                                      for lv, x in pr) or "<span style='color:%s'>✓ sẵn sàng</span>" % GREEN)

    # ---------------------------------------------------------------- trang 3
    def _page_adv(self):
        w = QWidget()
        g = QGridLayout(w)
        g.setContentsMargins(8, 14, 8, 8)
        g.setHorizontalSpacing(12)
        g.setVerticalSpacing(10)
        g.addWidget(lbl("◆ Chuyển sang model dự phòng", "aiSec"), 0, 0, 1, 3)
        g.addWidget(lbl("Số lần thử lại model chính trước khi chuyển", "aiSub"), 1, 0)
        self.sp_retry = QSpinBox()
        self.sp_retry.setRange(0, 5)
        self.sp_retry.setValue(int(self.s.d.get("retries_before_fallback") or 2))
        self.sp_retry.valueChanged.connect(lambda v: self.s.d.__setitem__("retries_before_fallback", int(v)))
        g.addWidget(self.sp_retry, 1, 1)
        g.addWidget(lbl("hết hạn mức / key sai / model sai: chuyển ngay, không thử lại", "aiSub"), 1, 2)
        g.addWidget(lbl("Chờ tối đa khi bị giới hạn tốc độ (Retry-After)", "aiSub"), 2, 0)
        self.sp_wait = QDoubleSpinBox()
        self.sp_wait.setRange(1, 300)
        self.sp_wait.setDecimals(0)
        self.sp_wait.setSuffix(" giây")
        self.sp_wait.setValue(float(self.s.d.get("retry_after_max") or 30))
        self.sp_wait.valueChanged.connect(lambda v: self.s.d.__setitem__("retry_after_max", float(v)))
        g.addWidget(self.sp_wait, 2, 1)
        g.addWidget(lbl("◆ Cache", "aiSec"), 3, 0, 1, 3)
        self.cache_lbl = lbl("", "aiSub", wrap=True)
        g.addWidget(self.cache_lbl, 4, 0, 1, 2)
        b = _btn("Xoá cache quét ghép đồ", "small", self.clear_craft_cache)
        g.addWidget(b, 4, 2, Qt.AlignLeft)
        g.addWidget(lbl("Cache bản dịch nằm theo từng map (thư mục _data của map) – dùng lại khi dịch lại, kể cả bản dịch "
                        "của model dự phòng.", "aiSub", wrap=True), 5, 0, 1, 3)
        g.setRowStretch(6, 1)
        g.setColumnStretch(2, 1)
        self._cache_info()
        return w

    def _craft_cache(self):
        return os.path.join(A.profile_dir(), "craft_ai_cache.sqlite")

    def _cache_info(self):
        p = self._craft_cache()
        n = 0
        try:
            import sqlite3
            if os.path.isfile(p):
                n = sqlite3.connect(p).execute("select count(*) from tr").fetchone()[0]
        except Exception:  # noqa: BLE001
            n = 0
        self.cache_lbl.setText("Cache quét ghép đồ: %d đoạn (%s)" % (n, p))

    def clear_craft_cache(self):
        try:
            os.remove(self._craft_cache())
        except OSError:
            pass
        self._cache_info()

    # ---------------------------------------------------------------- luu / huy
    def save(self):
        for acc in self.removed:
            self.keys.delete(acc)
        self.s.save()
        self.accept()
        QTimer.singleShot(0, bus().changed.emit)

    def reject(self):
        for acc in self.added:          # huy: tai khoan moi khong duoc luu -> bo key vua luu cho no
            if self.s.account(acc) is not None or acc in self.removed:
                self.keys.delete(acc)
        super().reject()


# ================================================================================================ kiem thu (Xvfb / exe)
def selftest(win, out_dir):
    """Chup hop thoai Cai dat AI (3 trang) + dong model gon tren trang Dich. Khong goi AI.
    WC3_AI_DEMO=1: them 2 tai khoan xAI mau (key gia) + du phong de anh co du lieu (chi dung voi WC3TR_HOME tam)."""
    import json
    import traceback
    from PySide6.QtCore import QPoint
    from PySide6.QtGui import QColor, QPainter
    os.makedirs(out_dir, exist_ok=True)
    rep = {}
    try:
        if os.environ.get("WC3_AI_DEMO") == "1":
            st = A.AiSettings.load()
            ks = A.AccountKeys()
            if not [a for a in st.accounts if a["type"] == "xai"]:
                a1 = st.add_account("xai")
                a2 = st.add_account("xai")
                a3 = st.add_account("deepseek")
                st.set_model(a1["id"], "grok-4-fast-non-reasoning", 0.2, 0.5, show=True)
                ks.set(a1["id"], "xai-DEMO-not-a-real-key-a1b2")
                ks.set(a2["id"], "xai-DEMO-not-a-real-key-77c9")
                st.set_slot("translate", "primary", a1["id"], "grok-4-fast-non-reasoning")
                st.set_slot("translate", "fallback", A.GROK_ID, st.task("craft")["primary"]["model"])
                st.set_slot("craft", "fallback", a2["id"], st.models(a2["id"])[0]["name"] if st.models(a2["id"]) else "")
                _ = a3
                st.save()
                bus().changed.emit()
        QApplication.processEvents()

        def shot(name, dlg):
            QApplication.processEvents()
            pm = win.grab()
            p = QPainter(pm)
            p.fillRect(pm.rect(), QColor(0, 0, 0, 120))
            pos = QPoint((pm.width() - dlg.width()) // 2, max(0, (pm.height() - dlg.height()) // 2))
            p.drawPixmap(pos, dlg.grab())
            p.end()
            pm.save(os.path.join(out_dir, name))
            dlg.grab().save(os.path.join(out_dir, name.replace(".png", "_only.png")))

        d = AiSettingsDialog(win, 0)
        d.show()
        QApplication.processEvents()
        for i, nm in enumerate(("ai_settings_1_accounts.png", "ai_settings_2_tasks.png", "ai_settings_3_advanced.png")):
            d.tabs.setCurrentIndex(i)
            shot(nm, d)
        rep["dialog_size"] = [d.width(), d.height()]
        rep["accounts"] = [dict(name=a["name"], type=a["type"]) for a in d.s.accounts]
        txt = d.findChildren(QLabel)
        blob = " ".join(x.text() for x in txt)
        rep["no_raw_key_shown"] = "not-a-real-key" not in blob
        d.reject()
        tr = getattr(win, "tr_tab", None)
        if tr is not None:
            win.tabs.setCurrentIndex(win.tabs.indexOf(tr))
            QApplication.processEvents()
            win.grab().save(os.path.join(out_dir, "translate_page_model_line.png"))
        rep["ok"] = True
    except Exception:  # noqa: BLE001
        rep["ok"] = False
        rep["error"] = traceback.format_exc()
    with open(os.path.join(out_dir, "ai_settings_selftest.json"), "w", encoding="utf-8") as f:
        json.dump(rep, f, ensure_ascii=False, indent=1)
    print("[selftest-ai] %s" % json.dumps({k: rep.get(k) for k in ("ok", "dialog_size", "no_raw_key_shown", "error")}, ensure_ascii=False))
    return rep
