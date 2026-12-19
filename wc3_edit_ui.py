# -*- coding: utf-8 -*-
"""
wc3_edit_ui.py - Widget cua trang SUA (v4.4), ket hop 3 mock-up:
  1) "Character sheet" cho unit/hero: STR/AGI/INT co -/+, o chi so co -/+, o ability dang luoi icon.
  2) "Inspector + diff": bang "Thay doi" ben phai (cu -> moi, hoan tac tung dong, bam de nhay toi), bang field tho.
  3) Luoi cap cho ability (field x cap) + o sua nhanh (1 cap / khoang / tat ca, dien dan, -10%/+10%/x2, bieu do);
     item: ability gan kem sua tai cho, canh bao dung chung, tong chi so, goi y sua so trong tooltip, xem truoc tooltip.

Chi co layout/ve o day; logic (kiem tra, ap dung, hoan tac, tong, goi y) nam o wc3_edit_logic.EditLogic.
Trang sua do ObjectTab (wc3_qt_gui) dung; giao tiep qua "host":
  host.lg (EditLogic), host.commit(key, text) -> bool, host.undo(key), host.bind(key, ham_refresh),
  host.env (pixmap/strip/wc3_html/rec), host.open_ability(aid), host.find_script(pattern).
key = (kind, oid, fid, level) voi kind = "w3u" / "w3t" / "w3a".
"""
import html
import re

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QAbstractItemView, QButtonGroup, QFrame, QGridLayout, QHBoxLayout, QHeaderView,
                               QLabel, QLineEdit, QPushButton, QRadioButton, QScrollArea, QSizePolicy, QSpinBox,
                               QStyledItemDelegate, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
                               QApplication, QStackedWidget, QLayout)

import wc3_edit_logic as el
import wc3_objwriter as ow

GOLD = "#f2cf6b"
GOLD2 = "#c9a24a"
TEXT = "#efe3c4"
MUTED = "#8f7f5c"
RED = "#e0533d"
F_LABEL = "Alegreya SC"
F_BODY = "Alegreya Sans"
F_MONO = "IBM Plex Mono"
F_SYM = "WC3 Symbols"

EDIT_QSS = """
#ecell { border: 1px solid #3d3017; background: #0d0a06; border-radius: 3px; }
#ecell[state="chg"] { border: 1px solid #e9b949; background: #1d1608; }
#ecell[state="err"] { border: 1px solid %(red)s; background: #1f0c08; }
#ecTitle { color: #cdbb8f; font-size: 13px; background: transparent; }
#ecFid { font-family: "%(mono)s", "%(sym)s"; font-size: 10px; color: #6f6142; background: transparent; }
#ecNote { font-size: 12px; color: #a8946a; background: transparent; }
#ecNote[state="err"] { color: #ff8b72; }
#ecNote[state="warn"] { color: #ffb648; }
#stepEdit { font-size: 17px; font-weight: 700; padding: 2px 6px; background: #0a0805; border: 1px solid #4d3c1c; border-radius: 3px; }
#stepEdit:focus { border: 1px solid %(gold2)s; background: #0a0805; }
#stepEdit[state="chg"] { color: #ffd36a; }
#stepEdit[state="err"] { color: #ff9b88; }
QPushButton#pm { font-family: "%(body)s", "%(sym)s"; font-size: 15px; font-weight: 700; padding: 0; min-width: 22px;
                 max-width: 22px; min-height: 22px; max-height: 22px; border-radius: 3px; }
QPushButton#mini { font-size: 12px; padding: 1px 6px; }
QPushButton#seg { font-size: 13px; padding: 4px 12px; border-radius: 0; }
QPushButton#seg:checked { color: #1a1207; background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #f6d77a, stop:1 #b8862b);
                          border-color: #f9e3a1; }
#attrS { border: 1px solid #8f3a2e; border-radius: 4px; background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #3a1612, stop:1 #1b0c09); }
#attrA { border: 1px solid #3e7d45; border-radius: 4px; background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #14331a, stop:1 #0b170d); }
#attrI { border: 1px solid #3f63a8; border-radius: 4px; background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #142545, stop:1 #0a1222); }
#attrS[state="chg"], #attrA[state="chg"], #attrI[state="chg"] { border: 1px solid #e9b949; }
#attrS[state="err"], #attrA[state="err"], #attrI[state="err"] { border: 1px solid %(red)s; }
#attrKS { font-family: "%(label)s"; font-size: 16px; font-weight: 700; color: #ff8b72; background: transparent; }
#attrKA { font-family: "%(label)s"; font-size: 16px; font-weight: 700; color: #8fe39a; background: transparent; }
#attrKI { font-family: "%(label)s"; font-size: 16px; font-weight: 700; color: #8fb4ff; background: transparent; }
QPushButton#crown { font-size: 11px; font-weight: 700; padding: 1px 6px; color: #1a1207; background: #d9b04f;
                    border: 1px solid #f0d27a; border-radius: 2px; }
QPushButton#crownOff { font-size: 11px; padding: 1px 6px; color: #8f7f5c; background: transparent; border: 1px dashed #5a4620;
                       border-radius: 2px; }
QPushButton#crownOff:hover { color: %(gold)s; border-color: %(gold2)s; }
#dmgRow { border: 1px solid #3d3017; background: #0d0a06; border-radius: 3px; }
#dmgRow[state="chg"] { border: 1px solid #e9b949; }
QLineEdit#tiny { font-size: 14px; font-weight: 700; padding: 2px 4px; max-width: 54px; min-width: 40px; }
QLineEdit#tiny[changed="true"] { border: 1px solid %(gold)s; background: #33250c; }
QLineEdit#tiny[state="err"] { border: 1px solid %(red)s; background: #3a120a; color: #ff9b88; }
QLineEdit#valEdit[state="err"] { border: 1px solid %(red)s; background: #3a120a; color: #ff9b88; }
QLineEdit#valEdit[changed="true"] { border: 1px solid %(gold)s; background: #33250c; color: #fff3d6; }
#slot { border: 1px solid #4d3c1c; background: #0b0906; border-radius: 3px; }
#slot:hover { border-color: %(gold2)s; }
#slot[sel="true"] { border: 2px solid %(gold)s; background: #241a0b; }
#slot[chg="true"] #slotName { color: #ffd36a; }
#slotAdd { border: 1px dashed #5a4620; background: transparent; border-radius: 3px; }
#slotAdd:hover { border-color: %(gold2)s; }
#slotName { font-size: 12px; color: #cdbb8f; background: transparent; }
#slotLv { font-family: "%(mono)s"; font-size: 10px; font-weight: 700; color: #1a1207; background: %(gold)s; padding: 0 3px; }
#rightPanel { border: 1px solid #8a6b2c; border-radius: 4px; background: #110d08; }
#rpTitle { font-family: "%(label)s", "%(sym)s"; font-size: 15px; font-weight: 700; color: %(gold2)s; letter-spacing: 1px;
           background: transparent; }
#rpSub { color: %(muted)s; font-size: 12px; background: transparent; }
#hintBox { border: 1px solid #6b5426; border-left: 3px solid %(gold2)s; background: #1b1408; border-radius: 3px; }
#hintTxt { color: #d8c9a3; font-size: 13px; background: transparent; }
#warnBox { border: 1px solid #6b4a1a; border-left: 3px solid #ffb648; background: #1d1408; border-radius: 3px; }
#errBox { border: 1px solid #6b2a1a; background: #2a120b; border-radius: 3px; }
#errTxt { color: #ff8a70; font-size: 13px; background: transparent; }
#dGroup { background: transparent; }
#dName { font-weight: 700; color: %(text)s; background: transparent; }
#dSub { font-size: 11px; color: %(muted)s; background: transparent; }
#dRow { border-left: 2px solid #8a6b2c; background: transparent; }
#dRow:hover { background: #1e170c; }
#dRow[err="true"] { border-left: 2px solid %(red)s; background: #2a100a; }
#dRowTxt { font-size: 12px; color: #cdbb8f; background: transparent; }
#lcard { border: 1px solid #4d3c1c; background: #0d0a06; border-radius: 3px; }
#lcard[state="chg"] { border: 1px solid #e9b949; background: #15100a; }
#lcName { font-family: "%(label)s", "%(sym)s"; font-size: 16px; font-weight: 700; color: %(text)s; background: transparent; }
#lcSub { font-size: 12px; color: %(muted)s; background: transparent; }
#lcShared { font-size: 12px; color: #ffb648; background: transparent; }
#timesBadge { font-family: "%(mono)s"; font-size: 12px; font-weight: 700; color: #1a1207; background: %(gold2)s;
              border-radius: 2px; padding: 0 5px; }
#sumLine { color: #d8c9a3; font-size: 13px; background: transparent; }
#drawer { border-top: 2px solid #8a6b2c; background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #22190d, stop:1 #120d07); }
#drTitle { font-family: "%(label)s", "%(sym)s"; font-size: 20px; font-weight: 700; color: %(gold)s; background: transparent; }
QLineEdit#bigVal { font-size: 22px; font-weight: 700; color: #ffd36a; border: 2px solid #e9b949; background: #0a0805;
                   padding: 4px 8px; qproperty-alignment: AlignCenter; }
#preview { border: 1px solid #5a4620; background: #050403; border-radius: 3px; padding: 8px; font-size: 13px; }
#legendChg { background: #3a2a0a; border: 1px solid #e9b949; min-width: 12px; max-width: 12px; min-height: 12px; max-height: 12px; }
#legendErr { background: #3a120a; border: 1px solid %(red)s; min-width: 12px; max-width: 12px; min-height: 12px; max-height: 12px; }
#legendNa { background: #100c07; border: 1px dashed #4d4330; min-width: 12px; max-width: 12px; min-height: 12px; max-height: 12px; }
QRadioButton { font-size: 13px; color: #cdbb8f; background: transparent; spacing: 6px; }
QRadioButton::indicator { width: 12px; height: 12px; border: 1px solid #8a6b2c; border-radius: 7px; background: #0a0805; }
QRadioButton::indicator:checked { background: qradialgradient(cx:0.5,cy:0.5,radius:0.5,fx:0.5,fy:0.5, stop:0 #f6d77a,
                                  stop:0.55 #b8862b, stop:0.6 #0a0805); }
#pill { border: 1px solid #8a6b2c; background: #1d1608; color: #ffb648; font-weight: 700; padding: 6px 12px; border-radius: 3px; }
#pill[err="true"] { border-color: %(red)s; color: #ff8b72; background: #2a100a; }
QHeaderView#gridVH::section { background: #120e09; color: #d8c9a3; font-family: "%(body)s"; font-size: 12px; font-weight: 400;
                              padding: 1px 8px; border: none; border-bottom: 1px solid #2a2111; border-right: 1px solid #3a2d15; }
QHeaderView#gridVH { background: #120e09; border: none; }
QTableCornerButton::section { background: #120e09; border: none; border-bottom: 1px solid #3a2d15; }
#qpBox { border: 1px solid #3d3017; background: #0d0a06; border-radius: 3px; }
""" % dict(red=RED, mono=F_MONO, sym=F_SYM, gold=GOLD, gold2=GOLD2, label=F_LABEL, body=F_BODY, muted=MUTED, text=TEXT)


# ---------------------------------------------------------------------------- layout co dan (v4.4.1)
class FlowLayout(QLayout):
    """Xep widget theo hang, het cho thi xuong dong (thanh cong cu khong bi cat o cua so hep).
    align_right: day ca hang sang phai (nhu addStretch truoc cac nut)."""

    def __init__(self, parent=None, hspacing=6, vspacing=6, align_right=False):
        super().__init__(parent)
        self._items = []
        self._h, self._v = hspacing, vspacing
        self.align_right = align_right
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, i):
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientations(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        return self._do(QRect(0, 0, w, 0), True)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._do(rect, False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        sz = QSize()
        for it in self._visible():
            sz = sz.expandedTo(it.minimumSize())
        m = self.contentsMargins()
        return sz + QSize(m.left() + m.right(), m.top() + m.bottom())

    def _visible(self):
        out = []
        for it in self._items:
            w = it.widget()
            if w is not None and w.isHidden():
                continue
            out.append(it)
        return out

    def _do(self, rect, test):
        m = self.contentsMargins()
        r = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        rows, row, roww = [], [], 0
        for it in self._visible():
            w = it.sizeHint().width()
            if row and roww + self._h + w > r.width():
                rows.append(row)
                row, roww = [], 0
            roww += (self._h if row else 0) + w
            row.append(it)
        if row:
            rows.append(row)
        y = r.y()
        for row in rows:
            hh = max(it.sizeHint().height() for it in row)
            tot = sum(min(it.sizeHint().width(), r.width()) for it in row) + self._h * (len(row) - 1)
            x = r.x() + (max(0, r.width() - tot) if self.align_right else 0)
            for it in row:
                sh = it.sizeHint()
                w = min(sh.width(), r.width())
                if not test:
                    it.setGeometry(QRect(QPoint(x, y + (hh - sh.height()) // 2), QSize(w, sh.height())))
                x += w + self._h
            y += hh + self._v
        return max(0, y - r.y() - (self._v if rows else 0)) + m.top() + m.bottom()


def flow_widget(widgets, hspacing=6, vspacing=6, align_right=False):
    w = QWidget()
    w.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
    f = FlowLayout(w, hspacing, vspacing, align_right)
    for x in widgets:
        if x is not None:
            f.addWidget(x)
    w.flow = f
    return w


def pair(*widgets, spacing=4):
    """Gom nhan + o nhap thanh 1 khoi (khong bi tach khi xuong dong)."""
    w = QWidget()
    h = QHBoxLayout(w)
    h.setContentsMargins(0, 0, 0, 0)
    h.setSpacing(spacing)
    for x in widgets:
        h.addWidget(x)
    return w


class ResponsiveGrid(QWidget):
    """Luoi o tu doi so cot theo be rong (min_w moi o, toi da max_cols cot)."""

    def __init__(self, widgets, min_w=150, max_cols=3, spacing=8):
        super().__init__()
        self.ws = list(widgets)
        self.min_w, self.max_cols = min_w, max_cols
        self.g = QGridLayout(self)
        self.g.setContentsMargins(0, 0, 0, 0)
        self.g.setSpacing(spacing)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.cols = 0
        self._place(max_cols)

    def _place(self, cols):
        cols = max(1, min(self.max_cols, cols, len(self.ws) or 1))
        if cols == self.cols:
            return
        self.cols = cols
        for w in self.ws:
            self.g.removeWidget(w)
        for c in range(self.max_cols):
            self.g.setColumnStretch(c, 1 if c < cols else 0)
        for i, w in enumerate(self.ws):
            self.g.addWidget(w, i // cols, i % cols)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        sp = self.g.spacing()
        self._place((self.width() + sp) // (self.min_w + sp))


class ElideLabel(QLabel):
    """Nhan 1 dong tu cat "…" theo be rong (vd duong dan icon dai); tooltip = chu day du; khong ep be rong toi thieu."""

    def __init__(self, text="", name=None, mode=Qt.ElideMiddle):
        super().__init__()
        if name:
            self.setObjectName(name)
        self._full, self._mode = "", mode
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.setMinimumWidth(40)
        self.set_full(text)

    def set_full(self, text):
        self._full = str(text or "")
        if not self.toolTip():
            self.setToolTip(self._full)
        self._fit()

    def full_text(self):
        return self._full

    def _fit(self):
        super().setText(self.fontMetrics().elidedText(self._full, self._mode, max(10, self.width() - 2)))

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._fit()

    def minimumSizeHint(self):
        return QSize(40, super().minimumSizeHint().height())

    def sizeHint(self):
        return QSize(self.fontMetrics().horizontalAdvance(self._full) + 4, super().sizeHint().height())


# ---------------------------------------------------------------------------- tien ich
def lbl(text="", name=None, wrap=False, rich=False):
    w = QLabel(text)
    if name:
        w.setObjectName(name)
    if wrap:
        w.setWordWrap(True)
    w.setTextFormat(Qt.RichText if rich else Qt.PlainText)
    return w


def repolish(w):
    st = w.style()
    st.unpolish(w)
    st.polish(w)


def setprop(w, name, value):
    if w.property(name) != value:
        w.setProperty(name, value)
        repolish(w)


def button(text, name="small", tip=None, cb=None, check=False):
    b = QPushButton(text)
    b.setObjectName(name)
    if tip:
        b.setToolTip(tip)
    if check:
        b.setCheckable(True)
    if cb is not None:
        b.clicked.connect(lambda _=False: cb())
    return b


def esc(s):
    return html.escape(str(s))


def old_new_html(old, new):
    return "<s style='color:%s'>%s</s> → <b style='color:#ffd36a'>%s</b>" % (MUTED, esc(old or "—"), esc(new or "—"))


def clear_layout(lay):
    while lay.count():
        it = lay.takeAt(0)
        w = it.widget()
        if w is not None:
            w.hide()
            w.setParent(None)
            w.deleteLater()
        elif it.layout() is not None:
            clear_layout(it.layout())


def data_tag(lg, fid):
    """'DataA' cho field du lieu cua ability."""
    info = lg.ed.field_info("w3a", fid)
    return ("Data" + "ABCDEFGHI"[info["data"] - 1]) if info.get("data") else ""


# ---------------------------------------------------------------------------- Stepper  [-][ gia tri ][+]
class Stepper(QFrame):
    committed = Signal(str)
    stepped = Signal(int)

    def __init__(self, numeric=True, parent=None, align=Qt.AlignCenter, width=None):
        super().__init__(parent)
        self.setObjectName("stepper")
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(4)
        # v4.4.1: bo nut −/+ (nguoi dung chi go gia tri) -> o nhap rong hon
        self.edit = QLineEdit()
        self.edit.setObjectName("stepEdit")
        self.edit.setAlignment(align)
        self.edit.setPlaceholderText("—")          # map khong dat gia tri -> hien "—" (game dung mac dinh)
        self.edit.setMinimumWidth(width or 30)
        self.edit.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.edit.editingFinished.connect(self._finish)
        self._shown = ""
        h.addWidget(self.edit, 1)

    def _finish(self):
        t = self.edit.text()
        if t != self._shown:
            self.committed.emit(t)

    def set_value(self, text, state=""):
        self._shown = text
        if self.edit.text() != text:
            self.edit.blockSignals(True)
            self.edit.setText(text)
            self.edit.setCursorPosition(0)
            self.edit.blockSignals(False)
        setprop(self.edit, "state", state)

    def commit_text(self, text):
        """Kiem thu: go chu roi Enter."""
        self.edit.setText(str(text))
        self._finish()


def bind_stepper(host, key, st, note=None, frame=None, undo=None, fmt_new=None):
    """Noi Stepper voi field key: commit/-/+ va cap nhat trang thai (vien, ghi chu cu -> moi, loi do)."""
    lg = host.lg
    kind, oid, fid, lv = key
    st.committed.connect(lambda t, k=key: host.commit(k, t))

    if undo is not None:
        undo.clicked.connect(lambda _=False, k=key: host.undo(k))

    def refresh():
        val, orig, changed = lg.state(kind, oid, fid, lv)
        e = lg.error_of(kind, oid, fid, lv)
        state = "err" if e else ("chg" if changed else "")
        st.set_value(e[0] if e else val, state)
        tip = "%s (%s)\nLưu vào: %s" % (lg.ed.label(kind, fid), fid, lg.where(kind, oid, fid, lv))
        st.edit.setToolTip(tip + ("\nGốc: %s" % (orig or "(trống)") if changed else ""))
        if frame is not None:
            setprop(frame, "state", state)
        if undo is not None:
            undo.setVisible(bool(changed or e))
        if note is not None:
            warn = lg.warning(kind, oid, fid, lv)
            if e:
                note.setText("⚠ " + esc(e[1].split(": ", 1)[-1]))
                setprop(note, "state", "err")
            elif changed:
                note.setText(old_new_html(orig, val) + ((" &nbsp;<span style='color:#ffb648'>⚠ %s</span>" % esc(warn))
                                                        if warn else ""))
                setprop(note, "state", "")
            else:
                note.setText(note.property("idle") or "")
                setprop(note, "state", "")
    host.bind(key, refresh, st)
    refresh()
    return refresh


def stat_cell(host, key, title, idle=""):
    """O chi so: tieu de + field ID, [-][gia tri][+], dong duoi: cu -> moi ↺ / loi do."""
    f = QFrame()
    f.setObjectName("ecell")
    f.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
    v = QVBoxLayout(f)
    v.setContentsMargins(10, 6, 10, 6)
    v.setSpacing(2)
    top = QHBoxLayout()
    tt_ = lbl(title, "ecTitle")
    tt_.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
    tt_.setToolTip(title)
    top.addWidget(tt_, 1)
    top.addWidget(lbl(key[2], "ecFid"))
    v.addLayout(top)
    t = host.lg.ftype(key[0], key[2])
    st = Stepper(numeric=t in el.NUMERIC, align=Qt.AlignLeft | Qt.AlignVCenter)
    v.addWidget(st)
    bot = QHBoxLayout()
    bot.setSpacing(4)
    note = lbl("", "ecNote", rich=True)
    note.setProperty("idle", idle)
    note.setMinimumHeight(16)
    note.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
    bot.addWidget(note, 1)
    ub = button("↺", "mini", "Hoàn tác field này")
    bot.addWidget(ub)
    v.addLayout(bot)
    bind_stepper(host, key, st, note, f, ub)
    f.stepper = st
    return f


def val_edit(host, key, name="valEdit", placeholder=None, undo=None):
    """QLineEdit gan voi field (cho chuoi / danh sach / o nho)."""
    lg = host.lg
    kind, oid, fid, lv = key
    le = QLineEdit()
    le.setObjectName(name)
    le.setPlaceholderText(placeholder or "—")      # map khong dat gia tri -> "—"
    shown = {"t": ""}

    def fin(k=key):
        if le.text() != shown["t"]:
            host.commit(k, le.text())
    le.editingFinished.connect(fin)
    if undo is not None:
        undo.clicked.connect(lambda _=False, k=key: host.undo(k))

    def refresh():
        val, orig, changed = lg.state(kind, oid, fid, lv)
        e = lg.error_of(kind, oid, fid, lv)
        t = e[0] if e else val
        shown["t"] = t
        if le.text() != t:
            le.blockSignals(True)
            le.setText(t)
            le.setCursorPosition(0)
            le.blockSignals(False)
        setprop(le, "changed", "true" if changed and not e else "false")
        setprop(le, "state", "err" if e else "")
        le.setToolTip("%s (%s)\nLưu vào: %s%s%s" % (lg.ed.label(kind, fid), fid, lg.where(kind, oid, fid, lv),
                                                   ("\nGốc: %s" % (orig or "(trống)")) if changed else "",
                                                   ("\n⚠ " + e[1]) if e else ""))
        if undo is not None:
            undo.setEnabled(bool(changed or e))
    host.bind(key, refresh, le)
    refresh()
    le.commit_text = lambda text: (le.setText(str(text)), fin())
    return le


def hint_box(text_html, button_text=None, cb=None, name="hintBox"):
    f = QFrame()
    f.setObjectName(name)
    v = QVBoxLayout(f)
    v.setContentsMargins(10, 7, 10, 7)
    v.setSpacing(5)
    t = lbl(text_html, "hintTxt", wrap=True, rich=True)
    t.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
    v.addWidget(t)
    # nut dat o hang rieng ben phai (khong bi cat khi the hep); them nut khac: f.layout().addWidget(...)
    btns = FlowLayout(None, 6, 4, align_right=True)
    v.addLayout(btns)
    f.addButton = lambda b: btns.addWidget(b)
    if button_text:
        btns.addWidget(button(button_text, "small", None, cb))
    f.text_lbl = t
    return f


def script_hint(host, rid, extra=""):
    lg = host.lg
    n, lines = lg.script_refs(rid)
    if not n:
        return None
    pat = "'%s'" % re.escape(rid) + ("|\\%s" % el.rawcode_hex(rid))
    txt = ("<b>ℹ Giá trị này có thể được tính trong script.</b> %s%s xuất hiện %d lần trong war3map.j (dòng %s%s) — "
           "trigger có thể tính thêm / ghi đè chỉ số; khi đó phải sửa trong script." % (
               extra, esc(rid), n, ", ".join(str(x) for x in lines), "…" if n > len(lines) else ""))
    return hint_box(txt, "Xem trong Script ›", lambda: host.find_script(pat))


# ---------------------------------------------------------------------------- Unit: STR/AGI/INT
class AttrBlock(QFrame):
    NAMES = {"STR": ("S", "Sức mạnh", "ustr", "ustp"), "AGI": ("A", "Nhanh nhẹn", "uagi", "uagp"),
             "INT": ("I", "Trí tuệ", "uint", "uinp")}

    def __init__(self, host, oid, attr, primary):
        super().__init__()
        c, vn, fmain, flev = self.NAMES[attr]
        self.setObjectName("attr" + c)
        v = QVBoxLayout(self)
        v.setContentsMargins(12, 7, 10, 7)
        v.setSpacing(3)
        top = QHBoxLayout()
        k = lbl(attr, "attrK" + c)
        top.addWidget(k)
        top.addWidget(lbl(vn, "ecTitle"))
        top.addStretch(1)
        if primary:
            cb = button("♛ Chính", "crown", "Thuộc tính chính (upra)")
        else:
            cb = button("☆", "crownOff", "Đặt %s làm thuộc tính chính (upra)" % attr,
                        lambda: host.commit(("w3u", oid, "upra", 0), attr))
        top.addWidget(cb)
        v.addLayout(top)
        self.stepper = Stepper(width=40)
        v.addWidget(self.stepper)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        bot = QHBoxLayout()
        bot.setSpacing(4)
        note = lbl("", "ecNote", rich=True)
        note.setProperty("idle", "<span style='color:#6f6142;font-family:%s'>%s</span>" % (F_MONO, fmain))
        note.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        bot.addWidget(note, 1)
        ub = button("↺", "mini", "Hoàn tác")
        bot.addWidget(ub)
        bot.addWidget(lbl("mỗi cấp +", "ecNote"))
        self.per = val_edit(host, ("w3u", oid, flev, 0), "tiny")
        bot.addWidget(self.per)
        v.addLayout(bot)
        bind_stepper(host, ("w3u", oid, fmain, 0), self.stepper, note, self, ub)


class DamageRow(QFrame):
    """Sat thuong don danh: goc + so xuc xac x mat = min-max."""

    def __init__(self, host, oid):
        super().__init__()
        self.setObjectName("dmgRow")
        lg = host.lg
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        h = FlowLayout(self, 8, 4, align_right=False)
        h.setContentsMargins(12, 7, 12, 7)
        t = lbl("⚔ Sát thương", "ecTitle")
        t.setToolTip("Sát thương đòn đánh = gốc (ua1b) + số xúc xắc (ua1d) × mặt (ua1s)")
        h.addWidget(t)
        self.eds = {}
        parts = []
        for fid, cap in (("ua1b", "gốc"), ("ua1d", "+"), ("ua1s", "xúc xắc ×")):  # noqa
            self.eds[fid] = val_edit(host, ("w3u", oid, fid, 0), "tiny")
            parts.append((lbl(cap, "ecNote"), self.eds[fid]))
        h.addWidget(pair(*parts[0]))
        h.addWidget(pair(*parts[1]))
        h.addWidget(pair(parts[2][0], parts[2][1], lbl("mặt", "ecNote")))
        self.rng = lbl("", "attrKA")
        self.rng.setStyleSheet("color:%s" % GOLD)
        h.addWidget(self.rng)

        def refresh():
            try:
                b, d, s = (float(lg.state("w3u", oid, f, 0)[0] or 0) for f in ("ua1b", "ua1d", "ua1s"))
                self.rng.setText("= %d – %d" % (b + d, b + d * s))
            except ValueError:
                self.rng.setText("= ?")
            setprop(self, "state", "chg" if any(lg.ed.is_changed("w3u", oid, f) for f in ("ua1b", "ua1d", "ua1s")) else "")
        for f in ("ua1b", "ua1d", "ua1s"):
            host.bind(("w3u", oid, f, 0), refresh)
        refresh()


# ---------------------------------------------------------------------------- o ability (luoi icon)
class AbilitySlot(QFrame):
    clicked = Signal(str)

    def __init__(self, host, aid, sel=False, add=False):
        super().__init__()
        self.aid = aid
        self.setObjectName("slotAdd" if add else "slot")
        self.setFixedSize(72, 72)
        self.setCursor(Qt.PointingHandCursor)
        v = QVBoxLayout(self)
        v.setContentsMargins(3, 5, 3, 3)
        v.setSpacing(2)
        if add:
            p = lbl("+", "slotName")
            p.setStyleSheet("font-size:24px;color:%s" % MUTED)
            p.setAlignment(Qt.AlignCenter)
            v.addWidget(p, 1)
            n = lbl("Thêm", "slotName")
            n.setAlignment(Qt.AlignCenter)
            v.addWidget(n)
            return
        lg = host.lg
        ic = QLabel()
        ic.setFixedSize(40, 40)
        ic.setAlignment(Qt.AlignCenter)
        pm = host.env["pixmap"]("w3a", aid, 38)
        if pm is not None:
            ic.setPixmap(pm)
        else:
            ic.setText(aid)
            ic.setStyleSheet("font-family:'%s';font-size:10px;color:%s;border:1px solid #5a4a2c" % (F_MONO, GOLD))
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(ic)
        row.addStretch(1)
        v.addLayout(row)
        lvb = lbl(str(lg.ed.levels("w3a", aid)), "slotLv")
        lvb.setParent(self)
        lvb.adjustSize()
        lvb.move(47, 33)
        nm = lg.name_of("w3a", aid)
        n = lbl(QFontMetrics(QFont(F_BODY, 9)).elidedText(nm, Qt.ElideRight, 66), "slotName")
        n.setAlignment(Qt.AlignCenter)
        v.addWidget(n)
        self.setToolTip("%s (%s) — bấm để sửa" % (nm, aid))
        self.setProperty("sel", "true" if sel else "false")
        self.setProperty("chg", "true" if lg.ed.is_changed("w3a", aid) else "false")

    def mousePressEvent(self, ev):
        if ev.button() == Qt.LeftButton:
            self.clicked.emit(self.aid or "")


class SlotGrid(QWidget):
    picked = Signal(str)
    add = Signal(str)

    def __init__(self, host, fid, aids, sel=None, cols=4):
        super().__init__()
        g = QGridLayout(self)
        g.setContentsMargins(0, 0, 0, 0)
        g.setSpacing(6)
        self.slots = {}
        items = list(aids) + [None]
        for i, aid in enumerate(items):
            s = AbilitySlot(host, aid, sel=aid == sel, add=aid is None)
            if aid is None:
                s.clicked.connect(lambda _a, f=fid: self.add.emit(f))
            else:
                s.clicked.connect(self.picked.emit)
                self.slots[aid] = s
            g.addWidget(s, i // cols, i % cols)
        for c in range(cols):
            g.setColumnStretch(c, 1)


class AbilityMini(QFrame):
    """Sua nhanh 1 ability (mo tu o ability cua unit): field du lieu rieng + hoi chieu / tam / vung, theo cap."""
    closed = Signal()

    def __init__(self, host, aid, level=1):
        super().__init__()
        self.setObjectName("rightPanel")
        lg = host.lg
        ed = lg.ed
        self.aid = aid
        v = QVBoxLayout(self)
        v.setContentsMargins(12, 10, 12, 10)
        v.setSpacing(5)
        top = QHBoxLayout()
        ic = QLabel()
        pm = host.env["pixmap"]("w3a", aid, 36)
        if pm is not None:
            ic.setPixmap(pm)
        top.addWidget(ic)
        tv = QVBoxLayout()
        tv.setSpacing(0)
        nm_ = lbl(lg.name_of("w3a", aid), "lcName", wrap=True)
        nm_.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        tv.addWidget(nm_)
        nlev = ed.levels("w3a", aid)
        sb_ = lbl("%s · gốc %s · %d cấp" % (aid, ed.ability_code(aid), nlev), "lcSub", wrap=True)
        sb_.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        tv.addWidget(sb_)
        top.addLayout(tv, 1)
        top.addWidget(button("✕", "mini", "Đóng", self.closed.emit), 0, Qt.AlignTop)
        v.addLayout(top)
        self.level = max(1, min(level, nlev))
        if nlev > 1:
            lr = QHBoxLayout()
            lr.addWidget(lbl("Cấp", "ecTitle"))
            sp = QSpinBox()
            sp.setRange(1, nlev)
            sp.setValue(self.level)
            sp.valueChanged.connect(lambda x: host.mini_level(aid, x))
            lr.addWidget(sp)
            lr.addWidget(lbl("/ %d" % nlev, "ecNote"))
            lr.addStretch(1)
            v.addLayout(lr)
        users = lg.ability_users(aid)
        if len(users) > 1:
            v.addWidget(lbl("⚠ Dùng chung %d object: %s — sửa sẽ đổi tất cả" % (
                len(users), ", ".join(u for _k, u in users[:6]) + ("…" if len(users) > 6 else "")), "lcShared", wrap=True))
        fids = lg.specific_fields(aid) + [f for f in ("acdn", "amcs", "aran", "aare", "adur") if
                                         ed.field_info("w3a", f)["type"] is not None]
        seen = []
        g = QGridLayout()
        g.setHorizontalSpacing(6)
        g.setVerticalSpacing(3)
        for fid in fids:
            if fid in seen or lg.ftype("w3a", fid) not in el.NUMERIC:
                continue
            seen.append(fid)
            r = len(seen) - 1
            info = ed.field_info("w3a", fid)
            lv = self.level if info["leveled"] else 0
            kv = QVBoxLayout()
            kv.setSpacing(0)
            tl_ = lbl(lg.label("w3a", fid), "ecTitle", wrap=True)
            tl_.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            tl_.setToolTip("%s (%s)" % (lg.label("w3a", fid), fid))
            kv.addWidget(tl_)
            note = lbl("", "ecFid", rich=True, wrap=True)
            note.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            idle = "%s%s" % (fid, (" · " + data_tag(lg, fid)) if data_tag(lg, fid) else "")
            note.setProperty("idle", idle)
            kv.addWidget(note)
            g.addLayout(kv, r, 0)
            st = Stepper(width=60)
            st.setMinimumWidth(76)
            st.setMaximumWidth(170)
            st.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
            g.addWidget(st, r, 1)
            ub = button("↺", "mini", "Hoàn tác")
            g.addWidget(ub, r, 2)
            bind_stepper(host, ("w3a", aid, fid, lv), st, note, None, ub)
        g.setColumnStretch(0, 3)
        g.setColumnStretch(1, 2)
        v.addLayout(g)
        h = script_hint(host, aid)
        if h is not None:
            v.addWidget(h)
        v.addWidget(flow_widget([button("↺ Hoàn tác ability", "small", None, lambda: host.revert_object("w3a", aid)),
                                 button("Mở trang ability ▸", "small", "Mở lưới cấp của ability",
                                        lambda: host.open_ability(aid))]))


# ---------------------------------------------------------------------------- Ability: luoi cap
ROLE_KEY = Qt.UserRole + 1


class GridDelegate(QStyledItemDelegate):
    """Ve o luoi cap: da sua (vang, gia tri goc gach ngang), loi (do), khong co gia tri (gach cheo)."""

    def __init__(self, grid):
        super().__init__(grid)
        self.grid = grid

    def paint(self, p, opt, idx):
        c = idx.data(ROLE_KEY)
        r = opt.rect
        p.save()
        if not c:
            p.restore()
            return
        if c["err"]:
            bg, fg, edge = QColor("#3a120a"), QColor("#ff9b88"), QColor(RED)
        elif c["changed"]:
            bg, fg, edge = QColor("#3a2a0a"), QColor("#ffd36a"), QColor("#e9b949")
        else:
            bg, fg, edge = QColor("#0b0906"), QColor(TEXT), QColor("#2a2111")
        p.fillRect(r, bg)
        if c["empty"]:
            p.fillRect(r, QBrush(QColor("#1a150c"), Qt.BDiagPattern))
        sel = self.grid.currentIndex() == idx
        p.setPen(QPen(QColor("#ffe08a") if sel else edge, 2 if sel else 1))
        p.drawRect(r.adjusted(1 if sel else 0, 1 if sel else 0, -1, -1))
        f = QFont(F_BODY)
        txt = c["val"]
        is_text = c.get("text")
        f.setPixelSize(11 if is_text else 13)
        f.setBold(bool(c["changed"] or c["err"]))
        if c["empty"]:
            p.setPen(QColor("#4d4330"))
            p.setFont(f)
            p.drawText(r, Qt.AlignCenter, "—")
        elif c["changed"] and not c["err"] and not is_text:
            f2 = QFont(F_BODY)
            f2.setPixelSize(10)
            p.setFont(f2)
            p.setPen(QColor("#9c8a62"))
            top = r.adjusted(0, 2, 0, -r.height() // 2)
            p.drawText(top, Qt.AlignHCenter | Qt.AlignBottom, c["orig"] or "—")
            fm = QFontMetrics(f2)
            w = fm.horizontalAdvance(c["orig"] or "—")
            y = top.bottom() - fm.height() // 2 + 1
            p.drawLine(r.center().x() - w // 2, y, r.center().x() + w // 2, y)
            p.setFont(f)
            p.setPen(fg)
            p.drawText(r.adjusted(0, r.height() // 2 - 2, 0, 0), Qt.AlignHCenter | Qt.AlignTop, txt)
        else:
            p.setFont(f)
            p.setPen(fg)
            p.drawText(r.adjusted(4, 0, -4, 0), Qt.AlignCenter,
                       QFontMetrics(f).elidedText(re.sub(r"\|c[0-9a-fA-F]{8}|\|r|\|n", " ", txt), Qt.ElideRight, r.width() - 8))
        p.restore()

    def setModelData(self, editor, model, idx):
        c = idx.data(ROLE_KEY)
        if c and editor.text() != c["val"]:
            QTimer.singleShot(0, lambda f=c["fid"], lv=c["level"], t=editor.text(): self.grid.cell_edited.emit(f, lv, t))

    def setEditorData(self, editor, idx):
        c = idx.data(ROLE_KEY)
        editor.setText(c["val"] if c else "")


class LevelGrid(QTableWidget):
    cell_edited = Signal(str, int, str)
    cell_picked = Signal(str, int)

    def __init__(self, host, aid, fids, label_w=176):
        super().__init__()
        self.host = host
        self.aid = aid
        self.fids = fids
        lg = host.lg
        self.nlev = lg.ed.levels("w3a", aid)
        self.setColumnCount(self.nlev)
        self.setRowCount(len(fids))
        self.setHorizontalHeaderLabels(["Cấp %d" % i for i in range(1, self.nlev + 1)])
        vh = self.verticalHeader()
        vh.setFixedWidth(label_w)
        vh.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        vh.setSectionResizeMode(QHeaderView.Fixed)
        vh.setObjectName("gridVH")
        self.setShowGrid(False)
        self.setItemDelegate(GridDelegate(self))
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setEditTriggers(QAbstractItemView.DoubleClicked | QAbstractItemView.EditKeyPressed |
                             QAbstractItemView.AnyKeyPressed)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        hh = self.horizontalHeader()
        hh.setMinimumSectionSize(42)
        hh.setDefaultSectionSize(56)
        hh.setSectionResizeMode(QHeaderView.Stretch)    # cot gian theo be rong; hep qua -> thanh cuon ngang cua luoi
        vh.setDefaultSectionSize(34)
        for r, fid in enumerate(fids):
            info = lg.ed.field_info("w3a", fid)
            dt = data_tag(lg, fid)
            name = QFontMetrics(QFont(F_BODY, 9)).elidedText(lg.label("w3a", fid), Qt.ElideRight, label_w - 16)
            it = QTableWidgetItem("%s\n%s" % (name, fid + (" · " + dt if dt else "")))
            it.setToolTip("%s (%s)" % (lg.label("w3a", fid), fid))
            self.setVerticalHeaderItem(r, it)
            for lv in range(1, self.nlev + 1):
                ci = QTableWidgetItem()
                if info["type"] is None:
                    ci.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
                self.setItem(r, lv - 1, ci)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.currentCellChanged.connect(self._picked)
        self.cell_edited.connect(lambda f, lv, t: host.commit(("w3a", aid, f, lv), t))
        self.refresh()
        h = self.horizontalHeader().sizeHint().height() + sum(self.rowHeight(i) for i in range(len(fids))) + 18
        self.setFixedHeight(min(h, 620))

    def _picked(self, row, col, *_):
        if row >= 0 and col >= 0:
            self.cell_picked.emit(self.fids[row], col + 1)

    def refresh(self):
        lg = self.host.lg
        for r, fid in enumerate(self.fids):
            t = lg.ftype("w3a", fid)
            for lv in range(1, self.nlev + 1):
                c = lg.cell(self.aid, fid, lv)
                c.update(fid=fid, level=lv, text=t == ow.TYPE_STRING)
                it = self.item(r, lv - 1)
                it.setData(ROLE_KEY, c)
                tip = "%s · cấp %d = %s" % (fid, lv, c["val"] or "(map không đặt giá trị)")
                if c["changed"]:
                    tip += "\nGốc: %s" % (c["orig"] or "(trống)")
                if c["err"]:
                    tip += "\n⚠ " + c["err"]
                it.setToolTip(tip)
        self.viewport().update()

    def select(self, fid, level):
        if fid in self.fids:
            self.setCurrentCell(self.fids.index(fid), max(1, min(level, self.nlev)) - 1)

    def edit_cell(self, fid, level, text):
        """Kiem thu: go vao o (nhu nguoi dung)."""
        self.select(fid, level)
        self.cell_edited.emit(fid, level, str(text))


class Chart(QWidget):
    """Bieu do theo cap: goc (net dut) va moi (vang)."""

    def __init__(self):
        super().__init__()
        self.setMinimumHeight(90)
        self.orig, self.new, self.cur, self.preview = [], [], 0, None

    def set_data(self, orig, new, cur, preview=None):
        self.orig, self.new, self.cur, self.preview = orig, new, cur, preview
        self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(8, 8, -8, -18)
        p.fillRect(self.rect(), QColor("#0b0906"))
        p.setPen(QPen(QColor("#3d3017")))
        p.drawRect(QRectF(self.rect()).adjusted(0, 0, -1, -1))
        series = [s for s in (self.orig, self.new, self.preview or []) if s]
        vals = [v for s in series for v in s if v is not None]
        n = max((len(s) for s in series), default=0)
        if not vals or n == 0:
            p.setPen(QColor(MUTED))
            p.drawText(self.rect(), Qt.AlignCenter, "(không phải số)")
            return
        lo, hi = min(vals), max(vals)
        if hi == lo:
            hi, lo = hi + 1, lo - 1

        def pt(i, v):
            x = r.left() + (r.width() * i / max(1, n - 1))
            return QPointF(x, r.bottom() - (v - lo) / (hi - lo) * r.height())

        def line(s, pen, dots=False):
            path = QPainterPath()
            first = True
            for i, v in enumerate(s):
                if v is None:
                    continue
                if first:
                    path.moveTo(pt(i, v))
                    first = False
                else:
                    path.lineTo(pt(i, v))
            p.setPen(pen)
            p.drawPath(path)
            if dots:
                for i, v in enumerate(s):
                    if v is not None:
                        rad = 4.5 if i + 1 == self.cur else 2.6
                        p.setBrush(QColor("#ffe08a" if i + 1 == self.cur else GOLD))
                        p.drawEllipse(pt(i, v), rad, rad)
        line(self.orig, QPen(QColor("#9c8a62"), 1.4, Qt.DashLine))
        line(self.new, QPen(QColor(GOLD), 2), dots=True)
        if self.preview:
            line(self.preview, QPen(QColor("#8fe39a"), 1.6, Qt.DotLine))
        f = QFont(F_BODY)
        f.setPixelSize(10)
        p.setFont(f)
        p.setPen(QColor(MUTED))
        p.drawText(QRectF(4, self.height() - 16, 80, 14), Qt.AlignLeft, "Cấp 1")
        p.drawText(QRectF(self.width() - 84, self.height() - 16, 80, 14), Qt.AlignRight, "Cấp %d" % n)
        p.drawText(QRectF(4, 2, 120, 12), Qt.AlignLeft, el.fmt_value(hi, ow.TYPE_REAL))


class QuickPanel(QFrame):
    """O sua nhanh cho luoi cap: ap dung 1 cap / khoang / tat ca, dien dan a->b, -10%/+10%/x2/= goc, bieu do."""

    def __init__(self, host, aid, grid):
        super().__init__()
        self.host, self.aid, self.grid = host, aid, grid
        self.lg = host.lg
        self.fid, self.level = None, 1
        self.preview = None
        self.nlev = grid.nlev
        v = QVBoxLayout(self)
        v.setContentsMargins(12, 10, 12, 10)
        v.setSpacing(6)
        hd = lbl("Sửa nhanh · ô đang chọn", "rpSub")     # chu thuong: dau tieng Viet (Ô) khong bi cat tren Windows
        v.addWidget(hd)
        self.title = lbl("(chọn một ô trong lưới)", "drTitle", wrap=True)
        self.title.setStyleSheet("font-size:17px")
        self.title.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        v.addWidget(self.title)
        self.sub = lbl("", "ecFid", wrap=True)
        self.sub.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        v.addWidget(self.sub)

        def spin():
            sp = QSpinBox()
            sp.setRange(1, self.nlev)
            sp.setMinimumWidth(58)
            sp.setAlignment(Qt.AlignCenter)
            return sp

        def key(t):
            x = lbl(t, "ecTitle")
            x.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            return x
        g = QGridLayout()
        g.setHorizontalSpacing(8)
        g.setVerticalSpacing(5)
        g.addWidget(key("Gốc"), 0, 0)
        self.orig = QLineEdit()
        self.orig.setReadOnly(True)
        self.orig.setPlaceholderText("—")
        g.addWidget(self.orig, 0, 1)
        g.addWidget(key("Giá trị mới"), 1, 0)
        self.new = QLineEdit()
        self.new.setObjectName("valEdit")
        self.new.setPlaceholderText("—")
        self.new.returnPressed.connect(self.apply)
        g.addWidget(self.new, 1, 1)
        g.setColumnStretch(1, 1)
        v.addLayout(g)
        # ap dung cho: luoi 2 cot gon gang
        v.addWidget(lbl("Áp dụng cho", "ecTitle"))
        self.r_one = QRadioButton("Chỉ cấp 1")
        self.r_rng = QRadioButton("Từ cấp")
        self.r_all = QRadioButton("Tất cả %d cấp" % self.nlev)
        self.r_one.setChecked(True)
        bg = QButtonGroup(self)
        for b_ in (self.r_one, self.r_rng, self.r_all):
            bg.addButton(b_)
        ag = QGridLayout()
        ag.setHorizontalSpacing(6)
        ag.setVerticalSpacing(3)
        ag.addWidget(self.r_one, 0, 0, 1, 4)
        self.ra, self.rb = spin(), spin()
        self.rb.setValue(self.nlev)
        ag.addWidget(self.r_rng, 1, 0)
        ag.addWidget(self.ra, 1, 1)
        ag.addWidget(lbl("đến", "ecNote"), 1, 2, Qt.AlignCenter)
        ag.addWidget(self.rb, 1, 3)
        ag.addWidget(self.r_all, 2, 0, 1, 4)
        ag.setColumnStretch(1, 1)
        ag.setColumnStretch(3, 1)
        v.addLayout(ag)
        # dien dan: 2 hang (tu cap a = x, den cap b = y) thang cot
        box = QFrame()
        box.setObjectName("qpBox")
        bl = QGridLayout(box)
        bl.setContentsMargins(8, 6, 8, 6)
        bl.setHorizontalSpacing(6)
        bl.setVerticalSpacing(4)
        bl.addWidget(lbl("⇢ Điền dần", "ecTitle"), 0, 0, 1, 4)
        self.la, self.lb = spin(), spin()
        self.lb.setValue(self.nlev)
        self.lx, self.ly = QLineEdit(), QLineEdit()
        for e in (self.lx, self.ly):
            e.setObjectName("valEdit")
            e.setMinimumWidth(50)
            e.setAlignment(Qt.AlignCenter)
        for r_, (cap, sp, ed_) in enumerate((("Từ cấp", self.la, self.lx), ("Đến cấp", self.lb, self.ly)), 1):
            bl.addWidget(lbl(cap, "ecNote"), r_, 0)
            bl.addWidget(sp, r_, 1)
            bl.addWidget(lbl("=", "ecNote"), r_, 2, Qt.AlignCenter)
            bl.addWidget(ed_, r_, 3)
        bl.setColumnStretch(1, 1)
        bl.setColumnStretch(3, 2)
        pv = QHBoxLayout()
        pv.addWidget(button("Xem trước", "mini", "Vẽ thử lên biểu đồ (chưa áp dụng)", self.preview_linear))
        pv.addWidget(button("Điền", "mini", "Áp dụng điền dần vào lưới", self.apply_linear))
        bl.addLayout(pv, 3, 0, 1, 4)
        v.addWidget(box)
        self.lin_box = box
        self.chart_lbl = lbl("Biểu đồ theo cấp: <span style='color:#9c8a62'>- - gốc</span> · "
                             "<span style='color:%s'>— mới</span>" % GOLD, "ecNote", rich=True)
        v.addWidget(self.chart_lbl)
        self.chart = Chart()
        v.addWidget(self.chart, 1)
        if self.nlev < 2:          # 1 cap: khong can bieu do / khoang cap / dien dan
            for w_ in (self.chart_lbl, self.chart, box, self.r_rng, self.ra, self.rb):
                w_.hide()
            for i_ in range(ag.count()):
                it_ = ag.itemAt(i_).widget()
                if isinstance(it_, QLabel):
                    it_.hide()
            v.addStretch(1)
        self.msg = lbl("", "ecNote", wrap=True, rich=True)
        self.msg.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        v.addWidget(self.msg)
        ap = button("Áp dụng", "gold", "Áp dụng giá trị mới cho phạm vi đã chọn (Enter)", self.apply)
        ap.setStyleSheet("font-size:14px;padding:6px 14px")
        v.addWidget(flow_widget([button("↺ Hoàn tác ô", "small", None, self.undo_cell),
                                 button("↺ Cả hàng", "small", "Hoàn tác mọi cấp của field này", self.undo_row), ap],
                                align_right=True))
        grid.cell_picked.connect(self.set_cell)
        if grid.fids:
            QTimer.singleShot(0, lambda: grid.select(grid.fids[0], 1))

    def levels(self):
        if self.r_all.isChecked():
            return list(range(1, self.nlev + 1))
        if self.r_rng.isChecked():
            a, b = sorted((self.ra.value(), self.rb.value()))
            return list(range(a, b + 1))
        return [self.level]

    def set_cell(self, fid, level):
        self.fid, self.level = fid, level
        self.preview = None
        ed = self.lg.ed
        info = ed.field_info("w3a", fid)
        t = info["type"]
        tn = {ow.TYPE_INT: "int", ow.TYPE_REAL: "real", ow.TYPE_UNREAL: "unreal", ow.TYPE_STRING: "string"}.get(t, "?")
        self.title.setText("%s · Cấp %d" % (ed.label("w3a", fid), level))
        self.sub.setText("%s · %s · %s · %s" % (self.aid, fid, tn, "có cấp" if info["leveled"] else "không theo cấp"))
        self.r_one.setText("Chỉ cấp %d" % level)
        c = self.lg.cell(self.aid, fid, level)
        self.orig.setText(c["orig"])
        self.new.setText(c["val"])
        setprop(self.new, "state", "err" if c["err"] else "")
        if self.ra.value() == 1 and self.rb.value() == self.nlev:
            self.ra.setValue(level)
        self.la.setValue(1)
        self.lb.setValue(self.nlev)
        self.lx.setText(self.lg.cell(self.aid, fid, 1)["val"])
        self.ly.setText(self.lg.cell(self.aid, fid, self.nlev)["val"])
        self.msg.setText("<span style='color:#ff8b72'>⚠ %s</span>" % esc(c["err"]) if c["err"] else "")
        self.refresh_chart()

    def series(self, key):
        out = []
        for lv in range(1, self.nlev + 1):
            c = self.lg.cell(self.aid, self.fid, lv)
            try:
                out.append(float(c[key]) if c[key] != "" else None)
            except ValueError:
                out.append(None)
        return out

    def refresh_chart(self):
        if not self.fid:
            return
        self.chart.set_data(self.series("orig"), self.series("val"), self.level, self.preview)

    def refresh(self):
        if self.fid:
            c = self.lg.cell(self.aid, self.fid, self.level)
            if not self.new.hasFocus():
                self.new.setText(c["val"])
            setprop(self.new, "state", "err" if c["err"] else "")
            self.msg.setText("<span style='color:#ff8b72'>⚠ %s</span>" % esc(c["err"]) if c["err"] else "")
            self.refresh_chart()

    def _apply_values(self, values):
        n, errs = self.lg.apply_many(self.aid, self.fid, values)
        self.host.after_commit()
        self.msg.setText(("<span style='color:#ff8b72'>⚠ %s</span>" % esc(errs[0])) if errs else
                         "Đã đổi %d ô." % n)

    def apply(self):
        if self.fid:
            self._apply_values({lv: self.new.text() for lv in self.levels()})

    def _linear(self):
        t = self.lg.ftype("w3a", self.fid)
        try:
            x, y = float(self.lx.text()), float(self.ly.text())
        except ValueError:
            self.msg.setText("<span style='color:#ff8b72'>⚠ Điền dần cần 2 số</span>")
            return None
        a, b = sorted((self.la.value(), self.lb.value()))
        return self.lg.linear(a, b, x, y, t)

    def preview_linear(self):
        if not self.fid:
            return
        vals = self._linear()
        if vals is None:
            return
        cur = self.series("val")
        self.preview = [float(vals[lv]) if lv in vals else cur[lv - 1] for lv in range(1, self.nlev + 1)]
        self.refresh_chart()
        self.msg.setText("Xem trước (xanh): %s — bấm <b>Điền</b> để áp dụng." % esc(", ".join(vals[k] for k in sorted(vals))))

    def apply_linear(self):
        if self.fid:
            vals = self._linear()
            if vals is not None:
                self.preview = None
                self._apply_values(vals)

    def undo_cell(self):
        if self.fid:
            self.host.undo(("w3a", self.aid, self.fid, self.level))

    def undo_row(self):
        if self.fid:
            for lv in range(1, self.nlev + 1):
                self.lg.undo("w3a", self.aid, self.fid, lv)
            self.host.after_commit()


# ---------------------------------------------------------------------------- Item: ability gan kem
class LinkedCard(QFrame):
    """The 1 ability gan voi item: ten, so lan gan, ability goc, canh bao dung chung, bang field (goc | gia tri)."""
    focused = Signal(tuple)

    def __init__(self, host, owner_kind, owner_id, aid, times):
        super().__init__()
        self.setObjectName("lcard")
        lg = host.lg
        ed = lg.ed
        v = QVBoxLayout(self)
        v.setContentsMargins(10, 8, 10, 8)
        v.setSpacing(4)
        top = QHBoxLayout()
        top.setSpacing(8)
        ic = QLabel()
        pm = host.env["pixmap"]("w3a", aid, 34)
        if pm is not None:
            ic.setPixmap(pm)
        top.addWidget(ic, 0, Qt.AlignTop)
        tv = QVBoxLayout()
        tv.setSpacing(1)
        nr = QHBoxLayout()
        nr.setSpacing(6)
        nm_ = lbl(lg.name_of("w3a", aid), "lcName")
        nm_.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        nm_.setMinimumWidth(80)
        nr.addWidget(nm_, 1)
        rb = lbl(aid, "rawBadge")
        nr.addWidget(rb)
        if times > 1:
            nr.addWidget(lbl("× %d" % times, "timesBadge"))
        tv.addLayout(nr)
        code = ed.ability_code(aid)
        tv.addWidget(lbl("gốc %s · %d cấp%s" % (code, ed.levels("w3a", aid),
                                                 " · gắn %d lần (cộng dồn)" % times if times > 1 else ""), "lcSub"))
        users = [u for _k, u in lg.ability_users(aid)]
        others = [u for u in users if u != owner_id]
        if others:
            kinds = {u: k for k, u in lg.ability_users(aid)}
            names = ", ".join("<a href='%s:%s' style='color:%s'>%s</a> %s" % (kinds.get(u, "w3u"), u, GOLD, esc(u),
                                                                           esc(lg.name_of(kinds.get(u, "w3u"), u)))
                              for u in others[:4])
            sh = lbl("⚠ Dùng chung với %d object khác: %s%s — sửa sẽ áp dụng cho cả %d" % (
                len(others), names, "…" if len(others) > 4 else "", len(others) + 1), "lcShared", wrap=True, rich=True)
            sh.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            sh.setToolTip("\n".join(users))
            if hasattr(host, "goto"):     # bam ID -> mo object do
                sh.setTextInteractionFlags(Qt.LinksAccessibleByMouse)
                sh.linkActivated.connect(lambda h: host.goto(*h.split(":", 1)))
            tv.addWidget(sh)
        top.addLayout(tv, 1)
        top.addWidget(button("Mở ▸", "small", "Mở lưới cấp / mọi field của ability", lambda: host.open_ability(aid)),
                      0, Qt.AlignTop)
        v.addLayout(top)
        fids = [f for f in lg.specific_fields(aid) if ed.field_info("w3a", f)["type"] is not None]
        self.edits = {}
        if not fids:
            v.addWidget(lbl("(ability này không có chỉ số dữ liệu)", "lcSub"))
        else:
            g = QGridLayout()
            g.setHorizontalSpacing(10)
            g.setVerticalSpacing(2)
            for c, t in enumerate(("Thuộc tính", "Field", "Gốc", "Giá trị")):
                h = lbl(t, "rpSub")
                h.setStyleSheet("font-family:'%s';color:%s" % (F_LABEL, GOLD2))
                g.addWidget(h, 0, c)
            for i, fid in enumerate(fids, 1):
                info = ed.field_info("w3a", fid)
                lv = 1 if info["leveled"] else 0
                key = ("w3a", aid, fid, lv)
                l0 = lbl(lg.label("w3a", fid), "ecTitle", wrap=True)
                l0.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
                g.addWidget(l0, i, 0)
                dt = data_tag(lg, fid)
                l1 = lbl(fid + (" · " + dt if dt else "") + (" · cấp 1" if info["leveled"] and
                                                             ed.levels("w3a", aid) > 1 else ""), "ecFid", wrap=True)
                l1.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
                g.addWidget(l1, i, 1)
                og = lbl("", "ecNote", rich=True)
                g.addWidget(og, i, 2)
                ub = button("↺", "mini", "Hoàn tác")
                le = val_edit(host, key, "valEdit", undo=ub)
                le.setAlignment(Qt.AlignCenter)
                le.setMaximumWidth(110)
                le.setMinimumWidth(56)
                le.setPlaceholderText("—")
                le.installEventFilter(self)
                le.setProperty("fkey", key)
                g.addWidget(le, i, 3)
                g.addWidget(ub, i, 4)
                self.edits[fid] = le

                def ref(k=key, o=og):
                    val, orig, ch = lg.state(*k)
                    o.setText(old_new_html(orig, val) if ch else esc(orig or "—"))
                host.bind(key, ref)
                ref()
            g.setColumnStretch(0, 3)
            g.setColumnStretch(1, 2)
            v.addLayout(g)

        def refresh():
            setprop(self, "state", "chg" if ed.is_changed("w3a", aid) else "")
        host.bind(("w3a", aid, None, None), refresh)
        refresh()

    def eventFilter(self, obj, ev):
        if ev.type() == ev.Type.FocusIn and obj.property("fkey"):
            self.focused.emit(tuple(obj.property("fkey")))
        return super().eventFilter(obj, ev)


def tooltip_preview_html(text, wc3_html):
    """Tooltip trong game: |cAARRGGBB..|r -> mau, |n -> xuong dong."""
    t = str(text or "")
    parts = re.split(r"\|n|\n", t)
    return "<br>".join(wc3_html(p) if p else "" for p in parts) or "<i style='color:%s'>(trống)</i>" % MUTED


class QuickDrawer(QFrame):
    """Ngan keo duoi the item: sua nhanh field dang chon + xem truoc tooltip trong game."""

    def __init__(self, host, owner_kind, owner_id):
        super().__init__()
        self.setObjectName("drawer")
        self.host, self.lg = host, host.lg
        self.okind, self.oid = owner_kind, owner_id
        self.key = None
        g = QGridLayout(self)
        g.setContentsMargins(14, 8, 14, 8)
        g.setHorizontalSpacing(14)
        g.setVerticalSpacing(4)
        a = QVBoxLayout()
        a.setSpacing(1)
        a.addWidget(lbl("Sửa nhanh", "rpSub"))
        self.title = lbl("", "drTitle", wrap=True)
        self.title.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        a.addWidget(self.title)
        self.sub = lbl("", "ecFid", wrap=True)
        self.sub.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        a.addWidget(self.sub)
        self.aff = lbl("", "ecNote", wrap=True)
        self.aff.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        a.addWidget(self.aff)
        g.addLayout(a, 0, 0)
        b = QVBoxLayout()
        b.setSpacing(3)
        self.ol = lbl("", "rpSub")
        b.addWidget(self.ol)
        self.big = QLineEdit()
        self.big.setObjectName("bigVal")
        self.big.setMinimumWidth(110)
        self.big.setMaximumWidth(220)
        self.big.returnPressed.connect(self.apply)
        b.addWidget(self.big)
        g.addLayout(b, 0, 1)
        c = QVBoxLayout()
        c.setSpacing(3)
        c.addWidget(lbl("Xem trước trong game", "rpSub"))
        self.prev = lbl("", "preview", wrap=True, rich=True)
        self.prev.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.prev.setMaximumHeight(96)
        self.prev.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        c.addWidget(self.prev)
        g.addLayout(c, 1, 0, 1, 2)
        br = QHBoxLayout()
        br.addStretch(1)
        br.addWidget(button("↺ Hoàn tác", "small", None, lambda: self.key and host.undo(self.key)))
        br.addWidget(button("Đóng", "small", None, self.hide))
        ap = button("Áp dụng · Enter", "gold", None, self.apply)
        ap.setStyleSheet("font-size:14px;padding:5px 12px")
        br.addWidget(ap)
        g.addLayout(br, 2, 0, 1, 2)
        g.setColumnStretch(0, 1)
        self.hide()

    def open(self, key):
        self.key = key
        ed = self.lg.ed
        kind, aid, fid, lv = key
        t = self.lg.ftype(kind, fid)
        tn = {ow.TYPE_INT: "int", ow.TYPE_REAL: "real", ow.TYPE_UNREAL: "unreal", ow.TYPE_STRING: "string"}.get(t, "?")
        self.title.setText(ed.label(kind, fid))
        self.sub.setText("%s · %s · %s · %s" % (aid, fid, tn, "cấp %d" % lv if lv else "không theo cấp"))
        users = [u for _k, u in self.lg.ability_users(aid)]
        self.aff.setText("Ảnh hưởng: %d object (%s)" % (len(users), ", ".join(users[:5]) + ("…" if len(users) > 5 else ""))
                         if users else "")
        self.show()
        self.refresh()

    def refresh(self):
        if not self.key or not self.isVisible():
            return
        val, orig, _ch = self.lg.state(*self.key)
        e = self.lg.error_of(*self.key)
        self.ol.setText("Gốc %s → mới" % (orig or "—"))
        if not self.big.hasFocus():
            self.big.setText(e[0] if e else val)
        ed = self.lg.ed
        tip = ed.value(self.okind, self.oid, "utub") or ed.value(self.okind, self.oid, "ides") or ""
        sugg = self.lg.tooltip_suggestions(self.okind, self.oid)
        html_ = tooltip_preview_html(tip, self.host.env["wc3_html"])
        if sugg:
            html_ += "<br><span style='color:#ffb648'>⚠ Tooltip vẫn ghi số cũ (%s) — xem gợi ý phía trên.</span>" % ", ".join(
                s[2] for s in sugg)
        self.prev.setText(html_)

    def apply(self):
        if self.key:
            self.host.commit(self.key, self.big.text())


_DISP_CODE = re.compile(r"\|c[0-9a-fA-F]{8}|\|r|\|n|\|N", re.I)


def disp_text(v):
    """Bo ma mau |cAARRGGBB / |r, |n -> khoang trang (chi de hien thi)."""
    s = _DISP_CODE.sub(lambda m: " " if m.group(0).lower() == "|n" else "", str(v or ""))
    return re.sub(r"\s+", " ", s).strip()


def disp_short(v, n=18):
    s = disp_text(v)
    return s if len(s) < n else s[:n - 2] + "…"


class DiffPanel(QFrame):
    navigate = Signal(str, str, str, int)
    save = Signal()
    save_as = Signal()
    revert_all = Signal()
    undo = Signal(tuple)

    def __init__(self, lg_getter, env):
        super().__init__()
        self.setObjectName("rightPanel")
        self.lg_getter = lg_getter
        self.env = env
        self.out_name = ""
        self.script_info = None
        v = QVBoxLayout(self)
        v.setContentsMargins(12, 10, 12, 10)
        v.setSpacing(6)
        top = QHBoxLayout()
        self.title = lbl("◆ THAY ĐỔI", "rpTitle")
        top.addWidget(self.title)
        self.cnt = lbl("", "rpSub")
        top.addWidget(self.cnt)
        top.addStretch(1)
        self.all_btn = button("↺ Tất cả", "small", "Bỏ mọi thay đổi chưa lưu", self.revert_all.emit)
        top.addWidget(self.all_btn)
        v.addLayout(top)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        body = QWidget()
        body.setObjectName("scrollBody")
        self.lay = QVBoxLayout(body)
        self.lay.setContentsMargins(0, 0, 4, 0)
        self.lay.setSpacing(4)
        self.scroll.setWidget(body)
        v.addWidget(self.scroll, 1)
        self.err = QFrame()
        self.err.setObjectName("errBox")
        el_ = QVBoxLayout(self.err)
        el_.setContentsMargins(8, 6, 8, 6)
        self.err_txt = lbl("", "errTxt", wrap=True)
        el_.addWidget(self.err_txt)
        v.addWidget(self.err)
        self.out = lbl("", "ecNote", wrap=True, rich=True)
        v.addWidget(self.out)
        br = QHBoxLayout()
        self.b_as = button("Lưu thành…", "small", "Chọn tên file map mới", self.save_as.emit)
        self.b_save = button("Lưu map", "gold", "Lưu thành map mới (không ghi đè map gốc)", self.save.emit)
        self.b_save.setStyleSheet("font-size:15px;padding:7px 14px")
        self.b_as.setStyleSheet("padding:7px 12px")
        br.addWidget(self.b_as, 1)
        br.addWidget(self.b_save, 1)
        v.addLayout(br)
        self.rows = []

    def refresh(self):
        lg = self.lg_getter()
        clear_layout(self.lay)
        self.rows = []
        if lg is None:
            self.cnt.setText("")
            self.err.hide()
            self.lay.addWidget(lbl("Chưa có map.", "ecNote"))
            self.lay.addStretch(1)
            for b in (self.b_save, self.b_as, self.all_btn):
                b.setEnabled(False)
            return
        ch = lg.changes()
        nf = sum(len(r) for _k, _o, r in ch)
        si = self.script_info() if self.script_info else None
        self.cnt.setText("(%d field · %d object%s)" % (nf, len(ch), " · script" if si else ""))
        if not ch and not si:
            self.lay.addWidget(lbl("Chưa có thay đổi. Sửa một ô bất kỳ — mọi thay đổi hiện ở đây "
                                   "(cũ → mới), bấm để nhảy tới, ↺ để hoàn tác.", "ecNote", wrap=True))
        kind_vn = {"w3u": "Unit", "w3t": "Item", "w3a": "Ability"}
        for kind, oid, rows in ch:
            g = QHBoxLayout()
            g.setSpacing(8)
            ic = QLabel()
            ic.setFixedSize(30, 30)
            pm = self.env["pixmap"](kind, oid, 28)
            if pm is not None:
                ic.setPixmap(pm)
            g.addWidget(ic, 0, Qt.AlignTop)
            tv = QVBoxLayout()
            tv.setSpacing(0)
            dn = lbl(lg.name_of(kind, oid), "dName")
            dn.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            tv.addWidget(dn)
            extra = ""
            if kind == "w3a":
                n = len(lg.ability_users(oid))
                extra = " · ảnh hưởng %d object" % n if n > 1 else ""
            tv.addWidget(lbl("%s · %s%s" % (kind_vn[kind], oid, extra), "dSub"))
            g.addLayout(tv, 1)
            self.lay.addLayout(g)
            for fid, lv, label, old, new, err in rows:
                self.lay.addWidget(self._row(kind, oid, fid, lv, label, old, new, err))
        if si:
            self.lay.addWidget(lbl("war3map.j", "dName"))
            r = QFrame()
            r.setObjectName("dRow")
            h = QHBoxLayout(r)
            h.setContentsMargins(8, 3, 4, 3)
            h.addWidget(lbl(si, "dRowTxt", rich=True), 1)
            self.lay.addWidget(r)
        self.lay.addStretch(1)
        errs = lg.errors()
        self.err.setVisible(bool(errs))
        if errs:
            self.err_txt.setText("⚠ %d lỗi: %s%s\nSửa hoặc hoàn tác trước khi lưu." % (
                len(errs), errs[0], (" (+%d)" % (len(errs) - 1)) if len(errs) > 1 else ""))
        self.out.setText("Lưu ra: <span style='font-family:%s;color:%s'>%s</span> · map gốc không bị ghi đè" % (
            F_MONO, TEXT, esc(self.out_name)) if self.out_name else "")
        dirty = (bool(ch) or bool(si)) and not getattr(self, "saved", False)
        self.b_save.setEnabled(dirty and not errs)
        self.b_as.setEnabled(dirty and not errs)
        self.all_btn.setEnabled(bool(ch))
        tip = "Còn %d giá trị lỗi — sửa hoặc hoàn tác trước khi lưu" % len(errs) if errs else ""
        if getattr(self, "saved", False) and not errs:
            tip = "Đã lưu — sửa tiếp để lưu lại"
            self.b_as.setEnabled(bool(ch) or bool(si))
        self.b_save.setToolTip(tip or "Lưu thành map mới (không ghi đè map gốc)")

    def _row(self, kind, oid, fid, lv, label, old, new, err):
        r = QFrame()
        r.setObjectName("dRow")
        r.setProperty("err", "true" if err else "false")
        r.setCursor(Qt.PointingHandCursor)
        h = QHBoxLayout(r)
        h.setContentsMargins(8, 3, 4, 3)
        h.setSpacing(6)
        name = "%s · %s%s" % (label, fid, (" · cấp %d" % lv) if lv else "")
        t = lbl(esc(name) + (" · <span style='color:#ff8b72'>lỗi</span>" if err else ""), "dRowTxt", rich=True)
        t.setToolTip(err or name)
        t.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        h.addWidget(t, 1)
        o, n = disp_short(old), disp_short(new)
        h.addWidget(lbl(old_new_html(o, n) if not err else "<s style='color:%s'>%s</s> → <b style='color:#ff8b72'>%s</b>" % (
            MUTED, esc(o or "—"), esc(n or "—")), "dRowTxt", rich=True))
        h.addWidget(button("↺", "mini", "Hoàn tác", lambda k=(kind, oid, fid, lv): self.undo.emit(k)))
        r.mousePressEvent = lambda ev, a=(kind, oid, fid, lv): self.navigate.emit(*a)
        self.rows.append((kind, oid, fid, lv, r))
        return r


class SideColumn(QFrame):
    """Cot phai cua trang sua: nut chon [ngu canh | Thay doi] + QStackedWidget."""

    def __init__(self, diff, ctx_title=None):
        super().__init__()
        self.setObjectName("sideCol")
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(6)
        self.seg = QHBoxLayout()
        self.seg.setSpacing(0)
        self.b_ctx = button(ctx_title or "", "seg", check=True)
        self.b_diff = button("Thay đổi", "seg", check=True)
        bg = QButtonGroup(self)
        bg.setExclusive(True)
        bg.addButton(self.b_ctx)
        bg.addButton(self.b_diff)
        self.seg.addWidget(self.b_ctx, 1)
        self.seg.addWidget(self.b_diff, 1)
        v.addLayout(self.seg)
        self.stack = QStackedWidget()
        self.ctx_scroll = QScrollArea()
        self.ctx_scroll.setWidgetResizable(True)
        self.ctx_scroll.setFrameShape(QFrame.NoFrame)
        self.ctx_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.ctx_holder = QWidget()
        self.ctx_holder.setObjectName("scrollBody")
        self.ctx_lay = QVBoxLayout(self.ctx_holder)
        self.ctx_lay.setContentsMargins(0, 0, 0, 0)
        self.ctx_lay.setSpacing(8)
        self.ctx_scroll.setWidget(self.ctx_holder)
        self.stack.addWidget(self.ctx_scroll)
        self.stack.addWidget(diff)
        v.addWidget(self.stack, 1)
        self.diff = diff
        self.b_ctx.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        self.b_diff.clicked.connect(lambda: self.stack.setCurrentIndex(1))
        self.set_ctx_title(ctx_title)

    def set_ctx_title(self, title):
        self.b_ctx.setVisible(bool(title))
        self.b_ctx.setText(title or "")
        if not title:
            self.show_diff()

    def show_ctx(self):
        if self.b_ctx.isVisible():
            self.b_ctx.setChecked(True)
            self.stack.setCurrentIndex(0)

    def show_diff(self):
        self.b_diff.setChecked(True)
        self.stack.setCurrentIndex(1)

    def set_count(self, n):
        self.b_diff.setText("Thay đổi (%d)" % n if n else "Thay đổi")
