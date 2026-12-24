# -*- coding: utf-8 -*-
"""WC3 RPG Map Analyzer v4.7 - tab "✦ Dich AI": wizard 4 buoc (Cau hinh -> Chay dich -> Duyet -> Kiem tra & luu).
Backend: wc3_translate.py. Moi viec nang (tach chuoi, goi AI, ghi map) chay trong QThread."""
import html
import os
import re
import sys
import time
import traceback

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QButtonGroup, QCheckBox, QDoubleSpinBox, QFileDialog,
                               QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QMessageBox, QPlainTextEdit, QProgressBar, QPushButton, QRadioButton,
                               QScrollArea, QSizePolicy, QSpinBox, QSplitter, QStackedWidget, QStyledItemDelegate,
                               QTableView, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

import wc3_translate as T
import wc3_ai_settings as A
import wc3_ai_settings_ui as AU

GOLD = "#f2cf6b"
GOLD2 = "#c9a24a"
GOLD_DK = "#8a6b2c"
LINE = "#4d3c1c"
TEXT = "#efe3c4"
MUTED = "#8f7f5c"
RED = "#e0675a"
GREEN = "#8fbf6a"
AMBER = "#e8a23a"
BLUE = "#7fb2e0"

F_LABEL = "Alegreya SC"
F_BODY = "Alegreya Sans"
F_MONO = "IBM Plex Mono"
F_SYM = "WC3 Symbols"

QSS_TR = """
#trPill { font-family: "%(label)s", "%(sym)s"; font-size: 14px; color: %(text)s; border: 1px solid %(golddk)s;
  background: #120d07; border-radius: 3px; padding: 3px 10px; }
#trBadge { font-family: "%(mono)s", "%(sym)s"; font-size: 12px; color: #1a1207; background: %(gold2)s; border-radius: 3px; padding: 3px 8px; }
#trBadge[plain="true"] { color: #cdbb8f; background: #2a1f0e; border: 1px solid %(line)s; }
#trSess { font-size: 13px; color: %(muted)s; }
QPushButton#trStep { font-family: "%(label)s", "%(sym)s"; font-size: 14px; text-align: left; padding: 6px 12px;
  color: #8f7f5c; background: #120d07; border: 1px solid #3d3017; border-radius: 3px; }
QPushButton#trStep:checked { color: #1a1207; background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #f6d77a, stop:1 #b8862b); border-color: %(gold)s; }
QPushButton#trStep[done="true"] { color: %(gold)s; border-color: %(golddk)s; }
QPushButton#trStep:disabled { color: #4d4028; }
#trCard { border: 1px solid %(golddk)s; border-radius: 4px; background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #1a140b, stop:1 #100c07); }
#trCard QLabel { background: transparent; }
#trCardTitle { font-family: "%(label)s", "%(sym)s"; font-size: 16px; font-weight: 700; color: %(gold)s; }
#trSub { font-size: 12px; color: %(muted)s; }
#trBig { font-family: "%(label)s", "%(sym)s"; font-size: 30px; font-weight: 700; color: %(gold)s; }
#trVal { font-family: "%(mono)s", "%(sym)s"; font-size: 13px; color: %(text)s; }
#trValBig { font-family: "%(mono)s", "%(sym)s"; font-size: 16px; color: %(gold)s; }
#provCard { border: 1px solid #3d3017; border-radius: 3px; background: #0d0a06; }
#provCard[sel="true"] { border: 1px solid %(gold)s; background: #261c0c; }
#provCard QLabel { background: transparent; }
#provName { font-family: "%(label)s", "%(sym)s"; font-size: 14px; font-weight: 700; color: %(text)s; }
#tile { border: 1px solid %(line)s; border-radius: 3px; background: #0d0a06; }
#tile QLabel { background: transparent; }
QPushButton#chipF { font-size: 13px; padding: 3px 10px; border-radius: 10px; }
QPushButton#chipF:checked { color: #1a1207; background: %(gold2)s; border-color: %(gold)s; }
#trNav { border-top: 1px solid %(line)s; background: #0d0a06; }
#trNav QLabel { background: transparent; }
#trWarn { color: %(amber)s; font-size: 13px; }
#trErr { color: %(red)s; font-size: 13px; }
#trOk { color: %(green)s; font-size: 13px; }
#trDetail { border: 1px solid %(line)s; background: #0b0906; }
QPlainTextEdit#trLog { font-family: "%(mono)s"; font-size: 12px; background: #0a0805; color: #cdbb8f; border: 1px solid %(line)s; }
QListWidget#trList { font-size: 13px; background: #0a0805; border: 1px solid %(line)s; color: %(text)s; }
QProgressBar#trBar { max-height: 14px; min-height: 14px; }
QProgressBar#trCost::chunk { background: %(amber)s; }
QProgressBar#trMini { max-height: 6px; min-height: 6px; min-width: 60px; }
QSpinBox, QDoubleSpinBox { background: #0a0805; border: 1px solid #5a4620; border-radius: 3px; padding: 3px 6px;
  color: %(text)s; font-family: "%(mono)s"; font-size: 13px; }
QSpinBox:focus, QDoubleSpinBox:focus { border-color: %(gold2)s; }
QSpinBox::up-button, QDoubleSpinBox::up-button, QSpinBox::down-button, QDoubleSpinBox::down-button { width: 14px; background: #1c150b; border: none; }
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow { image: none; border-left: 4px solid transparent; border-right: 4px solid transparent; border-bottom: 5px solid %(gold2)s; width: 0; height: 0; }
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow { image: none; border-left: 4px solid transparent; border-right: 4px solid transparent; border-top: 5px solid %(gold2)s; width: 0; height: 0; }
QTableView::indicator { width: 13px; height: 13px; border: 1px solid %(golddk)s; background: #0a0805; border-radius: 2px; }
QTableView::indicator:checked { background: %(gold2)s; border-color: %(gold)s; }
#trDetailBox { border: 1px solid %(line)s; background: #0b0906; }
#trDetailBox QLabel { background: transparent; font-size: 13px; }
QTableView#trTable { font-size: 13px; background: #0b0906; alternate-background-color: #100c08; gridline-color: #2a2012;
  selection-background-color: #3d2c12; selection-color: #fff3d6; border: 1px solid %(line)s; }
""" % dict(label=F_LABEL, sym=F_SYM, mono=F_MONO, text=TEXT, gold=GOLD, gold2=GOLD2, golddk=GOLD_DK, line=LINE,
           muted=MUTED, amber=AMBER, red=RED, green=GREEN)


def fmt_n(n):
    try:
        return "{:,}".format(int(n)).replace(",", ".")
    except (TypeError, ValueError):
        return str(n)


def fmt_usd(x, nd=2):
    return ("$%." + str(nd) + "f") % (x or 0.0)


def fmt_usd_vi(x, nd=2):
    return fmt_usd(x, nd).replace(".", ",")


def fmt_k(n):
    n = int(n or 0)
    if n >= 10000:
        return ("%.0fk" % (n / 1000.0))
    if n >= 1000:
        return ("%.1fk" % (n / 1000.0)).replace(".", ",")
    return str(n)


def repolish(w):
    w.style().unpolish(w)
    w.style().polish(w)


def lbl(text="", obj=None, wrap=False, rich=False):
    l = QLabel(text)
    if obj:
        l.setObjectName(obj)
    if wrap:
        l.setWordWrap(True)
    if rich:
        l.setTextFormat(Qt.RichText)
    return l


def card(title, sub=None):
    f = QFrame()
    f.setObjectName("trCard")
    v = QVBoxLayout(f)
    v.setContentsMargins(12, 9, 12, 10)
    v.setSpacing(6)
    h = QHBoxLayout()
    h.setSpacing(8)
    t = lbl(title, "trCardTitle")
    h.addWidget(t)
    h.addStretch(1)
    if sub:
        s = lbl(sub, "trSub")
        h.addWidget(s)
    v.addLayout(h)
    return f, v


_COLOR = re.compile(r"\|c([0-9A-Fa-f]{2})([0-9A-Fa-f]{6})(.*?)(?:\|r|(?=\|c)|$)", re.S)


def color_html(s):
    out, pos = [], 0
    for m in _COLOR.finditer(s or ""):
        out.append(html.escape(s[pos:m.start()]))
        out.append('<span style="color:#%s">%s</span>' % (m.group(2), html.escape(m.group(3))))
        pos = m.end()
    out.append(html.escape((s or "")[pos:]))
    return "".join(out).replace("|r", "").replace("|n", "<br>").replace("\n", "<br>")


def one_line(s, n=220):
    s = (s or "").replace("\r", "").replace("\n", " ¶ ")
    return s if len(s) <= n else s[:n - 1] + "…"


WARN_TXT = {"code": ("⚠ Sai mã", RED), "len": ("↔ Quá dài", AMBER), "un": ("≡ Chưa dịch", MUTED), "lock": ("⌘ Mã/khoá", BLUE)}


# ================================================================================================ workers
class LoadWorker(QThread):
    done = Signal(object)
    failed = Signal(str)

    def __init__(self, path, parent=None):
        super().__init__(parent)
        self.path = path

    def run(self):
        try:
            mt = T.MapTexts(self.path)
            ents, st = T.build_entries(mt)
            pr = T.Project(self.path)
            self.done.emit((mt, ents, st, pr))
        except Exception:  # noqa: BLE001
            self.failed.emit(traceback.format_exc())


class RunWorker(QThread):
    progress = Signal(object)
    result = Signal(object)
    log = Signal(str)
    done = Signal(object)

    def __init__(self, runner, entries, force=False, parent=None):
        super().__init__(parent)
        self.runner = runner
        self.entries = entries
        self.force = force
        runner.log = lambda m: self.log.emit(str(m))
        runner.on_result = lambda items: self.result.emit(list(items))
        runner.on_progress = lambda d: self.progress.emit(d)

    def run(self):
        try:
            res = self.runner.run(self.entries, force=self.force)
        except Exception:  # noqa: BLE001
            res = dict(fatal=traceback.format_exc(), translated=0, failed=0, stopped=0, cost=0, usage={})
        self.done.emit(res)


class SaveWorker(QThread):
    step = Signal(str)
    done = Signal(object)

    def __init__(self, fn, parent=None):
        super().__init__(parent)
        self.fn = fn

    def run(self):
        try:
            res = self.fn(self.step.emit)
        except Exception as e:  # noqa: BLE001
            res = dict(ok=False, error="%s" % e, tb=traceback.format_exc(), checks=[], problems=[str(e)])
        self.done.emit(res)


# ================================================================================================ review model
class ReviewModel(QAbstractTableModel):
    HDR = ["", "Nhóm · nguồn", "Gốc", "Bản dịch (sửa trực tiếp)", "Cảnh báo", "✓", "✕"]
    edited = Signal(int, str)        # row index (vao rows), text

    def __init__(self, parent=None):
        super().__init__(parent)
        self.rows = []      # list dict tu T.review_view (+ 'chk')
        self.idx = []       # chi so dong dang hien (sau loc)

    def set_rows(self, rows):
        self.beginResetModel()
        self.rows = rows
        self.idx = list(range(len(rows)))
        self.endResetModel()

    def set_filter(self, fn):
        self.beginResetModel()
        self.idx = [i for i, r in enumerate(self.rows) if fn(r)]
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.idx)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.HDR)

    def headerData(self, s, o, role=Qt.DisplayRole):
        if o == Qt.Horizontal and role == Qt.DisplayRole:
            return self.HDR[s]
        return None

    def row_at(self, r):
        return self.rows[self.idx[r]]

    def flags(self, ix):
        f = Qt.ItemIsEnabled | Qt.ItemIsSelectable
        r = self.row_at(ix.row())
        if ix.column() == 0:
            f |= Qt.ItemIsUserCheckable
        if ix.column() == 3 and r["e"].status != "locked":
            f |= Qt.ItemIsEditable
        return f

    def data(self, ix, role=Qt.DisplayRole):
        if not ix.isValid():
            return None
        r = self.row_at(ix.row())
        e = r["e"]
        c = ix.column()
        if role == Qt.CheckStateRole and c == 0:
            return Qt.Checked if r.get("chk") else Qt.Unchecked
        if role == Qt.DisplayRole:
            if c == 1:
                return "%s · %s" % (T.GROUP_LABEL.get(e.group, e.group).split(" /")[0], e.where)
            if c == 2:
                return one_line(e.text)
            if c == 3:
                if e.status == "locked":
                    return "(giữ nguyên – %s)" % (e.why or "mã/khoá")
                return one_line(r["vi"]) if r["vi"] else ("(lỗi: %s)" % one_line(r["err"], 80) if r.get("err") else "—")
            if c == 4:
                ws = []
                for w, _ in r["warn"]:
                    t = WARN_TXT.get(w, (w, ""))[0]
                    if t not in ws:
                        ws.append(t)
                return "  ".join(ws)
            if c == 5:
                return "✓" if e.status != "locked" else ""
            if c == 6:
                return "✕" if e.status != "locked" else ""
        if role == Qt.EditRole and c == 3:
            return r["vi"] or ""
        if role == Qt.ToolTipRole:
            if c in (2, 3):
                return "<b>Gốc:</b><br>%s<hr><b>Bản dịch:</b><br>%s" % (color_html(e.text), color_html(r["vi"] or ""))
            if c == 4 and r["warn"]:
                return "<br>".join(html.escape(d) for _, d in r["warn"])
            if c == 5:
                return "Duyệt dòng này (bấm lần nữa để bỏ duyệt)"
            if c == 6:
                return "Bỏ dòng này – giữ bản gốc"
        if role == Qt.ForegroundRole:
            if c == 4 and r["warn"]:
                return QColor(WARN_TXT.get(r["warn"][0][0], ("", MUTED))[1])
            if c == 5:
                return QColor(GREEN if r["st"] == "a" else "#3f4a33")
            if c == 6:
                return QColor(RED if r["st"] == "r" else "#4a3330")
            if c == 3 and e.status == "locked":
                return QColor(BLUE)
            if c == 3 and r["st"] == "r":
                return QColor("#6d5f45")
            if c == 3 and r.get("by") == "user":
                return QColor("#ffe08a")
            if c == 1:
                return QColor(MUTED)
        if role == Qt.FontRole and c in (5, 6):
            f = QFont()
            f.setFamilies([F_SYM])
            f.setPixelSize(15)
            f.setBold(True)
            return f
        if role == Qt.TextAlignmentRole and c in (5, 6):
            return int(Qt.AlignCenter)
        return None

    def setData(self, ix, value, role=Qt.EditRole):
        if not ix.isValid():
            return False
        r = self.row_at(ix.row())
        if role == Qt.CheckStateRole and ix.column() == 0:
            r["chk"] = (value == Qt.Checked or value == Qt.Checked.value or value == 2)
            self.dataChanged.emit(ix, ix)
            return True
        if role == Qt.EditRole and ix.column() == 3:
            self.edited.emit(self.idx[ix.row()], str(value))
            return True
        return False

    def refresh_row(self, ri):
        try:
            r = self.idx.index(ri)
        except ValueError:
            return
        self.dataChanged.emit(self.index(r, 0), self.index(r, self.columnCount() - 1))


class MultiLineDelegate(QStyledItemDelegate):
    def createEditor(self, parent, option, index):
        ed = QPlainTextEdit(parent)
        ed.setTabChangesFocus(True)
        ed.setStyleSheet("QPlainTextEdit { background:#1d160c; color:#fff3d6; border:1px solid %s; font-size:13px; }" % GOLD)
        return ed

    def setEditorData(self, ed, index):
        ed.setPlainText(index.data(Qt.EditRole) or "")

    def setModelData(self, ed, model, index):
        model.setData(index, ed.toPlainText(), Qt.EditRole)

    def updateEditorGeometry(self, ed, option, index):
        r = option.rect
        r.setHeight(max(r.height(), 84))
        ed.setGeometry(r)


# ================================================================================================ tab
class TranslateTab(QWidget):
    STEPS = ["Cấu hình", "Chạy dịch", "Duyệt bản dịch", "Kiểm tra && lưu"]
    status_msg = Signal(str)

    def __init__(self, main=None, parent=None):
        super().__init__(parent)
        self.main = main
        self.setStyleSheet(QSS_TR)
        self.ks = A.AccountKeys()        # v4.7: key theo tai khoan (Cai dat AI)
        self.settings = T.load_settings()
        self.mt = self.ents = self.stats = self.project = None
        self.map_path = None
        self.loader = self.worker = self.saver = None
        self.runner = None
        self.rows = []
        self.gl_dirty = set()
        self.reached = 0
        self.sample_res = []
        self.last_run = None
        self.last_save = None
        self.out_path = None
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.timeout.connect(self._save_project)
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 6, 10, 0)
        root.setSpacing(6)
        # ---- dong tren: map + GRT + phien
        top = QFrame()
        top.setObjectName("trTop")
        th = QHBoxLayout(top)
        th.setContentsMargins(0, 0, 0, 0)
        th.setSpacing(8)
        self.pill = lbl("⚑ (chưa chọn map)", "trPill")
        self.badge = lbl("", "trBadge")
        self.badge.hide()
        self.sess = lbl("", "trSess")
        self.sess.setMaximumWidth(460)
        th.addWidget(self.pill)
        th.addWidget(self.badge)
        top.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Preferred)
        self.top = top
        self.pill.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Preferred)
        self.badge.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Preferred)
        # ---- step bar
        sb = QHBoxLayout()
        sb.setSpacing(6)
        self.step_btns = []
        self.step_group = QButtonGroup(self)
        self.step_group.setExclusive(True)
        for i, s in enumerate(self.STEPS):
            b = QPushButton("%d   %s" % (i + 1, s))
            b.setObjectName("trStep")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=i: self.go(k))
            self.step_group.addButton(b, i)
            self.step_btns.append(b)
            sb.addWidget(b, 1)
            if i < 3:
                a = lbl("→", "trSub")
                sb.addWidget(a)
        topw = QHBoxLayout()
        topw.setSpacing(12)
        topw.addWidget(top, 0)
        topw.addLayout(sb, 1)
        root.addLayout(topw)
        # ---- pages
        self.stack = QStackedWidget()
        root.addWidget(self.stack, 1)
        self.page_cfg = self._build_cfg()
        self.page_run = self._build_run()
        self.page_rev = self._build_review()
        self.page_save = self._build_save()
        for p in (self.page_cfg, self.page_run, self.page_rev, self.page_save):
            self.stack.addWidget(p)
        # ---- nav
        nav = QFrame()
        nav.setObjectName("trNav")
        nh = QHBoxLayout(nav)
        nh.setContentsMargins(4, 6, 4, 6)
        nh.setSpacing(8)
        self.nav_left = QPushButton("Huỷ")
        self.nav_left2 = QPushButton("")
        self.nav_left2.hide()
        self.nav_info = lbl("", "trSub", wrap=True)
        self.nav_right2 = QPushButton("")
        self.nav_right2.hide()
        self.nav_right = QPushButton("Tiếp: Dịch toàn bộ →")
        self.nav_right.setObjectName("gold")
        nh.addWidget(self.nav_left)
        nh.addWidget(self.nav_left2)
        nh.addWidget(self.sess)
        nh.addWidget(self.nav_info, 1)
        nh.addWidget(self.nav_right2)
        nh.addWidget(self.nav_right)
        self.nav_left.clicked.connect(self._nav_left)
        self.nav_left2.clicked.connect(self._nav_left2)
        self.nav_right.clicked.connect(self._nav_right)
        self.nav_right2.clicked.connect(self._nav_right2)
        root.addWidget(nav)
        self.go(0, force=True)
        self._update_enabled()

    # ------------------------------------------------------------------------------------------- page 1
    def _build_cfg(self):
        w = QWidget()
        h = QHBoxLayout()
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(10)
        # v4.7: khoi "Nha cung cap AI" chuyen vao hop Cai dat AI -> 1 dong model gon + che do thu
        outer = QVBoxLayout(w)
        outer.setContentsMargins(0, 2, 0, 2)
        outer.setSpacing(8)
        self.model_line = AU.ModelLine("translate", self)
        self.model_line.changed.connect(lambda: (self._refresh_est(), self._update_enabled()))
        self.mock_chk = self.model_line.mock
        self.mock_chk.setChecked(bool(self.settings.get("mock")))
        self.mock_chk.toggled.connect(self._mock_toggled)
        outer.addWidget(self.model_line)
        outer.addLayout(h, 1)
        # card 2: noi dung
        c2, v2 = card("Nội dung cần dịch")
        self.grp_chk = {}
        self.grp_cnt = {}
        for gid, label, sub in T.GROUPS:
            row = QHBoxLayout()
            row.setSpacing(6)
            cb = QCheckBox(label)
            cb.setChecked(bool(self.settings["groups"].get(gid, True)))
            cb.toggled.connect(self._groups_changed)
            col = QVBoxLayout()
            col.setSpacing(0)
            col.addWidget(cb)
            col.addWidget(lbl("      " + sub, "trSub"))
            row.addLayout(col, 1)
            cnt = lbl("—", "trVal")
            cnt.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            row.addWidget(cnt)
            self.grp_chk[gid] = cb
            self.grp_cnt[gid] = cnt
            v2.addLayout(row)
        self.lock_lbl = lbl("", "trSub", wrap=True)
        v2.addWidget(self.lock_lbl)
        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setStyleSheet("color:%s" % LINE)
        v2.addWidget(sep)
        lh = QHBoxLayout()
        lh.addWidget(lbl("Ngôn ngữ nguồn", "trSub"))
        self.lang_lbl = lbl("Tự nhận: —", "trBadge")
        self.lang_lbl.setProperty("plain", True)
        lh.addWidget(self.lang_lbl)
        lh.addStretch(1)
        v2.addLayout(lh)
        nh = QHBoxLayout()
        nh.addWidget(lbl("Tên gốc tiếng Trung →", "trSub"))
        self.rb_tv = QRadioButton("Thuần Việt")
        self.rb_hv = QRadioButton("Hán-Việt")
        self.rb_en = QRadioButton("Tiếng Anh")
        _cm = self.settings.get("cjk_names") or "thuanviet"
        {"english": self.rb_en, "hanviet": self.rb_hv}.get(_cm, self.rb_tv).setChecked(True)
        self.rb_hv.toggled.connect(self._cjk_changed)
        self.rb_tv.toggled.connect(self._cjk_changed)
        nh.addWidget(self.rb_tv)
        nh.addWidget(self.rb_hv)
        nh.addWidget(self.rb_en)
        nh.addStretch(1)
        v2.addLayout(nh)
        jh = QHBoxLayout()
        jh.addWidget(lbl("Kiểm tra JASS", "trSub"))
        self.j127 = QCheckBox("1.27 DZ")
        self.j131 = QCheckBox("1.31.1")
        self.j127.setChecked("1.27" in self.settings.get("jass", []))
        self.j131.setChecked("1.31.1" in self.settings.get("jass", []))
        self.j127.toggled.connect(self._jass_changed)
        self.j131.toggled.connect(self._jass_changed)
        jh.addWidget(self.j127)
        jh.addWidget(self.j131)
        jh.addWidget(lbl("mặc định: cả hai", "trSub"))
        jh.addStretch(1)
        v2.addLayout(jh)
        pj = T.pjass_bin()
        self.pjass_lbl = lbl(("pjass: có (%s) – kiểm tra thêm bằng pjass" % os.path.basename(pj)) if pj else
                             ("pjass: không có trên Windows trong bản .exe – dùng kiểm tra JASS riêng của tool "
                              "(mã ngoài chuỗi giữ nguyên, số chuỗi, giới hạn 1023 byte, hàm theo common.j/blizzard.j "
                              "của từng bản)" if os.name == "nt" else
                              "pjass: không tìm thấy – dùng kiểm tra JASS riêng của tool"), "trSub", wrap=True)
        v2.addWidget(self.pjass_lbl)
        v2.addStretch(1)
        # card 3: uoc tinh
        c3, v3 = card("Ước tính & chạy thử")
        eg = QGridLayout()
        eg.setHorizontalSpacing(10)
        eg.setVerticalSpacing(3)
        self.est = {}
        for i, (k, t) in enumerate([("n", "Chuỗi cần dịch"), ("chars", "Ký tự"), ("tok", "Token ước tính (vào / ra)"),
                                    ("batches", "Số lô"), ("done", "Đã có bản dịch (phiên trước)"),
                                    ("cost", "Chi phí ước tính")]):
            eg.addWidget(lbl(t, "trSub"), i, 0)
            v = lbl("—", "trValBig" if k == "cost" else "trVal")
            v.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            eg.addWidget(v, i, 1)
            self.est[k] = v
        v3.addLayout(eg)
        self.price_lbl = lbl("", "trSub", wrap=True)
        v3.addWidget(self.price_lbl)
        ch = QHBoxLayout()
        ch.addWidget(lbl("Trần chi phí", "trSub"))
        self.cap_sp = QDoubleSpinBox()
        self.cap_sp.setRange(0, 10000)
        self.cap_sp.setDecimals(2)
        self.cap_sp.setPrefix("$ ")
        self.cap_sp.setValue(A.AiSettings.load().cap("translate"))     # mac dinh tu Cai dat AI, sua duoc cho lan chay
        self.cap_sp.setFixedWidth(100)
        self.cap_sp.valueChanged.connect(self._cap_changed)
        ch.addWidget(self.cap_sp)
        ch.addWidget(lbl("lần này · chạm trần → dừng hẳn (0 = không giới hạn)", "trSub"), 1)
        v3.addLayout(ch)
        sh = QHBoxLayout()
        self.sample_btn = QPushButton("Chạy thử")
        self.sample_btn.setObjectName("small")
        self.sample_btn.clicked.connect(self.run_sample)
        self.sample_sp = QSpinBox()
        self.sample_sp.setRange(1, 200)
        self.sample_sp.setValue(int(self.settings.get("sample") or 20))
        self.sample_sp.setFixedWidth(64)
        sh.addWidget(self.sample_btn)
        sh.addWidget(self.sample_sp)
        sh.addWidget(lbl("chuỗi rải đều cả map", "trSub"), 1)
        v3.addLayout(sh)
        self.sample_list = QListWidget()
        self.sample_list.setObjectName("trList")
        self.sample_list.setMinimumHeight(60)
        v3.addWidget(self.sample_list, 1)
        self.out_lbl = lbl("", "trSub", wrap=True)
        v3.addWidget(self.out_lbl)
        h.addWidget(c2, 52)
        h.addWidget(c3, 48)
        return w

    # ------------------------------------------------------------------------------------------- page 2
    def _build_run(self):
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 2, 0, 2)
        h.setSpacing(10)
        c1, v1 = card("Tiến độ dịch")
        bh = QHBoxLayout()
        self.big = lbl("0 / 0", "trBig")
        bh.addWidget(self.big)
        bh.addWidget(lbl("chuỗi", "trSub"))
        bh.addStretch(1)
        self.phase_lbl = lbl("", "trSub")
        bh.addWidget(self.phase_lbl)
        v1.addLayout(bh)
        self.bar = QProgressBar()
        self.bar.setObjectName("trBar")
        self.bar.setTextVisible(False)
        v1.addWidget(self.bar)
        tg = QHBoxLayout()
        tg.setSpacing(6)
        self.tiles = {}
        for k, t in (("batch", "Lô"), ("tok", "Token vào / ra"), ("retry", "Thử lại / lỗi"), ("cache", "Từ cache")):
            f = QFrame()
            f.setObjectName("tile")
            fv = QVBoxLayout(f)
            fv.setContentsMargins(8, 4, 8, 4)
            fv.setSpacing(0)
            fv.addWidget(lbl(t, "trSub"))
            v = lbl("—", "trValBig")
            fv.addWidget(v)
            self.tiles[k] = v
            tg.addWidget(f, 1)
        v1.addLayout(tg)
        ch = QHBoxLayout()
        self.cost_lbl = lbl("Chi phí: $0,00", "trVal")
        ch.addWidget(self.cost_lbl)
        ch.addStretch(1)
        self.cap_lbl = lbl("", "trSub")
        ch.addWidget(self.cap_lbl)
        v1.addLayout(ch)
        self.cost_bar = QProgressBar()
        self.cost_bar.setObjectName("trCost")
        self.cost_bar.setTextVisible(False)
        self.cost_bar.setRange(0, 1000)
        v1.addWidget(self.cost_bar)
        v1.addWidget(lbl("Nhật ký", "trSub"))
        self.run_log = QPlainTextEdit()
        self.run_log.setObjectName("trLog")
        self.run_log.setReadOnly(True)
        self.run_log.setMaximumBlockCount(2000)
        v1.addWidget(self.run_log, 1)
        c2, v2 = card("Bản dịch mới nhất")
        self.recent = QListWidget()
        self.recent.setObjectName("trList")
        self.recent.setWordWrap(True)
        v2.addWidget(self.recent, 1)
        v2.addWidget(lbl("Theo nhóm", "trSub"))
        self.grp_bars = {}
        for gid, label, _ in T.GROUPS:
            r = QHBoxLayout()
            r.addWidget(lbl(label, "trSub"), 2)
            b = QProgressBar()
            b.setObjectName("trMini")
            b.setTextVisible(False)
            r.addWidget(b, 3)
            n = lbl("—", "trVal")
            n.setMinimumWidth(90)
            n.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            r.addWidget(n)
            self.grp_bars[gid] = (b, n)
            v2.addLayout(r)
        h.addWidget(c1, 56)
        h.addWidget(c2, 44)
        return w

    # ------------------------------------------------------------------------------------------- page 3
    def _build_review(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 2, 0, 2)
        v.setSpacing(5)
        fh = QHBoxLayout()
        fh.setSpacing(5)
        self.chips = {}
        self.chip_group = QButtonGroup(self)
        self.chip_group.setExclusive(True)
        for k, t in (("all", "Tất cả"), ("code", "⚠ Sai mã"), ("len", "↔ Quá dài"), ("un", "≡ Chưa dịch"),
                     ("lock", "⌘ Mã/khoá"), ("pend", "Chưa duyệt"), ("rej", "Đã bỏ")):
            b = QPushButton(t)
            b.setObjectName("chipF")
            b.setCheckable(True)
            b.clicked.connect(self._apply_filter)
            self.chip_group.addButton(b)
            self.chips[k] = b
            fh.addWidget(b)
        self.chips["all"].setChecked(True)
        fh.addStretch(1)
        from PySide6.QtWidgets import QComboBox
        self.grp_combo = QComboBox()
        self.grp_combo.addItem("Mọi nhóm", "")
        for gid, label, _ in T.GROUPS:
            self.grp_combo.addItem(label, gid)
        self.grp_combo.currentIndexChanged.connect(self._apply_filter)
        fh.addWidget(self.grp_combo)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Tìm trong gốc / bản dịch…")
        self.search.setFixedWidth(220)
        self.search.textChanged.connect(lambda _t: self._filter_timer.start(250))
        self._filter_timer = QTimer(self)
        self._filter_timer.setSingleShot(True)
        self._filter_timer.timeout.connect(self._apply_filter)
        fh.addWidget(self.search)
        v.addLayout(fh)
        sp = QSplitter(Qt.Horizontal)
        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        lv.setSpacing(4)
        self.model = ReviewModel(self)
        self.model.edited.connect(self._row_edited)
        self.table = QTableView()
        self.table.setObjectName("trTable")
        self.table.setModel(self.model)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.table.setEditTriggers(QAbstractItemView.DoubleClicked | QAbstractItemView.EditKeyPressed |
                                   QAbstractItemView.AnyKeyPressed)
        self.table.setItemDelegateForColumn(3, MultiLineDelegate(self.table))
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(24)
        self.table.setWordWrap(False)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.Fixed)
        hh.setSectionResizeMode(1, QHeaderView.Interactive)
        hh.setSectionResizeMode(2, QHeaderView.Stretch)
        hh.setSectionResizeMode(3, QHeaderView.Stretch)
        hh.setSectionResizeMode(4, QHeaderView.Interactive)
        hh.setSectionResizeMode(5, QHeaderView.Fixed)
        hh.setSectionResizeMode(6, QHeaderView.Fixed)
        self.table.setColumnWidth(0, 26)
        self.table.setColumnWidth(1, 150)
        self.table.setColumnWidth(4, 96)
        self.table.setColumnWidth(5, 30)
        self.table.setColumnWidth(6, 30)
        self.table.clicked.connect(self._table_clicked)
        self.table.selectionModel().currentRowChanged.connect(lambda cur, _p: self._show_detail(cur))
        lv.addWidget(self.table, 1)
        dbox = QFrame()
        dbox.setObjectName("trDetailBox")
        dbox.setFixedHeight(104)
        dh = QVBoxLayout(dbox)
        dh.setContentsMargins(8, 3, 8, 4)
        dh.setSpacing(2)
        self.detail_hdr = lbl("Chọn 1 dòng để xem đầy đủ (mã màu hiển thị như trong game). Nhấp đúp ô Bản dịch để sửa.", "trSub")
        dh.addWidget(self.detail_hdr)
        dr = QHBoxLayout()
        dr.setSpacing(10)
        self.detail_src = lbl("", None, wrap=True, rich=True)
        self.detail = lbl("", None, wrap=True, rich=True)
        for d in (self.detail_src, self.detail):
            d.setAlignment(Qt.AlignTop | Qt.AlignLeft)
            d.setTextInteractionFlags(Qt.TextSelectableByMouse)
            sa = QScrollArea()
            sa.setWidgetResizable(True)
            sa.setFrameShape(QFrame.NoFrame)
            sa.setWidget(d)
            sa.setStyleSheet("QScrollArea { background: transparent; } QScrollArea > QWidget > QWidget { background: transparent; }")
            dr.addWidget(sa, 1)
        dh.addLayout(dr, 1)
        lv.addWidget(dbox)
        bh = QHBoxLayout()
        bh.setSpacing(5)
        for t, fn in (("✓ Duyệt mục đã chọn", lambda: self._bulk("a", "sel")),
                      ("✕ Bỏ mục đã chọn", lambda: self._bulk("r", "sel")),
                      ("✓ Duyệt hết dòng không cảnh báo", lambda: self._bulk("a", "clean")),
                      ("✕ Bỏ hết dòng sai mã", lambda: self._bulk("r", "code")),
                      ("↺ Dịch lại mục đã chọn", self._retranslate_sel)):
            b = QPushButton(t)
            b.setObjectName("small")
            b.clicked.connect(fn)
            bh.addWidget(b)
        bh.addStretch(1)
        self.chk_all = QPushButton("☑ Chọn hết (đang lọc)")
        self.chk_all.setObjectName("small")
        self.chk_all.clicked.connect(self._check_all)
        bh.addWidget(self.chk_all)
        lv.addLayout(bh)
        sp.addWidget(left)
        # glossary
        gw = QFrame()
        gw.setObjectName("trCard")
        gv = QVBoxLayout(gw)
        gv.setContentsMargins(8, 6, 8, 8)
        gv.setSpacing(4)
        gt = QHBoxLayout()
        gt.addWidget(lbl("Thuật ngữ", "trCardTitle"))
        gt.addStretch(1)
        self.gl_count = lbl("", "trSub")
        gt.addWidget(self.gl_count)
        gv.addLayout(gt)
        self.gl_search = QLineEdit()
        self.gl_search.setPlaceholderText("Lọc thuật ngữ…")
        self.gl_search.textChanged.connect(self._fill_glossary)
        gv.addWidget(self.gl_search)
        self.gl_table = QTableWidget(0, 3)
        self.gl_table.setObjectName("trTable")
        self.gl_table.setHorizontalHeaderLabels(["Gốc", "Dịch", "Ghi chú"])
        self.gl_table.verticalHeader().setVisible(False)
        self.gl_table.verticalHeader().setDefaultSectionSize(22)
        self.gl_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.gl_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.gl_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Interactive)
        self.gl_table.setColumnWidth(2, 60)
        self.gl_table.itemChanged.connect(self._gl_item_changed)
        gv.addWidget(self.gl_table, 1)
        g1 = QHBoxLayout()
        g1.setSpacing(4)
        for t, fn in (("+ Thêm", self._gl_add), ("Xoá", self._gl_del), ("Nhập CSV", self._gl_import),
                      ("Xuất CSV", self._gl_export)):
            b = QPushButton(t)
            b.setObjectName("small")
            b.clicked.connect(fn)
            g1.addWidget(b)
        gv.addLayout(g1)
        self.gl_info = lbl("", "trWarn", wrap=True)
        gv.addWidget(self.gl_info)
        self.gl_retr = QPushButton("↺ Dịch lại 0 chuỗi")
        self.gl_retr.setObjectName("small")
        self.gl_retr.clicked.connect(self._retranslate_glossary)
        self.gl_retr.setEnabled(False)
        gv.addWidget(self.gl_retr)
        sp.addWidget(gw)
        sp.setStretchFactor(0, 4)
        sp.setStretchFactor(1, 1)
        sp.setSizes([900, 300])
        v.addWidget(sp, 1)
        return w

    # ------------------------------------------------------------------------------------------- page 4
    def _build_save(self):
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 2, 0, 2)
        h.setSpacing(10)
        c1, v1 = card("Kiểm tra trước khi lưu")
        self.check_list = QListWidget()
        self.check_list.setObjectName("trList")
        self.check_list.setWordWrap(True)
        v1.addWidget(self.check_list, 1)
        rh = QHBoxLayout()
        self.recheck_btn = QPushButton("⟳ Kiểm tra lại")
        self.recheck_btn.setObjectName("small")
        self.recheck_btn.clicked.connect(self.run_precheck)
        rh.addWidget(self.recheck_btn)
        self.check_state = lbl("", "trSub", wrap=True)
        rh.addWidget(self.check_state, 1)
        v1.addLayout(rh)
        c2, v2 = card("Lưu bản dịch")
        sg = QGridLayout()
        sg.setHorizontalSpacing(10)
        sg.setVerticalSpacing(4)
        self.sv = {}
        for i, (k, t) in enumerate([("applied", "Bản dịch được áp dụng"), ("kept", "Giữ bản gốc (bỏ / chưa dịch / lỗi)"),
                                    ("locked", "Mã / khoá / lệnh chat giữ nguyên"), ("segments", "Vị trí chữ được ghi"),
                                    ("cost", "Chi phí thực (cả phiên)")]):
            sg.addWidget(lbl(t, "trSub"), i, 0)
            v = lbl("—", "trValBig" if k in ("applied", "cost") else "trVal")
            v.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            sg.addWidget(v, i, 1)
            self.sv[k] = v
        v2.addLayout(sg)
        v2.addWidget(lbl("File xuất (map gốc không bao giờ bị ghi đè)", "trSub"))
        oh = QHBoxLayout()
        self.out_ed = QLineEdit()
        oh.addWidget(self.out_ed, 1)
        b = QPushButton("Chọn…")
        b.setObjectName("small")
        b.clicked.connect(self._choose_out)
        oh.addWidget(b)
        v2.addLayout(oh)
        self.rep_chk = QCheckBox("Xuất báo cáo CSV cạnh file map (gốc · bản dịch · cảnh báo)")
        self.rep_chk.setChecked(True)
        self.cache_chk = QCheckBox("Giữ cache & trạng thái duyệt cho lần sau")
        self.cache_chk.setChecked(True)
        v2.addWidget(self.rep_chk)
        v2.addWidget(self.cache_chk)
        # v4.25: 2 che do xuat tach bach
        self.save_btn = QPushButton("⬇  Chỉ xuất dòng đã duyệt")
        self.save_btn.setObjectName("gold")
        self.save_btn.setMinimumHeight(46)
        self.save_btn.setToolTip("Chỉ ghi các dòng ĐÃ DUYỆT vào file ở trên (<map>_VI.w3x). "
                                 "Dòng chưa duyệt giữ nguyên chữ gốc. Map gốc không bị thay đổi.")
        self.save_btn.clicked.connect(lambda _c=False: self.do_save(T.EXPORT_APPROVED))
        v2.addWidget(self.save_btn)
        self.draft_btn = QPushButton("📝  Xuất bản nháp")
        self.draft_btn.setMinimumHeight(40)
        self.draft_btn.setToolTip("Ghi dòng đã duyệt + dòng đã dịch nhưng CHƯA duyệt vào file bản nháp riêng "
                                  "(<tên file ở trên>_nhap.w3x). Map gốc không bị thay đổi.")
        self.draft_btn.clicked.connect(lambda _c=False: self.do_save(T.EXPORT_DRAFT))
        v2.addWidget(self.draft_btn)
        self.draft_lbl = lbl("", "trSub", wrap=True)
        v2.addWidget(self.draft_lbl)
        self.save_prog = QProgressBar()
        self.save_prog.setRange(0, 0)
        self.save_prog.hide()
        v2.addWidget(self.save_prog)
        self.save_res = lbl("", "trSub", wrap=True, rich=True)
        self.save_res.setTextInteractionFlags(Qt.TextSelectableByMouse)
        v2.addWidget(self.save_res)
        v2.addStretch(1)
        h.addWidget(c1, 55)
        h.addWidget(c2, 45)
        return w

    # =========================================================================================== map
    def set_map(self, path, res=None):
        if self.worker and self.worker.isRunning():
            return
        self.map_path = os.path.abspath(path)
        self.pill.setText("⚑ " + os.path.basename(path))
        self.pill.setToolTip(path)
        self._relayout_top()
        self.sess.setText("● Đang tách chuỗi…")
        self.mt = self.ents = self.project = None
        self.reached = 0
        self.go(0, force=True)
        self._update_enabled()
        self.loader = LoadWorker(path, self)
        self.loader.done.connect(self._loaded)
        self.loader.failed.connect(self._load_failed)
        self.loader.start()

    def _relayout_top(self):
        for w in (self.pill, self.badge):
            w.setMinimumWidth(0)
            w.setMaximumWidth(16777215)
            w.setFixedWidth(w.sizeHint().width())
        self.top.layout().invalidate()
        self.top.layout().activate()
        self.top.setFixedWidth(self.top.layout().sizeHint().width())
        self.top.updateGeometry()

    def _load_failed(self, tb):
        self.sess.setText("● Không tách được chuỗi: %s" % tb.strip().splitlines()[-1][:120])
        self.log("[!] Dịch AI: " + tb)

    def _loaded(self, data):
        mt, ents, st, pr = data
        if self.project is not None:
            self.project.close()
        self.mt, self.ents, self.stats, self.project = mt, ents, st, pr
        self.badge.setText("GRT · đọc kiểu WC3" if mt.protected else "MPQ thường")
        self.badge.setProperty("plain", not mt.protected)
        self.badge.setToolTip("\n".join(mt.notes) or "MPQ chuẩn")
        repolish(self.badge)
        self.badge.show()
        self._relayout_top()
        self.lang_lbl.setText("Tự nhận: %s" % ("Tiếng Trung" if mt.lang == "zh" else "Tiếng Anh"))
        self.rb_tv.setEnabled(True)
        self.rb_hv.setEnabled(True)
        self.rb_en.setEnabled(True)
        self.out_path = T.vi_path(mt.path)
        self.out_ed.setText(self.out_path)
        self._update_draft_lbl()
        if not getattr(self, "_draft_lbl_connected", False):
            self.out_ed.textChanged.connect(self._update_draft_lbl)
            self._draft_lbl_connected = True
        self.out_lbl.setText("File xuất: <b>%s</b>" % html.escape(os.path.basename(self.out_path)))
        self.out_lbl.setTextFormat(Qt.RichText)
        T.seed_glossary(pr, mt, self.grp_chk["name"].isChecked())
        self._refresh_counts()
        self._rebuild_rows()
        nrow = sum(1 for r in self.rows if r["vi"])
        if nrow:
            self.sess.setText("● Phiên dịch đã lưu: %s bản dịch · tiếp tục được" % fmt_n(nrow))
            self.reached = 2
        else:
            self.sess.setText("● %s chuỗi · %s file văn bản%s" % (fmt_n(len(mt.segs)), len(mt.files),
                                                                 " · %d SLK (số liệu, không dịch)" % len(mt.slk) if mt.slk else ""))
        self.log("[*] Dịch AI: %s chuỗi tách từ %d file; %d SLK chỉ chứa số liệu/ID (không dịch). Phiên: %s" %
                 (fmt_n(len(mt.segs)), len(mt.files), len(mt.slk), pr.dir))
        self._update_enabled()
        self.go(0, force=True)

    def log(self, msg):
        if self.main is not None and hasattr(self.main, "log"):
            try:
                self.main.log(msg)
            except Exception:  # noqa: BLE001
                pass

    # =========================================================================================== model (v4.7)
    def _ai(self):
        return A.AiSettings.load()

    def _chain(self):
        mk = self.mock_chk.isChecked()
        pr, fb = self._ai().chain("translate", self.ks, mock=mk)
        if pr is None:
            pr = T.provider_cfg(dict(self.settings, provider="grok_cli"), None, mock=True)
            pr["label"] = "Grok CLI"
        for c in (pr, fb):
            if c is not None:
                c["cjk_names"] = self.settings.get("cjk_names", "thuanviet")
                c["cost_cap"] = float(self.cap_sp.value()) if hasattr(self, "cap_sp") else c.get("cost_cap", 0)
        return pr, fb

    def _mock_toggled(self, on):
        self.settings["mock"] = bool(on)
        self._persist()
        self._update_enabled()

    def _groups_changed(self):
        self.settings["groups"] = {g: self.grp_chk[g].isChecked() for g in self.grp_chk}
        self._persist()
        self._refresh_est()

    def _cjk_changed(self):
        self.settings["cjk_names"] = "english" if self.rb_en.isChecked() else ("hanviet" if self.rb_hv.isChecked() else "thuanviet")
        self._persist()

    def _jass_changed(self):
        self.settings["jass"] = [v for v, cb in (("1.27", self.j127), ("1.31.1", self.j131)) if cb.isChecked()]
        self._persist()

    def _cap_changed(self, v):
        self._update_nav()          # v4.7: tran chi cho lan chay nay (mac dinh nam trong Cai dat AI)

    def _persist(self):
        self.settings["sample"] = self.sample_sp.value() if hasattr(self, "sample_sp") else 20
        try:
            T.save_settings(self.settings)
        except Exception:  # noqa: BLE001
            pass

    def jass_versions(self):
        v = tuple(self.settings.get("jass") or ())
        return v or T.JASS_VERSIONS

    # =========================================================================================== counts / estimate
    def _enabled_groups(self):
        return {g for g, cb in self.grp_chk.items() if cb.isChecked()}

    def _refresh_counts(self):
        if not self.ents:
            return
        gc = T.group_counts(self.ents)
        for g, d in gc.items():
            self.grp_cnt[g].setText("%s chuỗi · %s ký tự" % (fmt_n(d["n"]), fmt_k(d["chars"])))
            self.grp_cnt[g].setToolTip("%d chuỗi mã/khoá giữ nguyên" % d["locked"])
        nl = sum(1 for e in self.ents.values() if e.status == "locked")
        self.lock_lbl.setText("⌘ %s chuỗi trông như mã / ID / khoá / lệnh chat / chuỗi so sánh trong trigger: "
                              "luôn giữ nguyên, không gửi AI." % fmt_n(nl))
        self._refresh_est()

    def todo_entries(self, only_missing=True):
        if not self.ents:
            return []
        gs = self._enabled_groups()
        out = []
        for e in self.ents.values():
            if e.status == "locked" or e.group not in gs:
                continue
            if only_missing and self.project:
                r = self.project.row(e.key)
                if r and r.get("vi") and r.get("src") == e.text:
                    continue
            out.append(e)
        return out

    def _cfg(self):
        return self._chain()[0]

    def _refresh_est(self):
        if not self.ents:
            return
        allt = self.todo_entries(only_missing=False)
        miss = self.todo_entries(only_missing=True)
        cfg = self._cfg()
        es = T.estimate(miss, cfg)
        self.est["n"].setText(fmt_n(len(allt)) + ("" if len(miss) == len(allt) else "  (còn %s)" % fmt_n(len(miss))))
        self.est["chars"].setText(fmt_n(sum(len(e.text) for e in allt)))
        self.est["tok"].setText("~%s / ~%s" % (fmt_k(es["tok_in"]), fmt_k(es["tok_out"])))
        self.est["batches"].setText("%s lô × ≤%d chuỗi" % (fmt_n(es["batches"]), cfg["batch_size"]))
        self.est["done"].setText(fmt_n(len(allt) - len(miss)))
        if cfg["price_in"] or cfg["price_out"]:
            self.est["cost"].setText("%s – %s" % (fmt_usd_vi(es["cost_lo"]), fmt_usd_vi(es["cost_hi"])))
        else:
            self.est["cost"].setText("? (nhập giá)")
        self.est["cost"].setToolTip("Ước tính: vào ≈ ký tự/3,2 + 25/chuỗi + 1.100/lô; ra ≈ ký tự/2,2; "
                                    "mức cao tính thêm token suy luận. Grok CLI tự báo chi phí thật.")
        self._last_est = es
        pr, fb = self._chain()
        self.price_lbl.setText("Giá %s · %s: vào %s · ra %s USD / 1M token%s" % (
            pr.get("label", ""), pr.get("model", ""), A.fmt_usd(pr["price_in"]), A.fmt_usd(pr["price_out"]),
            (" · dự phòng %s: %s / %s" % (fb["model"], A.fmt_usd(fb["price_in"]), A.fmt_usd(fb["price_out"]))) if fb else ""))
        self._update_enabled()

    # =========================================================================================== navigation
    def go(self, k, force=False):
        if not force and k > self.reached:
            k = self.reached
        if k < 0:
            k = 0
        self.stack.setCurrentIndex(k)
        for i, b in enumerate(self.step_btns):
            b.setChecked(i == k)
            b.setProperty("done", i < self.reached and i != k)
            repolish(b)
        if k == 2:
            self._rebuild_rows()
        if k == 3:
            self._fill_save_stats()
            if self.mt is not None and not (self.saver and self.saver.isRunning()):
                QTimer.singleShot(50, self.run_precheck)
        self._update_nav()

    def cur(self):
        return self.stack.currentIndex()

    def _running(self):
        return bool(self.worker and self.worker.isRunning())

    def _update_enabled(self):
        ok = self.ents is not None
        for i, b in enumerate(self.step_btns):
            b.setEnabled(ok and (i <= self.reached or (i == 1 and self._running())))
        self.sample_btn.setEnabled(ok and not self._running())
        self._update_nav()

    def _update_nav(self):
        k = self.cur()
        self.nav_left2.hide()
        self.nav_right2.hide()
        ready = self.ents is not None
        run = self._running()
        if k == 0:
            self.nav_left.setText("Huỷ")
            self.nav_left.setEnabled(run)
            n = len(self.todo_entries()) if ready else 0
            done = len(self.todo_entries(False)) - n if ready else 0
            self.nav_right.setText(("Tiếp: Dịch %s chuỗi còn lại →" % fmt_n(n)) if done and n else
                                   ("Tiếp: Dịch toàn bộ →" if n else "Tiếp: Duyệt →"))
            self.nav_right.setEnabled(ready and not run)
            if done:
                self.nav_right2.setText("Bỏ qua, tới Duyệt →")
                self.nav_right2.show()
                self.nav_right2.setEnabled(not run)
            mk = self.mock_chk.isChecked()
            cfg = self._cfg() if ready else {}
            cap = float(self.cap_sp.value())
            info = []
            if mk:
                info.append("Chế độ thử: bản dịch giả, không gọi AI.")
            elif ready and not (cfg.get("price_in") or cfg.get("price_out")) and cap:
                info.append("⚠ Giá = 0 → trần chi phí không tính được.")
            if ready and getattr(self, "_last_est", None) and cap and not mk and self._last_est["cost_hi"] > cap:
                info.append("Ước tính cao nhất vượt trần %s: sẽ dừng khi chạm trần." % fmt_usd_vi(cap))
            self.nav_info.setText(" ".join(info))
        elif k == 1:
            self.nav_left.setText("‖ Tạm dừng" if not (self.runner and self.runner.paused) else "▶ Tiếp tục")
            self.nav_left.setEnabled(run)
            self.nav_left2.setText("■ Dừng (giữ phần đã dịch)")
            self.nav_left2.show()
            self.nav_left2.setEnabled(run)
            self.nav_right.setText("Tiếp: Duyệt bản dịch →")
            self.nav_right.setEnabled(not run and self.reached >= 2)
        elif k == 2:
            self.nav_left.setText("← Cấu hình")
            self.nav_left.setEnabled(not run)
            nerr = sum(1 for r in self.rows if r["st"] != "r" and r["vi"] and any(w == "code" for w, _ in r["warn"]))
            self.nav_info.setText(("<span style='color:%s'>⚠ %d dòng sai mã sẽ không được ghi – sửa hoặc bỏ.</span>" % (RED, nerr))
                                  if nerr else "Dòng chưa duyệt (không cảnh báo) cũng được áp dụng; dòng ✕ giữ bản gốc.")
            self.nav_info.setTextFormat(Qt.RichText)
            self.nav_right.setText("Tiếp: Kiểm tra && lưu →")
            self.nav_right.setEnabled(not run)
        elif k == 3:
            self.nav_left.setText("← Quay lại Duyệt")
            self.nav_left.setEnabled(not (self.saver and self.saver.isRunning()))
            self.nav_right.setText("Mở thư mục" if self.last_save and self.last_save.get("ok") else "⬇ Lưu")
            self.nav_right.setEnabled(bool(self.mt) and not (self.saver and self.saver.isRunning()))
        if k != 0 and k != 2:
            self.nav_info.setText(self.nav_info.text() if k == 1 else "")

    def _nav_left(self):
        k = self.cur()
        if k == 0:
            if self._running():
                self.runner.stop("user")
        elif k == 1:
            if self.runner:
                if self.runner.paused:
                    self.runner.resume()
                    self._rlog("▶ Tiếp tục")
                else:
                    self.runner.pause()
                    self._rlog("‖ Tạm dừng (lô đang gửi sẽ chạy xong)")
            self._update_nav()
        elif k == 2:
            self.go(0)
        elif k == 3:
            self.go(2)

    def _nav_left2(self):
        if self.cur() == 1 and self.runner:
            self.runner.stop("user")
            self._rlog("■ Dừng: giữ phần đã dịch")

    def _nav_right(self):
        k = self.cur()
        if k == 0:
            if self.todo_entries():
                self.start_run()
            else:
                self.reached = max(self.reached, 2)
                self.go(2)
        elif k == 1:
            self.go(2)
        elif k == 2:
            self.reached = max(self.reached, 3)
            self.go(3)
        elif k == 3:
            if self.last_save and self.last_save.get("ok"):
                self._open_dir(os.path.dirname(self.last_save["out"]))
            else:
                self.do_save()

    def _nav_right2(self):
        if self.cur() == 0:
            self.reached = max(self.reached, 2)
            self.go(2)

    # =========================================================================================== run
    def _check_ready(self):
        if self.mock_chk.isChecked():
            return True
        errs = [x for lv, x in self._ai().problems("translate", self.ks) if lv == "err"]
        if errs:
            self._msg("Chưa chạy được:\n- " + "\n- ".join(errs) + "\n\nSửa trong ⚙ Tuỳ chọn → Cài đặt AI, hoặc bật Chế độ thử.")
            return False
        return True

    def _msg(self, text):
        if "--selftest" in " ".join(sys.argv):
            self.log("[selftest-translate] " + text)
            return
        QMessageBox.warning(self, "Dịch AI", text)

    def _make_runner(self, extra=None):
        cfg, fb = self._chain()
        if extra:
            cfg.update(extra)
            if fb is not None and "cost_cap" in extra:
                fb["cost_cap"] = extra["cost_cap"]
        return T.Runner(self.project, cfg, mock=self.mock_chk.isChecked(), map_title=self.mt.stem, fallback_cfg=fb)

    def run_sample(self):
        if not self.ents or self._running() or not self._check_ready():
            return
        n = self.sample_sp.value()
        ents = T.sample_entries(self.todo_entries(False), n)
        self.sample_list.clear()
        self.sample_list.addItem("Đang chạy thử %d chuỗi…" % len(ents))
        self.runner = self._make_runner(dict(cost_cap=min(float(self.cap_sp.value()) or 0.5, 0.5)))
        self._sample_mode = True
        self.worker = RunWorker(self.runner, ents, force=True, parent=self)
        self.worker.result.connect(self._sample_result)
        self.worker.log.connect(self.log)
        self.worker.done.connect(self._sample_done)
        self.worker.start()
        self._update_enabled()

    def _sample_result(self, items):
        if self.sample_list.count() == 1 and self.sample_list.item(0).text().startswith("Đang chạy thử"):
            self.sample_list.clear()
        for key, src, vi in items:
            it = QListWidgetItem("%s\n  → %s" % (one_line(T.strip_codes(src), 90), one_line(T.strip_codes(vi), 90)))
            it.setToolTip("<b>Gốc:</b> %s<br><b>Dịch:</b> %s" % (color_html(src), color_html(vi)))
            self.sample_list.addItem(it)

    def _sample_done(self, res):
        self._sample_mode = False
        self.sample_list.addItem("— xong: %d dịch, %d lỗi · %s%s" % (
            res.get("translated", 0), res.get("failed", 0), fmt_usd_vi(res.get("cost", 0), 4),
            " (mock)" if self.mock_chk.isChecked() else ""))
        if res.get("fatal"):
            self.sample_list.addItem("LỖI: %s" % one_line(res["fatal"], 200))
        self.worker = None
        self._refresh_est()
        self._update_enabled()

    def start_run(self, entries=None, force=False, back_to=None):
        if not self.ents or self._running() or not self._check_ready():
            return False
        ents = entries if entries is not None else self.todo_entries()
        if not ents:
            return False
        self._back_to = back_to
        self.runner = self._make_runner()
        self._run_total = len(ents)
        self._grp_total = {g: 0 for g, _, _ in T.GROUPS}
        self._grp_done = {g: 0 for g, _, _ in T.GROUPS}
        self._key_group = {e.key: e.group for e in ents}
        for e in ents:
            self._grp_total[e.group] += 1
        self._run_done = 0
        self.recent.clear()
        self.run_log.clear()
        self.bar.setRange(0, max(1, len(ents)))
        self.bar.setValue(0)
        self.big.setText("0 / %s" % fmt_n(len(ents)))
        cap = float(self.runner.cfg.get("cost_cap") or 0)
        self.cap_lbl.setText(("trần %s" % fmt_usd_vi(cap)) if cap else "không đặt trần")
        self._upd_cost(0.0)
        for g, (b, n) in self.grp_bars.items():
            b.setRange(0, max(1, self._grp_total[g]))
            b.setValue(0)
            n.setText("0 / %s" % fmt_n(self._grp_total[g]) if self._grp_total[g] else "—")
        self.tiles["batch"].setText("0 / ?")
        self.tiles["tok"].setText("0 / 0")
        self.tiles["retry"].setText("0 / 0")
        self.tiles["cache"].setText("0")
        mk = self.mock_chk.isChecked()
        cfg = self.runner.cfg
        fb = self.runner.fallback_cfg
        self._rlog("Bắt đầu: %s chuỗi · %s · model %s%s%s" % (
            fmt_n(len(ents)), cfg.get("label") or T.PROVIDERS[cfg["provider"]]["label"], cfg["model"] or "?",
            (" · dự phòng %s · %s" % (fb.get("label"), fb.get("model"))) if fb and not mk else "",
            " · CHẾ ĐỘ THỬ (mock)" if mk else ""))
        self.phase_lbl.setText("")
        self.reached = max(self.reached, 1)
        self.worker = RunWorker(self.runner, ents, force=force, parent=self)
        self.worker.progress.connect(self._on_progress)
        self.worker.result.connect(self._on_result)
        self.worker.log.connect(self._rlog)
        self.worker.done.connect(self._run_done_cb)
        self.worker.start()
        self.t_run = time.time()
        self.go(1, force=True)
        self._update_enabled()
        return True

    def _rlog(self, m):
        self.run_log.appendPlainText("[%s] %s" % (time.strftime("%H:%M:%S"), m))

    def _upd_cost(self, c):
        cap = float(self.runner.cfg.get("cost_cap") or 0) if self.runner else 0
        mk = self.mock_chk.isChecked()
        self.cost_lbl.setText("Chi phí: %s%s" % (fmt_usd_vi(c, 4 if c < 1 else 2), " (giả lập – mock không tốn tiền)" if mk else ""))
        self.cost_bar.setValue(int(1000 * min(1.0, c / cap)) if cap else 0)

    def _on_progress(self, d):
        self._upd_cost(d.get("cost", 0))
        u = d.get("usage") or {}
        self.tiles["batch"].setText("%s / %s" % (fmt_n(d.get("batches", 0)), fmt_n(d.get("batches_total", 0))))
        self.tiles["tok"].setText("%s / %s" % (fmt_k(u.get("prompt_tokens", 0)), fmt_k(u.get("completion_tokens", 0) + u.get("reasoning_tokens", 0))))
        self.tiles["retry"].setText("%s / %s" % (fmt_n(u.get("retries", 0)), fmt_n(u.get("errors", 0))))
        self.tiles["cache"].setText(fmt_n(d.get("cached", 0)))
        self.phase_lbl.setText("đang dịch tên" if d.get("phase") == "name" else "đang dịch nội dung")

    def _on_result(self, items):
        for key, src, vi in items:
            self._run_done += 1
            g = self._key_group.get(key)
            if g:
                self._grp_done[g] += 1
        self.bar.setValue(self._run_done)
        self.big.setText("%s / %s" % (fmt_n(self._run_done), fmt_n(self._run_total)))
        for g, (b, n) in self.grp_bars.items():
            if self._grp_total.get(g):
                b.setValue(self._grp_done[g])
                n.setText("%s / %s" % (fmt_n(self._grp_done[g]), fmt_n(self._grp_total[g])))
        for key, src, vi in items[-4:]:
            it = QListWidgetItem("%s\n  → %s" % (one_line(T.strip_codes(src), 80), one_line(T.strip_codes(vi), 80)))
            self.recent.insertItem(0, it)
        while self.recent.count() > 40:
            self.recent.takeItem(self.recent.count() - 1)

    def _run_done_cb(self, res):
        self.worker = None
        self.last_run = res
        sr = res.get("stop_reason")
        msg = "Xong: %s dịch · %s lỗi kiểm tra · %s dừng/chưa gửi · %s · %.0fs" % (
            fmt_n(res.get("translated", 0)), fmt_n(res.get("failed", 0)), fmt_n(res.get("stopped", 0)),
            fmt_usd_vi(res.get("cost", 0), 4), res.get("seconds", 0))
        if sr == "cap":
            msg += " · DỪNG VÌ CHẠM TRẦN CHI PHÍ"
        elif sr == "user":
            msg += " · đã dừng theo yêu cầu"
        if res.get("fatal"):
            msg += "\nLỖI: " + str(res["fatal"])[:400]
        self._rlog(msg)
        self.phase_lbl.setText("đã dừng (trần chi phí)" if sr == "cap" else ("đã dừng" if sr else "hoàn tất"))
        self.reached = max(self.reached, 2)
        self._refresh_est()
        self._rebuild_rows()
        self._update_enabled()
        self.log("[*] Dịch AI: " + msg)
        if getattr(self, "_back_to", None) is not None:
            k, self._back_to = self._back_to, None
            self.go(k)

    # =========================================================================================== review
    def _rebuild_rows(self):
        if not self.ents or not self.project:
            return
        old = {r["e"].key: r.get("chk") for r in self.rows}
        self.rows = T.review_view(self.ents, self.project)
        for r in self.rows:
            r["chk"] = old.get(r["e"].key, False)
        self.model.set_rows(self.rows)
        self._apply_filter()
        self._fill_glossary()
        self._update_chip_counts()

    def _update_chip_counts(self):
        c = dict(all=len(self.rows), code=0, len=0, un=0, lock=0, pend=0, rej=0)
        for r in self.rows:
            ws = {w for w, _ in r["warn"]}
            for k in ("code", "len", "un", "lock"):
                if k in ws:
                    c[k] += 1
            if r["e"].status != "locked":
                if r["st"] == "p" and r["vi"]:
                    c["pend"] += 1
                if r["st"] == "r":
                    c["rej"] += 1
        names = dict(all="Tất cả", code="⚠ Sai mã", len="↔ Quá dài", un="≡ Chưa dịch", lock="⌘ Mã/khoá",
                     pend="Chưa duyệt", rej="Đã bỏ")
        for k, b in self.chips.items():
            b.setText("%s · %s" % (names[k], fmt_n(c[k])))

    def _filter_fn(self):
        k = next((k for k, b in self.chips.items() if b.isChecked()), "all")
        g = self.grp_combo.currentData()
        q = self.search.text().strip().lower()

        def fn(r):
            e = r["e"]
            if g and e.group != g:
                return False
            ws = {w for w, _ in r["warn"]}
            if k in ("code", "len", "un", "lock") and k not in ws:
                return False
            if k == "pend" and not (e.status != "locked" and r["st"] == "p" and r["vi"]):
                return False
            if k == "rej" and r["st"] != "r":
                return False
            if q and q not in e.text.lower() and q not in (r["vi"] or "").lower():
                return False
            return True
        return fn

    def _apply_filter(self):
        self.model.set_filter(self._filter_fn())
        self._update_nav()

    def _show_detail(self, ix):
        if not ix.isValid():
            self.detail.setText("")
            self.detail_src.setText("")
            return
        r = self.model.row_at(ix.row())
        e = r["e"]
        ws = "".join("<br><span style='color:%s'>%s: %s</span>" % (WARN_TXT.get(w, ("", MUTED))[1], WARN_TXT.get(w, (w,))[0],
                                                                   html.escape(d)) for w, d in r["warn"])
        self.detail_hdr.setText("%s · %s · %s · %d vị trí" % (T.GROUP_LABEL.get(e.group, e.group), e.hint or "",
                                                             e.where or "", len(e.sids)))
        self.detail_src.setText("<b style='color:%s'>Gốc:</b> %s" % (GOLD2, color_html(e.text)))
        self.detail.setText("<b style='color:%s'>Bản dịch:</b> %s%s" % (GOLD2, color_html(r["vi"] or "—"), ws))

    def _ri(self, row_dict):
        return self.rows.index(row_dict)

    def _row_edited(self, ri, text):
        r = self.rows[ri]
        e = r["e"]
        if e.status == "locked":
            return
        if text == (r["vi"] or ""):
            return
        self.project.set_tr(e.key, e.text, text, "user")
        r["vi"] = text
        r["by"] = "user"
        r["warn"] = T.row_warnings(e, text)
        self.model.refresh_row(ri)
        self._show_detail(self.table.currentIndex())
        self._update_chip_counts()
        self._update_nav()
        self._save_timer.start(800)

    def _set_status(self, ri, st):
        r = self.rows[ri]
        if r["e"].status == "locked":
            return
        r["st"] = st
        self.project.set_status(r["e"].key, st)
        if self.project.row(r["e"].key) and not self.project.row(r["e"].key).get("src"):
            self.project.row(r["e"].key)["src"] = r["e"].text
        self.model.refresh_row(ri)

    def _table_clicked(self, ix):
        c = ix.column()
        if c not in (5, 6):
            return
        r = self.model.row_at(ix.row())
        ri = self._ri(r)
        want = "a" if c == 5 else "r"
        self._set_status(ri, "p" if r["st"] == want else want)
        self._after_status()

    def _after_status(self):
        self._update_chip_counts()
        self._update_nav()
        self._save_timer.start(800)

    def _targets(self, mode):
        if mode == "sel":
            sel = {self.model.idx[i.row()] for i in self.table.selectionModel().selectedRows()}
            sel |= {i for i in self.model.idx if self.rows[i].get("chk")}
            return sorted(sel)
        if mode == "clean":
            return [i for i in self.model.idx if self.rows[i]["vi"] and not self.rows[i]["warn"]]
        if mode == "code":
            return [i for i, r in enumerate(self.rows) if r["vi"] and any(w == "code" for w, _ in r["warn"])]
        return []

    def _bulk(self, st, mode):
        ids = self._targets(mode)
        for ri in ids:
            self._set_status(ri, st)
        self.log("[*] Dịch AI: %s %d dòng" % ("duyệt" if st == "a" else "bỏ", len(ids)))
        self._after_status()
        return len(ids)

    def _check_all(self):
        on = not all(self.rows[i].get("chk") for i in self.model.idx) if self.model.idx else True
        for i in self.model.idx:
            self.rows[i]["chk"] = on
        self.model.dataChanged.emit(self.model.index(0, 0), self.model.index(max(0, self.model.rowCount() - 1), 0))

    def _retranslate_sel(self):
        ids = self._targets("sel")
        ents = [self.rows[i]["e"] for i in ids if self.rows[i]["e"].status != "locked"]
        if ents:
            self.start_run(ents, force=True, back_to=2)

    def _save_project(self):
        if self.project:
            try:
                self.project.save()
            except Exception as e:  # noqa: BLE001
                self.log("[!] Không lưu được trạng thái duyệt: %s" % e)

    # ---- glossary
    def _fill_glossary(self):
        if not self.project:
            return
        q = self.gl_search.text().strip().lower()
        rows = sorted(self.project.gl.rows.values(), key=lambda r: (r["note"].startswith("auto"), r["english"].lower()))
        if q:
            rows = [r for r in rows if q in r["english"].lower() or q in r["vietnamese"].lower()]
        self.gl_table.blockSignals(True)
        self.gl_table.setRowCount(0)
        for r in rows[:1500]:
            i = self.gl_table.rowCount()
            self.gl_table.insertRow(i)
            for c, k in enumerate(("english", "vietnamese", "note")):
                it = QTableWidgetItem(r[k])
                if c == 0:
                    it.setData(Qt.UserRole, r["english"].lower())
                if c == 2:
                    it.setForeground(QColor(MUTED))
                self.gl_table.setItem(i, c, it)
        self.gl_table.blockSignals(False)
        self.gl_count.setText("%s mục" % fmt_n(len(self.project.gl.rows)))
        self._gl_info()

    def _gl_item_changed(self, it):
        row = it.row()
        k_old = self.gl_table.item(row, 0).data(Qt.UserRole)
        en = (self.gl_table.item(row, 0).text() or "").strip()
        vi = (self.gl_table.item(row, 1).text() if self.gl_table.item(row, 1) else "").strip()
        note = (self.gl_table.item(row, 2).text() if self.gl_table.item(row, 2) else "").strip()
        rows = self.project.gl.rows
        if k_old and k_old in rows and k_old != en.lower():
            del rows[k_old]
        if en:
            if note.startswith("auto"):
                note = "sửa tay"
            rows[en.lower()] = {"english": en, "vietnamese": vi or en, "note": note}
            self.gl_table.blockSignals(True)
            self.gl_table.item(row, 0).setData(Qt.UserRole, en.lower())
            if self.gl_table.item(row, 2):
                self.gl_table.item(row, 2).setText(note)
            self.gl_table.blockSignals(False)
            self.gl_dirty.add(en)
        self.project.gl.save()
        self._gl_info()

    def _gl_info(self):
        n = len(T.glossary_hits(self.ents, self.gl_dirty)) if (self.ents and self.gl_dirty) else 0
        self._gl_hits = n
        self.gl_info.setText(("Đã sửa %d thuật ngữ → %s chuỗi liên quan nên dịch lại." % (len(self.gl_dirty), fmt_n(n)))
                             if self.gl_dirty else "")
        self.gl_retr.setText("↺ Dịch lại %s chuỗi" % fmt_n(n))
        self.gl_retr.setEnabled(bool(n) and not self._running())

    def set_glossary_term(self, en, vi, note="sửa tay"):
        """(dung cho kiem thu) them/sua 1 thuat ngu nhu nguoi dung go."""
        self.project.gl.rows[en.lower()] = {"english": en, "vietnamese": vi, "note": note}
        self.project.gl.save()
        self.gl_dirty.add(en)
        self._fill_glossary()

    def _gl_add(self):
        self.gl_search.clear()
        self.gl_table.blockSignals(True)
        self.gl_table.insertRow(0)
        for c in range(3):
            self.gl_table.setItem(0, c, QTableWidgetItem(""))
        self.gl_table.blockSignals(False)
        self.gl_table.setCurrentCell(0, 0)
        self.gl_table.editItem(self.gl_table.item(0, 0))

    def _gl_del(self):
        rows = sorted({i.row() for i in self.gl_table.selectedIndexes()}, reverse=True)
        for r in rows:
            k = self.gl_table.item(r, 0).data(Qt.UserRole) if self.gl_table.item(r, 0) else None
            if k and k in self.project.gl.rows:
                self.gl_dirty.add(self.project.gl.rows[k]["english"])
                del self.project.gl.rows[k]
            self.gl_table.removeRow(r)
        self.project.gl.save()
        self._gl_info()

    def _gl_import(self):
        p, _ = QFileDialog.getOpenFileName(self, "Nhập thuật ngữ CSV", "", "CSV (*.csv)")
        if not p:
            return
        g2 = T.glossary.Glossary(p)
        for k, r in g2.rows.items():
            old = self.project.gl.rows.get(k)
            if not old or old["vietnamese"] != r["vietnamese"]:
                self.gl_dirty.add(r["english"])
            self.project.gl.rows[k] = r
        self.project.gl.save()
        self._fill_glossary()

    def _gl_export(self):
        p, _ = QFileDialog.getSaveFileName(self, "Xuất thuật ngữ CSV", os.path.join(os.path.dirname(self.map_path or ""),
                                           "glossary.csv"), "CSV (*.csv)")
        if not p:
            return
        g2 = T.glossary.Glossary(p + ".__none__")
        g2.path = p
        g2.rows = dict(self.project.gl.rows)
        g2.save()

    def _retranslate_glossary(self):
        keys = set(T.glossary_hits(self.ents, self.gl_dirty))
        ents = [e for e in self.ents.values() if e.key in keys]
        # dong nguoi dung tu sua: khong dich de
        ents = [e for e in ents if (self.project.row(e.key) or {}).get("by") != "user"]
        if ents and self.start_run(ents, force=True, back_to=2):
            self.gl_dirty.clear()

    # =========================================================================================== save
    def _fill_save_stats(self):
        if not self.ents:
            return
        tr, st = T.build_translation(self.mt, self.ents, self.project)
        self._pre_st = st
        kept = st.get("rejected", 0) + st.get("untranslated", 0) + st.get("blocked", 0)
        self.sv["applied"].setText(fmt_n(st.get("applied", 0)))
        self.sv["kept"].setText(fmt_n(kept))
        self.sv["kept"].setToolTip("bỏ: %d · chưa dịch: %d · lỗi mã: %d" % (st.get("rejected", 0), st.get("untranslated", 0),
                                                                          st.get("blocked", 0)))
        self.sv["locked"].setText(fmt_n(st.get("locked", 0)))
        self.sv["segments"].setText(fmt_n(st.get("segments", 0)))
        spent = float(self.project.state.get("spent") or 0)
        mocks = sum(1 for r in self.project.state.get("runs", []) if r.get("mock"))
        self.sv["cost"].setText(fmt_usd_vi(spent, 4 if spent < 1 else 2) + ("  (+%d lần chạy thử mock: $0)" % mocks if mocks else ""))

    def _set_checks(self, checks, pending=()):
        self.check_list.clear()
        icon = {"ok": ("✓", GREEN), "warn": ("⚠", AMBER), "err": ("✕", RED), "wait": ("…", MUTED)}
        for s, l, d in list(checks) + [("wait", p, "chưa chạy") for p in pending]:
            ic, col = icon.get(s, ("•", MUTED))
            it = QListWidgetItem("%s  %s — %s" % (ic, l, d))
            it.setForeground(QColor(col if s != "ok" else TEXT))
            it.setToolTip(d)
            self.check_list.addItem(it)

    def run_precheck(self):
        if not self.mt or (self.saver and self.saver.isRunning()):
            return
        self._fill_save_stats()
        self.check_state.setText("Đang kiểm tra…")
        vers = self.jass_versions()
        mt, ents, pr = self.mt, self.ents, self.project
        self.saver = SaveWorker(lambda step: dict(checks=T.precheck(mt, ents, pr, vers)[0], pre=True), self)
        self.saver.done.connect(self._precheck_done)
        self.saver.start()
        self._update_nav()

    def _precheck_done(self, res):
        self.saver = None
        ch = res.get("checks") or []
        self._set_checks(ch, pending=["Danh sách file", "Đọc lại map đã lưu"])
        nerr = sum(1 for s, _, _ in ch if s == "err")
        self.check_state.setText(("<span style='color:%s'>%d mục lỗi – sửa trước khi lưu</span>" % (RED, nerr)) if nerr else
                                 "Sẵn sàng lưu. Danh sách file và đọc lại sẽ kiểm tra khi lưu.")
        self.check_state.setTextFormat(Qt.RichText)
        if res.get("error"):
            self.check_state.setText("Lỗi kiểm tra: %s" % res["error"])
        self._update_nav()

    def _choose_out(self):
        p, _ = QFileDialog.getSaveFileName(self, "Lưu bản dịch", self.out_ed.text(), "Warcraft III map (*.w3x *.w3m)")
        if p:
            self.out_ed.setText(p)

    def _update_draft_lbl(self, *_a):
        base = self.out_ed.text().strip() or (T.vi_path(self.mt.path) if self.mt else "")
        self.draft_lbl.setText("Bản nháp sẽ lưu riêng: %s" % os.path.basename(T.draft_path_for(base)) if base else "")

    def draft_out_path(self):
        base = self.out_ed.text().strip() or T.vi_path(self.mt.path)
        return T.draft_path_for(base)

    def do_save(self, mode=T.EXPORT_APPROVED):
        """mode: T.EXPORT_APPROVED ("Chỉ xuất dòng đã duyệt") | T.EXPORT_DRAFT ("Xuất bản nháp")."""
        if mode not in T.EXPORT_MODES:
            mode = T.EXPORT_APPROVED
        if not self.mt or (self.saver and self.saver.isRunning()):
            return
        if mode == T.EXPORT_DRAFT:
            out = self.draft_out_path()
        else:
            out = self.out_ed.text().strip() or T.vi_path(self.mt.path)
            if os.path.splitext(os.path.basename(out))[0].lower().endswith("_nhap"):
                self._msg("Tên file xuất đang kết thúc bằng _nhap (dành cho bản nháp) – chọn tên khác cho bản đã duyệt.")
                return
        if os.path.normcase(os.path.abspath(out)) == os.path.normcase(self.mt.path):
            self._msg("Không được ghi đè map gốc – chọn tên khác.")
            return
        if os.path.exists(out) and "--selftest" not in " ".join(sys.argv):
            if QMessageBox.question(self, "Dịch AI", "%s đã có. Ghi đè bản dịch cũ?\n(Map gốc không bị đụng tới.)"
                                    % os.path.basename(out)) != QMessageBox.Yes:
                return
        self._save_project()
        self.save_btn.setEnabled(False)
        self.draft_btn.setEnabled(False)
        self.save_prog.show()
        self.save_res.setText("Đang lưu (%s)…" % T.EXPORT_LABELS[mode])
        vers = self.jass_versions()
        mt, ents, pr = self.mt, self.ents, self.project
        rep = self.rep_chk.isChecked()

        def job(step):
            r = T.export_vi(mt, ents, pr, mode, out, vers, log=None, progress=step)
            if r.get("ok") and rep:
                cp = os.path.splitext(out)[0] + "_bao_cao.csv"
                T.export_report_csv(ents, pr, cp)
                r["report"] = cp
            return r
        self.saver = SaveWorker(job, self)
        self.saver.step.connect(lambda s: self.save_res.setText(html.escape(s)))
        self.saver.done.connect(self._save_done)
        self.saver.start()
        self._update_nav()

    def _save_done(self, res):
        self.saver = None
        self.last_save = res
        self.save_prog.hide()
        self.save_btn.setEnabled(True)
        self.draft_btn.setEnabled(True)
        self._set_checks(res.get("checks") or [])
        if res.get("ok"):
            if not self.cache_chk.isChecked():
                self.project.close()
                try:
                    os.remove(os.path.join(self.project.dir, "cache.db"))
                except OSError:
                    pass
            self.save_res.setText("<span style='color:%s'>✓ Đã lưu (%s)</span> <b>%s</b> (%s MB)%s" % (
                GREEN, html.escape(T.EXPORT_LABELS.get(res.get("mode"), "")), html.escape(res["out"]), ("%.1f" % (res.get("size", 0) / 1e6)).replace(".", ","),
                ("<br>Báo cáo: %s" % html.escape(res["report"])) if res.get("report") else ""))
            self.check_state.setText("<span style='color:%s'>Tất cả kiểm tra đạt.</span>" % GREEN)
            self.log("[+] Dịch AI: đã lưu %s" % res["out"])
        else:
            self.save_res.setText("<span style='color:%s'>✕ Chưa lưu:</span> %s" % (
                RED, html.escape("; ".join(res.get("problems") or [res.get("error", "?")])[:600])))
            if res.get("tb"):
                self.log("[!] Dịch AI: " + res["tb"])
        self._fill_save_stats()
        self._update_nav()

    def _open_dir(self, d):
        try:
            if os.name == "nt":
                os.startfile(d)  # noqa: S606
            else:
                import subprocess
                subprocess.Popen(["xdg-open", d])
        except Exception:  # noqa: BLE001
            pass


# ================================================================================================ selftest
def selftest(win, out_dir, close=True):
    """Kiem thu GUI (mock, KHONG goi AI): chup 4 buoc + luu _VI vao out_dir."""
    os.makedirs(out_dir, exist_ok=True)
    tab = win.tr_tab
    msgs = []

    def note(m):
        msgs.append(m)
        win.log("[selftest-translate] " + m)
        try:
            print("[selftest-translate] " + m, flush=True)
        except Exception:  # noqa: BLE001
            print(("[selftest-translate] " + m).encode("ascii", "replace").decode(), flush=True)

    def shot(name):
        QApplication.processEvents()
        win.grab().save(os.path.join(out_dir, name))
        note("shot " + name)

    def wait(cond, then, timeout=600.0, t0=None):
        t0 = t0 or time.time()
        QApplication.processEvents()
        if cond():
            QTimer.singleShot(300, then)
        elif time.time() - t0 > timeout:
            note("TIMEOUT")
            finish()
        else:
            QTimer.singleShot(150, lambda: wait(cond, then, timeout, t0))

    def finish():
        with open(os.path.join(out_dir, "selftest_translate.log"), "w", encoding="utf-8") as f:
            f.write("\n".join(msgs) + "\n")
        if close:
            QTimer.singleShot(300, win.close)

    def s1():
        win.tabs.setCurrentWidget(tab)
        tab.mock_chk.setChecked(True)
        tab.cap_sp.setValue(5.0)
        tab.sample_sp.setValue(12)
        tab.out_ed.setText(os.path.join(out_dir, os.path.basename(T.vi_path(tab.mt.path))))
        note("map=%s protected=%s lang=%s segs=%d" % (os.path.basename(tab.mt.path), tab.mt.protected, tab.mt.lang,
                                                     len(tab.mt.segs)))
        gc = T.group_counts(tab.ents)
        note("groups " + ", ".join("%s=%d/%d chars (khoa %d)" % (g, d["n"], d["chars"], d["locked"]) for g, d in gc.items()))
        note("keystore backend=%s dir=%s" % (tab.ks.backend, tab.ks.dir))
        try:
            import ssl
            note("ssl OK: %s" % ssl.OPENSSL_VERSION)
        except Exception as e:  # noqa: BLE001
            note("ssl MISSING: %s" % e)
        import tempfile
        kt = T.KeyStore(tempfile.mkdtemp(prefix="wc3tr_kt_"))
        kt.set("xai", "xai-TEST-KEY-NOT-REAL")
        raw = open(kt._path("xai"), "rb").read()
        note("key roundtrip backend=%s ok=%s plaintext_in_file=%s status=%s" % (
            kt.backend, kt.get("xai") == "xai-TEST-KEY-NOT-REAL", b"TEST-KEY" in raw, kt.status("xai")[1]))
        kt.delete("xai")
        note("pjass=%s data=%s" % (T.pjass_bin(), sorted(os.listdir(T._DATA))))
        note("provider_status grok=%s" % (T.grok_status(),))
        note("model line: %s" % A.line_text(A.AiSettings.load().describe("translate", tab.ks), "translate"))
        tab.run_sample()
        wait(lambda: tab.worker is None, s1_shot)

    def s1_shot():
        tab._refresh_est()
        note("estimate " + str({k: (round(v, 4) if isinstance(v, float) else v) for k, v in tab._last_est.items()}))
        shot("tr_1_cau_hinh.png")
        # chay toan bo (mock co do tre de chup giua chung)
        tab.runner = None
        ok = tab.start_run()
        tab.runner.cfg["mock_delay"] = 0.06
        note("start_run=%s n=%d" % (ok, tab._run_total))
        wait(lambda: tab._run_done >= tab._run_total * 0.35 or tab.worker is None, s2_shot)

    def s2_shot():
        if tab.runner:
            tab.runner.pause()
            tab._update_nav()
        QTimer.singleShot(500, lambda: (shot("tr_2_tien_do.png"), tab.runner.resume(), tab._update_nav(),
                                        wait(lambda: tab.worker is None, s3)))

    def s3():
        lr = tab.last_run or {}
        note("run translated=%s failed=%s stopped=%s cost=%.4f" % (lr.get("translated"), lr.get("failed"),
                                                                 lr.get("stopped"), lr.get("cost", 0)))
        tab.go(2)
        rows = tab.rows
        # sua tay 1 dong: lam mat |r -> canh bao Sai ma; 1 dong dai -> Qua dai; duyet 1 dong
        bad = next((i for i, r in enumerate(rows) if r["vi"] and "|r" in r["vi"] and r["e"].group == "tip"), None)
        if bad is not None:
            tab._row_edited(bad, rows[bad]["vi"].replace("|r", "", 1))
            note("edit row %d -> warn %s" % (bad, [w for w, _ in rows[bad]["warn"]]))
        lng = next((i for i, r in enumerate(rows) if r["vi"] and 20 <= len(r["e"].text) <= 60 and r["e"].group == "tip"), None)
        if lng is not None:
            tab._row_edited(lng, rows[lng]["vi"] + " (bản dịch dài hơn nhiều so với gốc để thử cảnh báo độ dài)")
        ok1 = next((i for i, r in enumerate(rows) if r["vi"] and not r["warn"]), None)
        if ok1 is not None:
            tab._set_status(ok1, "a")
        # glossary: sua 1 thuat ngu
        term = next((r["english"] for r in tab.project.gl.rows.values() if len(r["english"]) > 4), None)
        if term:
            tab.set_glossary_term(term, term + " (VI)")
            note("glossary edit '%s' -> %d chuoi can dich lai" % (term, tab._gl_hits))
        tab._update_chip_counts()
        tab._apply_filter()
        if bad is not None:
            r = tab.model.idx.index(bad) if bad in tab.model.idx else 0
            def sel(r=r):
                tab.table.selectRow(r)
                tab.table.scrollTo(tab.model.index(max(0, r - 3), 0), QAbstractItemView.PositionAtTop)
                tab._show_detail(tab.model.index(r, 2))
            QTimer.singleShot(300, sel)
        QTimer.singleShot(900, lambda: (shot("tr_3_duyet.png"), s3b()))

    def s3b():
        tab.chips["code"].setChecked(True)
        tab._apply_filter()
        QTimer.singleShot(400, lambda: (shot("tr_3b_duyet_loc_sai_ma.png"), s3c()))

    def s3c():
        n = tab._bulk("r", "code")
        note("bo %d dong sai ma" % n)
        tab.chips["all"].setChecked(True)
        tab._apply_filter()
        tab.reached = 3
        tab.go(3)
        wait(lambda: tab.saver is None and tab.check_list.count() > 0, s4a)

    def s4a():
        shot("tr_4a_kiem_tra.png")
        tab.do_save()
        wait(lambda: tab.saver is None and tab.last_save is not None, s4b, timeout=900)

    def s4b():
        r = tab.last_save or {}
        note("save ok=%s out=%s size=%s problems=%s" % (r.get("ok"), r.get("out"), r.get("size"), r.get("problems")))
        for c in r.get("checks") or []:
            note("check %s | %s | %s" % c)
        if r.get("ok"):
            # doc lai map _VI bang wc3_mpq + tach chuoi: so chuoi da dich
            mt2 = T.MapTexts(r["out"])
            orig = {g.sid.split("|", 1)[1]: g.text for g in tab.mt.segs}
            changed = sum(1 for g in mt2.segs if orig.get(g.sid.split("|", 1)[1]) not in (None, g.text))
            note("readback segs=%d changed=%d protected_src=%s" % (len(mt2.segs), changed, tab.mt.protected))
        shot("tr_4_luu.png")
        finish()

    def start():
        wait(lambda: tab.ents is not None, s1, timeout=300)
    win.after_done.append(lambda: QTimer.singleShot(400, start))
