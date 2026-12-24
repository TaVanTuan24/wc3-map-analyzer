# -*- coding: utf-8 -*-
"""WC3 RPG Map Analyzer v4.7 - tab "⚒ Ghép đồ".
Danh sach item + cay tu thanh pham xuong nguyen lieu (node = icon item). Bam icon -> bang noi: nguon (shop/roi/quest/
trigger), tong nguyen lieu goc, "dung de che" (bam de chuyen). Bang noi tu chon vi tri it che node nhat.
Xuat PNG cay dang xem. Quet AI ca map + doi chieu backend (mock cho test). Sua tay cong thuc, luu theo map."""
import html
import json
import os
import sys
import time
import traceback

from PySide6.QtCore import QPoint, QRect, QRectF, QSize, Qt, QThread, QTimer, Signal
from PySide6.QtGui import (QBrush, QColor, QFont, QIcon, QImage, QKeySequence, QLinearGradient, QPainter, QPainterPath,
                           QPen, QPixmap, QShortcut)
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QButtonGroup, QCheckBox, QComboBox, QCompleter,
                               QDialog, QDoubleSpinBox, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QHeaderView,
                               QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu, QMessageBox, QPlainTextEdit,
                               QProgressBar, QPushButton, QRadioButton, QScrollArea, QSizePolicy, QSpinBox,
                               QTableWidget, QTableWidgetItem, QToolButton, QVBoxLayout, QWidget)

import wc3_craft as C
import wc3_craft_ai as CA
import wc3_craft_pld as PLD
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
AMBER = "#c79a4e"
BLUE = "#6fb0ea"
PURPLE = "#b49be8"
F_LABEL = "Alegreya SC"
F_BODY = "Alegreya Sans"
F_MONO = "IBM Plex Mono"
F_TITLE = "Cinzel"
F_SYM = "WC3 Symbols"

QSS_CRAFT = """
#crLeft { border: 1px solid %(line)s; background: rgba(18,14,9,215); border-radius: 4px; }
#crLeft QLabel { background: transparent; }
QPushButton#crFilt { font-size: 13px; padding: 2px 9px; border-radius: 9px; color: #cdbb8f; background: #17110a; border: 1px solid #5a4620; }
QPushButton#crFilt:checked { color: #1a1207; background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #f6d77a, stop:1 #b8862b); border-color: %(gold)s; }
QListWidget#crList { background: transparent; border: none; outline: 0; font-size: 14px; }
QListWidget#crList::item { padding: 3px 4px; border-bottom: 1px solid #241b0e; color: %(text)s; }
QListWidget#crList::item:selected { background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #3d2c12, stop:1 #1a140b); color: %(gold)s;
  border-left: 3px solid %(gold2)s; }
#crBar { border: 1px solid %(line)s; background: rgba(18,14,9,215); border-radius: 4px; }
#crBar QLabel { background: transparent; }
#crTitle { font-family: "%(label)s", "%(sym)s"; font-size: 16px; font-weight: 700; color: %(gold)s; }
#crBadge { font-size: 12px; color: #9fe08a; background: #13240f; border: 1px solid #3f6b2c; border-radius: 3px; padding: 1px 7px; }
#crBadge[kind="manual"] { color: #d9c6ff; background: #221a3a; border-color: #5b4a8f; }
#crBadge[kind="ai"] { color: #9cc8f0; background: #0f1d2c; border-color: #2f5a85; }
#crBadge[kind="medium"], #crBadge[kind="low"] { color: #f0c27a; background: #2a1d0b; border-color: #8a6b2c; }
#crLegend { font-size: 12px; color: #b8a77f; }
#crCanvasBox { border: 1px solid %(line)s; border-radius: 4px; background: qradialgradient(cx:0.5, cy:0.0, radius:1.0, fx:0.5, fy:0.0,
  stop:0 #241a0d, stop:1 #0e0b07); }
#crHint { font-size: 12px; color: %(muted)s; background: transparent; }
#crStatus { font-size: 12px; color: #a8946a; background: transparent; }
#crStatus[ok="true"] { color: #8fbf6a; }
#crPop { border: 1px solid %(gold2)s; border-radius: 4px; background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #1d160c, stop:1 #0f0b07); }
#crPop QLabel { background: transparent; }
#crPopName { font-size: 19px; font-weight: 700; color: %(gold)s; }
#crPopSub { font-size: 12px; color: #a8946a; }
#crSec { font-family: "%(label)s", "%(sym)s"; font-size: 14px; font-weight: 700; color: %(gold2)s; }
#crSrcTag { font-family: "%(mono)s", "%(sym)s"; font-size: 10px; font-weight: 700; color: #1a1207; background: %(gold2)s;
  border-radius: 2px; padding: 1px 4px; }
#crSrcTag[kind="shop"] { background: #8fbf6a; }
#crSrcTag[kind="drop"] { background: #e8a23a; }
#crSrcTag[kind="quest"], #crSrcTag[kind="trigger"] { background: #7fb2e0; }
#crSrcTag[kind="map"] { background: #b49be8; }
#crSrcTag[kind="craft"] { background: %(gold)s; }
#crSrcTxt { font-size: 13px; color: %(text)s; }
#crQty { font-family: "%(mono)s", "%(sym)s"; font-size: 12px; color: %(gold)s; }
QPushButton#crLink { text-align: left; font-family: "%(body)s", "%(sym)s"; font-size: 13px; font-weight: 400; padding: 2px 4px;
  border: none; background: transparent; color: #e7d6a8; }
QPushButton#crLink:hover { color: %(gold)s; background: #2a1f0e; }
QToolButton#crClose { border: none; color: #b8a77f; font-size: 16px; background: transparent; }
QToolButton#crClose:hover { color: %(gold)s; }
QDialog#crDlg { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #1c150b, stop:1 #0e0b07); border: 1px solid %(gold2)s; }
QDialog#crDlg QLabel { background: transparent; }
#crBox { border: 1px solid %(line)s; border-radius: 4px; background: rgba(10,8,5,200); }
#crLbl { font-size: 12px; color: #a8946a; }
#crBig { font-family: "%(label)s", "%(sym)s"; font-size: 22px; font-weight: 700; color: %(gold)s; }
#crMono { font-family: "%(mono)s", "%(sym)s"; font-size: 12px; color: %(text)s; }
#crWarn { font-size: 12px; color: #f0c27a; }
#crOk { font-size: 12px; color: #9fe08a; }
#crErr { font-size: 12px; color: #ff8a70; }
QRadioButton { font-size: 14px; color: #cdbb8f; background: transparent; spacing: 6px; }
QRadioButton::indicator { width: 13px; height: 13px; border: 1px solid %(golddk)s; border-radius: 7px; background: #0a0805; }
QRadioButton::indicator:checked { background: qradialgradient(cx:0.5, cy:0.5, radius:0.5, fx:0.5, fy:0.5, stop:0 #f6d77a, stop:0.55 #b8862b, stop:0.6 #0a0805); }
QRadioButton:disabled { color: #5d5032; }
QDoubleSpinBox { background: #0a0805; border: 1px solid #5a4620; border-radius: 3px; padding: 3px 6px; color: %(text)s; }
QFrame#crZoomBar { background: rgba(14, 11, 7, 225); border: 1px solid %(golddk)s; border-radius: 4px; }
QFrame#crZoomBar QPushButton { background: #1c150b; color: %(gold)s; border: 1px solid #5a4620; border-radius: 3px;
    padding: 1px 7px; font-size: 12px; min-height: 18px; }
QFrame#crZoomBar QPushButton:hover { background: #2e2210; border-color: %(gold)s; }
QFrame#crZoomBar QPushButton:pressed { background: #3d2c12; }
QLabel#crZoomLbl { color: %(gold)s; font-family: "%(mono)s"; font-size: 12px; min-width: 40px; }
QTableWidget#crTable { font-size: 13px; }
QTableWidget#crTable::item { padding: 2px 4px; }
QTableWidget#crTable::item:selected { background: #3d2c12; color: %(gold)s; }
""" % dict(line=LINE, gold=GOLD, gold2=GOLD2, golddk=GOLD_DK, text=TEXT, muted=MUTED, label=F_LABEL, sym=F_SYM,
           mono=F_MONO, body=F_BODY)

NODE_W, NODE_H, ICON = 112, 90, 46
POP_RESERVE = 350
ZOOM_MIN, ZOOM_MAX, ZOOM_STEP = 0.2, 4.0, 1.15     # v4.11: lan chuot phong to / thu nho cay
DRAG_THRESHOLD = 6                                 # px: bam roi keo qua nguong nay = keo cay, khong phai bam node
GAP_X, GAP_Y, PAD = 12, 40, 18
STATUS_TXT = {"CONFIRMED": "Trùng", "CONFLICT": "Khác", "AI_ONLY": "AI bổ sung", "REJECT": "Bị loại",
              "MISSING": "AI không thấy"}
STATUS_COL = {"CONFIRMED": GREEN, "CONFLICT": AMBER, "AI_ONLY": BLUE, "REJECT": RED, "MISSING": MUTED}


def _G():
    """module GUI chinh (wc3_qt_gui hoac __main__) - de dung chung ICONS / mkfont."""
    for name in ("wc3_qt_gui", "__main__"):
        m = sys.modules.get(name)
        if m is not None and hasattr(m, "ICONS") and hasattr(m, "mkfont"):
            return m
    import wc3_qt_gui
    return wc3_qt_gui


def font(family, px, bold=False):
    try:
        return _G().mkfont(family, px, bold)
    except Exception:  # noqa: BLE001
        f = QFont(family)
        f.setPixelSize(px)
        f.setBold(bold)
        return f


def title_family(s):
    try:
        return _G().title_font_family(s)
    except Exception:  # noqa: BLE001
        return F_LABEL


def lbl(text="", name=None, wrap=False, rich=False):
    w = QLabel(text)
    if name:
        w.setObjectName(name)
    if wrap:
        w.setWordWrap(True)
    if rich:
        w.setTextFormat(Qt.RichText)
    return w


def repolish(w):
    w.style().unpolish(w)
    w.style().polish(w)


_LETTER_CACHE = {}


def item_pixmap(db, iid, size):
    """icon item (tu map / goi goc) hoac o chu cai."""
    path = db.icon(iid) if db else None
    pm = None
    if path:
        try:
            pm = _G().ICONS.pixmap(path, size)
        except Exception:  # noqa: BLE001
            pm = None
    if pm is not None:
        return pm
    name = db.name(iid) if db else "?"
    ch = "?" if (not iid or iid.startswith("?")) else (name.strip()[:1].upper() or "?")
    key = (ch, size)
    if key not in _LETTER_CACHE:
        img = QPixmap(size, size)
        img.fill(QColor("#1a140b"))
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing)
        g = QLinearGradient(0, 0, 0, size)
        g.setColorAt(0, QColor("#3a2c16"))
        g.setColorAt(1, QColor("#16110a"))
        p.fillRect(0, 0, size, size, g)
        p.setPen(QColor(GOLD))
        p.setFont(font(F_LABEL, int(size * 0.5), True))
        p.drawText(QRect(0, 0, size, size), Qt.AlignCenter, ch)
        p.end()
        _LETTER_CACHE[key] = img
    return _LETTER_CACHE[key]


def _req_text(req):
    """dieu kien de doc: bo bieu thuc JASS kho hieu ({complex:..}, ham FuncXXX)"""
    out = []
    lab = {"gold": "%s vàng", "lumber": "%s gỗ", "level": "cấp hero ≥ %s", "chance_pct": "tỉ lệ %s%%", "region": "khu vực %s",
           "hero": "hero %s", "shop": "tại %s"}
    req = req or {}
    order = ["shop", "gold", "lumber", "chance_pct", "level", "hero", "region"]
    for k, v in sorted(req.items(), key=lambda kv: order.index(kv[0]) if kv[0] in order else 99):
        if k in lab and v:
            out.append(lab[k] % str(v).replace("gg_rct_", ""))
        elif k == "other" and v:
            for part in str(v).split(";"):
                part = part.strip()
                if part and "{complex" not in part and not __import__("re").search(r"Func\d{3}|\bnot\s+Trig_", part):
                    out.append(part[:80])
    return "; ".join(out[:6])


def recipe_text(db, r, html_mode=False):
    if not r:
        return "—"
    parts = []
    for i in r.get("ingredients", []):
        t = ("%d× " % i["qty"] if int(i.get("qty") or 1) > 1 else "") + db.name(i["id"])
        if i.get("role") == C.ROLE_CAT:
            t += " (xúc tác)"
        parts.append(t)
    s = " + ".join(parts) or "?"
    return html.escape(s) if html_mode else s


# ================================================================================================ cay
class TNode:
    __slots__ = ("id", "qty", "role", "recipe", "children", "cycle", "depth", "x", "y", "sw", "path", "collapsed", "n_rec")

    def __init__(self, d, depth=0, path=""):
        self.id = d["id"]
        self.qty = d.get("qty", 1)
        self.role = d.get("role", C.ROLE_ING)
        self.recipe = d.get("recipe")
        self.cycle = d.get("cycle", False)
        self.n_rec = d.get("n_recipes", 0)
        self.depth = depth
        self.path = path + "/" + self.id
        self.children = [TNode(c, depth + 1, self.path + ":%d" % k) for k, c in enumerate(d.get("children", []))]
        self.collapsed = False
        self.x = self.y = self.sw = 0

    def walk(self, visible=True):
        yield self
        if not (visible and self.collapsed):
            for c in self.children:
                yield from c.walk(visible)


class TreeCanvas(QWidget):
    node_clicked = Signal(str, QRect)        # item id, rect trong canvas
    node_menu = Signal(str, QPoint)
    node_double = Signal(str)
    zoom_changed = Signal(float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.db = None
        self.root = None
        self.selected_path = None
        self.collapsed = set()
        self.setMouseTracking(True)
        self.hover = None
        self.setMinimumSize(200, 200)
        self.zoom = 1.0
        self.fit_mode = False
        self.offx = 0
        self.tree_w = self.tree_h = 0
        self._press = None          # (vi tri global, hsb, vsb, node) khi nhan chuot trai
        self.panning = False
        self.view_gen = 0           # v4.13: tang moi lan nguoi dung doi tam nhin (zoom / keo / cuon) -> huy cuon-ve-goc tre
        self.setCursor(Qt.OpenHandCursor)

    def set_tree(self, db, tree_dict, keep_collapse=False):
        self.db = db
        self.root = TNode(tree_dict) if tree_dict else None
        if not keep_collapse:
            self.collapsed = set()
            if self.root is not None and sum(1 for _ in self.root.walk(False)) > 70:
                for n in self.root.walk(False):          # cay qua lon (vd chuoi 16 cap): thu gon tu cap 3
                    if n.depth >= 3 and n.children:
                        self.collapsed.add(n.path)
        self.selected_path = None
        if not keep_collapse:                       # v4.11: doi item goc -> ve 100%
            self.zoom = 1.0
            self.fit_mode = False
        self._relayout()
        if not keep_collapse:
            self.zoom_changed.emit(self.zoom)

    def _relayout(self):
        if self.root is None:
            self.setFixedSize(400, 200)
            self.update()
            return
        for n in self.root.walk(False):
            n.collapsed = n.path in self.collapsed

        def measure(n):
            if n.collapsed or not n.children:
                n.sw = NODE_W
            else:
                for c in n.children:
                    measure(c)
                n.sw = max(NODE_W, sum(c.sw for c in n.children) + GAP_X * (len(n.children) - 1))

        def place(n, left):
            n.y = PAD + n.depth * (NODE_H + GAP_Y)
            if n.collapsed or not n.children:
                n.x = left + (n.sw - NODE_W) / 2
                return
            tot = sum(c.sw for c in n.children) + GAP_X * (len(n.children) - 1)
            cx = left + (n.sw - tot) / 2
            for c in n.children:
                place(c, cx)
                cx += c.sw + GAP_X
            n.x = (n.children[0].x + n.children[-1].x) / 2
        measure(self.root)
        place(self.root, PAD)
        maxd = max(n.depth for n in self.root.walk())
        self.tree_w = int(self.root.sw + 2 * PAD)
        self.tree_h = int(PAD * 2 + (maxd + 1) * NODE_H + maxd * GAP_Y)
        self._fit()
        self.update()

    def _vp_size(self):
        vp = self.parentWidget()
        return (vp.width(), vp.height()) if vp else (0, 0)

    def _scroll_area(self):
        vp = self.parentWidget()
        sa = vp.parentWidget() if vp else None
        return sa if isinstance(sa, QScrollArea) else None

    def _fit(self):
        """canh giua theo chieu ngang neu viewport rong hon cay (offx tinh bang px man hinh, sau khi zoom)"""
        vw, vh = self._vp_size()
        tw, th = int(round(self.tree_w * self.zoom)), int(round(self.tree_h * self.zoom))
        if self.fit_mode:                           # 'Vua khung': can giua ca 2 chieu, khong chua cot bang noi
            w, h = max(tw, vw), max(th, vh, 200)
            self.offx = max(0, (vw - tw) // 2)
        else:
            # cay canh trai + chua san 1 khoang ben phai cho bang noi (khong che node)
            res = int(POP_RESERVE * min(1.0, self.zoom))
            w, h = max(tw + res, vw), max(th, 200)
            self.offx = max(0, min((vw - tw - res) // 2, 60)) if vw > tw + res else 0
        self.setFixedSize(w, h)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)

    def node_rect(self, n):
        """o cua node theo toa do widget (da nhan zoom)"""
        z = self.zoom
        return QRect(int(round(n.x * z)) + self.offx, int(round(n.y * z)), int(round(NODE_W * z)), int(round(NODE_H * z)))

    def icon_rect(self, n):
        z = self.zoom
        r = self.node_rect(n)
        s = int(round((ICON + 6) * z))
        return QRect(r.center().x() - s // 2, r.top(), s, s)

    # ---------- v4.11: zoom / keo
    def to_logical(self, pos):
        return ((pos.x() - self.offx) / self.zoom, pos.y() / self.zoom)

    def from_logical(self, lx, ly):
        return QPoint(int(round(lx * self.zoom)) + self.offx, int(round(ly * self.zoom)))

    def set_zoom(self, z, anchor=None):
        """doi ti le; anchor = diem (toa do widget) giu nguyen vi tri tren man hinh (vd con tro chuot)"""
        z = max(ZOOM_MIN, min(ZOOM_MAX, float(z)))
        if self.root is None:
            self.zoom = z
            self.zoom_changed.emit(z)
            return z
        sa = self._scroll_area()
        if anchor is None:
            vw, vh = self._vp_size()
            vp = self.parentWidget()
            anchor = self.mapFrom(vp, QPoint(vw // 2, vh // 2)) if vp else QPoint(0, 0)
        vp = self.parentWidget()
        on_vp = self.mapTo(vp, anchor) if vp else anchor
        lx, ly = self.to_logical(anchor)
        self.zoom = z
        self._fit()
        self.update()
        if sa is not None:
            QApplication.sendPostedEvents(self, 0)
            QApplication.sendPostedEvents(sa, 0)
            t = self.from_logical(lx, ly)
            hsb, vsb = sa.horizontalScrollBar(), sa.verticalScrollBar()
            hsb.setValue(max(0, min(hsb.maximum(), t.x() - on_vp.x())))
            vsb.setValue(max(0, min(vsb.maximum(), t.y() - on_vp.y())))
        self.zoom_changed.emit(z)
        return z

    def zoom_by(self, factor, anchor=None):
        self.view_gen += 1
        self.fit_mode = False
        return self.set_zoom(self.zoom * factor, anchor)

    def zoom_100(self):
        self.view_gen += 1
        self.fit_mode = False
        z = self.set_zoom(1.0)
        return z

    def fit_view(self):
        """'Vua khung': ca cay nam gon trong vung nhin (toi da 100%)"""
        if self.root is None:
            return self.zoom
        vw, vh = self._vp_size()
        z = min(1.0, (vw - 8) / max(1, self.tree_w), (vh - 8) / max(1, self.tree_h))
        self.view_gen += 1
        self.fit_mode = True
        z = self.set_zoom(z)
        sa = self._scroll_area()
        if sa is not None:
            sa.horizontalScrollBar().setValue(0)
            sa.verticalScrollBar().setValue(0)
        return z

    def wheelEvent(self, ev):
        self.view_gen += 1
        if self.root is None or ev.modifiers() & Qt.ShiftModifier:
            return super().wheelEvent(ev)       # Shift+lan: cuon ngang nhu cu
        d = ev.angleDelta().y()
        if not d:
            return super().wheelEvent(ev)
        self.zoom_by(ZOOM_STEP ** (d / 120.0), ev.position().toPoint())
        ev.accept()

    def visible_nodes(self):
        return list(self.root.walk()) if self.root else []

    def node_at(self, pos):
        for n in self.visible_nodes():
            if self.node_rect(n).contains(pos):
                return n
        return None

    def find_path(self, path):
        return next((n for n in self.visible_nodes() if n.path == path), None)

    def kind(self, n):
        if n.id.startswith(("~", "?")) and not n.children:
            return "virtual"
        if n.role == C.ROLE_SCROLL:
            return "scroll"
        if n.role == C.ROLE_CAT:
            return "catalyst"
        if n.depth == 0:
            return "final"
        if n.children:
            return "inter"
        return "base"

    COLORS = {"final": GOLD, "inter": BLUE, "base": AMBER, "scroll": RED, "catalyst": GREEN, "virtual": "#7d7360"}

    def paint_tree(self, p, offx=None):
        if self.root is None:
            return
        offx = self.offx if offx is None else offx
        p.setRenderHint(QPainter.Antialiasing)
        pen = QPen(QColor("#8a6b2c"), 1.6)
        for n in self.visible_nodes():
            if n.collapsed or not n.children:
                continue
            x0 = n.x + offx + NODE_W / 2
            y0 = n.y + ICON + 8
            ymid = n.y + NODE_H + GAP_Y / 2
            p.setPen(pen)
            p.drawLine(int(x0), int(y0 + 34), int(x0), int(ymid))
            xs = [c.x + offx + NODE_W / 2 for c in n.children]
            p.drawLine(int(min(xs)), int(ymid), int(max(xs)), int(ymid))
            for c, cx in zip(n.children, xs):
                p.drawLine(int(cx), int(ymid), int(cx), int(c.y - 3))
            # mui ten nho
            p.setBrush(QColor(GOLD2))
            p.setPen(Qt.NoPen)
            path = QPainterPath()
            path.moveTo(x0 - 4, ymid - 9)
            path.lineTo(x0 + 4, ymid - 9)
            path.lineTo(x0, ymid - 3)
            path.closeSubpath()
            p.drawPath(path)
        for n in self.visible_nodes():
            self._paint_node(p, n, offx)

    def _paint_node(self, p, n, offx):
        db = self.db
        r = QRect(int(n.x) + offx, int(n.y), NODE_W, NODE_H)
        k = self.kind(n)
        col = QColor(self.COLORS[k])
        ir = QRect(r.center().x() - ICON // 2, r.top() + 3, ICON, ICON)
        sel = self.selected_path == n.path
        if sel:
            for w, a in ((10, 40), (6, 80), (3, 140)):
                p.setPen(QPen(QColor(111, 176, 234, a), w))
                p.setBrush(Qt.NoBrush)
                p.drawRoundedRect(ir.adjusted(-4, -4, 4, 4), 4, 4)
        elif self.hover == n.path:
            p.setPen(QPen(QColor(242, 207, 107, 90), 6))
            p.drawRoundedRect(ir.adjusted(-4, -4, 4, 4), 4, 4)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#0b0805"))
        p.drawRect(ir.adjusted(-4, -4, 4, 4))
        p.drawPixmap(ir, item_pixmap(db, n.id, ICON))
        pen = QPen(col, 2.2)
        if k == "virtual":
            pen.setStyle(Qt.DashLine)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawRect(ir.adjusted(-3, -3, 3, 3))
        if n.qty and n.qty > 1:
            t = "×%d" % n.qty
            p.setFont(font(F_MONO, 12, True))
            br = QRect(ir.right() - 14, ir.bottom() - 12, 26, 17)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#2a1f0e"))
            p.drawRoundedRect(br, 3, 3)
            p.setPen(QColor(GOLD))
            p.drawText(br, Qt.AlignCenter, t)
        if n.collapsed and n.children:
            br = QRect(ir.left() - 12, ir.bottom() - 12, 20, 17)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#3d2c12"))
            p.drawRoundedRect(br, 3, 3)
            p.setPen(QColor(GOLD))
            p.setFont(font(F_MONO, 11, True))
            p.drawText(br, Qt.AlignCenter, "+%d" % len(n.children))
        rec = db.recipe(n.recipe) if (db and n.recipe and n.children) else None
        req = (rec or {}).get("requirements") or {}
        if req.get("chance_pct"):                   # v4.8: ti le thanh cong (ren / doi co ti le)
            t = "%s%%" % (int(round(float(req["chance_pct"]))))
            p.setFont(font(F_MONO, 10, True))
            br = QRect(ir.left() - 14, ir.top() - 9, max(26, p.fontMetrics().horizontalAdvance(t) + 6), 15)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#5a1b14"))
            p.drawRoundedRect(br, 3, 3)
            p.setPen(QColor("#ffb39e"))
            p.drawText(br, Qt.AlignCenter, t)
        if n.cycle or (n.n_rec and n.n_rec > 1):
            p.setFont(font(F_MONO, 12, True))       # '↻' chi co trong IBM Plex Mono
            p.setPen(QColor(AMBER))
            p.drawText(QRect(ir.right() + 4, ir.top() - 2, 24, 16), Qt.AlignLeft, "↻" if n.cycle else "%d" % n.n_rec)
        p.setPen(QColor("#e9dcb8") if k != "virtual" else QColor("#b4a98c"))
        p.setFont(font(F_BODY, 12, k in ("final", "inter")))
        tr = QRect(r.left() - 2, ir.bottom() + 6, NODE_W + 4, NODE_H - ICON - 9)
        name = db.name(n.id) if db else n.id
        fm = p.fontMetrics()
        el = fm.elidedText(name, Qt.ElideRight, int(tr.width() * 2 - 12))
        p.drawText(tr, Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap, el)

    def paintEvent(self, ev):
        p = QPainter(self)
        g = QLinearGradient(0, 0, 0, max(1, self.height()))
        g.setColorAt(0, QColor("#1f170c"))
        g.setColorAt(1, QColor("#0e0b07"))
        p.fillRect(self.rect(), g)
        if self.root is None:
            p.setPen(QColor(MUTED))
            p.setFont(font(F_BODY, 15))
            p.drawText(self.rect(), Qt.AlignCenter, "Chọn một item ở danh sách bên trái")
            return
        p.translate(self.offx, 0)
        p.scale(self.zoom, self.zoom)
        self.paint_tree(p, offx=0)

    def mousePressEvent(self, ev):
        n = self.node_at(ev.position().toPoint())
        if ev.button() == Qt.RightButton:
            if n is not None:
                self.selected_path = n.path
                self.update()
                self.node_menu.emit(n.path, ev.globalPosition().toPoint())
            return
        if ev.button() != Qt.LeftButton:
            return
        # v4.11: chua bam ngay -- tha chuot ma chua keo qua nguong moi tinh la bam (bam node / bam cho trong)
        sa = self._scroll_area()
        hv = (sa.horizontalScrollBar().value(), sa.verticalScrollBar().value()) if sa else (0, 0)
        self._press = (ev.globalPosition().toPoint(), hv[0], hv[1], n)
        self.panning = False
        self.view_gen += 1

    def mouseReleaseEvent(self, ev):
        if ev.button() != Qt.LeftButton or self._press is None:
            return
        _g, _h, _v, n = self._press
        was_pan = self.panning
        self._press = None
        self.panning = False
        n2 = self.node_at(ev.position().toPoint())
        self.setCursor(Qt.PointingHandCursor if n2 else Qt.OpenHandCursor)
        if was_pan:
            return
        if n is None:
            self.node_clicked.emit("", QRect())
        else:
            self.click_node(n)

    def click_node(self, n):
        self.selected_path = n.path
        self.update()
        self.node_clicked.emit(n.id, self.icon_rect(n))

    def mouseDoubleClickEvent(self, ev):
        if ev.button() != Qt.LeftButton:
            return
        n = self.node_at(ev.position().toPoint())
        if n is None:
            self._press = None
            self.fit_view()                         # nhay dup cho trong: vua khung
        elif n.children:
            self.toggle(n.path)

    def toggle(self, path):
        if path in self.collapsed:
            self.collapsed.discard(path)
        else:
            self.collapsed.add(path)
        self._relayout()

    def expand_all(self):
        self.collapsed = set()
        self._relayout()

    def collapse_all(self, depth=1):
        if self.root is None:
            return
        self.collapsed = {n.path for n in self.root.walk(False) if n.depth >= depth and n.children}
        self._relayout()

    def mouseMoveEvent(self, ev):
        if self._press is not None and ev.buttons() & Qt.LeftButton:
            g0, h0, v0, _n = self._press
            d = ev.globalPosition().toPoint() - g0
            if not self.panning and d.manhattanLength() > DRAG_THRESHOLD:
                self.panning = True
                self.setCursor(Qt.ClosedHandCursor)
                if self.hover is not None:
                    self.hover = None
                    self.update()
            if self.panning:
                sa = self._scroll_area()
                if sa is not None:
                    sa.horizontalScrollBar().setValue(h0 - d.x())
                    sa.verticalScrollBar().setValue(v0 - d.y())
                return
        n = self.node_at(ev.position().toPoint())
        h = n.path if n else None
        if h != self.hover:
            self.hover = h
            self.setCursor(Qt.PointingHandCursor if n else Qt.OpenHandCursor)
            self.update()

    def render_png(self, path, title="", subtitle=""):
        """xuat toan bo cay (ke ca phan khong nhin thay) ra PNG, nen toi + tieu de."""
        if self.root is None:
            return None
        head = 64
        w = max(self.tree_w, 520)
        h = self.tree_h + head + 30
        img = QImage(w, h, QImage.Format_ARGB32)
        img.fill(QColor("#0e0b07"))
        p = QPainter(img)
        g = QLinearGradient(0, 0, 0, h)
        g.setColorAt(0, QColor("#2a1f10"))
        g.setColorAt(0.25, QColor("#16110b"))
        g.setColorAt(1, QColor("#0c0a07"))
        p.fillRect(0, 0, w, h, g)
        p.setPen(QPen(QColor(GOLD_DK), 2))
        p.drawRect(1, 1, w - 3, h - 3)
        p.setPen(QColor(GOLD))
        p.setFont(font(title_family(title), 22, True))
        p.drawText(QRect(18, 10, w - 36, 30), Qt.AlignLeft | Qt.AlignVCenter, title)
        p.setPen(QColor("#a8946a"))
        p.setFont(font(F_BODY, 13))
        p.drawText(QRect(18, 38, w - 36, 20), Qt.AlignLeft | Qt.AlignVCenter, subtitle)
        p.translate(0, head)
        self.paint_tree(p, offx=(w - self.tree_w) // 2)
        p.resetTransform()
        p.setPen(QColor("#6b5a3a"))
        p.setFont(font(F_BODY, 11))
        p.drawText(QRect(18, h - 24, w - 36, 18), Qt.AlignRight | Qt.AlignVCenter, "WC3 RPG Map Analyzer · Ghép đồ")
        p.end()
        img.save(path)
        return path


# ================================================================================================ bang noi
class InfoPopup(QFrame):
    navigate = Signal(str)
    edit = Signal(str)
    set_root = Signal(str)
    open_item = Signal(str)
    hidden = Signal()

    def hideEvent(self, ev):
        super().hideEvent(ev)
        self.hidden.emit()

    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName("crPop")
        self.setFixedWidth(320)
        self.iid = None
        v = QVBoxLayout(self)
        v.setContentsMargins(12, 10, 10, 10)
        v.setSpacing(6)
        top = QHBoxLayout()
        top.setSpacing(10)
        self.ic = QLabel()
        self.ic.setFixedSize(46, 46)
        self.ic.setStyleSheet("border:2px solid %s; background:#000;" % GOLD2)
        top.addWidget(self.ic, 0, Qt.AlignTop)
        tv = QVBoxLayout()
        tv.setSpacing(0)
        self.name = lbl("", "crPopName", wrap=True)
        self.sub = lbl("", "crPopSub", wrap=True)
        tv.addWidget(self.name)
        tv.addWidget(self.sub)
        top.addLayout(tv, 1)
        x = QToolButton()
        x.setObjectName("crClose")
        x.setText("✕")
        x.clicked.connect(self.hide)
        top.addWidget(x, 0, Qt.AlignTop)
        v.addLayout(top)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.body = QWidget()
        self.body.setObjectName("scrollBody")
        self.bl = QVBoxLayout(self.body)
        self.bl.setContentsMargins(0, 0, 4, 0)
        self.bl.setSpacing(4)
        self.scroll.setWidget(self.body)
        v.addWidget(self.scroll, 1)
        bt = QHBoxLayout()
        bt.setSpacing(6)
        self.b_item = QPushButton("Trang Item")
        self.b_edit = QPushButton("✎ Sửa")
        self.b_root = QPushButton("Đặt làm gốc")
        for b in (self.b_item, self.b_edit, self.b_root):
            b.setObjectName("small")
            bt.addWidget(b)
        bt.addStretch(1)
        self.b_item.clicked.connect(lambda: self.open_item.emit(self.iid))
        self.b_edit.clicked.connect(lambda: self.edit.emit(self.iid))
        self.b_root.clicked.connect(lambda: self.set_root.emit(self.iid))
        v.addLayout(bt)
        self.hide()

    def _clear(self):
        while self.bl.count():
            it = self.bl.takeAt(0)
            w = it.widget()
            if w is not None:
                w.hide()                 # v4.13: an ngay (deleteLater cham) -> khong ve chong noi dung cu / moi
                w.deleteLater()
            elif it.layout() is not None:
                lay = it.layout()
                while lay.count():
                    x = lay.takeAt(0)
                    if x.widget():
                        x.widget().hide()
                        x.widget().deleteLater()

    def _sec(self, text):
        self.bl.addSpacing(4)
        self.bl.addWidget(lbl("◆ " + text, "crSec"))

    def _row_item(self, db, iid, right, link=True):
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(6)
        ic = QLabel()
        ic.setPixmap(item_pixmap(db, iid, 22))
        ic.setFixedSize(24, 24)
        h.addWidget(ic)
        if link:
            b = QPushButton(db.name(iid))
            b.setObjectName("crLink")
            b.setCursor(Qt.PointingHandCursor)
            b.setToolTip("Mở cây của %s" % db.name(iid))
            b.clicked.connect(lambda _=False, i=iid: self.navigate.emit(i))
            b.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            h.addWidget(b, 1)
        else:
            t = lbl(db.name(iid), "crSrcTxt")
            t.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            h.addWidget(t, 1)
        q = lbl(right, "crQty")
        q.setMinimumWidth(52)
        q.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        h.addWidget(q)
        self.bl.addWidget(w)
        return w

    def show_item(self, db, iid, choice=None):
        self.iid = iid
        self._clear()
        self.ic.setPixmap(item_pixmap(db, iid, 42))
        nm = db.name(iid)
        self.name.setText(nm)
        self.name.setFont(font(title_family(nm), 19, True))
        it = db.items.get(iid) or {}
        rs = db.recipes_for(iid)
        role = "Thành phẩm" if iid in set(db.finals()) else ("Trung gian" if rs else "Nguyên liệu gốc")
        sub = [iid if not iid.startswith("~") else "chưa có ID (tên trong mô tả)", role]
        if rs:
            r = rs[0]
            sub.append("%s · %s" % (C.ORIGIN_LABEL.get(r.get("origin"), r.get("origin")),
                                    {"high": "tin cậy cao", "medium": "cần xác nhận", "low": "thấp"}.get(r.get("conf"), "")))
            if r.get("ai_confirmed"):
                sub.append("✓ AI xác nhận")
            w = r.get("where") or {}
            if w.get("function"):
                sub.append("%s%s" % (w["function"], (" (L%s)" % w["line"]) if w.get("line") else ""))
        self.sub.setText(" · ".join(sub))
        # nguon
        self._sec("Nguồn")
        srcs = db.item_sources(iid)
        if not srcs:
            self.bl.addWidget(lbl("Nguồn chưa xác định (không thấy shop / rơi / trigger)", "crWarn", wrap=True))
        for s in srcs[:8]:
            row = QWidget()
            h = QHBoxLayout(row)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(6)
            tg = lbl(C.SRC_LABEL.get(s["kind"], s["kind"].upper()), "crSrcTag")
            tg.setProperty("kind", s["kind"])
            h.addWidget(tg, 0, Qt.AlignTop)
            t = lbl(s["text"], "crSrcTxt", wrap=True)
            t.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            h.addWidget(t, 1)
            self.bl.addWidget(row)
        if len(srcs) > 8:
            self.bl.addWidget(lbl("… và %d nguồn khác" % (len(srcs) - 8), "crPopSub"))
        # tong nguyen lieu goc
        if rs:
            tot, scrolls = db.base_materials(iid, choice)
            self._sec("Tổng nguyên liệu gốc")
            for bid, q in tot[:14]:
                self._row_item(db, bid, "×%d" % q)
            if len(tot) > 14:
                self.bl.addWidget(lbl("… và %d loại khác" % (len(tot) - 14), "crPopSub"))
            if scrolls:
                self.bl.addWidget(lbl("+ %d cuộn công thức / bản vẽ" % sum(q for _, q in scrolls), "crPopSub"))
            r = rs[0]
            req = r.get("requirements") or {}
            nice = _req_text(req)
            if r.get("cat") in ("shop", "combine") and r.get("mechanism"):
                self.bl.addWidget(lbl("Cách làm: " + html.escape(r["mechanism"]), "crPopSub", wrap=True))
            if nice:
                self.bl.addWidget(lbl("Điều kiện: " + html.escape(nice), "crPopSub", wrap=True))
            if "Thất bại vẫn mất" in (r.get("note") or ""):      # v4.8: ren co ti le
                self.bl.addWidget(lbl(html.escape(r["note"].strip()), "crWarn", wrap=True))
            if len(rs) > 1:
                self.bl.addWidget(lbl("Có %d công thức cho item này (đang xem công thức đầu)" % len(rs), "crWarn", wrap=True))
        # dung de che
        used = []
        for r in db.used_in.get(iid, []):
            if r["result"] not in used:
                used.append(r["result"])
        self._sec("Dùng để chế")
        if not used:
            self.bl.addWidget(lbl("Không dùng trong công thức nào", "crPopSub"))
        for u in used[:12]:
            r = next(x for x in db.used_in[iid] if x["result"] == u)
            ing = next((i for i in r["ingredients"] if i["id"] == iid), {})
            tag = "xúc tác" if ing.get("role") == C.ROLE_CAT else ("×%d" % ing.get("qty", 1))
            self._row_item(db, u, tag)
        if len(used) > 12:
            self.bl.addWidget(lbl("… và %d item khác" % (len(used) - 12), "crPopSub"))
        self.bl.addStretch(1)
        self.b_item.setEnabled(len(iid) == 4 and not iid.startswith(("~", "?")))
        self.b_edit.setText("✎ Sửa" if rs else "+ Công thức")

    def ideal_height(self):
        """chieu cao noi dung thuc (chi de tham khao / kiem thu). v4.13: KHONG dung de dat chieu cao bang noi nua —
        sizeHint cua body ngay sau _clear()/show_item() con cu (widget cu cho deleteLater, layout chua activate,
        nhan wrap co SizePolicy.Ignored khong bao heightForWidth) -> tra ve ~128px -> bang noi bi bop con 260px."""
        self.bl.activate()
        w = max(1, self.scroll.viewport().width())
        bh = self.bl.totalHeightForWidth(w) if self.bl.hasHeightForWidth() else self.bl.totalSizeHint().height()
        m = self.layout().contentsMargins()
        return bh + 46 + 40 + m.top() + m.bottom() + 2 * self.layout().spacing()


# ================================================================================================ tab
class CraftTab(QWidget):
    def __init__(self, main=None):
        super().__init__()
        self.main = main
        self.db = None
        self.res = None
        self.map_path = None
        self.output_dir = None
        self.cur = None
        self.choice = {}
        self.ai_last = None
        self.setStyleSheet(QSS_CRAFT)
        h = QHBoxLayout(self)
        h.setContentsMargins(14, 10, 14, 6)
        h.setSpacing(10)
        # ---- trai
        left = QFrame()
        left.setObjectName("crLeft")
        left.setFixedWidth(236)
        lv = QVBoxLayout(left)
        lv.setContentsMargins(8, 8, 8, 6)
        lv.setSpacing(6)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Tìm item…")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(lambda _t: self.fill_list())
        lv.addWidget(self.search)
        fw = QWidget()
        fg = QGridLayout(fw)
        fg.setContentsMargins(0, 0, 0, 0)
        fg.setHorizontalSpacing(4)
        fg.setVerticalSpacing(4)
        self.filt = QButtonGroup(self)
        self.filt_btns = {}
        for k, (key, text) in enumerate((("final", "Thành phẩm"), ("inter", "Trung gian"), ("unsure", "Cần xác nhận"),
                                          ("all", "Tất cả"))):
            b = QPushButton(text)
            b.setObjectName("crFilt")
            b.setCheckable(True)
            self.filt.addButton(b)
            self.filt_btns[key] = b
            b.clicked.connect(lambda _=False: self.fill_list())
            fg.addWidget(b, k // 2, k % 2)
        self.filt_btns["final"].setChecked(True)
        lv.addWidget(fw)
        self.list = QListWidget()
        self.list.setObjectName("crList")
        self.list.setIconSize(QSize(28, 28))
        self.list.setUniformItemSizes(True)
        self.list.setTextElideMode(Qt.ElideRight)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.currentItemChanged.connect(self._list_changed)
        lv.addWidget(self.list, 1)
        self.list_info = lbl("", "crHint")
        lv.addWidget(self.list_info)
        h.addWidget(left)
        # ---- phai
        right = QVBoxLayout()
        right.setSpacing(6)
        bar = QFrame()
        bar.setObjectName("crBar")
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(10, 4, 8, 4)
        bl.setSpacing(8)
        self.title = lbl("◆ Ghép đồ", "crTitle")
        self.title.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.title.setMinimumWidth(120)
        bl.addWidget(self.title, 1)
        self.badge = lbl("", "crBadge")
        self.badge.hide()
        bl.addWidget(self.badge)
        self.legend = lbl("", "crLegend", rich=True)
        self.legend.setText(" ".join("<span style='color:%s'>■</span> %s" % (c, t) for c, t in
                                     ((GOLD, "Thành phẩm"), (BLUE, "Trung gian"), (AMBER, "Nguyên liệu"),
                                      (RED, "Cuộn công thức"), (GREEN, "Xúc tác"))))
        self.b_exp = QPushButton("▾ Mở hết")
        self.b_col = QPushButton("▸ Thu gọn")
        self.b_ai = QPushButton("✦ Quét AI…")
        self.b_add = QPushButton("+ Công thức")
        self.b_png = QPushButton("⬇ Xuất PNG")
        # v7.0: xuat cong thuc ra CustomMapData\wc3mm_craft.pld -> xem trong game bang phim F8 (So Tay Ghep Do)
        self.b_pld = QPushButton("Xuất vào game (F8)")
        self.b_pld.setToolTip("Xuất công thức ghép đồ ra Documents\\Warcraft III\\CustomMapData\\wc3mm_craft.pld "
                             "để xem bằng phím F8 trong Warcraft III 1.31.1")
        for b in (self.b_exp, self.b_col, self.b_ai, self.b_add, self.b_png, self.b_pld):
            b.setObjectName("small")
            bl.addWidget(b)
        self.b_pld.clicked.connect(lambda: self.export_pld())
        self.b_exp.clicked.connect(lambda: (self.canvas.expand_all(), self.popup.hide()))
        self.b_col.clicked.connect(lambda: (self.canvas.collapse_all(1), self.popup.hide()))
        self.b_ai.clicked.connect(self.open_ai)
        self.b_add.clicked.connect(lambda: self.open_edit(None, new=True))
        self.b_png.clicked.connect(lambda: self.export_png())
        right.addWidget(bar)
        box = QFrame()
        box.setObjectName("crCanvasBox")
        bxl = QHBoxLayout(box)
        bxl.setContentsMargins(1, 1, 1, 1)
        bxl.setSpacing(0)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(False)
        self.scroll.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        self.canvas = TreeCanvas()
        self.scroll.setWidget(self.canvas)
        self.scroll.viewport().setStyleSheet("background:#0e0b07;")
        self.canvas.node_clicked.connect(self._node_clicked)
        self.canvas.node_menu.connect(self._node_menu)
        self.canvas.zoom_changed.connect(self._zoom_changed)
        # v4.11: thanh zoom noi o goc duoi-trai vung cay
        self.zoom_bar = QFrame(self.scroll)
        self.zoom_bar.setObjectName("crZoomBar")
        zl = QHBoxLayout(self.zoom_bar)
        zl.setContentsMargins(5, 3, 5, 3)
        zl.setSpacing(4)
        self.b_zout = QPushButton("−")
        self.zoom_lbl = QLabel("100%")
        self.zoom_lbl.setObjectName("crZoomLbl")
        self.zoom_lbl.setAlignment(Qt.AlignCenter)
        self.b_zin = QPushButton("+")
        self.b_zfit = QPushButton("Vừa khung")
        self.b_z100 = QPushButton("100%")
        for w, tip in ((self.b_zout, "Thu nhỏ (Ctrl −)"), (self.zoom_lbl, "Lăn chuột: phóng to / thu nhỏ quanh con trỏ · kéo chuột: di chuyển"),
                       (self.b_zin, "Phóng to (Ctrl +)"), (self.b_zfit, "Cả cây vừa khung (Ctrl 9 · nháy đúp chỗ trống)"),
                       (self.b_z100, "Về 100% (Ctrl 0)")):
            w.setToolTip(tip)
            if isinstance(w, QPushButton):
                w.setFocusPolicy(Qt.NoFocus)
                w.setCursor(Qt.PointingHandCursor)
            zl.addWidget(w)
        self.b_zout.clicked.connect(lambda: self.canvas.zoom_by(1 / ZOOM_STEP))
        self.b_zin.clicked.connect(lambda: self.canvas.zoom_by(ZOOM_STEP))
        self.b_zfit.clicked.connect(lambda: self.canvas.fit_view())
        self.b_z100.clicked.connect(lambda: self.canvas.zoom_100())
        self.zoom_bar.adjustSize()
        self.zoom_bar.hide()
        self.scroll.installEventFilter(self)
        # v4.13: timer la con cua tab (tu huy cung tab, gop nhieu yeu cau, huy duoc) thay cho QTimer.singleShot tu do
        self._relayout_timer = QTimer(self)
        self._relayout_timer.setSingleShot(True)
        self._relayout_timer.setInterval(0)
        self._relayout_timer.timeout.connect(self._deferred_place)
        self._root_timer = QTimer(self)
        self._root_timer.setSingleShot(True)
        self._root_timer.timeout.connect(self._root_tick)
        self._root_gen = None
        self._root_left = []
        self._placing = False
        for keys, fn in ((("Ctrl++", "Ctrl+="), lambda: self.canvas.zoom_by(ZOOM_STEP)),
                         (("Ctrl+-",), lambda: self.canvas.zoom_by(1 / ZOOM_STEP)),
                         (("Ctrl+0",), lambda: self.canvas.zoom_100()), (("Ctrl+9",), lambda: self.canvas.fit_view())):
            for k in keys:
                sc = QShortcut(QKeySequence(k), self)
                sc.setContext(Qt.WidgetWithChildrenShortcut)
                sc.activated.connect(fn)
        self.scroll.horizontalScrollBar().valueChanged.connect(lambda _v: self._place_popup())
        self.scroll.verticalScrollBar().valueChanged.connect(lambda _v: self._place_popup())
        for sb in (self.scroll.horizontalScrollBar(), self.scroll.verticalScrollBar()):
            sb.actionTriggered.connect(self._user_view_change)     # keo / bam thanh cuon (khong tinh setValue trong code)
        bxl.addWidget(self.scroll, 1)
        # v4.7: cay qua rong (vd KVCT) -> bang noi "neo" vao cot rieng ben phai, ngoai vung cay (khong che node nao)
        self.dock = QWidget()
        self.dock.setFixedWidth(332)
        self.dock.setStyleSheet("background:#0b0906; border-left:1px solid %s;" % LINE)
        self.dock.hide()
        bxl.addWidget(self.dock)
        self._docked = False
        right.addWidget(box, 1)
        self.hint = lbl("Bấm biểu tượng item: nguồn · nguyên liệu gốc · dùng để chế. Nháy đúp: mở/thu nhánh. "
                        "Chuột phải: sửa. Kéo: di chuyển · lăn: zoom.", "crHint")
        self.hint.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        hr = QHBoxLayout()
        hr.addWidget(self.hint, 1)
        hr.addWidget(self.legend)
        right.addLayout(hr)
        st = QHBoxLayout()
        self.status = lbl("Chưa có map", "crStatus")
        self.status.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.status_r = lbl("", "crStatus")
        st.addWidget(self.status, 1)
        st.addWidget(self.status_r)
        right.addLayout(st)
        h.addLayout(right, 1)
        self.popup = InfoPopup(self)
        self.popup.navigate.connect(self.select_item)
        self.popup.set_root.connect(self.select_item)
        self.popup.edit.connect(lambda i: self.open_edit(i))
        self.popup.open_item.connect(self._open_item_tab)
        self.popup.hidden.connect(self._undock)
        self._pop_rect = None
        self._set_enabled(False)

    def _set_enabled(self, on):
        for b in (self.b_exp, self.b_col, self.b_ai, self.b_add, self.b_png, self.b_pld):
            b.setEnabled(on)
        self.zoom_bar.setVisible(bool(on))
        self._place_zoom_bar()

    def eventFilter(self, obj, ev):
        if obj is self.scroll and ev.type() in (ev.Type.Resize, ev.Type.Show, ev.Type.LayoutRequest):
            self._relayout_timer.start()          # thanh zoom + bang noi (vung cay doi co -> bang cao lai)
        return super().eventFilter(obj, ev)

    def _deferred_place(self):
        self._place_zoom_bar()
        self._place_popup()

    def _user_view_change(self, *_a):
        self.canvas.view_gen += 1

    def _root_tick(self):
        """cuon-ve-goc tre sau khi doi item; bo neu nguoi dung da zoom / keo / cuon tu luc doi item"""
        if self._root_gen != self.canvas.view_gen:
            self._root_left = []
            return
        self._scroll_to_root()
        if self._root_left:
            self._root_timer.start(self._root_left.pop(0))

    def closeEvent(self, ev):
        self._relayout_timer.stop()
        self._root_timer.stop()
        super().closeEvent(ev)

    def _place_zoom_bar(self):
        """goc duoi-trai viewport (tranh thanh cuon; bang noi uu tien ben phai)"""
        vp = self.scroll.viewport()
        self.zoom_bar.adjustSize()
        g = vp.geometry()
        self.zoom_bar.move(g.left() + 8, g.bottom() - self.zoom_bar.height() - 7)
        self.zoom_bar.raise_()

    def _zoom_changed(self, z):
        self.zoom_lbl.setText("%d%%" % int(round(z * 100)))
        self.b_zout.setEnabled(z > ZOOM_MIN + 1e-6)
        self.b_zin.setEnabled(z < ZOOM_MAX - 1e-6)
        # bang noi dang mo: cap nhat o node da bam theo ti le moi
        if self.popup.isVisible() and self.canvas.selected_path:
            n = self.canvas.find_path(self.canvas.selected_path)
            if n is not None:
                self._pop_rect = self.canvas.icon_rect(n)
                self._place_popup()

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        if self.canvas.root is not None:
            self.canvas._fit()
        self._relayout_timer.start()

    # ---------- du lieu
    def set_map(self, map_path, res, log=None):
        self.map_path = map_path
        self.res = res
        self.output_dir = getattr(res, "output_dir", None)
        if not self.output_dir or not os.path.isdir(self.output_dir):
            try:
                import wc3_extract as ex
                stem = os.path.splitext(os.path.basename(map_path or "map"))[0]
                self.output_dir = os.path.join(ex.default_output_root(), stem + "_data")
            except Exception:  # noqa: BLE001
                self.output_dir = None
        self.db = C.build(res, self.output_dir, log=log)
        self.choice = {}
        self.cur = None
        self.popup.hide()
        self._set_enabled(True)
        self.refresh()
        return self.db

    def refresh(self, keep=True):
        cur = self.cur if keep else None
        self.fill_list()
        if cur and (cur in self.db.by_result or cur in self.db.items):
            self.select_item(cur)
        elif self.list.count():
            self.list.setCurrentRow(0)
        else:
            self.canvas.set_tree(self.db, None)
        self._update_status()

    def _update_status(self):
        db = self.db
        if db is None:
            return
        c = db.counts()
        auto = [r for r in db.recipes if r.get("origin") in ("backend", "tooltip")]
        hi = sum(1 for r in auto if r.get("conf") == "high")
        txt = "● %s: %d công thức · %d chắc chắn · %d cần xác nhận" % (
            "Tooltip" if db.mode == "tooltip" else "Backend", len(auto), hi, len(auto) - hi)
        if getattr(db, "lua_files", None):
            txt += "   ·   ⚠ Logic map viết bằng Lua (%d file) — backend không đọc được Lua, hãy dùng Quét AI" % len(db.lua_files)
        est = getattr(db, "_ai_req_est", None)
        if est is None:
            try:
                import wc3_craft_ai as _A
                rq = _A.build_requests(db, "all")
                est = (len(rq), sum(r["chars"] for r in rq))
            except Exception:  # noqa: BLE001
                est = (0, 0)
            db._ai_req_est = est
        if est[0]:
            txt += "   ·   Quét AI cả map ≈ %d request (%d k ký tự)" % (est[0], est[1] // 1000)
        nrule = sum(1 for r in auto if r.get("cat") == "rule")
        if nrule:
            txt += "   ·   %d quy tắc động" % nrule
        if self.ai_last:
            txt += "   ·   AI: %d trùng · %d khác · %d bổ sung · %d bị loại" % tuple(
                self.ai_last.get(k, 0) for k in ("CONFIRMED", "CONFLICT", "AI_ONLY", "REJECT"))
        else:
            nconf = sum(1 for r in db.recipes if r.get("ai_confirmed"))
            if c["ai"] or nconf:
                txt += "   ·   AI: %d xác nhận · %d công thức đã nhận" % (nconf, c["ai"])
                emb = getattr(db, "embedded_ai", None)
                if emb:
                    txt += " (kết quả AI nhúng sẵn%s%s)" % (
                        (" · " + emb["model"]) if emb.get("model") else "", (" · " + emb["scan_date"]) if emb.get("scan_date") else "")
            else:
                txt += "   ·   AI chưa quét"
        self.status.setText(txt)
        self.status.setProperty("ok", "true")
        repolish(self.status)
        self.status_r.setText("Chỉnh tay: %d công thức" % c["manual"])
        if self.main is not None and hasattr(self.main, "tabs"):
            i = self.main.tabs.indexOf(self)
            if i >= 0:
                self.main.tabs.setTabText(i, "⚒ Ghép đồ · %d" % c["total"])

    def _ids_for_filter(self):
        db = self.db
        key = next((k for k, b in self.filt_btns.items() if b.isChecked()), "final")
        if key == "final":
            ids = db.finals()
        elif key == "inter":
            ids = db.intermediates()
        elif key == "unsure":
            ids = db.uncertain()
        else:
            ids = list(dict.fromkeys(list(db.by_result) + list(db.used_in)))
        return ids

    def fill_list(self):
        if self.db is None:
            return
        db = self.db
        q = self.search.text().strip().lower()
        if q:
            ids = [i for i in dict.fromkeys(list(db.by_result) + list(db.used_in) + list(db.items))
                   if q in db.name(i).lower() or q in i.lower()]
        else:
            ids = self._ids_for_filter()
        ids = sorted(set(ids), key=lambda i: (db.name(i).lower(), i))
        self.list.blockSignals(True)
        self.list.clear()
        for i in ids[:3000]:
            it = QListWidgetItem(QIcon(item_pixmap(db, i, 28)), db.name(i))
            it.setData(Qt.UserRole, i)
            rs = db.recipes_for(i)
            tip = "%s · %s" % (db.name(i), i)
            if rs:
                tip += "\n%s" % recipe_text(db, rs[0])
                if rs[0].get("origin") == "manual":
                    it.setForeground(QColor("#d9c6ff"))
                elif rs[0].get("conf") != "high":
                    it.setForeground(QColor("#f0c27a"))
            it.setToolTip(tip)
            self.list.addItem(it)
            if i == self.cur:
                self.list.setCurrentItem(it)
        self.list.blockSignals(False)
        for k, b in self.filt_btns.items():
            n = len({"final": db.finals, "inter": db.intermediates, "unsure": db.uncertain}.get(k, lambda: list(
                dict.fromkeys(list(db.by_result) + list(db.used_in))))())
            b.setText("%s %d" % ({"final": "Thành phẩm", "inter": "Trung gian", "unsure": "Cần xác nhận",
                                  "all": "Tất cả"}[k], n))
        self.list_info.setText("%d item%s" % (len(ids), " (tìm trong mọi item)" if q else ""))

    def _list_changed(self, cur, _prev):
        if cur is not None:
            self.select_item(cur.data(Qt.UserRole), from_list=True)

    def select_item(self, iid, from_list=False):
        if self.db is None or not iid:
            return
        self.cur = iid
        self.popup.hide()
        db = self.db
        t = db.tree(iid, max_depth=24, choice=self.choice)
        self.canvas.set_tree(db, t)
        self._scroll_to_root()
        # sau khi bo cuc / kich thuoc xong (cay rong KVCT bi cuon lech): cuon lai luc 0 ms va 150 ms — nhung v4.13: huy
        # neu nguoi dung da zoom / keo truoc do (truoc day timer tu do 150 ms keo thanh cuon ve goc giua luc dang zoom)
        self._root_gen = self.canvas.view_gen
        self._root_left = [150]
        self._root_timer.start(0)
        nm = db.name(iid)
        self.title.setText("◆ " + nm)
        self.title.setFont(font(title_family(nm), 16, True))
        rs = db.recipes_for(iid)
        if rs:
            r = rs[0]
            o = r.get("origin")
            txt = "%s · %s" % (C.ORIGIN_LABEL.get(o, o), {"high": "tin cậy cao", "medium": "cần xác nhận",
                                                           "low": "độ tin thấp"}.get(r.get("conf"), ""))
            self.badge.setText((txt if o != "manual" else "Sửa tay") + ("  ✓ AI xác nhận" if r.get("ai_confirmed") else ""))
            self.badge.setProperty("kind", o if o in ("manual", "ai") else r.get("conf"))
            repolish(self.badge)
            self.badge.show()
        else:
            self.badge.setText("Không có công thức")
            self.badge.setProperty("kind", "low")
            repolish(self.badge)
            self.badge.show()
        if not from_list:
            for k in range(self.list.count()):
                if self.list.item(k).data(Qt.UserRole) == iid:
                    self.list.blockSignals(True)
                    self.list.setCurrentRow(k)
                    self.list.blockSignals(False)
                    break

    def _scroll_to_root(self):
        """mo cay: node goc nam trong tam nhin (cuon doc ve dau, cuon ngang de goc o giua neu cay rong)"""
        if self.canvas.root is None or self.cur is None or self.popup.isVisible():
            return
        r = self.canvas.node_rect(self.canvas.root)
        hsb = self.scroll.horizontalScrollBar()
        vw = self.scroll.viewport().width()
        hsb.setValue(max(0, min(hsb.maximum(), r.center().x() - vw // 2)))
        self.scroll.verticalScrollBar().setValue(0)

    # ---------- bang noi
    def _node_clicked(self, iid, rect):
        if not iid:
            self.popup.hide()
            return
        self.popup.show_item(self.db, iid, self.choice)
        self._pop_rect = rect
        self._undock()
        self.popup.show()
        self.popup.raise_()
        self._place_popup()
        if self.popup_covers_nodes():
            # thu cac vi tri cuon ngang: node da bam van nhin thay, bang noi che it node nhat (it cuon nhat)
            hsb = self.scroll.horizontalScrollBar()
            v0 = hsb.value()
            best = None
            for v in sorted(set(list(range(0, hsb.maximum() + 1, 30)) + [hsb.maximum(), v0]), key=lambda x: abs(x - v0)):
                hsb.setValue(v)          # (khong chan tin hieu: QScrollArea can valueChanged de dich widget)
                nr = QRect(self.canvas.mapTo(self, rect.topLeft()), rect.size())
                if not self._area().contains(nr):
                    continue
                self._place_popup()
                c = self.popup_covers_nodes()
                if best is None or c < best[0]:
                    best = (c, v)
                if c == 0:
                    break
            hsb.setValue(best[1] if best else v0)
            self._place_popup()
        if self.popup_covers_nodes():
            self._dock_popup(rect)

    def _dock_popup(self, rect):
        """khong co vi tri noi nao trong: thu hep vung cay, dat bang noi vao cot ben phai + cuon de node da bam hien ra"""
        self._docked = True
        self.dock.show()
        QApplication.processEvents()
        self.canvas._fit()
        self.scroll.ensureVisible(rect.center().x(), rect.center().y(), rect.width() // 2 + 20, rect.height() // 2 + 20)
        self._place_popup()

    def _undock(self):
        if self._docked:
            self._docked = False
            self.dock.hide()
            if self.canvas.root is not None:
                self.canvas._fit()

    def _area(self):
        vp = self.scroll.viewport()
        tl = vp.mapTo(self, QPoint(0, 0))
        return QRect(tl, vp.size())

    def _place_popup(self):
        """dat bang noi canh node da bam, chon vi tri che it node nhat (uu tien ben phai).
        Chi doi hinh hoc cua bang noi (con cua tab, nam ngoai viewport) — khong dung toi thanh cuon / zoom cua cay."""
        if self._placing or not self.popup.isVisible() or self._pop_rect is None or self.canvas.root is None:
            return
        self._placing = True
        try:
            self._place_popup_impl()
        finally:
            self._placing = False

    def _place_popup_impl(self):
        area = self._area().adjusted(6, 6, -6, -6)
        pw = self.popup.width()
        if self._docked:
            dr = QRect(self.dock.mapTo(self, QPoint(0, 0)), self.dock.size()).adjusted(6, 6, -6, -6)
            ph = dr.height()                     # v4.13: luon cao het cot, noi dung dai thi cuon trong bang
            self.popup.setFixedHeight(ph)
            self.popup.setGeometry(QRect(dr.left(), dr.top(), pw, ph))
            self.popup_overlap = 0
            self.popup.raise_()
            return
        # v4.13: chieu cao co dinh = het chieu cao vung cay (khong phu thuoc sizeHint noi dung -> khong con luc bi bop
        # nho); than bang la QScrollArea nen noi dung dai thi cuon, hang nut luon o day. Cot nao trung thanh zoom
        # (goc duoi-trai) thi bang dung tren thanh zoom de khong che no.
        ph = area.height()
        zr = None
        if self.zoom_bar.isVisible():
            zr = QRect(self.zoom_bar.mapTo(self, QPoint(0, 0)), self.zoom_bar.size()).adjusted(-4, -6, 4, 4)
        nr = QRect(self.canvas.mapTo(self, self._pop_rect.topLeft()), self._pop_rect.size())
        rects = []
        for n in self.canvas.visible_nodes():
            r = self.canvas.node_rect(n)
            r = QRect(self.canvas.mapTo(self, r.topLeft()), r.size())
            if r.intersects(area):
                rects.append(r)
        cands = [QPoint(nr.right() + 14, area.top()), QPoint(nr.left() - 14 - pw, area.top()),
                 QPoint(area.right() - pw, area.top()), QPoint(area.left(), area.top())]
        # quet them cac cot doc (tim khoang trong)
        for x in range(area.left(), area.right() - pw + 1, 40):
            cands.append(QPoint(x, area.top()))
        best, bscore = None, None
        for k, pt in enumerate(cands):
            x = min(max(pt.x(), area.left()), area.right() - pw)
            h_ = ph
            if zr is not None and x <= zr.right() and x + pw > zr.left():
                h_ = max(120, zr.top() - area.top())
            pr = QRect(x, area.top(), pw, h_)
            if pr.intersects(nr.adjusted(-6, -6, 6, 6)):
                score = 10 ** 9
            else:
                score = 0
                for r in rects:
                    ir = pr.intersected(r)
                    if not ir.isEmpty():
                        score += ir.width() * ir.height()
            score += k          # hoa: uu tien thu tu
            if bscore is None or score < bscore:
                best, bscore = pr, score
        self.popup.setFixedHeight(best.height())
        self.popup.setGeometry(best)
        self.popup_overlap = bscore
        self.popup.raise_()

    def popup_covers_nodes(self):
        """so node bi bang noi che (de kiem thu)"""
        if not self.popup.isVisible():
            return 0
        pr = self.popup.geometry()
        vp = self.scroll.viewport()
        vr = QRect(vp.mapTo(self, QPoint(0, 0)), vp.size()) & self._area()   # chi phan cay dang hien (ngoai cot neo)
        n = 0
        for nd in self.canvas.visible_nodes():
            r = self.canvas.node_rect(nd)
            r = QRect(self.canvas.mapTo(self, r.topLeft()), r.size()) & vr
            if not r.isEmpty() and pr.intersects(r):
                n += 1
        return n

    def _node_menu(self, path, gpos):
        n = self.canvas.find_path(path)
        if n is None:
            return
        m = QMenu(self)
        a_info = m.addAction("Xem thông tin")
        a_edit = m.addAction("✎ Sửa công thức…" if self.db.recipes_for(n.id) else "+ Thêm công thức…")
        a_root = m.addAction("Đặt làm gốc")
        a_tog = m.addAction("Mở / thu nhánh") if n.children else None
        alt = None
        rs = self.db.recipes_for(n.id)
        if len(rs) > 1:
            alt = m.addMenu("Chọn công thức khác")
            for r in rs:
                a = alt.addAction(recipe_text(self.db, r)[:80])
                a.setData(r["key"])
        act = m.exec(gpos)
        if act is None:
            return
        if act == a_info:
            self.canvas.click_node(n)
        elif act == a_edit:
            self.open_edit(n.id)
        elif act == a_root:
            self.select_item(n.id)
        elif a_tog is not None and act == a_tog:
            self.canvas.toggle(path)
        elif act.data():
            self.choice[n.id] = act.data()
            self.select_item(self.cur)

    def _open_item_tab(self, iid):
        if self.main is not None and hasattr(self.main, "goto_object"):
            self.main.goto_object("w3t", iid)

    # ---------- xuat PNG
    def export_png(self, path=None):
        if self.db is None or self.cur is None:
            return None
        nm = self.db.name(self.cur)
        if path is None:
            safe = "".join(ch if ch.isalnum() or ch in " -_" else "_" for ch in nm).strip() or "tree"
            d = self.output_dir or os.path.expanduser("~")
            path, _ = QFileDialog.getSaveFileName(self, "Xuất cây ghép đồ (PNG)", os.path.join(d, "ghep_do_%s.png" % safe),
                                                  "Ảnh PNG (*.png)")
            if not path:
                return None
            if not path.lower().endswith(".png"):
                path += ".png"
        tot, scrolls = self.db.base_materials(self.cur, self.choice)
        sub = "%s · %d nguyên liệu gốc (%d món)%s" % (
            os.path.basename(self.map_path or ""), len(tot), sum(q for _, q in tot),
            (" · %d cuộn công thức" % sum(q for _, q in scrolls)) if scrolls else "")
        out = self.canvas.render_png(path, nm, sub)
        if out and self.main is not None and hasattr(self.main, "log"):
            self.main.log("[Ghép đồ] Đã xuất PNG: %s" % out)
        return out

    # ---------- v7.0: xuat .pld cho So Tay Ghep Do trong game (F8)
    PLD_GAME_DIR = r"D:\Games\Warcraft-3-131\CustomMapData"

    @staticmethod
    def _pld_settings():
        from PySide6.QtCore import QSettings
        return QSettings("WC3RPGAnalyzer", "CraftTab")

    @staticmethod
    def documents_dirs():
        r"""v7.1: cac thu muc Documents co the co (thu muc that cua Windows, ke ca khi OneDrive chuyen huong)."""
        docs = []
        try:
            from PySide6.QtCore import QStandardPaths
            d = QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation)
            if d:
                docs.append(os.path.normpath(d))
        except Exception:  # noqa: BLE001
            pass
        if os.name == "nt" or sys.platform.startswith("win"):
            home = os.environ.get("USERPROFILE") or os.path.expanduser("~")
            docs.append(os.path.join(home, "OneDrive", "Documents"))
            docs.append(os.path.join(home, "Documents"))
        else:
            docs.append(os.path.join(os.path.expanduser("~"), "Documents"))
        out, seen = [], set()
        for d in docs:
            k = os.path.normcase(os.path.abspath(d))
            if k not in seen:
                seen.add(k)
                out.append(d)
        return out

    @classmethod
    def documents_craft_dir(cls):
        r"""v7.1: <Documents>\Warcraft III\CustomMapData - WC3 1.31.1 doc Preloader("wc3mm_craft.pld") tu day.
        Uu tien Documents nao da co thu muc "Warcraft III" (tao CustomMapData neu chua co)."""
        docs = cls.documents_dirs()
        for d in docs:
            w3 = os.path.join(d, "Warcraft III")
            if os.path.isdir(w3):
                cmd = os.path.join(w3, "CustomMapData")
                if not os.path.isdir(cmd):
                    try:
                        os.makedirs(cmd, exist_ok=True)
                    except OSError:
                        pass
                return cmd
        for d in docs:
            if os.path.isdir(d):
                return os.path.join(d, "Warcraft III", "CustomMapData")
        return os.path.join(docs[0], "Warcraft III", "CustomMapData") if docs else None

    def default_pld_path(self):
        r"""duong dan goi y (v7.1): lan luu truoc -> <Documents>\Warcraft III\CustomMapData
        -> D:\Games\Warcraft-3-131\CustomMapData -> thu muc output -> home."""
        last = ""
        try:
            last = str(self._pld_settings().value("pld_last_path", "") or "")
        except Exception:  # noqa: BLE001
            last = ""
        if last and os.path.isdir(os.path.dirname(last)):
            return last
        try:
            dd = self.documents_craft_dir()
        except Exception:  # noqa: BLE001
            dd = None
        # Documents ton tai (hoac da co Warcraft III\CustomMapData) -> goi y duong dan do
        if dd and (os.path.isdir(dd) or os.path.isdir(os.path.dirname(os.path.dirname(dd)))):
            return os.path.join(dd, PLD.DEFAULT_NAME)
        for d in (self.PLD_GAME_DIR, self.output_dir, os.path.expanduser("~")):
            if d and os.path.isdir(d):
                return os.path.join(d, PLD.DEFAULT_NAME)
        if dd:
            return os.path.join(dd, PLD.DEFAULT_NAME)
        return PLD.DEFAULT_NAME

    def export_pld(self, path=None, quiet=False):
        """Xuat toan bo cong thuc (gom ca sua tay / AI da nhan) ra file .pld cho phim F8 trong game."""
        if self.db is None or not self.db.recipes:
            if not quiet:
                QMessageBox.information(self, "Xuất vào game (F8)", "Chưa có công thức ghép đồ nào để xuất.")
            return None
        if path is None:
            path, _ = QFileDialog.getSaveFileName(self, "Xuất công thức vào game (F8) - lưu vào Documents\\Warcraft III\\CustomMapData",
                                                  self.default_pld_path(), "Preloader Warcraft III (*.pld)")
            if not path:
                return None
            if not path.lower().endswith(".pld"):
                path += ".pld"
        stem = os.path.splitext(os.path.basename(self.map_path or self.db.map_name or ""))[0]
        try:
            st = PLD.export_craft_pld(self.db, path, map_name=stem)
        except Exception as e:  # noqa: BLE001
            if not quiet:
                QMessageBox.warning(self, "Xuất vào game (F8)", "Không xuất được file .pld:\n%s" % e)
            return None
        try:
            self._pld_settings().setValue("pld_last_path", st["out_path"])
        except Exception:  # noqa: BLE001
            pass
        if self.main is not None and hasattr(self.main, "log"):
            self.main.log("[Ghép đồ] Đã xuất %d công thức vào game (F8): %s" % (st["recipe_count"], st["out_path"]))
        if not quiet:
            warn = ""
            if os.path.basename(path).lower() != PLD.DEFAULT_NAME:
                warn = ("\n\n⚠ Game chỉ đọc đúng tên file %s - hãy đổi tên file hoặc lưu lại đúng tên." % PLD.DEFAULT_NAME)
            elif os.path.basename(os.path.dirname(st["out_path"])).lower() != "custommapdata":
                warn = ("\n\n⚠ File cần nằm trong thư mục Documents\\Warcraft III\\CustomMapData "
                        "(vd C:\\Users\\<tên>\\Documents\\Warcraft III\\CustomMapData hoặc "
                        "C:\\Users\\<tên>\\OneDrive\\Documents\\Warcraft III\\CustomMapData).")
            QMessageBox.information(
                self, "Xuất vào game (F8)",
                "Đã xuất %d công thức (%d item, %s KB) của map %s ra:\n%s\n\n"
                "Trong Warcraft III 1.31.1: vào map rồi bấm F8 (hoặc gõ -ghep) để mở Sổ Tay Ghép Đồ.\n"
                "Nếu đang trong trận: bấm nút \"Nạp lại\" trong cửa sổ F8 (hoặc gõ -ghep nap).%s"
                % (st["recipe_count"], st["item_count"], round(st["size_bytes"] / 1024.0, 1), st["map_name"],
                   st["out_path"], warn))
        return st

    # ---------- hop thoai
    def open_edit(self, iid, new=False, seed=None):
        if self.db is None:
            return None
        rec = None
        if not new and iid:
            rs = self.db.recipes_for(iid)
            if rs:
                rec = rs[0]
                if self.choice.get(iid):
                    rec = next((r for r in rs if r["key"] == self.choice[iid]), rec)
        dlg = RecipeEditDialog(self, self.db, rec=seed or rec, result_id=iid)
        self._dlg = dlg
        if _selftest():
            dlg.show()
            return dlg
        if dlg.exec() == QDialog.Accepted:
            self.refresh()
        return dlg

    def open_ai(self):
        if self.db is None:
            return None
        dlg = AiScanDialog(self, self.db)
        self._dlg = dlg
        if _selftest():
            dlg.show()
            return dlg
        dlg.exec()
        return dlg

    def after_save(self, result_id=None):
        self.db.save_manual()
        self.refresh()
        if result_id:
            self.select_item(result_id)


def _selftest():
    return "--selftest" in " ".join(sys.argv)


# ================================================================================================ sua cong thuc
class ItemCombo(QComboBox):
    """combo item co the go: hien 'Ten · ID'; go ten la -> item ao (chua co ID)."""

    def __init__(self, db, iid=None, parent=None):
        super().__init__(parent)
        self.db = db
        self.setEditable(True)
        self.setInsertPolicy(QComboBox.NoInsert)
        self.setMaxVisibleItems(16)
        self.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.setMinimumContentsLength(14)
        ids = [i for i, it in db.items.items() if it.get("kind") != "virtual"]
        ids.sort(key=lambda i: db.name(i).lower())
        self._ids = ids
        for i in ids:
            self.addItem(self._label(i), i)
        comp = QCompleter([self._label(i) for i in ids], self)
        comp.setCaseSensitivity(Qt.CaseInsensitive)
        comp.setFilterMode(Qt.MatchContains)
        self.setCompleter(comp)
        self.set_id(iid)

    def _label(self, i):
        return "%s · %s" % (self.db.name(i), i)

    def set_id(self, iid):
        if iid is None:
            self.setCurrentIndex(-1)
            self.setEditText("")
            return
        k = self.findData(iid)
        if k >= 0:
            self.setCurrentIndex(k)
        else:
            self.setCurrentIndex(-1)
            self.setEditText(self.db.name(iid))

    def item_id(self):
        t = self.currentText().strip()
        if not t:
            return None
        k = self.findText(t)
        if k >= 0:
            return self.itemData(k)
        if " · " in t:
            cand = t.rsplit(" · ", 1)[1].strip()
            if cand in self.db.items:
                return cand
        n = C.norm_name(t)
        hit = [i for i in self._ids if C.norm_name(self.db.name(i)) == n]
        if len(hit) == 1:
            return hit[0]
        return "~" + n


class IngRow(QWidget):
    removed = Signal(object)
    changed = Signal()

    def __init__(self, db, ing=None, origin="thêm tay"):
        super().__init__()
        self.db = db
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 1, 0, 1)
        h.setSpacing(6)
        self.ic = QLabel()
        self.ic.setFixedSize(28, 28)
        h.addWidget(self.ic)
        self.combo = ItemCombo(db, (ing or {}).get("id"))
        self.combo.currentTextChanged.connect(lambda _t: (self._icon(), self.changed.emit()))
        h.addWidget(self.combo, 1)
        self.qty = QSpinBox()
        self.qty.setRange(1, 99)
        self.qty.setValue(int((ing or {}).get("qty") or 1))
        self.qty.setFixedWidth(64)
        self.qty.setButtonSymbols(QSpinBox.PlusMinus)
        h.addWidget(self.qty)
        self.role = QComboBox()
        for k, t in C.ROLE_LABEL.items():
            self.role.addItem(t, k)
        self.role.setCurrentIndex(max(0, self.role.findData((ing or {}).get("role", C.ROLE_ING))))
        self.role.setFixedWidth(170)
        h.addWidget(self.role)
        self.src = lbl(origin, "crBadge")
        self.src.setProperty("kind", "manual" if origin == "thêm tay" else ("ai" if origin == "AI" else ""))
        self.src.setFixedWidth(74)
        self.src.setAlignment(Qt.AlignCenter)
        h.addWidget(self.src)
        x = QToolButton()
        x.setObjectName("crClose")
        x.setText("✕")
        x.setToolTip("Bỏ nguyên liệu này")
        x.clicked.connect(lambda: self.removed.emit(self))
        h.addWidget(x)
        self._icon()

    def _icon(self):
        iid = self.combo.item_id()
        self.ic.setPixmap(item_pixmap(self.db, iid, 26) if iid else item_pixmap(self.db, "?", 26))

    def value(self):
        iid = self.combo.item_id()
        if not iid:
            return None
        nm = self.db.name(iid) if not iid.startswith("~") else self.combo.currentText().strip()
        return dict(id=iid, name=nm, qty=self.qty.value(), role=self.role.currentData())


class MiniPreview(QWidget):
    def __init__(self, db):
        super().__init__()
        self.db = db
        self.res = None
        self.ings = []
        self.setMinimumHeight(118)

    def set_data(self, res, ings):
        self.res, self.ings = res, ings
        self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w = self.width()
        s = 34
        if self.res:
            x0 = w // 2 - s // 2
            p.drawPixmap(x0, 6, item_pixmap(self.db, self.res, s))
            p.setPen(QPen(QColor(GOLD), 2))
            p.drawRect(x0 - 2, 4, s + 4, s + 4)
        n = len(self.ings)
        if not n:
            return
        sp = min(48, (w - 20) // max(1, n))
        tot = sp * (n - 1)
        y = 76
        p.setPen(QPen(QColor(GOLD_DK), 1.5))
        p.drawLine(w // 2, 44, w // 2, 58)
        p.drawLine(w // 2 - tot // 2, 58, w // 2 + tot // 2, 58)
        for k, ing in enumerate(self.ings):
            cx = w // 2 - tot // 2 + k * sp
            p.setPen(QPen(QColor(GOLD_DK), 1.5))
            p.drawLine(cx, 58, cx, y - 4)
            sz = min(30, sp - 8)
            p.drawPixmap(cx - sz // 2, y, item_pixmap(self.db, ing["id"], sz))
            col = {C.ROLE_SCROLL: RED, C.ROLE_CAT: GREEN}.get(ing.get("role"), AMBER)
            pen = QPen(QColor(col), 2)
            if ing["id"].startswith("~"):
                pen.setStyle(Qt.DashLine)
            p.setPen(pen)
            p.drawRect(cx - sz // 2 - 2, y - 2, sz + 4, sz + 4)


class RecipeEditDialog(QDialog):
    MECH = ["combine", "shop", "table", "use", "upgrade", "dynamic", "other", "tooltip"]

    def __init__(self, tab, db, rec=None, result_id=None):
        super().__init__(tab)
        self.tab = tab
        self.db = db
        self.orig = rec
        self.setObjectName("crDlg")
        self.setStyleSheet(QSS_CRAFT)
        nm = db.name(rec["result"] if rec else result_id) if (rec or result_id) else "mới"
        self.setWindowTitle("Sửa công thức · %s" % nm if rec else "Thêm công thức")
        par = tab.window() if tab is not None else None
        W = min(1140, (par.width() - 40) if par else 1140)
        H = min(610, (par.height() - 40) if par else 610)
        self.resize(W, H)
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 12)
        root.setSpacing(8)
        head = lbl(("✎ Sửa công thức · " if rec else "+ Thêm công thức · ") + nm, "crTitle")
        head.setFont(font(title_family(nm), 17, True))
        root.addWidget(head)
        body = QHBoxLayout()
        body.setSpacing(14)
        left = QVBoxLayout()
        left.setSpacing(6)
        top = QHBoxLayout()
        top.setSpacing(10)
        self.res_ic = QLabel()
        self.res_ic.setFixedSize(46, 46)
        self.res_ic.setStyleSheet("border:2px solid %s; background:#000;" % GOLD2)
        top.addWidget(self.res_ic)
        g1 = QVBoxLayout()
        g1.setSpacing(2)
        g1.addWidget(lbl("Kết quả", "crLbl"))
        self.res = ItemCombo(db, rec["result"] if rec else result_id)
        self.res.currentTextChanged.connect(lambda _t: self._changed())
        g1.addWidget(self.res)
        top.addLayout(g1, 3)
        g2 = QVBoxLayout()
        g2.setSpacing(2)
        g2.addWidget(lbl("Số lượng", "crLbl"))
        self.res_q = QSpinBox()
        self.res_q.setRange(1, 99)
        self.res_q.setValue(int((rec or {}).get("qty") or 1))
        g2.addWidget(self.res_q)
        top.addLayout(g2)
        g3 = QVBoxLayout()
        g3.setSpacing(2)
        g3.addWidget(lbl("Cơ chế", "crLbl"))
        self.mech = QComboBox()
        for k in self.MECH:
            self.mech.addItem(C.CAT_LABEL[k], k)
        cat = (rec or {}).get("cat", "combine")
        self.mech.setCurrentIndex(max(0, self.mech.findData(cat if cat in self.MECH else "combine")))
        g3.addWidget(self.mech)
        top.addLayout(g3, 2)
        left.addLayout(top)
        left.addWidget(lbl("◆ Nguyên liệu", "crSec"))
        hdr = QHBoxLayout()
        hdr.setContentsMargins(34, 0, 30, 0)
        for t, wd in (("Item", 0), ("Số lượng", 64), ("Vai trò", 170), ("Nguồn", 74)):
            x = lbl(t, "crLbl")
            if wd:
                x.setFixedWidth(wd)
            hdr.addWidget(x, 0 if wd else 1)
        left.addLayout(hdr)
        self.rows_box = QWidget()
        self.rows_box.setObjectName("scrollBody")
        self.rows = QVBoxLayout(self.rows_box)
        self.rows.setContentsMargins(0, 0, 4, 0)
        self.rows.setSpacing(2)
        self.rows.addStretch(1)
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setWidget(self.rows_box)
        sa.setObjectName("crBox")
        left.addWidget(sa, 1)
        ab = QHBoxLayout()
        b = QPushButton("+ Thêm nguyên liệu")
        b.setObjectName("small")
        b.clicked.connect(lambda: self.add_row(None))
        ab.addWidget(b)
        b2 = QPushButton("+ Thêm cuộn công thức")
        b2.setObjectName("small")
        b2.clicked.connect(lambda: self.add_row({"id": None, "role": C.ROLE_SCROLL}))
        ab.addWidget(b2)
        ab.addStretch(1)
        left.addLayout(ab)
        left.addWidget(lbl("◆ Điều kiện", "crSec"))
        cg = QGridLayout()
        cg.setHorizontalSpacing(10)
        cg.setVerticalSpacing(2)
        req = (rec or {}).get("requirements") or {}
        self.f = {}
        for k, (key, t) in enumerate((("gold", "Vàng"), ("lumber", "Gỗ"), ("level", "Cấp hero ≥"), ("chance_pct", "Tỉ lệ thành công %"))):
            cg.addWidget(lbl(t, "crLbl"), 0, k)
            e = QLineEdit(str(req.get(key, "") or ""))
            e.setPlaceholderText("—")
            cg.addWidget(e, 1, k)
            self.f[key] = e
        cg.addWidget(lbl("Khu vực / vị trí", "crLbl"), 2, 0, 1, 2)
        cg.addWidget(lbl("Ghi chú hiển thị cho người chơi", "crLbl"), 2, 2, 1, 2)
        self.f["region"] = QLineEdit(str(req.get("region", "") or ""))
        self.f["other"] = QLineEdit(str((rec or {}).get("player_note") or ""))
        cg.addWidget(self.f["region"], 3, 0, 1, 2)
        cg.addWidget(self.f["other"], 3, 2, 1, 2)
        left.addLayout(cg)
        body.addLayout(left, 1)
        # phai
        rt = QVBoxLayout()
        rt.setSpacing(8)
        b1 = QFrame()
        b1.setObjectName("crBox")
        v1 = QVBoxLayout(b1)
        v1.setContentsMargins(10, 8, 10, 8)
        v1.addWidget(lbl("◆ Xem trước cây", "crSec"))
        self.prev = MiniPreview(db)
        v1.addWidget(self.prev)
        rt.addWidget(b1)
        b2_ = QFrame()
        b2_.setObjectName("crBox")
        v2 = QVBoxLayout(b2_)
        v2.setContentsMargins(10, 8, 10, 8)
        v2.setSpacing(3)
        v2.addWidget(lbl("◆ Bản ghi công thức", "crSec"))
        o = (rec or {}).get("origin")
        v2.addWidget(lbl("Gốc: %s%s" % (C.ORIGIN_LABEL.get(o, "mới (thêm tay)"),
                                       (" · " + {"high": "tin cậy cao", "medium": "cần xác nhận", "low": "thấp"}.get(
                                           rec.get("conf"), "")) if rec else ""), "crSrcTxt"))
        w = (rec or {}).get("where") or {}
        if w.get("function"):
            v2.addWidget(lbl("Vị trí: %s%s" % (w["function"], (" · dòng %s" % w["line"]) if w.get("line") else ""), "crMono", wrap=True))
        v2.addWidget(lbl("Lưu cạnh map:", "crLbl"))
        pth = db.manual_path or "(chưa có thư mục kết quả)"
        pl = lbl(pth, "crMono", wrap=True)
        pl.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        v2.addWidget(pl)
        v2.addWidget(lbl("Bản chỉnh tay luôn thắng khi quét lại / quét AI.", "crOk", wrap=True))
        rt.addWidget(b2_)
        b3 = QFrame()
        b3.setObjectName("crBox")
        v3 = QVBoxLayout(b3)
        v3.setContentsMargins(10, 8, 10, 8)
        v3.setSpacing(2)
        v3.addWidget(lbl("◆ Kiểm tra", "crSec"))
        self.checks = lbl("", "crSrcTxt", rich=True, wrap=True)
        v3.addWidget(self.checks)
        v3.addStretch(1)
        rt.addWidget(b3, 1)
        rw = QWidget()
        rw.setLayout(rt)
        rw.setFixedWidth(300)
        body.addWidget(rw)
        root.addLayout(body, 1)
        foot = QHBoxLayout()
        self.b_restore = QPushButton("↺ Khôi phục bản backend")
        self.b_restore.clicked.connect(self._restore)
        self.b_restore.setEnabled(any(r["result"] == (rec or {}).get("result") for r in db.auto) and bool(rec) and (
            rec.get("origin") in ("manual", "ai") or any(k in db.manual.get("hidden", []) for k in [rec["key"]])))
        foot.addWidget(self.b_restore)
        self.b_del = QPushButton("Xoá công thức")
        self.b_del.clicked.connect(self._delete)
        self.b_del.setEnabled(bool(rec))
        foot.addWidget(self.b_del)
        foot.addStretch(1)
        cc = QPushButton("Huỷ")
        cc.clicked.connect(self.reject)
        foot.addWidget(cc)
        self.b_save = QPushButton("Lưu công thức")
        self.b_save.setObjectName("gold")
        self.b_save.clicked.connect(self.save)
        foot.addWidget(self.b_save)
        root.addLayout(foot)
        src = {"backend": "backend", "tooltip": "tooltip", "ai": "AI", "manual": "sửa tay"}.get(o, "thêm tay")
        for ing in (rec or {}).get("ingredients", []):
            self.add_row(ing, src)
        if not rec:
            self.add_row(None)
        self._changed()

    def add_row(self, ing, origin="thêm tay"):
        r = IngRow(self.db, ing, origin)
        r.removed.connect(self._remove_row)
        r.changed.connect(self._changed)
        r.qty.valueChanged.connect(lambda _v: self._changed())
        r.role.currentIndexChanged.connect(lambda _i: self._changed())
        self.rows.insertWidget(self.rows.count() - 1, r)
        self._changed()
        return r

    def _remove_row(self, r):
        r.setParent(None)
        r.deleteLater()
        QTimer.singleShot(0, self._changed)

    def row_widgets(self):
        return [self.rows.itemAt(k).widget() for k in range(self.rows.count()) if self.rows.itemAt(k).widget() is not None
                and self.rows.itemAt(k).widget().parent() is not None]

    def value(self):
        rid = self.res.item_id()
        ings = [v for v in (r.value() for r in self.row_widgets()) if v]
        req = {k: e.text().strip() for k, e in self.f.items() if k != "other" and e.text().strip()}
        for k in ("gold", "lumber", "level", "chance_pct"):
            if k in req:
                try:
                    req[k] = int(float(req[k].replace(",", ".")))
                except ValueError:
                    pass
        note = self.f["other"].text().strip()
        if req.get("region") is None and (self.orig or {}).get("requirements", {}).get("other"):
            req["other"] = self.orig["requirements"]["other"]
        rec = dict(result=rid, result_name=self.db.name(rid) if rid and not rid.startswith("~") else self.res.currentText().strip(),
                   qty=self.res_q.value(), ingredients=ings, cat=self.mech.currentData(),
                   mechanism=self.mech.currentText(), requirements=req, player_note=note, note="",
                   where=(self.orig or {}).get("where") or dict(function="", line=0),
                   evidence=(self.orig or {}).get("evidence", ""))
        if self.orig and self.orig.get("origin") == "manual":
            rec["key"] = self.orig["key"]
            rec["replaces"] = self.orig.get("replaces") or []
        return rec

    def problems(self):
        rec = self.value()
        errs, warns = [], []
        if not rec["result"]:
            errs.append("Chưa chọn item kết quả")
        elif rec["result"].startswith("~"):
            warns.append("Kết quả \"%s\" chưa có ID: chọn item trong danh sách" % html.escape(rec["result_name"]))
        if not rec["ingredients"]:
            errs.append("Chưa có nguyên liệu")
        for i in rec["ingredients"]:
            if i["id"].startswith("~"):
                warns.append("\"%s\" chưa có ID: chọn item trong danh sách" % html.escape(i["name"]))
            if i["id"] == rec["result"]:
                errs.append("Nguyên liệu trùng với kết quả")
        ids = [i["id"] for i in rec["ingredients"]]
        if len(ids) != len(set(ids)):
            warns.append("Có nguyên liệu lặp: nên gộp và tăng số lượng")
        return errs, warns, rec

    def _changed(self):
        errs, warns, rec = self.problems()
        rid = rec["result"]
        self.res_ic.setPixmap(item_pixmap(self.db, rid or "?", 42))
        self.prev.set_data(rid, rec["ingredients"])
        lines = []
        if not errs:
            ok = [i for i in rec["ingredients"] if not i["id"].startswith("~")]
            lines.append("<span style='color:%s'>✓</span> %d/%d ID item có trong map" % (GREEN, len(ok), len(rec["ingredients"])))
        lines += ["<span style='color:%s'>✕ %s</span>" % (RED, e) for e in errs]
        lines += ["<span style='color:#f0c27a'>! %s</span>" % w for w in warns[:3]]
        if len(warns) > 3:
            lines.append("<span style='color:#f0c27a'>… và %d cảnh báo khác</span>" % (len(warns) - 3))
        self.checks.setText("<br>".join(lines))
        self.b_save.setEnabled(not errs)

    def save(self):
        errs, _w, rec = self.problems()
        if errs:
            return False
        replaces = []
        if self.orig and self.orig.get("origin") in ("backend", "tooltip", "ai"):
            replaces = [self.orig["key"]]
        out = self.db.set_manual(rec, replaces=replaces)
        self.saved = out
        if self.tab is not None:
            self.tab.after_save(out["result"])
        else:
            self.db.save_manual()
        self.accept()
        return True

    def _restore(self):
        rid = (self.orig or {}).get("result")
        if rid:
            self.db.restore_backend(rid)
            if self.orig and self.orig.get("origin") == "ai":
                self.db.manual["ai"] = [r for r in self.db.manual["ai"] if r["result"] != rid]
                self.db._rebuild()
            if self.tab is not None:
                self.tab.after_save(rid)
        self.accept()

    def _delete(self):
        if not self.orig:
            return
        if not _selftest() and QMessageBox.question(self, "Xoá công thức", "Xoá (ẩn) công thức này? Có thể khôi phục bằng "
                                                    "\"Khôi phục bản backend\".") != QMessageBox.Yes:
            return
        self.db.delete_recipe(self.orig["key"])
        if self.tab is not None:
            self.tab.after_save(self.orig["result"])
        self.accept()


# ================================================================================================ quet AI
class ScanWorker(QThread):
    progress = Signal(dict)
    done = Signal(dict)
    failed = Signal(str)

    def __init__(self, scanner, reqs):
        super().__init__()
        self.scanner = scanner
        self.reqs = reqs

    def run(self):
        try:
            s = self.scanner.run(self.reqs, on_progress=lambda d: self.progress.emit(d))
            self.done.emit(s)
        except Exception:  # noqa: BLE001
            self.failed.emit(traceback.format_exc())


class AiScanDialog(QDialog):
    def __init__(self, tab, db):
        super().__init__(tab)
        self.tab = tab
        self.db = db
        self.setObjectName("crDlg")
        self.setStyleSheet(QSS_CRAFT)
        self.setWindowTitle("Quét công thức bằng AI")
        par = tab.window() if tab is not None else None
        self.resize(min(1200, (par.width() - 30) if par else 1200), min(640, (par.height() - 30) if par else 640))
        self.ks = A.AccountKeys()
        self.settings = T.load_settings()
        self.rows = []
        self.scanner = None
        self.worker = None
        self.reqs = []
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 12)
        root.setSpacing(8)
        root.addWidget(lbl("⚒ Quét công thức bằng AI", "crTitle"))
        body = QHBoxLayout()
        body.setSpacing(12)
        # ---- trai: cau hinh
        lw = QWidget()
        lw.setFixedWidth(330)
        lv = QVBoxLayout(lw)
        lv.setContentsMargins(0, 0, 0, 0)
        lv.setSpacing(4)
        lv.addWidget(lbl("◆ Cấu hình quét AI", "crSec"))
        # v4.7: model chon trong Cai dat AI -> chi hien dong gon (khong co o chon nhanh)
        self.model_line = AU.ModelLine("craft", self, mock_text="Mô phỏng (không gọi AI, 0 USD)", compact=True)
        self.model_line.changed.connect(lambda: self._estimate() if hasattr(self, "e_req") else None)
        self.mock = self.model_line.mock
        self.mock.setChecked(bool(self.settings.get("mock")))
        self.mock.toggled.connect(lambda _b: self._estimate())
        lv.addWidget(self.model_line)
        lv.addWidget(lbl("Phạm vi", "crLbl"))
        self.sc_all = QRadioButton("Quét cả map (đối chiếu với backend)")
        n_unsure = len([r for r in db.auto if r.get("conf") != "high"])
        self.sc_uns = QRadioButton("Chỉ phần backend không chắc (%d)" % n_unsure)
        cur = tab.cur if tab is not None else None
        self.sc_item = QRadioButton("Chỉ item đang chọn%s" % ((" (%s)" % db.name(cur)[:24]) if cur else ""))
        self.sc_all.setChecked(True)
        self.sc_uns.setEnabled(n_unsure > 0)
        self.sc_item.setEnabled(bool(cur))
        for b in (self.sc_all, self.sc_uns, self.sc_item):
            b.toggled.connect(lambda _b: self._estimate())
            lv.addWidget(b)
        lv.addWidget(lbl("Cách cắt mã", "crLbl"))
        self.md_blk = QRadioButton("Theo khối quanh mỗi lệnh cho/xoá item (khuyên dùng)")
        self.md_fn = QRadioButton("Cả hàm (tốn gấp ~1,8×)")
        self.md_blk.setChecked(True)
        for b in (self.md_blk, self.md_fn):
            b.toggled.connect(lambda _b: self._estimate())
            lv.addWidget(b)
        if db.sc is None or db.mode == "tooltip":
            self.md_blk.setText("Theo bản ghi tooltip (map không có công thức trong mã)")
            self.md_fn.setEnabled(False)
        eb = QFrame()
        eb.setObjectName("crBox")
        eg = QGridLayout(eb)
        eg.setContentsMargins(10, 6, 10, 6)
        eg.setVerticalSpacing(2)
        self.e_req = lbl("", "crMono")
        self.e_tok = lbl("", "crMono")
        self.e_cost = lbl("", "crBig")
        self.e_alt = lbl("", "crLbl", wrap=True)
        eg.addWidget(lbl("Số lượt gọi", "crSrcTxt"), 0, 0)
        eg.addWidget(self.e_req, 0, 1, Qt.AlignRight)
        eg.addWidget(lbl("Token vào / ra (ước tính)", "crSrcTxt"), 1, 0)
        eg.addWidget(self.e_tok, 1, 1, Qt.AlignRight)
        eg.addWidget(lbl("Chi phí ước tính", "crSrcTxt"), 2, 0)
        eg.addWidget(self.e_cost, 2, 1, Qt.AlignRight)
        eg.addWidget(self.e_alt, 3, 0, 1, 2)
        lv.addWidget(eb)
        cr = QHBoxLayout()
        c1 = QVBoxLayout()
        c1.setSpacing(1)
        c1.addWidget(lbl("Trần lần này (dừng khi vượt)", "crLbl"))
        self.cap = QDoubleSpinBox()
        self.cap.setRange(0.0, 100.0)
        self.cap.setDecimals(2)
        self.cap.setSingleStep(0.25)
        self.cap.setPrefix("$ ")
        self.cap.setValue(A.AiSettings.load().cap("craft"))      # mac dinh tu Cai dat AI, sua duoc cho lan nay
        c1.addWidget(self.cap)
        cr.addLayout(c1)
        c2 = QVBoxLayout()
        c2.setSpacing(1)
        c2.addWidget(lbl("Cache", "crLbl"))
        self.cache_path = os.path.join(T.profile_dir(), "craft_ai_cache.sqlite")
        n_cache = 0
        try:
            import sqlite3
            if os.path.isfile(self.cache_path):
                n_cache = sqlite3.connect(self.cache_path).execute("select count(*) from tr").fetchone()[0]
        except Exception:  # noqa: BLE001
            n_cache = 0
        c2.addWidget(lbl("%d đoạn đã quét" % n_cache, "crMono"))
        cr.addLayout(c2)
        lv.addLayout(cr)
        self.prog = QProgressBar()
        self.prog.setRange(0, 1)
        self.prog.setValue(0)
        self.prog.setTextVisible(False)
        lv.addWidget(self.prog)
        self.prog_lbl = lbl("Chưa quét", "crLbl", wrap=True)
        lv.addWidget(self.prog_lbl)
        self.b_run = QPushButton("✦ Bắt đầu quét")
        self.b_run.setObjectName("gold")
        self.b_run.clicked.connect(self.start)
        lv.addWidget(self.b_run)
        lv.addWidget(lbl("Key API lưu bằng Windows DPAPI (⚙ Tuỳ chọn → Cài đặt AI), chỉ hiện 4 ký tự cuối, "
                         "không đưa vào prompt, log hay map.", "crLbl", wrap=True))
        lv.addStretch(1)
        body.addWidget(lw)
        # ---- phai: doi chieu
        rv = QVBoxLayout()
        rv.setSpacing(6)
        rh = QHBoxLayout()
        rh.addWidget(lbl("◆ Đối chiếu AI ↔ backend", "crSec"))
        self.badges = lbl("", "crSrcTxt", rich=True)
        rh.addWidget(self.badges)
        rh.addStretch(1)
        rv.addLayout(rh)
        self.table = QTableWidget(0, 5)
        self.table.setObjectName("crTable")
        self.table.setHorizontalHeaderLabels(["Item", "Backend (trích từ mã)", "AI", "Kết quả", "Nhận"])
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.Fixed)
        hh.setSectionResizeMode(1, QHeaderView.Stretch)
        hh.setSectionResizeMode(2, QHeaderView.Stretch)
        hh.setSectionResizeMode(3, QHeaderView.Fixed)
        hh.setSectionResizeMode(4, QHeaderView.Fixed)
        self.table.setColumnWidth(0, 190)
        self.table.setColumnWidth(3, 96)
        self.table.setColumnWidth(4, 52)
        self.table.verticalHeader().hide()
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setIconSize(QSize(22, 22))
        self.table.setWordWrap(False)
        self.table.verticalHeader().setDefaultSectionSize(28)
        self.table.itemSelectionChanged.connect(self._detail)
        self.table.itemChanged.connect(self._check_changed)
        rv.addWidget(self.table, 1)
        db_ = QFrame()
        db_.setObjectName("crBox")
        dv = QVBoxLayout(db_)
        dv.setContentsMargins(10, 6, 10, 6)
        dv.setSpacing(3)
        self.d_title = lbl("◆ Chi tiết", "crSec")
        dv.addWidget(self.d_title)
        self.d_text = QPlainTextEdit()
        self.d_text.setReadOnly(True)
        self.d_text.setFixedHeight(92)
        dv.addWidget(self.d_text)
        dbt = QHBoxLayout()
        self.d_conf = lbl("", "crBadge")
        dbt.addWidget(self.d_conf)
        self.b_keep = QPushButton("Giữ backend")
        self.b_take = QPushButton("Nhận bản AI")
        self.b_edit = QPushButton("Sửa tay…")
        for b in (self.b_keep, self.b_take, self.b_edit):
            b.setObjectName("small")
            b.setEnabled(False)
            dbt.addWidget(b)
        dbt.addStretch(1)
        self.b_keep.clicked.connect(lambda: self._set_accept(False))
        self.b_take.clicked.connect(lambda: self._set_accept(True))
        self.b_edit.clicked.connect(self._edit_row)
        dv.addLayout(dbt)
        rv.addWidget(db_)
        body.addLayout(rv, 1)
        root.addLayout(body, 1)
        foot = QHBoxLayout()
        foot.addWidget(lbl("Quy tắc: ID phải có thật trong map và xuất hiện trong đoạn đã gửi · bằng chứng phải trích nguyên văn · "
                           "kết quả \"khác\" không tự ghi đè backend.", "crLbl", wrap=True), 1)
        b_cancel = QPushButton("Đóng")
        b_cancel.clicked.connect(self.reject)
        foot.addWidget(b_cancel)
        self.b_retry = QPushButton("Chạy lại phần lỗi")
        self.b_retry.setEnabled(False)
        self.b_retry.clicked.connect(lambda: self.start(retry=True))
        foot.addWidget(self.b_retry)
        self.b_apply = QPushButton("Áp dụng 0 mục đã nhận")
        self.b_apply.setObjectName("gold")
        self.b_apply.setEnabled(False)
        self.b_apply.clicked.connect(self.apply)
        foot.addWidget(self.b_apply)
        root.addLayout(foot)
        self._estimate()

    # ---------- cau hinh
    def _scope(self):
        if self.sc_item.isChecked():
            return "item"
        if self.sc_uns.isChecked():
            return "uncertain"
        return "all"

    def _chain(self):
        pr, fb = A.AiSettings.load().chain("craft", self.ks, mock=self.mock.isChecked())
        if pr is None:
            pr = T.provider_cfg(dict(self.settings, provider="grok_cli"), None, mock=True)
            pr["label"] = "Grok CLI"
        for c in (pr, fb):
            if c is not None:
                c["cost_cap"] = self.cap.value()
        return pr, fb

    def _cfg(self):
        return self._chain()[0]

    def _estimate(self):
        cfg = self._cfg()
        self.reqs = CA.build_requests(self.db, self._scope(), "functions" if self.md_fn.isChecked() else "blocks",
                                      self.tab.cur if self.tab is not None else None)
        e = CA.estimate(self.reqs, cfg)
        self.e_req.setText("%d" % e["n_req"])
        self.e_tok.setText("~%s / ~%s" % (_k(e["tok_in"]), _k(e["tok_out"])))
        self.e_cost.setText(("%s – %s USD" % (_usd(e["cost_lo"]), _usd(e["cost_hi"]))) if not self.mock.isChecked()
                            else "0 USD (mô phỏng)")
        fb = self._chain()[1]
        alt = "%s · %s" % (cfg.get("label", ""), cfg.get("model", ""))
        if fb is not None:
            e2 = CA.estimate(self.reqs, fb)
            alt += " · nếu chuyển dự phòng (%s): %s – %s USD" % (fb.get("model"), _usd(e2["cost_lo"]), _usd(e2["cost_hi"]))
        self.e_alt.setText(alt + " · giá theo Cài đặt AI")
        self.est = e
        return e

    # ---------- chay
    def start(self, retry=False):
        if self.worker is not None and self.worker.isRunning():
            self.scanner.stop("user")
            self.b_run.setText("Đang dừng…")
            return
        cfg, fb = self._chain()
        mock = self.mock.isChecked()
        if not mock:
            errs = [x for lv, x in A.AiSettings.load().problems("craft", self.ks) if lv == "err"]
            if errs:
                if not _selftest():
                    QMessageBox.warning(self, "Chưa quét được", "- " + "\n- ".join(errs) +
                                        "\n\nSửa trong ⚙ Tuỳ chọn → Cài đặt AI, hoặc bật Mô phỏng.")
                return
            e = self.est
            if not _selftest() and QMessageBox.question(
                    self, "Xác nhận quét AI", "Gửi %d lượt tới %s · %s%s.\nChi phí ước tính %s – %s USD (trần $%.2f).\nTiếp tục?" % (
                        e["n_req"], cfg.get("label"), cfg.get("model"), (" (dự phòng %s)" % fb.get("model")) if fb else "",
                        _usd(e["cost_lo"]), _usd(e["cost_hi"]), self.cap.value())) != QMessageBox.Yes:
                return
        st = dict(self.settings)
        st["mock"] = mock
        try:
            T.save_settings(st)
        except Exception:  # noqa: BLE001
            pass
        reqs = self.reqs
        if retry and self.scanner is not None:
            failed = set(self.scanner.failed)
            reqs = [r for r in self.reqs if r["idx"] in failed]
            old = self.scanner
            self.scanner = CA.Scanner(self.db, cfg, self.cache_path, mock, self._log, os.path.basename(self.tab.map_path or ""),
                                      fallback_cfg=fb)
            self.scanner.ai_recs, self.scanner.rejected = old.ai_recs, old.rejected
            self.scanner.usage = old.usage
            if old.client is not None and self.scanner.client is not None:
                self.scanner.client = old.client         # giu trang thai da chuyen du phong
        else:
            self.scanner = CA.Scanner(self.db, cfg, self.cache_path, mock, self._log,
                                      os.path.basename((self.tab.map_path if self.tab else "") or ""), fallback_cfg=fb)
        self.prog.setRange(0, max(1, len(reqs)))
        self.prog.setValue(0)
        self.b_run.setText("■ Dừng")
        self.b_apply.setEnabled(False)
        self.worker = ScanWorker(self.scanner, reqs)
        self.worker.progress.connect(self._progress)
        self.worker.done.connect(self._done)
        self.worker.failed.connect(self._failed)
        self.worker.start()

    def _log(self, m):
        if self.tab is not None and self.tab.main is not None and hasattr(self.tab.main, "log"):
            QTimer.singleShot(0, lambda: self.tab.main.log("[Ghép đồ AI] " + m))

    def _progress(self, d):
        self.prog.setValue(d["done"])
        self.prog_lbl.setText("%d/%d lượt · đã dùng %s USD · %d công thức · %d bị loại · %d từ cache" % (
            d["done"], d["total"], _usd(d["cost"]), d["recipes"], d["rejected"], d["cached"]))

    def _failed(self, tb):
        self.b_run.setText("✦ Bắt đầu quét")
        msg = "Lỗi: " + tb.strip().splitlines()[-1]
        self.prog_lbl.setText(msg)
        self.prog_lbl.setStyleSheet("color:#ff6b6b;")
        self.zero_msg = msg
        if not _selftest():
            QMessageBox.warning(self, "Quét AI bị lỗi", msg + "\n\nChi tiết trong tab Log.")

    def _done(self, s):
        self.b_run.setText("✦ Quét lại")
        self.summary = s
        stop = {"cap": " · DỪNG: chạm trần chi phí", "user": " · đã dừng", "fatal": " · lỗi kết nối"}.get(s.get("stop"), "")
        if s.get("switched"):
            stop += " · đã chuyển sang dự phòng (%s)" % s.get("active_model")
        self.prog_lbl.setText("%d/%d lượt · đã dùng %s USD · %d công thức hợp lệ · %d bị loại tự động%s%s" % (
            s["done"], s["total"], _usd(s["cost"]), s["recipes"], s["rejected"],
            (" · %d lượt lỗi" % len(s["failed"])) if s["failed"] else "", stop))
        # v4.23: 0 cong thuc -> noi ro VI SAO (loi model/key/mang, bi cat, sai JSON, bi loai het...) thay vi im lang
        self.zero_msg = CA.zero_reason(s)
        if self.zero_msg:
            self.prog_lbl.setText(self.prog_lbl.text() + "\n⚠ " + self.zero_msg)
            self.prog_lbl.setStyleSheet("color:#ff6b6b;")
            if not _selftest():
                QMessageBox.warning(self, "Quét AI: 0 công thức", self.zero_msg + "\n\nChi tiết từng lượt trong tab Log.")
        else:
            self.prog_lbl.setStyleSheet("")
            if s.get("errors"):
                self.prog_lbl.setText(self.prog_lbl.text() + "\nLỗi đầu tiên: " + str(s["errors"][0][1])[:200])
        self.b_retry.setEnabled(bool(s["failed"]))
        self.rows = CA.crosscheck(self.db, self.scanner.ai_recs, self.scanner.rejected)
        self.fill()

    def fill(self):
        db = self.db
        self.table.blockSignals(True)
        self.table.setRowCount(0)
        cnt = {}
        for r in self.rows:
            cnt[r["status"]] = cnt.get(r["status"], 0) + 1
        for k, r in enumerate(self.rows):
            self.table.insertRow(k)
            it = QTableWidgetItem(QIcon(item_pixmap(db, r["result"], 22)), db.name(r["result"]))
            it.setToolTip("%s · %s" % (db.name(r["result"]), r["result"]))
            self.table.setItem(k, 0, it)
            b = r.get("backend")
            self.table.setItem(k, 1, QTableWidgetItem(recipe_text(db, b) if b else "—"))
            if r["status"] == "REJECT":
                ai_t = "Loại: " + r["detail"]
            elif r.get("ai"):
                ai_t = ("AI ✓ giống" if r["status"] == "CONFIRMED" else "AI: " + recipe_text(db, r["ai"]))
            else:
                ai_t = "—"
            x = QTableWidgetItem(ai_t)
            x.setToolTip(ai_t)
            self.table.setItem(k, 2, x)
            st = QTableWidgetItem(STATUS_TXT[r["status"]])
            st.setForeground(QColor(STATUS_COL[r["status"]]))
            f = st.font()
            f.setBold(True)
            st.setFont(f)
            self.table.setItem(k, 3, st)
            ck = QTableWidgetItem()
            if r["status"] in ("REJECT", "MISSING"):
                ck.setFlags(Qt.ItemIsEnabled)
                ck.setText("—")
            else:
                ck.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable | Qt.ItemIsSelectable)
                ck.setCheckState(Qt.Checked if r["accept"] else Qt.Unchecked)
            self.table.setItem(k, 4, ck)
            if r["status"] in ("REJECT", "MISSING"):
                for c in range(3):
                    self.table.item(k, c).setForeground(QColor("#7d7360"))
        self.table.blockSignals(False)
        chips = []
        for key in ("CONFIRMED", "CONFLICT", "AI_ONLY", "REJECT", "MISSING"):
            if cnt.get(key):
                chips.append("<span style='color:%s'>■ %s %d</span>" % (STATUS_COL[key], STATUS_TXT[key], cnt[key]))
        self.badges.setText(" &nbsp; ".join(chips))
        self.counts = cnt
        self._upd_apply()
        if self.rows:
            self.table.selectRow(0)

    def _check_changed(self, item):
        if item.column() == 4:
            r = self.rows[item.row()]
            r["accept"] = item.checkState() == Qt.Checked
            self._upd_apply()

    def _upd_apply(self):
        n = sum(1 for r in self.rows if r.get("accept") and r["status"] in ("CONFIRMED", "CONFLICT", "AI_ONLY"))
        self.b_apply.setText("Áp dụng %d mục đã nhận" % n)
        self.b_apply.setEnabled(n > 0)

    def _sel(self):
        rs = self.table.selectionModel().selectedRows()
        return rs[0].row() if rs else None

    def _detail(self):
        k = self._sel()
        if k is None or k >= len(self.rows):
            return
        r = self.rows[k]
        db = self.db
        self.d_title.setText("◆ Chi tiết · %s" % db.name(r["result"]))
        L = []
        if r.get("backend"):
            b = r["backend"]
            L.append("%s backend: %s  [%s%s]" % ("-" if r["status"] == "CONFLICT" else " ", recipe_text(db, b),
                                               (b.get("where") or {}).get("function", ""),
                                               (":%s" % b["where"]["line"]) if (b.get("where") or {}).get("line") else ""))
        if r.get("ai"):
            a = r["ai"]
            L.append("+ AI: %s  (%s)" % (recipe_text(db, a), a.get("mechanism") or ""))
            L.append("bằng chứng (trích nguyên văn): " + (a.get("evidence") or "").replace("\n", " / "))
            if a.get("unresolved"):
                L.append("chưa rõ: " + "; ".join(map(str, a["unresolved"])))
        if r["status"] == "REJECT":
            L.append("BỊ LOẠI: " + r["detail"])
            raw = r.get("raw") or {}
            L.append("AI trả về: " + json.dumps(raw, ensure_ascii=False)[:400])
        self.d_text.setPlainText("\n".join(L))
        if r.get("ai"):
            self.d_conf.setText("độ tin cậy AI %.1f" % r["ai"].get("ai_confidence", 0))
            self.d_conf.show()
        else:
            self.d_conf.hide()
        can = r["status"] in ("CONFIRMED", "CONFLICT", "AI_ONLY")
        self.b_keep.setEnabled(can)
        self.b_take.setEnabled(can)
        self.b_edit.setEnabled(bool(r.get("ai") or r.get("backend")))

    def _set_accept(self, on):
        k = self._sel()
        if k is None:
            return
        it = self.table.item(k, 4)
        if it is not None and it.flags() & Qt.ItemIsUserCheckable:
            it.setCheckState(Qt.Checked if on else Qt.Unchecked)

    def _edit_row(self):
        k = self._sel()
        if k is None:
            return
        r = self.rows[k]
        seed = r.get("ai") or r.get("backend")
        if self.tab is not None:
            self.tab.open_edit(r["result"], seed=seed)

    def apply(self):
        n = CA.apply_rows(self.db, self.rows, by=(getattr(self, "summary", {}) or {}).get("active_model") or "")
        self.db.save_manual()
        cnt = getattr(self, "counts", {})
        if self.tab is not None:
            self.tab.ai_last = dict(cnt)
            self.tab.refresh()
            if self.tab.main is not None and hasattr(self.tab.main, "log"):
                self.tab.main.log("[Ghép đồ AI] Đã áp dụng %d mục (lưu %s)" % (n, self.db.manual_path))
        self.applied = n
        self.accept()
        return n


def _k(n):
    return ("%.1fk" % (n / 1000.0)).replace(".", ",") if n >= 1000 else "%d" % n


def _usd(x):
    return ("%.2f" % x if x >= 0.1 else "%.3f" % x).replace(".", ",")


# ================================================================================================ kiem thu (Xvfb / exe)
def selftest(win, out_dir, close=True):
    """Sau khi phan tich xong: chup tab Ghep do, bang noi, hop thoai AI (mock), hop thoai sua; xuat PNG; ghi bao cao.
    KHONG goi AI that (mock), khong ghi de file sua tay that (dung thu muc out_dir)."""
    os.makedirs(out_dir, exist_ok=True)
    rep = {}

    def shot(w, name, dlg=None):
        QApplication.processEvents()
        pm = w.grab()
        if dlg is not None:      # hop thoai la cua so rieng: ghep len anh cua so chinh dung vi tri
            p = QPainter(pm)
            p.fillRect(pm.rect(), QColor(0, 0, 0, 120))
            pos = dlg.mapToGlobal(QPoint(0, 0)) - w.mapToGlobal(QPoint(0, 0))
            if pos.x() < 0 or pos.y() < 0 or pos.x() + dlg.width() > pm.width():
                pos = QPoint((pm.width() - dlg.width()) // 2, max(0, (pm.height() - dlg.height()) // 2))
            p.drawPixmap(pos, dlg.grab())
            p.end()
        pm.save(os.path.join(out_dir, name))

    def go():
        tab = win.craft_tab
        try:
            win.tabs.setCurrentIndex(win.tabs.indexOf(tab))
            db = tab.db
            db.manual_path = os.path.join(out_dir, C.MANUAL_FILE)      # khong dong vao file that cua nguoi dung
            rep["counts"] = db.counts()
            rep["mode"] = db.mode
            pick = os.environ.get("WC3_CRAFT_PICK")
            finals = db.finals()
            if not pick or pick not in db.items:
                good = [i for i in finals if db.recipes_for(i)[0].get("cat") in ("combine", "use", "tooltip", "shop", "table")] or finals
                pick = max(good, key=lambda i: (min(db.depth(i), 5), len(db.base_materials(i)[0])), default=None)
            tab.select_item(pick)
            QApplication.processEvents()
            shot(win, "craft_tab.png")
            # v4.11: vua khung (thu nho) + phong to 200% quanh node goc, roi ve 100%
            tab.canvas.expand_all()                   # mo het nhanh -> cay lon, thay ro tac dung thu nho
            rep["zoom_fit"] = round(tab.canvas.fit_view(), 3)
            QApplication.processEvents()
            shot(win, "craft_zoom_fit.png")
            tab.select_item(pick)
            QApplication.processEvents()
            QApplication.processEvents()
            tab._scroll_to_root()
            rr = tab.canvas.icon_rect(tab.canvas.root)
            rep["zoom_in"] = round(tab.canvas.zoom_by(2.0, rr.center()), 3)
            QApplication.processEvents()
            shot(win, "craft_zoom_in.png")
            tab.canvas.zoom_100()
            tab._scroll_to_root()
            QApplication.processEvents()
            # bam node trung gian dau tien (hoac goc)
            nodes = tab.canvas.visible_nodes()
            cand = [x for x in nodes if x.depth == 1 and x.children]
            n = next((x for x in cand if ((db.recipe(x.recipe) or {}).get("requirements") or {})), None) or \
                next(iter(cand), nodes[0] if nodes else None)
            if n is not None:
                nr0 = tab.canvas.node_rect(n)
                tab.scroll.ensureVisible(nr0.center().x(), nr0.center().y(), 80, 80)
                tab.canvas.click_node(n)
                QApplication.processEvents()
                rep["popup_item"] = n.id
                rep["popup_covers_nodes"] = tab.popup_covers_nodes()
                rep["popup_geom"] = [tab.popup.x(), tab.popup.y(), tab.popup.width(), tab.popup.height()]
                rep["popup_docked"] = bool(getattr(tab, "_docked", False))
            shot(win, "craft_popup.png")
            rep["png"] = tab.export_png(os.path.join(out_dir, "craft_export.png"))
            # hop thoai AI (mock)
            dlg = tab.open_ai()
            dlg.mock.setChecked(True)
            QApplication.processEvents()
            dlg.start()
            t0 = time.time()
            while dlg.worker is not None and dlg.worker.isRunning() and time.time() - t0 < 120:
                QApplication.processEvents()
                time.sleep(0.02)
            QApplication.processEvents()
            k = next((i for i, r in enumerate(dlg.rows) if r["status"] == "CONFLICT"), None)
            if k is None:
                k = next((i for i, r in enumerate(dlg.rows) if r["status"] == "REJECT"), 0)
            if dlg.rows:
                dlg.table.selectRow(k)
            QApplication.processEvents()
            rep["ai"] = dict(getattr(dlg, "counts", {}))
            rep["ai_summary"] = {kk: v for kk, v in getattr(dlg, "summary", {}).items() if kk != "usage"}
            shot(win, "craft_ai_dialog.png", dlg)
            dlg.grab().save(os.path.join(out_dir, "craft_ai_dialog_only.png"))
            rep["ai_applied"] = dlg.apply()
            QApplication.processEvents()
            # hop thoai sua
            ed = tab.open_edit(pick)
            QApplication.processEvents()
            r = ed.add_row({"id": None, "role": C.ROLE_CAT})
            r.combo.setEditText("Forge Blessing")
            ed._changed()
            QApplication.processEvents()
            shot(win, "craft_edit_dialog.png", ed)
            ed.grab().save(os.path.join(out_dir, "craft_edit_dialog_only.png"))
            ed.reject()
            rep["ok"] = True
        except Exception:  # noqa: BLE001
            rep["ok"] = False
            rep["error"] = traceback.format_exc()
        with open(os.path.join(out_dir, "craft_selftest.json"), "w", encoding="utf-8") as f:
            json.dump(rep, f, ensure_ascii=False, indent=1, default=str)
        try:
            print("[selftest-craft] %s" % json.dumps({k: rep.get(k) for k in ("ok", "counts", "ai", "popup_covers_nodes",
                                                                                 "zoom_fit", "zoom_in")},
                                                    ensure_ascii=False, default=str), flush=True)
        except Exception:  # noqa: BLE001
            pass
        if close:
            QTimer.singleShot(300, win.close)
    win.after_done.append(lambda: QTimer.singleShot(600, go))
