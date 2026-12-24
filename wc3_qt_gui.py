# -*- coding: utf-8 -*-
"""
wc3_qt_gui.py - Giao dien PySide6 phong cach Warcraft (vang - den) cho WC3 RPG Map Analyzer.

- Header vang + huy hieu, ten map (giu mau |cAARRGGBB), nut Chon map / ⚔ PHAN TICH, keo-tha .w3x/.w3m vao cua so.
- Tab: Unit · N, Item · N, Ability · N (danh sach ben trai + the chi tiet ben phai), Script, Tep trong map, Bao cao, Nhat ky.
- Phan tich chay trong QThread (UI khong bao gio dung).
- Font nhung san (OFL): Alegreya SC (nhan tieng Viet), Alegreya Sans (noi dung), Cinzel (chi chu Latin/ASCII),
  IBM Plex Mono (script, raw ID). Nap bang QFontDatabase tu assets/fonts (hoac sys._MEIPASS khi la .exe).
"""
import bisect
import html
import os
import re
import sys
import time

from PySide6.QtCore import (QEvent, QAbstractListModel, QModelIndex, QRect, QSize, Qt, QThread, QTimer, Signal)
from PySide6.QtGui import (QImage, QPixmap, QBrush, QColor, QFont, QFontDatabase, QFontMetrics, QIcon, QPainter, QPen,
                           QPolygon, QTextCharFormat, QTextCursor, QTextFormat, QTextLayout)
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QComboBox, QFileDialog, QFrame,
                               QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListView,
                               QMainWindow, QMenu, QMessageBox, QPlainTextEdit, QProgressBar, QPushButton,
                               QScrollArea, QSizePolicy, QSpinBox, QStyledItemDelegate, QTabWidget, QTableWidget,
                               QTableWidgetItem, QTextEdit, QToolButton,
                               QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

import wc3_edit
import wc3_edit_logic
import wc3_edit_ui as eui
import wc3_extract as ex
import wc3_icons as wi
import wc3_builtin as wb
import wc3_lists as wl
import wc3_search as se

VERSION = "4.25"
APP_TITLE = "WC3 RPG Map Analyzer"

# ---------------------------------------------------------------------------- mau & font
GOLD = "#f2cf6b"
GOLD2 = "#c9a24a"
GOLD_DK = "#8a6b2c"
LINE = "#4d3c1c"
TEXT = "#efe3c4"
MUTED = "#8f7f5c"

F_LABEL = "Alegreya SC"     # nhan tieng Viet (co dau)
F_BODY = "Alegreya Sans"    # noi dung
F_TITLE = "Cinzel"          # CHI dung cho chu Latin khong dau
F_MONO = "IBM Plex Mono"
F_SYM = "WC3 Symbols"       # ky hieu ⚔ ⚑ ❖ ✓ ● (subset DejaVu Sans) - font du phong cho glyph thieu


def mkfont(family, px=None, bold=False, weight=None):
    f = QFont()
    f.setFamilies([family, F_SYM])
    if px:
        f.setPixelSize(px)
    if weight is not None:
        f.setWeight(weight)
    elif bold:
        f.setBold(True)
    return f


def resource_dir():
    """Thu muc chua assets/: sys._MEIPASS khi chay .exe, nguoc lai thu muc file nay."""
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, "assets")


_FONTS_LOADED = []


def load_fonts():
    """Nap cac font .ttf trong assets/fonts bang QFontDatabase. -> list ho font da nap."""
    if _FONTS_LOADED:
        return _FONTS_LOADED
    d = os.path.join(resource_dir(), "fonts")
    fams = set()
    if os.path.isdir(d):
        for fn in sorted(os.listdir(d)):
            if fn.lower().endswith((".ttf", ".otf")):
                fid = QFontDatabase.addApplicationFont(os.path.join(d, fn))
                if fid >= 0:
                    fams.update(QFontDatabase.applicationFontFamilies(fid))
    _FONTS_LOADED.extend(sorted(fams))
    return _FONTS_LOADED


def is_latin_plain(s):
    """True neu chuoi chi gom ASCII in duoc (dung duoc font Cinzel - Cinzel khong co dau tieng Viet)."""
    return all(32 <= ord(c) < 127 for c in s)


def title_font_family(s):
    return F_TITLE if is_latin_plain(s) else F_LABEL


_WC3_COLOR = re.compile(r"\|c([0-9A-Fa-f]{2})([0-9A-Fa-f]{6})(.*?)(?:\|r|(?=\|c)|$)", re.S)


def wc3_color_html(s):
    """'|cFFFF3535The|r x' -> HTML co mau (giu mau chu nhu trong game)."""
    out, pos = [], 0
    for m in _WC3_COLOR.finditer(s):
        out.append(html.escape(s[pos:m.start()]))
        out.append('<span style="color:#%s">%s</span>' % (m.group(2), html.escape(m.group(3))))
        pos = m.end()
    out.append(html.escape(s[pos:]))
    return "".join(out).replace("|r", "")


def strip_wc3_color(s):
    return re.sub(r"\|c[0-9A-Fa-f]{8}|\|r", "", s or "")


def initial_letter(name):
    n = re.sub(r"^\s*tier\s*\d+\s*-\s*", "", name or "", flags=re.I)
    n = re.sub(r"^\s*(\[[^\]]*\]\s*)+", "", n)
    n = re.sub(r"^(the|a|an)\s+", "", n, flags=re.I)
    for ch in n:
        if ch.isalnum():
            return ch.upper()
    return "?"


def _plus(v):
    """'25' -> '+25' (tong chi so cong them)."""
    return v if str(v).startswith("-") else "+" + str(v)


def rawcode_hex(rid):
    try:
        b = rid.encode("latin-1")
    except UnicodeEncodeError:
        return None
    return "$%08X" % int.from_bytes(b, "big") if len(b) == 4 else None


QSS = """
* { font-family: "%(body)s", "%(sym)s"; font-size: 14px; color: %(text)s; }
QMainWindow, #root { background: qradialgradient(cx:0.5, cy:-0.1, radius:1.1, fx:0.5, fy:-0.1,
                      stop:0 #3a2a14, stop:0.55 #16110b, stop:1 #0c0a07); }
QToolTip { background: #1d160c; color: %(text)s; border: 1px solid %(golddk)s; padding: 4px; }
QMenu { background: #17110a; color: %(text)s; border: 1px solid %(golddk)s; padding: 4px; }
QMenu::item { padding: 6px 18px; }
QMenu::item:selected { background: #3a2a12; color: %(gold2)s; }
#hdr { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #2a1f10, stop:1 #17120a);
       border-bottom: 2px solid #6b5426; }
#appTitle { font-family: "%(title)s", "%(sym)s"; font-size: 22px; font-weight: 700; color: %(gold)s; letter-spacing: 1px; }
#appSub { color: #a8946a; font-size: 13px; }
#mapBox { border: 1px solid #6b5426; background: #0e0b07; border-radius: 3px; padding: 6px 12px; color: #cdbb8f; }
#mapBox[drag="true"] { border: 2px dashed %(gold)s; background: #241a0b; }
QPushButton { font-family: "%(label)s", "%(sym)s"; font-size: 15px; font-weight: 600; color: #e6c76a; background: #1c150b;
              border: 1px solid %(golddk)s; border-radius: 3px; padding: 8px 14px; }
QPushButton:hover { background: #2a1f0e; border-color: %(gold2)s; color: %(gold)s; }
QPushButton:pressed { background: #120d07; }
QPushButton:disabled { color: #5d5032; border-color: #3d3017; background: #15100a; }
QPushButton#gold { color: #1a1207; font-size: 16px; font-weight: 700; padding: 9px 22px;
                   background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #f6d77a, stop:1 #b8862b);
                   border: 1px solid #f9e3a1; }
QPushButton#gold:hover { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #ffe594, stop:1 #c99634); }
QPushButton#gold:disabled { color: #6b5a30; background: #3a2e17; border-color: #5a4620; }
QPushButton#small { font-size: 13px; padding: 4px 10px; }
QPushButton#toggle { font-size: 14px; padding: 6px 10px; }
QPushButton#toggle:checked { color: %(gold)s; background: #2a1f0e; border-color: %(gold2)s; }
QCheckBox { font-family: "%(label)s", "%(sym)s"; font-size: 14px; color: #cdbb8f; spacing: 6px; background: transparent; }
QCheckBox::indicator { width: 14px; height: 14px; border: 1px solid %(golddk)s; background: #0a0805; border-radius: 2px; }
QCheckBox::indicator:checked { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #f6d77a, stop:1 #b8862b);
                               border-color: #f9e3a1; image: none; }
#corner { background: transparent; border: none; }
QToolButton#optBtn { font-family: "%(label)s", "%(sym)s"; font-size: 14px; color: #cdbb8f; background: #17120a;
                     border: 1px solid #5a4620; border-radius: 3px; padding: 6px 10px; }
QToolButton#optBtn:hover { color: %(gold)s; border-color: %(gold2)s; }
QToolButton#optBtn::menu-indicator { image: none; width: 0; }
QMenu { font-family: "%(label)s", "%(sym)s"; font-size: 14px; color: #cdbb8f; background: #120e09; border: 1px solid %(golddk)s; padding: 4px; }
QMenu::item { padding: 6px 28px 6px 28px; border-radius: 2px; }
QMenu::item:selected { background: #3d2c12; color: %(gold)s; }
QMenu::item:disabled { color: #6b5a30; }
QMenu::separator { height: 1px; background: #3a2d15; margin: 4px 6px; }
QMenu::indicator { width: 12px; height: 12px; left: 7px; border: 1px solid %(golddk)s; background: #0a0805; border-radius: 2px; }
QMenu::indicator:checked { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #f6d77a, stop:1 #b8862b); border-color: #f9e3a1; }
QTabWidget::pane { border: none; border-top: 1px solid %(line)s; }
QTabBar { qproperty-drawBase: 0; }
QTabBar::tab { font-family: "%(label)s", "%(sym)s"; font-size: 15px; font-weight: 600; color: #9c8a62; background: transparent;
               padding: 8px 12px; margin-right: 2px; border: 1px solid transparent; border-bottom: none;
               border-top-left-radius: 4px; border-top-right-radius: 4px; }
QTabBar::tab:hover { color: #d9c08a; }
QTabBar::tab:selected { color: %(gold)s; border-color: #6b5426; border-top: 2px solid %(gold2)s;
                        background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #2d2212, stop:1 #1a140b); }
QLineEdit { background: #0a0805; border: 1px solid #5a4620; border-radius: 3px; padding: 6px 9px; color: %(text)s;
            selection-background-color: #6b5426; }
QLineEdit:focus { border-color: %(gold2)s; }
QComboBox { background: #0a0805; border: 1px solid #5a4620; border-radius: 3px; padding: 4px 8px; color: #cdbb8f; }
QComboBox QAbstractItemView { background: #120e09; border: 1px solid %(golddk)s; selection-background-color: #3d2c12; }
#leftPanel { border: 1px solid %(line)s; background: rgba(18,14,9,215); border-radius: 4px; }
#leftTop { border-bottom: 1px solid #3a2d15; }
#leftFoot { border-top: 1px solid #3a2d15; color: %(muted)s; font-size: 12px; padding: 6px 10px; }
QListView { background: transparent; border: none; outline: 0; }
#cardOuter { border: 1px solid %(golddk)s; border-radius: 4px; background: #110d08; }
#cardInner { border: 1px solid %(line)s; background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #1d160c, stop:1 #110d08); }
#orn { color: %(gold2)s; font-size: 14px; background: transparent; }
#portrait { border: 2px solid %(gold2)s; font-family: "%(title)s", "%(sym)s"; font-size: 34px; font-weight: 700; color: white; }
#nameLbl { font-size: 26px; font-weight: 700; color: %(gold)s; background: transparent; }
#subLbl { color: #a8946a; font-size: 14px; background: transparent; }
#descLbl { color: #cbbf9f; font-size: 14px; background: transparent; }
#rawBadge { font-family: "%(mono)s", "%(sym)s"; font-size: 12px; color: %(gold)s; background: #2a1f0e; border: 1px solid #6b5426;
            border-radius: 2px; padding: 1px 6px; }
#heroBadge { font-family: "%(title)s", "%(sym)s"; font-size: 11px; font-weight: 700; color: #1a1207; background: #d9b04f;
             border-radius: 2px; padding: 1px 6px; }
#sep { background: %(line)s; max-height: 1px; min-height: 1px; }
#stat { border: 1px solid #3d3017; background: #0d0a06; border-radius: 2px; }
#statK { color: %(muted)s; font-size: 12px; background: transparent; }
#statV { color: %(text)s; font-size: 18px; font-weight: 700; background: transparent; }
#secTitle { font-family: "%(label)s", "%(sym)s"; font-size: 15px; font-weight: 700; color: %(gold2)s; letter-spacing: 1px;
            background: transparent; }
#chip { border: 1px solid #3d3017; background: #0d0a06; border-radius: 2px; }
#chipIcon { border: 1px solid #5a4a2c; background: #000; }
#chip[hero="true"] { border-color: %(golddk)s; background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #241a0b, stop:1 #0d0a06); }
#chip[link="true"]:hover { border-color: %(gold)s; background: #2a1f0e; }
#chipRid { font-family: "%(mono)s", "%(sym)s"; font-size: 12px; color: #efe3c4; background: #5a4a2c; border-radius: 2px; padding: 1px 6px; }
#chip[hero="true"] #chipRid { color: #1a1207; background: %(gold2)s; }
#chipName { font-weight: 700; color: %(text)s; background: transparent; }
#chipDesc { font-size: 12px; color: #9c8c68; background: transparent; }
#empty { color: %(muted)s; font-size: 16px; background: transparent; }
QPlainTextEdit, QTreeWidget { background: #0b0906; border: 1px solid %(line)s; border-radius: 3px;
                              selection-background-color: #5a4620; selection-color: white; }
QPlainTextEdit { font-family: "%(mono)s", "%(sym)s"; font-size: 13px; color: #d8ccab; }
#logView { font-size: 13px; }
QTreeWidget { alternate-background-color: #100c08; font-size: 13px; }
QTreeWidget::item { padding: 3px 2px; }
QTreeWidget::item:selected { background: #3d2c12; color: %(gold)s; }
QHeaderView::section { background: #1a140b; color: %(gold2)s; font-family: "%(label)s", "%(sym)s"; font-size: 14px;
                       border: none; border-right: 1px solid #3a2d15; border-bottom: 1px solid %(line)s; padding: 5px 8px; }
QScrollBar:vertical { background: #0d0a06; width: 11px; margin: 0; border-left: 1px solid #2a2012; }
QScrollBar:horizontal { background: #0d0a06; height: 11px; margin: 0; border-top: 1px solid #2a2012; }
QScrollBar::handle { background: #5a4620; border-radius: 4px; min-height: 30px; min-width: 30px; margin: 2px; }
QScrollBar::handle:hover { background: %(golddk)s; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: none; }
QScrollArea { background: transparent; border: none; }
#scrollBody { background: transparent; }
#footer { border-top: 1px solid #3a2d15; background: #0e0b07; }
#footer QLabel { color: #7f7050; font-size: 12px; background: transparent; }
#footer QLabel#ok { color: #8fbf6a; }
#footer QLabel#dirtyLbl { color: #ffb347; font-weight: 700; }
QProgressBar { border: 1px solid #5a4620; background: #0a0805; border-radius: 2px; max-height: 8px; min-width: 120px; }
QProgressBar::chunk { background: %(gold2)s; }
#searchInfo { color: %(muted)s; background: transparent; }
QLineEdit[changed="true"] { border: 1px solid %(gold)s; background: #33250c; color: #fff3d6; }
#editKey { color: #cdbb8f; font-size: 13px; background: transparent; }
#editKey[changed="true"] { color: %(gold)s; font-weight: 700; }
#editFid { font-family: "%(mono)s", "%(sym)s"; font-size: 11px; color: #7f7050; background: transparent; }
#editErr { color: #ff8a70; font-size: 13px; background: #2a120b; border: 1px solid #6b2a1a; border-radius: 3px; padding: 5px 8px; }
#editNote { color: #a8946a; font-size: 12px; background: transparent; }
#dirtyLbl { color: #ffb347; font-weight: 700; }
QPushButton#undo { font-size: 13px; padding: 2px 6px; min-width: 24px; }
QTableWidget { background: #0b0906; border: 1px solid %(line)s; gridline-color: #2a2012; font-size: 13px;
               alternate-background-color: #100c08; selection-background-color: #3d2c12; }
QTableWidget QLineEdit { padding: 1px 4px; }
QSpinBox { background: #0a0805; border: 1px solid #5a4620; border-radius: 3px; padding: 3px 6px; color: %(text)s; }
""" % dict(sym=F_SYM, body=F_BODY, label=F_LABEL, title=F_TITLE, mono=F_MONO, text=TEXT, gold=GOLD, gold2=GOLD2,
           golddk=GOLD_DK, line=LINE, muted=MUTED) + eui.EDIT_QSS


# ---------------------------------------------------------------------------- widget nho
class Crest(QWidget):
    """Huy hieu hinh thoi vang chu 'W'."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(60, 60)

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = self.rect().center()
        r = 25
        poly = QPolygon([c + QPoint(0, -r), c + QPoint(r, 0), c + QPoint(0, r), c + QPoint(-r, 0)])
        p.setPen(QPen(QColor(201, 162, 74, 70), 7))
        p.drawPolygon(poly)
        p.setPen(QPen(QColor(GOLD2), 2))
        p.setBrush(QColor("#24190b"))
        p.drawPolygon(poly)
        p.setPen(QColor(GOLD))
        p.setFont(mkfont(F_TITLE, 23, True))
        p.drawText(self.rect(), Qt.AlignCenter, "W")


from PySide6.QtCore import QPoint  # noqa: E402  (dung trong Crest)


def lbl(text="", name=None, wrap=False, rich=False):
    w = QLabel(text)
    if name:
        w.setObjectName(name)
    if wrap:
        w.setWordWrap(True)
    w.setTextFormat(Qt.RichText if rich else Qt.PlainText)
    return w


def clear_layout(lay):
    while lay.count():
        it = lay.takeAt(0)
        w = it.widget()
        if w is not None:
            w.hide()             # an ngay (deleteLater chi chay khi ve vong lap chinh)
            w.setParent(None)
            w.deleteLater()
        elif it.layout() is not None:
            clear_layout(it.layout())


def repolish(w):
    w.style().unpolish(w)
    w.style().polish(w)
    w.update()


class IconProvider:
    """Giai ma icon luoi (chi khi can ve) + cache QPixmap theo (duong dan, co).
    Nguon: bytes lay tu map (res.icon_data) -> goi icon goc dong goi san (wc3_builtin) -> None (dung chu cai)."""

    def __init__(self):
        self.map_data = {}
        self._img = {}      # path_lower -> QImage goc | None
        self._pm = {}       # (path_lower, size) -> QPixmap | None
        self.decoded = 0

    def set_map(self, icon_data):
        self.map_data = icon_data or {}
        self._img.clear()
        self._pm.clear()

    def source(self, path):
        """-> 'map' | 'bundled' | 'missing' | None (khong co duong dan). Khong giai ma anh."""
        if not path:
            return None
        k = wi.norm_path(path).lower()
        if k in self.map_data:
            return "map"
        if wb.has_icon(path):
            return "bundled"
        return "missing"

    def _image(self, path):
        k = wi.norm_path(path).lower()
        if k in self._img:
            return self._img[k]
        d = wi.resolve(path, self.map_data)[1]
        img = None
        if d:
            try:
                im = wi.decode_icon(d)
                raw = im.tobytes("raw", "RGBA")
                img = QImage(raw, im.width, im.height, 4 * im.width, QImage.Format_RGBA8888).copy()
                self.decoded += 1
            except Exception:
                img = None
        self._img[k] = img
        return img

    def pixmap(self, path, size):
        if not path:
            return None
        key = (wi.norm_path(path).lower(), size)
        if key in self._pm:
            return self._pm[key]
        img = self._image(path)
        pm = QPixmap.fromImage(img.scaled(size, size, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)) if img else None
        self._pm[key] = pm
        return pm


ICONS = IconProvider()


def icon_label(path, size, name="chipIcon"):
    pm = ICONS.pixmap(path, size)
    if pm is None:
        return None
    w = QLabel()
    w.setObjectName(name)
    w.setPixmap(pm)
    w.setFixedSize(size + 2, size + 2)
    w.setAlignment(Qt.AlignCenter)
    return w


class Chip(QFrame):
    """The ability: [icon] [RAWID] Ten + mo ta ngan. Bam -> nhay toi ability do."""
    clicked = Signal(str)

    def __init__(self, rid, name, desc, hero=False, link=True, parent=None, icon=None):
        super().__init__(parent)
        self.rid = rid
        self.setObjectName("chip")
        self.setProperty("hero", "true" if hero else "false")
        self.setProperty("link", "true" if link else "false")
        if link:
            self.setCursor(Qt.PointingHandCursor)
            self.setToolTip("Bấm để mở ability %s" % rid)
        h = QHBoxLayout(self)
        h.setContentsMargins(8, 7, 8, 7)
        h.setSpacing(10)
        il = icon_label(icon, 32) if icon else None
        if il is not None:
            h.addWidget(il, 0, Qt.AlignTop)
        r = lbl(rid, "chipRid")
        r.setAlignment(Qt.AlignCenter)
        r.setFixedHeight(20)
        h.addWidget(r, 0, Qt.AlignTop)
        v = QVBoxLayout()
        v.setSpacing(1)
        nm = lbl(name or "(không tên)", "chipName", wrap=True)
        nm.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        v.addWidget(nm)
        if desc:
            d = lbl(desc, "chipDesc", wrap=True)
            d.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            v.addWidget(d)
        v.addStretch(1)
        h.addLayout(v, 1)
        self.link = link

    def mousePressEvent(self, ev):
        if self.link and ev.button() == Qt.LeftButton:
            self.clicked.emit(self.rid)
        super().mousePressEvent(ev)


class AttrBar(QFrame):
    """Thanh STR/AGI/INT: nen to mau theo ty le so voi chi so lon nhat."""

    COLORS = {"STR": ("#3a1410", "#7a2a1c", "#8a3324", "#ff9a7a"),
              "AGI": ("#10301c", "#1f6a3a", "#2b7a45", "#7fe0a0"),
              "INT": ("#10223a", "#1f4f86", "#2c5f9a", "#8cc4ff")}

    def __init__(self, key, value_text, ratio, primary, parent=None):
        super().__init__(parent)
        bg, fill, border, fg = self.COLORS[key]
        ratio = max(0.02, min(1.0, ratio))
        a = min(0.999, ratio)
        self.setStyleSheet(
            "QFrame{border:1px solid %s;border-radius:2px;background:qlineargradient(x1:0,y1:0,x2:1,y2:0,"
            "stop:0 %s, stop:%.3f %s, stop:%.3f %s, stop:1 %s);}" % (border, fill, a, fill, min(1, a + 0.001), bg, bg))
        h = QHBoxLayout(self)
        h.setContentsMargins(12, 7, 12, 7)
        k = QLabel(key)
        k.setStyleSheet("border:none;background:transparent;color:%s;font-family:'%s';font-size:15px;font-weight:700"
                        % (fg, F_TITLE))
        v = QLabel(value_text + ("  · chính" if primary else ""))
        v.setStyleSheet("border:none;background:transparent;color:%s;font-size:16px;font-weight:%d"
                        % ("#fff3d6" if primary else "#e6dcc0", 700 if primary else 500))
        h.addWidget(k)
        h.addStretch(1)
        h.addWidget(v)


# ---------------------------------------------------------------------------- danh sach ben trai
ROLE_REC = Qt.UserRole + 1


class RecordModel(QAbstractListModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.rows = []

    def set_rows(self, rows):
        self.beginResetModel()
        self.rows = rows
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def data(self, idx, role=Qt.DisplayRole):
        if not idx.isValid():
            return None
        r = self.rows[idx.row()]
        if role == Qt.DisplayRole:
            return r["name"] or r["id"]
        if role == Qt.ToolTipRole:
            return "%s  %s" % (r["id"], r["name"])
        if role == ROLE_REC:
            return r
        return None


class RecordDelegate(QStyledItemDelegate):
    H = 49

    def __init__(self, kind, parent=None):
        super().__init__(parent)
        self.kind = kind
        self.f_name = mkfont(F_BODY, 15, weight=QFont.Medium)
        self.f_sub = mkfont(F_BODY, 12)
        self.f_ico = mkfont(F_TITLE, 16, True)
        self.f_ico_vn = mkfont(F_LABEL, 17, True)
        self.f_tag = mkfont(F_TITLE, 10, True)

    def sizeHint(self, opt, idx):
        return QSize(200, self.H)

    def subline(self, r):
        if self.kind == "unit":
            n = len(r.get("abilities") or []) + len(r.get("hero_abilities") or [])
            st = r.get("stats", {})
            parts = [r["id"], "%d ability" % n]
            if r.get("hero") and st.get("primary"):
                parts.append(str(st["primary"]))
            elif st.get("hp"):
                parts.append("HP %s" % wl.fmt_num(st["hp"]))
            return " · ".join(parts)
        d = " ".join(wl.clean_text(r.get("description", ""), " ").split())
        return r["id"] + (" · " + d if d else "")

    def paint(self, p, opt, idx):
        r = idx.data(ROLE_REC)
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        rc = opt.rect
        sel = bool(opt.state & QStyle_State_Selected())
        hover = bool(opt.state & QStyle_State_MouseOver())
        if sel:
            from PySide6.QtGui import QLinearGradient
            g = QLinearGradient(rc.left(), 0, rc.right(), 0)
            g.setColorAt(0, QColor("#3d2c12"))
            g.setColorAt(1, QColor("#1a140b"))
            p.fillRect(rc, g)
            p.fillRect(QRect(rc.left(), rc.top(), 3, rc.height()), QColor(GOLD))
        elif hover:
            p.fillRect(rc, QColor(42, 31, 14, 120))
        p.setPen(QColor("#22190d"))
        p.drawLine(rc.left(), rc.bottom(), rc.right(), rc.bottom())
        # icon
        ico = QRect(rc.left() + 12, rc.top() + 7, 34, 34)
        hero = bool(r.get("hero"))
        border = {"unit": GOLD_DK if hero else "#5a4a2c", "item": "#4f7a3a", "ability": "#3d5f8a"}[self.kind]
        from PySide6.QtGui import QLinearGradient
        g = QLinearGradient(ico.topLeft(), ico.bottomRight())
        g.setColorAt(0, QColor({"unit": "#3b2b12", "item": "#1f3315", "ability": "#16263d"}[self.kind]))
        g.setColorAt(1, QColor("#120d07"))
        pm = ICONS.pixmap(r.get("icon"), 34) if r.get("icon") else None
        if pm is not None:
            p.drawPixmap(ico, pm)
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(GOLD if sel else border), 1))
            p.drawRect(ico.adjusted(0, 0, -1, -1))
        else:
            p.setBrush(g)
            p.setPen(QPen(QColor(border), 1))
            p.drawRoundedRect(ico.adjusted(0, 0, -1, -1), 2, 2)
            ch = initial_letter(r.get("name") or r["id"])
            p.setFont(self.f_ico if is_latin_plain(ch) else self.f_ico_vn)
            p.setPen(QColor(GOLD if (hero or self.kind != "unit") else "#cdbb8f"))
            p.drawText(ico, Qt.AlignCenter, ch)
        # tag HERO
        right = rc.right() - 12
        if hero:
            fm = QFontMetrics(self.f_tag)
            tw = fm.horizontalAdvance("HERO") + 12
            tr = QRect(right - tw, rc.top() + (rc.height() - 16) // 2, tw, 16)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#d9b04f"))
            p.drawRoundedRect(tr, 2, 2)
            p.setFont(self.f_tag)
            p.setPen(QColor("#1a1207"))
            p.drawText(tr, Qt.AlignCenter, "HERO")
            right = tr.left() - 8
        # text
        tx = ico.right() + 12
        p.setFont(self.f_name)
        p.setPen(QColor(GOLD if sel else TEXT))
        fm = QFontMetrics(self.f_name)
        name = strip_wc3_color(r.get("name") or "(không tên)")
        p.drawText(QRect(tx, rc.top() + 6, right - tx, 20), Qt.AlignLeft | Qt.AlignVCenter,
                   fm.elidedText(name, Qt.ElideRight, right - tx))
        p.setFont(self.f_sub)
        p.setPen(QColor(MUTED))
        fm = QFontMetrics(self.f_sub)
        p.drawText(QRect(tx, rc.top() + 26, right - tx, 17), Qt.AlignLeft | Qt.AlignVCenter,
                   fm.elidedText(self.subline(r), Qt.ElideRight, right - tx))
        p.restore()


def QStyle_State_Selected():
    from PySide6.QtWidgets import QStyle
    return QStyle.State_Selected


def QStyle_State_MouseOver():
    from PySide6.QtWidgets import QStyle
    return QStyle.State_MouseOver


# ---------------------------------------------------------------------------- tab object (Unit/Item/Ability)
COMPACT_W = 1200      # cua so hep hon (vd 1920x1080 @150% = 1280, 1366 @125%...) -> cot trai/phai gon lai


class ObjectTab(QWidget):
    jump_ability = Signal(str)
    jump_unit = Signal(str)
    jump_obj = Signal(str, str)      # (kind w3u/w3t/w3a, id): mo object o tab cua no (giu che do xem/sua)
    find_in_script = Signal(str)
    edited = Signal()
    open_ability_edit = Signal(str)
    edit_toggled = Signal(bool)

    TITLES = {"unit": "unit", "item": "item", "ability": "ability"}

    def __init__(self, kind, parent=None):
        super().__init__(parent)
        self.kind = kind
        self.all = []
        self.ctx = {}
        self.edit_mode = False
        self.edit_level = 1
        self.edit_filter = ""
        self._rows = {}         # (kind, oid, fid, level) -> (nhan, o nhap, nut hoan tac, tooltip)
        self._cur_rec = None
        self._shown_key = None
        self._binds = []        # (key, ham cap nhat) cua cac o sua dang hien
        self._widgets = {}      # key -> widget nhap (kiem thu / nhay toi field)
        self._dyn = []          # ham ve lai phan dong (tong chi so, goi y tooltip...)
        self.grid = self.quick = self.drawer = None
        self.upd_desc = None
        self._mini = None
        self._compact = False
        h = QHBoxLayout(self)
        h.setContentsMargins(22, 14, 22, 12)
        h.setSpacing(18)
        # ---- ben trai
        left = QFrame()
        left.setObjectName("leftPanel")
        left.setFixedWidth(400)
        self.left = left
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        lv.setSpacing(0)
        top = QFrame()
        top.setObjectName("leftTop")
        tl = QHBoxLayout(top)
        tl.setContentsMargins(10, 10, 10, 10)
        tl.setSpacing(8)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Tìm %s theo ID, tên, mô tả…" % self.TITLES[kind])
        self.search.setClearButtonEnabled(True)
        self._filter_timer = QTimer(self)
        self._filter_timer.setSingleShot(True)
        self._filter_timer.setInterval(60)
        self._filter_timer.timeout.connect(lambda: self.refilter())
        self.search.textChanged.connect(lambda _: self._filter_timer.start())   # loc ngay khi go (gom phim nhanh)
        tl.addWidget(self.search, 1)
        self.hero_btn = None
        if kind == "unit":
            self.hero_btn = QPushButton("✓ Chỉ hero")
            self.hero_btn.setObjectName("toggle")
            self.hero_btn.setCheckable(True)
            self.hero_btn.toggled.connect(self._hero_toggled)
            tl.addWidget(self.hero_btn)
        lv.addWidget(top)
        self.model = RecordModel(self)
        self.view = QListView()
        self.view.setModel(self.model)
        self.view.setItemDelegate(RecordDelegate(kind, self.view))
        self.view.setUniformItemSizes(True)
        self.view.setMouseTracking(True)
        self.view.setSelectionMode(QAbstractItemView.SingleSelection)
        self.view.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.view.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.view.selectionModel().currentChanged.connect(lambda cur, prev: self.show_detail(cur.data(ROLE_REC)))
        lv.addWidget(self.view, 1)
        foot = QFrame()
        foot.setObjectName("leftFoot")
        fl = QHBoxLayout(foot)
        fl.setContentsMargins(10, 4, 8, 4)
        self.count_lbl = lbl("", None)
        self.count_lbl.setStyleSheet("color:%s;font-size:12px;background:transparent" % MUTED)
        fl.addWidget(self.count_lbl, 1)
        fl.addWidget(lbl("sắp xếp:", None))
        self.sort = QComboBox()
        self.sort.addItems(["ID", "Tên"] + (["Số ability"] if kind == "unit" else []))
        self.sort.currentIndexChanged.connect(lambda _: self.refilter())
        fl.addWidget(self.sort)
        lv.addWidget(foot)
        h.addWidget(left)
        # ---- ben phai: the chi tiet
        outer = QFrame()
        outer.setObjectName("cardOuter")
        ol = QVBoxLayout(outer)
        ol.setContentsMargins(4, 4, 4, 4)
        inner = QFrame()
        inner.setObjectName("cardInner")
        ol.addWidget(inner)
        il = QVBoxLayout(inner)
        il.setContentsMargins(0, 0, 0, 0)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setFrameShape(QFrame.NoFrame)
        body = QWidget()
        body.setObjectName("scrollBody")
        self.body = QVBoxLayout(body)
        self.body.setContentsMargins(20, 18, 16, 18)
        self.body.setSpacing(0)
        self.scroll.setWidget(body)
        il.addWidget(self.scroll)
        self.orn = []
        for _ in range(2):
            o = lbl("❖", "orn")
            o.setParent(inner)
            self.orn.append(o)
        self.inner = inner
        inner.installEventFilter(self)
        h.addWidget(outer, 1)
        # ---- cot phai cua trang sua: [Ky nang / Sua nhanh | Thay doi]
        self.diff = eui.DiffPanel(lambda: self._logic() if self.ctx.get("editor") is not None else None,
                                  {"pixmap": lambda k, o, n: self._pixmap_of(k, o, n)})
        self.side = eui.SideColumn(self.diff, {"unit": "Kỹ năng", "item": None, "ability": "Sửa nhanh"}[kind])
        self.side.setFixedWidth(350)
        self.side.hide()
        h.addWidget(self.side)
        self.show_empty()

    def eventFilter(self, obj, ev):
        if obj is self.inner and ev.type() in (QEvent.Resize, QEvent.Show):
            w = self.inner.width()
            self.orn[0].adjustSize()
            self.orn[1].adjustSize()
            self.orn[0].move(5, 1)
            self.orn[1].move(w - self.orn[1].width() - 5, 1)
            for o in self.orn:
                o.raise_()
        return super().eventFilter(obj, ev)

    # ---- du lieu
    def set_data(self, records, ctx):
        self.all = list(records)
        self.ctx = ctx
        self._shown_key = None
        self._cur_rec = None
        self.refilter(select_first=True)

    def _hero_toggled(self, on):
        self.hero_btn.setText("✓ Chỉ hero" if on else "Chỉ hero")
        self.refilter(select_first=True)

    def refilter(self, select_first=False, keep_id=None):
        cur = self.view.currentIndex().data(ROLE_REC)
        keep_id = keep_id or (cur["id"] if cur else None)
        recs = self.all
        if self.hero_btn is not None and self.hero_btn.isChecked():
            recs = [r for r in recs if r.get("hero")]
        q = self.search.text().strip().lower()
        if q:
            recs = [r for r in recs if q in r["id"].lower() or q in (r["name"] or "").lower()
                    or q in (r.get("description") or "").lower()]
        s = self.sort.currentText()
        if s == "Tên":
            recs = sorted(recs, key=lambda r: (strip_wc3_color(r["name"]).lower(), r["id"]))
        elif s == "Số ability":
            recs = sorted(recs, key=lambda r: (-(len(r.get("abilities") or []) + len(r.get("hero_abilities") or [])), r["id"]))
        self.model.set_rows(recs)
        n_all = len(self.all)
        if self.kind == "unit":
            nh = sum(1 for r in self.all if r.get("hero"))
            self.count_lbl.setText("%d hiển thị · %d hero / %d unit" % (len(recs), nh, n_all))
        else:
            self.count_lbl.setText("%d / %d %s" % (len(recs), n_all, self.kind))
        row = 0
        if keep_id:
            for i, r in enumerate(recs):
                if r["id"] == keep_id:
                    row = i
                    break
        if recs:
            self.view.setCurrentIndex(self.model.index(row, 0))
            self.view.scrollTo(self.model.index(row, 0), QAbstractItemView.PositionAtCenter)
        else:
            self.show_empty("Không có %s nào khớp bộ lọc." % self.kind if self.all else None)
        return len(recs)

    def select_id(self, rid):
        idx = next((i for i, r in enumerate(self.model.rows) if r["id"] == rid), None)
        if idx is None:
            if not any(r["id"] == rid for r in self.all):
                return False
            self.search.blockSignals(True)
            self.search.clear()
            self.search.blockSignals(False)
            if self.hero_btn is not None and self.hero_btn.isChecked():
                self.hero_btn.blockSignals(True)
                self.hero_btn.setChecked(False)
                self.hero_btn.setText("Chỉ hero")
                self.hero_btn.blockSignals(False)
            self.refilter(keep_id=rid)
            return True
        self.view.setCurrentIndex(self.model.index(idx, 0))
        self.view.scrollTo(self.model.index(idx, 0), QAbstractItemView.PositionAtCenter)
        return True

    def current(self):
        return self.view.currentIndex().data(ROLE_REC)

    # ---- the chi tiet
    def show_empty(self, msg=None):
        clear_layout(self.body)
        self.body.addStretch(1)
        e = lbl(msg or "Kéo-thả file map .w3x / .w3m vào cửa sổ\nhoặc bấm “Chọn map” rồi “⚔ Phân tích”.", "empty")
        e.setAlignment(Qt.AlignCenter)
        self.body.addWidget(e)
        self.body.addStretch(2)

    def _section(self, text):
        self.body.addSpacing(16)
        self.body.addWidget(lbl("❖ " + text, "secTitle", wrap=True))
        self.body.addSpacing(7)

    def _chip_grid(self, pairs, hero):
        g = QGridLayout()
        g.setHorizontalSpacing(8)
        g.setVerticalSpacing(8)
        abil = self.ctx.get("abil_by_id", {})
        for i, (rid, name) in enumerate(pairs):
            rec = abil.get(rid)
            if rec:
                d = " ".join(wl.clean_text(rec.get("description", ""), " ").split())
                d = d[:150] + "…" if len(d) > 150 else d
                if not d and rid in wl.BUILTIN_ABILITY_NAMES:
                    d = "(ability gốc của game)"
            else:
                st = wb.stock_record("ability", rid)
                if st:
                    d = " ".join(wl.clean_text(st.get("uber") or st.get("desc") or st.get("tip") or "", " ").split())
                    d = d[:150] + "…" if len(d) > 150 else d
                    d = d or "(ability gốc của game)"
                else:
                    d = "(ability gốc của game)" if rid in wl.BUILTIN_ABILITY_NAMES else "(không có trong danh sách ability)"
            c = Chip(rid, strip_wc3_color(name), d, hero=hero, link=rec is not None,
                     icon=(rec or {}).get("icon") or wl.clean_art((wb.stock_record("ability", rid) or {}).get("art")))
            c.clicked.connect(self.jump_ability.emit)
            g.addWidget(c, i // 2, i % 2)
        g.setColumnStretch(0, 1)
        g.setColumnStretch(1, 1)
        self.body.addLayout(g)

    def _unit_chip_grid(self, units):
        g = QGridLayout()
        g.setHorizontalSpacing(8)
        g.setVerticalSpacing(8)
        for i, u in enumerate(units[:40]):
            c = Chip(u["id"], strip_wc3_color(u["name"]), "HERO" if u.get("hero") else "", hero=bool(u.get("hero")),
                     icon=u.get("icon"))
            c.setToolTip("Bấm để mở unit %s" % u["id"])
            c.clicked.connect(self.jump_unit.emit)
            g.addWidget(c, i // 3, i % 3)
        for k in range(3):
            g.setColumnStretch(k, 1)
        self.body.addLayout(g)
        if len(units) > 40:
            self.body.addWidget(lbl("… và %d unit khác" % (len(units) - 40), "subLbl"))

    # ---- "Dùng bởi": unit / hero / item co ability nay (bam -> mo object do)
    def users_of(self, aid):
        """[(kind, rec)]: item (iabi), unit / hero (uabi, uhab) dung ability aid."""
        recs = self.ctx.get("recs") or {}
        out = []
        if self.ctx.get("editor") is not None:
            for k, rid in self._logic().ability_users(aid):
                rec = recs.get(k, {}).get(rid)
                if rec is not None:
                    out.append((k, rec))
        else:
            out = [("w3u", u) for u in self.ctx.get("ability_users", {}).get(aid, [])]
        order = {"w3u": 0, "w3t": 1}
        out.sort(key=lambda x: (0 if x[0] == "w3u" and x[1].get("hero") else 1 + order.get(x[0], 2), x[1]["id"]))
        return out

    def goto(self, kind, rid):
        self.jump_obj.emit(kind, rid)

    def users_links_html(self, aid, users=None, limit=8):
        users = self.users_of(aid) if users is None else users
        parts = ["<a href='%s:%s' style='color:%s;text-decoration:underline'>%s</a>" % (k, u["id"], GOLD, html.escape(u["id"]))
                 for k, u in users[:limit]]
        return ", ".join(parts) + ("…" if len(users) > limit else "")

    def _used_by_section(self, aid):
        users = self.users_of(aid)
        self._section("DÙNG BỞI · %d" % len(users))
        if not users:
            self.body.addWidget(lbl("Không unit / hero / item nào gán sẵn ability này (có thể được thêm bằng trigger).",
                                    "subLbl", wrap=True))
            return
        chips = []
        self.used_by_chips = {}
        for k, u in users[:60]:
            typ = "Item" if k == "w3t" else ("Hero" if u.get("hero") else "Unit")
            c = Chip(u["id"], strip_wc3_color(u.get("name") or ""), typ, hero=bool(u.get("hero")), icon=u.get("icon"))
            c.setToolTip("Bấm để mở %s %s ở tab %s" % (typ.lower(), u["id"], "Item" if k == "w3t" else "Unit"))
            c.clicked.connect(lambda _rid, kk=k, rr=u["id"]: self.goto(kk, rr))
            self.used_by_chips[u["id"]] = c
            chips.append(c)
        self.body.addWidget(eui.ResponsiveGrid(chips, min_w=210, max_cols=3, spacing=8))
        if len(users) > 60:
            self.body.addWidget(lbl("… và %d object khác" % (len(users) - 60), "subLbl"))

    def _desc_html(self, text):
        lines = [ln for ln in wl.clean_text(text or "").split("\n")]
        out = []
        for ln in lines:
            e = html.escape(ln)
            if re.match(r"^\s*\[[^\]]+\]", ln):
                e = re.sub(r"^(\s*\[[^\]]+\])", r'<span style="color:%s;font-weight:700">\1</span>' % GOLD, e)
            out.append(e)
        return "<br>".join(out)

    def _pixmap_of(self, kind, oid, size):
        r = (self.ctx.get("recs") or {}).get(kind, {}).get(oid)
        path = r.get("icon") if r else None
        return ICONS.pixmap(path, size) if path else None

    def _icon_info(self, r):
        path = r.get("icon")
        src = ICONS.source(path)
        txt = {None: "Icon: (không khai báo)",
               "map": "Icon trong map: %s",
               "bundled": "Icon gốc của game (gói đi kèm): %s",
               "missing": "Không tìm thấy icon: %s"}[src]
        w = eui.ElideLabel(txt % path if "%s" in txt else txt, "iconInfo")   # duong dan dai -> "…" (khong ep tran ngang)
        w.setStyleSheet("font-family:'%s';font-size:11px;color:#7f7050;background:transparent" % F_MONO)
        w.setToolTip(path or "")
        return w

    def show_detail(self, r, force=False):
        if not r:
            return
        key = (r.get("id"), self.edit_mode, self.edit_level, id(self.ctx.get("editor")))
        if not force and key == self._shown_key and self._cur_rec is r:
            return            # loc real-time: object dang hien khong doi -> khong ve lai
        if self._cur_rec is None or self._cur_rec.get("id") != r.get("id"):
            self.edit_level = 1
            key = (r.get("id"), self.edit_mode, 1, id(self.ctx.get("editor")))
        self._shown_key = key
        self._cur_rec = r
        clear_layout(self.body)
        self._rows = {}
        self.tbl = None
        self._binds, self._widgets, self._dyn = [], {}, []
        self.grid = self.quick = None
        self.upd_desc = None
        self._raw_box = None
        self._cnt_lbl = None
        self._revert_btn = None
        if self.drawer is not None:
            self.drawer.hide()
            self.drawer.setParent(None)
            self.drawer.deleteLater()
            self.drawer = None
        if self._mini and self._mini[0] and self.kind == "unit" and key[0] != getattr(self, "_mini_owner", None):
            self._mini = None
        self._mini_owner = r.get("id")
        self._apply_mode()
        if self.ctx.get("editor") is not None:
            self.ctx.setdefault("env", {})
            self.ctx["env"].update(pixmap=self._pixmap_of, wc3_html=wc3_color_html, strip=strip_wc3_color)
        kind = self.kind
        name = strip_wc3_color(r.get("name") or "(không tên)")
        # tieu de
        tt = QHBoxLayout()
        tt.setSpacing(16)
        pt = lbl(initial_letter(name), "portrait")
        pt.setAlignment(Qt.AlignCenter)
        pt.setFixedSize(80, 80)
        grad = {"unit": ("#5a4ad6", "#1b1240"), "item": ("#4f9a3a", "#14280c"), "ability": ("#3a7ad6", "#0f1f3d")}[kind]
        if kind == "unit" and not r.get("hero"):
            grad = ("#8a6b3c", "#2a1d0c")
        pt.setStyleSheet("#portrait{background:qradialgradient(cx:0.4,cy:0.35,radius:0.8,fx:0.4,fy:0.35,stop:0 %s,stop:1 %s);"
                         "font-family:'%s';}" % (grad[0], grad[1], title_font_family(initial_letter(name))))
        big = ICONS.pixmap(r.get("icon"), 76) if r.get("icon") else None
        if big is not None:
            pt.setText("")
            pt.setPixmap(big)
            pt.setStyleSheet("#portrait{background:#000;}")
        tt.addWidget(pt, 0, Qt.AlignTop)
        tv = QVBoxLayout()
        tv.setSpacing(3)
        sub = QHBoxLayout() if not self.edit_mode else eui.FlowLayout(None, 8, 4)
        sub.setSpacing(8)
        sub.addWidget(lbl(r["id"], "rawBadge"))
        hx = rawcode_hex(r["id"])
        kind_vn = {"unit": "Anh hùng" if r.get("hero") else "Unit", "item": "Vật phẩm", "ability": "Kỹ năng"}[kind]
        if kind == "unit" and r.get("hero"):
            sub.addWidget(lbl("HERO", "heroBadge"))
            kind_vn += " · %d kỹ năng hero" % len(r.get("hero_abilities") or [])
        sub.addWidget(lbl(kind_vn, "subLbl"))
        if hx:
            m = lbl(hx, "subLbl")
            m.setStyleSheet("font-family:'%s';font-size:12px;color:#7f7050" % F_MONO)
            m.setToolTip("Rawcode dạng số trong script JASS")
            sub.addWidget(m)
        if not self.edit_mode:
            sub.addStretch(1)
        if self.ctx.get("editor") is not None:
            nch = self.ctx["editor"].changed_count(wc3_edit.KIND_OF[kind], r["id"])
            if nch:
                cl_ = lbl("● %d thay đổi" % nch, "dirtyLbl")
                sub.addWidget(cl_)
            eb = QPushButton("✎ Chỉnh sửa" if not self.edit_mode else "✓ Đang sửa")
            eb.setObjectName("toggle")
            eb.setCheckable(True)
            eb.setChecked(self.edit_mode)
            eb.setToolTip("Bật/tắt chế độ sửa chỉ số của %s này" % self.TITLES[kind])
            eb.toggled.connect(self._toggle_edit)
            self.edit_btn = eb
            eb.setVisible(not self.edit_mode)      # che do sua: dung nut Xem | Chinh sua tren thanh tab
            sub.addWidget(eb)
        tv.addLayout(sub)
        nl = lbl(name, "nameLbl", wrap=True)
        nl.setStyleSheet("font-family:'%s','%s';" % (title_font_family(name), F_SYM))
        tv.addWidget(nl)
        tv.addWidget(self._icon_info(r))
        if kind == "unit":
            dl = lbl(" ".join(wl.clean_text(r.get("description", ""), " ").split()), "descLbl", wrap=True)
            if dl.text():
                tv.addWidget(dl)
        tv.addStretch(1)
        tt.addLayout(tv, 1)
        self.body.addLayout(tt)
        self.body.addSpacing(12)
        sep = QFrame()
        sep.setObjectName("sep")
        self.body.addWidget(sep)

        if self.edit_mode and self.ctx.get("editor") is not None:
            self._edit_body(r)
            self.body.addStretch(1)
            return
        if kind == "unit":
            self._unit_body(r)
        else:
            self._section("MÔ TẢ")
            d = lbl(self._desc_html(r.get("description")) or "<i>(không có mô tả)</i>", "descLbl", wrap=True, rich=True)
            d.setTextInteractionFlags(Qt.TextSelectableByMouse)
            d.setStyleSheet("font-size:15px;line-height:150%")
            self.body.addWidget(d)
        # dung trong script
        n, pat = self.ctx.get("script_refs", lambda rid: (0, ""))(r["id"])
        self._section("TRONG SCRIPT")
        row = QHBoxLayout()
        row.addWidget(lbl("Rawcode %s xuất hiện %d lần trong %s" % (r["id"], n, self.ctx.get("script_name") or "script"),
                          "subLbl"))
        row.addStretch(1)
        if n:
            b = QPushButton("Tìm trong Script ›")
            b.setObjectName("small")
            b.clicked.connect(lambda _=False, p=pat: self.find_in_script.emit(p))
            row.addWidget(b)
        self.body.addLayout(row)
        if kind == "ability":
            self._used_by_section(r["id"])
        self.body.addStretch(1)
        self.scroll.verticalScrollBar().setValue(0)


    # ---- che do sua (v4.4: layout o wc3_edit_ui, logic o wc3_edit_logic.EditLogic)
    def _toggle_edit(self, on):
        self.edit_toggled.emit(bool(on))

    def set_edit_mode(self, on):
        self.edit_mode = bool(on)
        QTimer.singleShot(0, self._rerender)

    def _apply_mode(self):
        on = bool(self.edit_mode and self.ctx.get("editor") is not None)
        w = self.window().width()
        self._compact = w < COMPACT_W
        if on:
            self.left.setFixedWidth(200 if self._compact else 250)
            self.side.setFixedWidth(300 if self._compact else 350)
        else:
            self.left.setFixedWidth(300 if self._compact else 400)
        self.side.setVisible(on)
        self.layout().setSpacing(12 if on else 18)
        self.layout().setContentsMargins(*((14, 12, 14, 10) if on else (22, 14, 22, 12)))
        if not on and self.drawer is not None:
            self.drawer.hide()

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        if (self.window().width() < COMPACT_W) != self._compact:
            QTimer.singleShot(0, self._rerender)

    def _rerender(self):
        if self._cur_rec is not None:
            pos = self.scroll.verticalScrollBar().value()
            self.show_detail(self._cur_rec, force=True)
            QApplication.processEvents()
            self.scroll.verticalScrollBar().setValue(pos)
        else:
            self._apply_mode()

    fmt_value = staticmethod(wc3_edit_logic.fmt_value)

    def _ekind(self):
        return wc3_edit.KIND_OF[self.kind]

    def _logic(self):
        ed = self.ctx.get("editor")
        lg = self.ctx.get("edit_logic")
        if lg is None or lg.ed is not ed:
            lg = wc3_edit_logic.EditLogic(ed)
            self.ctx["edit_logic"] = lg
        return lg

    # -- giao dien "host" cho wc3_edit_ui
    @property
    def lg(self):
        return self._logic()

    @property
    def env(self):
        return self.ctx.get("env") or {}

    def bind(self, key, fn, widget=None):
        self._binds.append((key, fn))
        if widget is not None:
            self._widgets[key] = widget

    def commit(self, key, text):
        return self._on_commit(key, text)

    def undo(self, key):
        self._on_undo(key)

    def open_ability(self, aid):
        self.open_ability_edit.emit(aid)

    def find_script(self, pat):
        self.find_in_script.emit(pat)

    def revert_object(self, kind, oid):
        self._logic().revert_object(kind, oid)
        self.edited.emit()
        QTimer.singleShot(0, self._rerender)

    def mini_level(self, aid, lv):
        self._mini = (aid, lv)
        QTimer.singleShot(0, self._build_unit_side)

    def after_commit(self):
        self.refresh_all()
        self.edited.emit()

    def refresh_all(self):
        for _k, fn in list(self._binds):
            try:
                fn()
            except RuntimeError:     # widget da bi xoa
                pass
        for w in (self.grid, self.quick, self.drawer):
            if w is not None:
                w.refresh()
        for fn in self._dyn:
            fn()
        if getattr(self, "_revert_btn", None) is not None and self._cur_rec is not None:
            self._revert_btn.setEnabled(self._logic().ed.is_changed(self._ekind(), self._cur_rec["id"]))
        self._refresh_counts()
        for f in getattr(self, "_tbl_rows", {}):
            self._refresh_row(f)

    def _refresh_counts(self):
        if getattr(self, "_cnt_lbl", None) is None or self._cur_rec is None:
            return
        lg = self._logic()
        n = lg.ed.changed_count(self._ekind(), self._cur_rec["id"]) + sum(
            1 for k in lg.invalid if k[0] == self._ekind() and k[1] == self._cur_rec["id"])
        self._cnt_lbl.setText("● %d thay đổi trên %s" % (n, self._cur_rec["id"]) if n else "Chưa sửa %s" % self._cur_rec["id"])

    def _show_err(self, msg):
        if getattr(self, "err_lbl", None) is not None:
            self.err_lbl.setText("⚠ " + msg if msg else "")
            self.err_lbl.setVisible(bool(msg))

    def _show_info(self, msg):
        if getattr(self, "info_lbl", None) is not None:
            self.info_lbl.setText(msg or "")
            self.info_lbl.setVisible(bool(msg))

    def _on_commit(self, key, text, expect=None):
        """Ap dung gia tri cho key=(kind, oid, fid, level). Tra ve True neu hop le (sai -> o do, chan luu)."""
        r = self._cur_rec
        if self.ctx.get("editor") is None or r is None or not self.edit_mode:
            return False
        lg = self._logic()
        kind, oid, fid, level = key
        changed, old, err = lg.commit(kind, oid, fid, str(text), level)
        if err:
            self._show_err(err)
            self.after_commit()
            return False
        self._show_err("")
        if changed:
            if self.upd_desc is not None and self.upd_desc.isChecked() and lg.ftype(kind, fid) in wc3_edit_logic.NUMERIC:
                new = lg.state(kind, oid, fid, level)[0]
                n = lg.replace_number(kind, oid, old, new, level)
                if oid != r["id"]:
                    n += lg.replace_number(self._ekind(), r["id"], old, new, self.edit_level)
                self._show_info("Đã thay %d chỗ “%s” → “%s” trong mô tả." % (n, old, new) if n else
                                "Không thấy số “%s” trong mô tả để cập nhật." % old)
            if fid in ("alev", "uabi", "uhab", "iabi", "upra"):
                lg._users = None                           # danh sach "Dùng bởi" tinh lai
                QTimer.singleShot(0, self._rerender)      # so cap / danh sach ability doi -> ve lai
        self.after_commit()
        return True

    def _on_undo(self, key):
        kind, oid, fid, level = key
        self._logic().undo(kind, oid, fid, level)
        self._show_err("")
        self.after_commit()
        if fid in ("alev", "uabi", "uhab", "iabi", "upra"):
            self._logic()._users = None
            QTimer.singleShot(0, self._rerender)

    def _revert_object(self, oid):
        self.revert_object(self._ekind(), oid)

    def edit_field(self, fid, text, level=None, oid=None, kind=None):
        """Kiem thu tu dong: sua field nhu nguoi dung go (qua widget neu co; oid khac = ability gan kem)."""
        if level is not None and level != self.edit_level and oid is None and self.kind != "ability":
            self.edit_level = level
        kind = kind or (self._ekind() if oid is None else "w3a")
        oid = oid or self._cur_rec["id"]
        info = self._logic().ed.field_info(kind, fid)
        lv = (level if level is not None else 1) if info["leveled"] else 0
        key = (kind, oid, fid, lv)
        w = self._widgets.get(key)
        if w is not None and hasattr(w, "commit_text"):
            w.commit_text(text)
            return key not in self._logic().invalid
        if self.grid is not None and kind == "w3a" and oid == self.grid.aid and fid in self.grid.fids:
            self.grid.edit_cell(fid, lv, text)
            QApplication.processEvents()
            return key not in self._logic().invalid
        return self._on_commit(key, str(text))

    def widget_for(self, key):
        return self._widgets.get(key)

    def focus_key(self, key):
        """Nhay toi o cua field (bam dong trong bang Thay doi)."""
        kind, oid, fid, lv = key
        if self.grid is not None and fid in self.grid.fids:
            self.grid.select(fid, lv or 1)
            self.grid.setFocus()
            self.scroll.ensureWidgetVisible(self.grid, 20, 40)
            return True
        w = self._widgets.get(key)
        if w is not None:
            target = getattr(w, "edit", w)
            self.scroll.ensureWidgetVisible(target, 40, 80)
            target.setFocus()
            return True
        if getattr(self, "tbl", None) is not None and fid in self._tbl_rows:
            self._raw_box.setVisible(True)
            self.tbl.selectRow(self._tbl_rows[fid])
            self.scroll.ensureWidgetVisible(self.tbl, 20, 40)
            return True
        return False

    def _edit_body(self, r):
        lg = self._logic()
        ed = lg.ed
        kind, oid = self._ekind(), r["id"]
        try:
            ed.objfile(kind)
            nlev = ed.levels(kind, oid)
        except wc3_edit.EditError as e:
            self._section("CHỈNH SỬA")
            self.body.addWidget(lbl("Không sửa được object data của map: %s" % e, "editErr", wrap=True))
            return
        self.edit_level = max(1, min(self.edit_level, nlev))
        # thanh cong cu chung
        bar = eui.FlowLayout(None, 8, 6)
        self._cnt_lbl = lbl("", "dirtyLbl")
        bar.addWidget(self._cnt_lbl)
        rv = QPushButton("↺ Hoàn tác")
        rv.setObjectName("small")
        rv.setToolTip("Hoàn tác object: bỏ mọi thay đổi chưa lưu của %s" % oid)
        rv.setEnabled(ed.is_changed(kind, oid))
        rv.clicked.connect(lambda: self._revert_object(oid))
        self._revert_btn = rv
        bar.addWidget(rv)
        self.upd_desc = QCheckBox("Sửa số trong mô tả")
        self.upd_desc.setToolTip("Cập nhật số trong mô tả: khi đổi một chỉ số (vd 500 → 1000), thay luôn số cũ "
                                 "trong tên/mô tả/tooltip")
        self.upd_desc.setChecked(self.ctx.get("upd_desc", False))
        self.upd_desc.toggled.connect(lambda on: self.ctx.__setitem__("upd_desc", on))
        bar.addWidget(self.upd_desc)
        nraw = len(ed.fields_for(kind, oid))
        rb = QPushButton("⚙ Field thô (%d)" % nraw)
        rb.setObjectName("small")
        rb.setToolTip("Bảng mọi field (nhãn dễ đọc ↔ field ID thô)")
        rb.clicked.connect(self._toggle_raw)
        bar.addWidget(rb)
        self.body.addSpacing(10)
        self.body.addLayout(bar)
        self.err_lbl = lbl("", "editErr", wrap=True)
        self.err_lbl.hide()
        self.body.addSpacing(6)
        self.body.addWidget(self.err_lbl)
        self.info_lbl = lbl("", "editNote", wrap=True)
        self.info_lbl.hide()
        self.body.addWidget(self.info_lbl)
        if kind == "w3u":
            self._unit_edit(r)
        elif kind == "w3t":
            self._item_edit(r)
        else:
            self._ability_edit(r)
        self._raw_section(kind, oid)
        if kind == "w3a":
            self._used_by_section(oid)
        self._refresh_counts()
        self.side.set_count(sum(len(x) for _k, _o, x in lg.changes()))

    # -- unit / hero (mock-up 1)
    def _unit_edit(self, r):
        lg = self._logic()
        ed = lg.ed
        oid = r["id"]
        if r.get("hero"):
            prim = str(lg.state("w3u", oid, "upra", 0)[0] or "").upper()
            hb = eui.ResponsiveGrid([eui.AttrBlock(self, oid, a, prim == a) for a in ("STR", "AGI", "INT")],
                                    min_w=150, max_cols=3, spacing=10)
            self.body.addSpacing(10)
            self.body.addWidget(hb)
        self.body.addSpacing(10)
        self.body.addWidget(eui.DamageRow(self, oid))
        cells = [("uhpm", "Máu tối đa"), ("umpm", "Mana tối đa"), ("uhpr", "Hồi máu / giây"),
                 ("udef", "Giáp cơ bản"), ("ua1c", "Hồi chiêu đánh (giây)"), ("ua1r", "Tầm đánh"),
                 ("umvs", "Tốc chạy"), ("usid", "Tầm nhìn ngày"), ("usin", "Tầm nhìn đêm"),
                 ("ugol", "Giá vàng"), ("ulum", "Giá gỗ"), ("umpi", "Mana ban đầu")]
        ws = []
        for fid, vn in cells:
            if ed.field_info("w3u", fid)["type"] is None:
                continue
            idle = "<span style='color:#6f6142'>tối đa 522 (giới hạn game)</span>" if fid == "umvs" else ""
            ws.append(eui.stat_cell(self, ("w3u", oid, fid, 0), vn, idle))
        self.body.addSpacing(8)
        self.body.addWidget(eui.ResponsiveGrid(ws, min_w=150, max_cols=3))
        self._text_rows("w3u", oid, [("unam", "Tên"), ("utub", "Mô tả (tooltip mở rộng)")])
        h = eui.script_hint(self, oid)
        if h is not None:
            self.body.addSpacing(8)
            self.body.addWidget(h)
        self._build_unit_side()

    def _build_unit_side(self):
        r = self._cur_rec
        if r is None or self.kind != "unit":
            return
        lg = self._logic()
        oid = r["id"]
        eui.clear_layout(self.side.ctx_lay)
        hero = [a.strip() for a in str(lg.ed.value("w3u", oid, "uhab") or "").split(",") if a.strip()]
        norm = [a.strip() for a in str(lg.ed.value("w3u", oid, "uabi") or "").split(",") if a.strip()]
        hero = [a for a in hero if lg.ed.exists("w3a", a)]
        norm = [a for a in norm if lg.ed.exists("w3a", a)]
        aid, lv = self._mini if self._mini and self._mini[0] in hero + norm else ((hero + norm)[0] if hero + norm else None, 1)
        self._mini = (aid, lv) if aid else None
        top = QFrame()
        top.setObjectName("rightPanel")
        tv = QVBoxLayout(top)
        tv.setContentsMargins(10, 8, 10, 10)
        tv.setSpacing(5)
        for fid, title, ids in (("uhab", "◆ KỸ NĂNG HERO", hero), ("uabi", "◆ ABILITY THƯỜNG", norm)):
            if fid == "uhab" and not r.get("hero") and not hero:
                continue
            hr = QHBoxLayout()
            hr.addWidget(lbl(title, "rpTitle"))
            hr.addStretch(1)
            hr.addWidget(lbl(fid, "ecFid"))
            tv.addLayout(hr)
            sg = eui.SlotGrid(self, fid, ids, sel=aid, cols=3 if self._compact else 4)
            sg.picked.connect(lambda a: self.mini_level(a, 1))
            sg.add.connect(self._add_ability)
            tv.addWidget(sg)
            self.slot_grids = getattr(self, "slot_grids", {})
            self.slot_grids[fid] = sg
        self.side.ctx_lay.addWidget(top)
        if aid:
            m = eui.AbilityMini(self, aid, lv)
            m.closed.connect(lambda: (setattr(self, "_mini", ("", 1)), QTimer.singleShot(0, self._build_unit_side)))
            self.mini = m
            self.side.ctx_lay.addWidget(m)
        self.side.ctx_lay.addStretch(1)

    def _add_ability(self, fid):
        from PySide6.QtWidgets import QInputDialog
        if self._selftest_mode():
            return
        rid, ok = QInputDialog.getText(self, "Thêm ability", "Raw ID ability (4 ký tự, vd AInv):")
        if ok and rid.strip():
            cur = str(self._logic().ed.value("w3u", self._cur_rec["id"], fid) or "")
            self.commit(("w3u", self._cur_rec["id"], fid, 0), ",".join([x for x in cur.split(",") if x.strip()] + [rid.strip()]))

    @staticmethod
    def _selftest_mode():
        return "--selftest" in " ".join(sys.argv)

    def _text_rows(self, kind, oid, fields):
        g = QGridLayout()
        g.setHorizontalSpacing(8)
        g.setVerticalSpacing(5)
        row = 0
        for fid, vn in fields:
            info = self._logic().ed.field_info(kind, fid)
            if info["type"] is None:
                continue
            lv = self.edit_level if info["leveled"] else 0
            g.addWidget(lbl(vn, "editKey"), row, 0)
            g.addWidget(lbl(fid, "editFid"), row, 1)
            ub = QPushButton("↺")
            ub.setObjectName("undo")
            le = eui.val_edit(self, (kind, oid, fid, lv), undo=ub)
            g.addWidget(le, row, 2)
            g.addWidget(ub, row, 3)
            row += 1
        g.setColumnStretch(2, 1)
        self.body.addSpacing(10)
        self.body.addLayout(g)

    # -- item (mock-up 2 + 3b)
    def _item_edit(self, r):
        lg = self._logic()
        ed = lg.ed
        oid = r["id"]
        ws = [eui.stat_cell(self, ("w3t", oid, fid, 0), vn)
              for fid, vn in (("igol", "Giá vàng"), ("iuse", "Số lần dùng"), ("ilev", "Cấp item"), ("ihtp", "Máu item"))
              if ed.field_info("w3t", fid)["type"] is not None]
        self.body.addSpacing(10)
        self.body.addWidget(eui.ResponsiveGrid(ws, min_w=125, max_cols=4))
        self._text_rows("w3t", oid, [("unam", "Tên"), ("ides", "Mô tả ngắn"), ("utub", "Tooltip mở rộng")])
        abils = lg.linked_abilities("w3t", oid)
        self._section("ABILITY GẮN KÈM · %d  —  chỉ số thật của item nằm ở đây" % len(abils))
        cnt = lg.linked_counts("w3t", oid)
        if not abils:
            self.body.addWidget(lbl("(item không gắn ability nào — thêm raw ID vào danh sách iabi bên dưới)", "editNote", wrap=True))
        for aid in abils:
            c = eui.LinkedCard(self, "w3t", oid, aid, cnt.get(aid, 1))
            c.focused.connect(self._open_drawer)
            for fid, le in c.edits.items():
                self._widgets[("w3a", aid, fid, 1 if ed.field_info("w3a", fid)["leveled"] else 0)] = le
            self.body.addSpacing(6)
            self.body.addWidget(c)
        # tong + goi y tooltip (ve lai sau moi lan sua)
        dyn = QWidget()
        dv = QVBoxLayout(dyn)
        dv.setContentsMargins(0, 6, 0, 0)
        dv.setSpacing(6)
        self.body.addWidget(dyn)
        self._sugg_ignored = getattr(self, "_sugg_ignored", set())

        def fill(dv=dv, oid=oid):
            eui.clear_layout(dv)
            for fid, label, o, v, fo, fv in lg.linked_sums("w3t", oid):
                if o == "0" and v == "0":
                    continue
                txt = ("Σ Tổng %s khi cầm: <b>%s</b>" % (eui.esc(label.lower()), eui.esc(_plus(v))) if o == v else
                       "Σ Tổng %s khi cầm: %s &nbsp;<span style='color:#8f7f5c'>(%s → %s)</span>" % (
                           eui.esc(label.lower()), eui.old_new_html(_plus(o), _plus(v)), eui.esc(fo), eui.esc(fv)))
                dv.addWidget(lbl(txt, "sumLine", rich=True, wrap=True))
            for fid, label, o, v, n in lg.tooltip_suggestions("w3t", oid):
                if (oid, fid, o, v) in self._sugg_ignored:
                    continue
                box = eui.hint_box("✎ Tooltip vẫn ghi <b>%s</b> (%d chỗ) cho %s. Đổi thành <b style='color:#ffd36a'>%s</b>?" % (
                    eui.esc(o), n, eui.esc(label.lower()), eui.esc(v)), None, None, "warnBox")
                ub = QPushButton("Cập nhật tooltip")
                ub.setObjectName("small")
                ub.clicked.connect(lambda _=False, o=o, v=v: self._apply_sugg(oid, o, v))
                box.addButton(ub)
                ig = QPushButton("Bỏ qua")
                ig.setObjectName("small")
                ig.clicked.connect(lambda _=False, k=(oid, fid, o, v): (self._sugg_ignored.add(k), self.refresh_all()))
                box.addButton(ig)
                self.sugg_buttons = getattr(self, "sugg_buttons", [])
                self.sugg_buttons.append(ub)
                dv.addWidget(box)
        self._dyn.append(fill)
        fill()
        self._text_rows("w3t", oid, [("iabi", "Danh sách ability (iabi)")])
        h = eui.script_hint(self, oid)
        if h is not None:
            self.body.addSpacing(8)
            self.body.addWidget(h)
        # ngan keo sua nhanh + xem truoc tooltip
        self.drawer = eui.QuickDrawer(self, "w3t", oid)
        self.inner.layout().addWidget(self.drawer)

    def _apply_sugg(self, oid, o, v):
        n = self._logic().replace_number("w3t", oid, o, v)
        self._show_info("Đã cập nhật %d chỗ “%s” → “%s” trong tooltip/mô tả." % (n, o, v))
        self.after_commit()

    def _open_drawer(self, key):
        if self.drawer is not None:
            self.drawer.open(key)

    # -- ability (mock-up 3a)
    def _ability_edit(self, r):
        lg = self._logic()
        ed = lg.ed
        oid = r["id"]
        top = eui.FlowLayout(None, 14, 6)
        top.addWidget(eui.pair(lbl("Số cấp", "editKey"), eui.val_edit(self, ("w3a", oid, "alev", 0), "tiny")))
        if ed.field_info("w3a", "alsk")["type"] is not None:
            top.addWidget(eui.pair(lbl("Cách cấp yêu cầu", "editKey"), lbl("alsk", "editFid"),
                                   eui.val_edit(self, ("w3a", oid, "alsk", 0), "tiny")))
        self.body.addSpacing(10)
        self.body.addLayout(top)
        top = eui.FlowLayout(None, 6, 6)
        top.addWidget(lbl("Thao tác hàng đang chọn:", "editNote"))
        for t, tip, fn in (("⇢ Điền dần", "Điền dần giá trị từ cấp a đến cấp b (ô Sửa nhanh)", self._focus_linear),
                           ("Chép cấp", "Chép giá trị ô đang chọn cho mọi cấp của hàng", self._copy_level),
                           ("Dán Excel", "Dán các giá trị (cách nhau Tab / xuống dòng) từ ô đang chọn", self._paste_excel)):
            b = QPushButton(t)
            b.setObjectName("small")
            b.setToolTip(tip)
            b.clicked.connect(fn)
            top.addWidget(b)
        self.body.addSpacing(6)
        self.body.addLayout(top)
        self._text_rows("w3a", oid, [("anam", "Tên")])
        # goi y: gia tri do script tinh
        zero = [f for f in lg.specific_fields(oid) if lg.ftype("w3a", f) in wc3_edit_logic.NUMERIC
                and all((lg.state("w3a", oid, f, lv)[0] or "0") in ("0", "") for lv in range(1, ed.levels("w3a", oid) + 1))]
        extra = ""
        if zero:
            extra = "%s = 0 trong data. " % ", ".join(ed.label("w3a", f) for f in zero[:2])
        h = eui.script_hint(self, oid, eui.esc(extra))
        if h is not None:
            self.body.addSpacing(8)
            self.body.addWidget(h)
        users = self.users_of(oid)
        if len(users) > 1:
            wl_ = lbl("⚠ Ability này dùng chung cho %d item/unit (%s) — sửa sẽ đổi tất cả. "
                      "<span style='color:%s'>Danh sách ở mục <i>Dùng bởi</i> cuối trang.</span>" % (
                          len(users), self.users_links_html(oid, users), MUTED), "editNote", wrap=True, rich=True)
            wl_.setTextInteractionFlags(Qt.LinksAccessibleByMouse)
            wl_.linkActivated.connect(lambda h: self.goto(*h.split(":", 1)))
            self.shared_warn = wl_
            self.body.addWidget(wl_)
        fids = lg.grid_fields(oid, all_fields=self.ctx.get("grid_all", False))
        self.body.addSpacing(8)
        self.grid = eui.LevelGrid(self, oid, fids, label_w=124 if self._compact else 150)
        self.body.addWidget(self.grid)
        lg_row = eui.FlowLayout(None, 12, 4)
        for name, t in (("legendChg", "Đã sửa (gạch ngang = gốc)"), ("legendErr", "Lỗi"),
                        ("legendNa", "Map không đặt giá trị")):
            sq = QFrame()
            sq.setObjectName(name)
            lg_row.addWidget(eui.pair(sq, lbl(t, "editNote"), spacing=5))
        self.body.addSpacing(4)
        self.body.addLayout(lg_row)
        lg_row = eui.FlowLayout(None, 12, 4)
        al = QCheckBox("Hiện mọi field theo cấp")
        al.setChecked(self.ctx.get("grid_all", False))
        al.toggled.connect(lambda on: (self.ctx.__setitem__("grid_all", on), QTimer.singleShot(0, self._rerender)))
        lg_row.addWidget(al)
        lg_row.addWidget(lbl("Nhấp đúp / gõ số để sửa · Enter · Tab", "editNote"))
        self.body.addLayout(lg_row)
        errl = lbl("", "errTxt", wrap=True)
        self.body.addWidget(errl)

        def fill_err(oid=oid, w=errl):
            es = [v[1] for k, v in lg.invalid.items() if k[0] == "w3a" and k[1] == oid]
            w.setText(("⚠ %s — không thể lưu map khi còn lỗi." % es[0]) if es else "")
            w.setVisible(bool(es))
        self._dyn.append(fill_err)
        fill_err()
        eui.clear_layout(self.side.ctx_lay)
        q = QFrame()
        q.setObjectName("rightPanel")
        ql = QVBoxLayout(q)
        ql.setContentsMargins(0, 0, 0, 0)
        self.quick = eui.QuickPanel(self, oid, self.grid)
        ql.addWidget(self.quick)
        self.side.ctx_lay.addWidget(q, 1)

    def _sel_cell(self):
        g = self.grid
        if g is None or g.currentRow() < 0:
            return None, None
        return g.fids[g.currentRow()], max(1, g.currentColumn())

    def _focus_linear(self):
        if self.quick is not None:
            self.side.show_ctx()
            self.quick.lx.setFocus()

    def _copy_level(self):
        fid, lv = self._sel_cell()
        if fid is None:
            return
        v = self._logic().cell(self.grid.aid, fid, lv)["val"]
        self._logic().apply_many(self.grid.aid, fid, {x: v for x in range(1, self.grid.nlev + 1)})
        self.after_commit()

    def _paste_excel(self):
        fid, lv = self._sel_cell()
        if fid is None:
            return
        txt = QApplication.clipboard().text() or ""
        vals = [x.strip() for x in re.split(r"[\t\r\n;]+", txt) if x.strip()]
        if not vals:
            self._show_err("Clipboard trống (chép một hàng ô từ Excel rồi bấm Dán)")
            return
        _n, errs = self._logic().apply_many(self.grid.aid, fid, {lv + i: v for i, v in enumerate(vals)
                                                                 if lv + i <= self.grid.nlev})
        self._show_err(errs[0] if errs else "")
        self.after_commit()

    # -- bang field tho (mock-up 2): nhan de doc <-> field ID tho
    def _toggle_raw(self):
        if getattr(self, "_raw_box", None) is not None:
            self._raw_box.setVisible(not self._raw_box.isVisible())
            self.ctx["raw_open"] = self._raw_box.isVisible()
            if self._raw_box.isVisible():
                QTimer.singleShot(50, lambda: self.scroll.ensureWidgetVisible(self._raw_box, 10, 10))

    def _raw_section(self, kind, oid):
        lg = self._logic()
        ed = lg.ed
        box = QWidget()
        bv = QVBoxLayout(box)
        bv.setContentsMargins(0, 0, 0, 0)
        bv.setSpacing(4)
        self._raw_box = box
        self.body.addSpacing(12)
        hdr = QHBoxLayout()
        hdr.addWidget(lbl("◆ BẢNG FIELD THÔ", "secTitle"))
        if kind == "w3a":
            hdr.addWidget(lbl("cấp", "editNote"))
            sp = QSpinBox()
            sp.setRange(1, ed.levels(kind, oid))
            sp.setValue(self.edit_level)
            sp.valueChanged.connect(self._level_changed)
            self.level_spin = sp
            hdr.addWidget(sp)
        hdr.addStretch(1)
        seg_l = QPushButton("Nhãn dễ đọc")
        seg_r = QPushButton("Field ID thô")
        for b in (seg_l, seg_r):
            b.setObjectName("seg")
            b.setCheckable(True)
        raw_ids = self.ctx.get("raw_ids", False)
        seg_l.setChecked(not raw_ids)
        seg_r.setChecked(raw_ids)
        seg_l.clicked.connect(lambda: self._set_raw_ids(False))
        seg_r.clicked.connect(lambda: self._set_raw_ids(True))
        self._seg = (seg_l, seg_r)
        hdr.addSpacing(6)
        hdr.addWidget(seg_l)
        hdr.addWidget(seg_r)
        bv.addLayout(hdr)
        fb = QHBoxLayout()
        self.tbl_filter = QLineEdit()
        self.tbl_filter.setPlaceholderText("Lọc thuộc tính (tên hoặc field ID)…")
        self.tbl_filter.setClearButtonEnabled(True)
        self.tbl_filter.setText(self.edit_filter)
        self.tbl_filter.textChanged.connect(self._filter_table)
        fb.addWidget(self.tbl_filter, 1)
        self.only_changed = QCheckBox("Chỉ field đã sửa")
        self.only_changed.toggled.connect(lambda _: self._filter_table(self.tbl_filter.text()))
        fb.addWidget(self.only_changed)
        bv.addLayout(fb)
        t = QTableWidget()
        t.setColumnCount(5)
        t.setHorizontalHeaderLabels(["Field", "Thuộc tính", "Giá trị" + (" (cấp %d)" % self.edit_level if kind == "w3a" else ""),
                                     "Gốc trong map", "Kiểu"])
        t.verticalHeader().hide()
        t.setAlternatingRowColors(True)
        t.setSelectionMode(QAbstractItemView.SingleSelection)
        t.setEditTriggers(QAbstractItemView.DoubleClicked | QAbstractItemView.EditKeyPressed |
                          QAbstractItemView.AnyKeyPressed)
        fids = ed.fields_for(kind, oid)
        t.setRowCount(len(fids))
        self._tbl_rows = {}
        tnames = {0: "int", 1: "real", 2: "unreal", 3: "string"}
        for i, fid in enumerate(fids):
            info = ed.field_info(kind, fid)
            it0 = QTableWidgetItem(fid)
            it1 = QTableWidgetItem(info["label"] + (" ·cấp" if info["leveled"] else ""))
            it1.setToolTip("%s (%s) · nhóm %s" % (info["label"], fid, (info.get("meta") or {}).get("category") or "?"))
            it3 = QTableWidgetItem()
            it4 = QTableWidgetItem(tnames.get(info["type"], "?") if fid not in wc3_edit.LIST_FIELDS else "list")
            for it in (it0, it1, it3, it4):
                it.setFlags(it.flags() & ~Qt.ItemIsEditable)
            it2 = QTableWidgetItem()
            if info["type"] is None:
                it2.setFlags(it2.flags() & ~Qt.ItemIsEditable)
            for c, it in enumerate((it0, it1, it2, it3, it4)):
                t.setItem(i, c, it)
            self._tbl_rows[fid] = i
        self.tbl = t
        for fid in fids:
            self._refresh_row(fid)
        t.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        t.setColumnWidth(0, 64)
        t.setColumnWidth(2, 180)
        t.setColumnWidth(3, 130)
        t.setColumnWidth(4, 56)
        t.setMinimumHeight(380)
        t.cellChanged.connect(self._cell_changed)
        bv.addWidget(t)
        self.body.addWidget(box)
        self._set_raw_ids(raw_ids)
        self._filter_table(self.edit_filter)
        box.setVisible(self.ctx.get("raw_open", False))

    def _set_raw_ids(self, on):
        self.ctx["raw_ids"] = on
        if getattr(self, "tbl", None) is None:
            return
        self._seg[0].setChecked(not on)
        self._seg[1].setChecked(on)
        self.tbl.setColumnHidden(0, not on)
        self.tbl.setColumnHidden(4, not on)
        self.tbl.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch if not on else QHeaderView.Interactive)
        if on:
            self.tbl.setColumnWidth(1, 170)
            self.tbl.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        else:
            self.tbl.horizontalHeader().setSectionResizeMode(2, QHeaderView.Interactive)
            self.tbl.setColumnWidth(2, 200)

    def _level_changed(self, v):
        self.edit_level = v
        QTimer.singleShot(0, self._rerender)

    def _refresh_row(self, fid):
        t = getattr(self, "tbl", None)
        i = getattr(self, "_tbl_rows", {}).get(fid)
        if t is None or i is None:
            return
        lg = self._logic()
        kind, oid = self._ekind(), self._cur_rec["id"]
        info = lg.ed.field_info(kind, fid)
        lv = self.edit_level if info["leveled"] else 0
        val, orig, changed = lg.state(kind, oid, fid, lv)
        e = lg.error_of(kind, oid, fid, lv)
        t.blockSignals(True)
        t.item(i, 2).setText(e[0] if e else val)
        t.item(i, 2).setToolTip(("⚠ %s\n" % e[1] if e else "") + "Lưu vào: " + lg.where(kind, oid, fid, lv))
        t.item(i, 3).setText(orig)
        col = QColor("#3a120a") if e else QColor("#33250c") if changed else QColor(0, 0, 0, 0)
        for c in range(5):
            t.item(i, c).setBackground(QBrush(col))
        t.item(i, 2).setForeground(QBrush(QColor("#ff9b88" if e else GOLD if changed else TEXT)))
        t.blockSignals(False)

    def _cell_changed(self, row, col):
        if col != 2:
            return
        fid = self.tbl.item(row, 0).text()
        text = self.tbl.item(row, 2).text()
        info = self._logic().ed.field_info(self._ekind(), fid)
        key = (self._ekind(), self._cur_rec["id"], fid, self.edit_level if info["leveled"] else 0)
        QTimer.singleShot(0, lambda: self._on_commit(key, text))

    def _filter_table(self, q):
        self.edit_filter = q
        t = getattr(self, "tbl", None)
        if t is None:
            return
        q = (q or "").strip().lower()
        only = self.only_changed.isChecked()
        lg = self._logic()
        oid = self._cur_rec["id"]
        for fid, i in self._tbl_rows.items():
            show = (not q or q in fid.lower() or q in t.item(i, 1).text().lower())
            if only:
                show = show and (lg.ed.is_changed(self._ekind(), oid, fid) or
                                 any(k[1] == oid and k[2] == fid for k in lg.invalid))
            t.setRowHidden(i, not show)

    def _unit_body(self, r):
        row = dict(zip(wl.UNIT_CSV_COLS, wl.unit_csv_row(r)))
        st = r.get("stats", {})
        cells = [("Máu", row["hp"]), ("Mana", row["mana"]), ("Giáp", row["armor"]), ("Sát thương", row["damage"]),
                 ("Hồi chiêu", row["cooldown"]), ("Tầm đánh", row["range"]), ("Tốc chạy", row["speed"])]
        if r.get("hero"):
            cells.append(("Thuộc tính chính", row["primary"] or "—"))
        elif st.get("level"):
            cells.append(("Cấp", wl.fmt_num(st["level"])))
        g = QGridLayout()
        g.setSpacing(8)
        for i, (k, v) in enumerate(cells):
            f = QFrame()
            f.setObjectName("stat")
            fv = QVBoxLayout(f)
            fv.setContentsMargins(10, 6, 10, 7)
            fv.setSpacing(0)
            fv.addWidget(lbl(k, "statK"))
            fv.addWidget(lbl(v or "—", "statV"))
            g.addWidget(f, i // 4, i % 4)
        for k in range(4):
            g.setColumnStretch(k, 1)
        self.body.addSpacing(14)
        self.body.addLayout(g)
        if r.get("hero"):
            vals = {}
            for k in ("str", "agi", "int"):
                v = wl._num(st.get(k))
                vals[k] = v or 0
            mx = max(vals.values()) or 1
            prim = str(st.get("primary") or "").upper()
            hb = QHBoxLayout()
            hb.setSpacing(8)
            for k in ("str", "agi", "int"):
                hb.addWidget(AttrBar(k.upper(), row[k] or "0", vals[k] / mx, prim == k.upper()), 1)
            self.body.addSpacing(8)
            self.body.addLayout(hb)
        ha = r.get("hero_abilities") or []
        na = r.get("abilities") or []
        if ha:
            self._section("KỸ NĂNG HERO · %d" % len(ha))
            self._chip_grid(ha, True)
        self._section("ABILITY THƯỜNG · %d" % len(na))
        if na:
            self._chip_grid(na, False)
        else:
            self.body.addWidget(lbl("(không có)", "subLbl"))


# ---------------------------------------------------------------------------- script viewer
JASS_KW = ("function takes returns nothing endfunction if then else elseif endif loop endloop exitwhen set call "
           "local return not and or true false null globals endglobals constant native type extends array debug")
JASS_TYPES = "boolean integer real string handle code unit item trigger player location group force timer effect"


_OPEN = re.compile(r"(function|if|loop|globals)\b")
_CLOSE = re.compile(r"(endfunction|endif|endloop|endglobals)\b")
_MID = re.compile(r"(else|elseif)\b")


def jass_reindent(text, unit="    "):
    """Thut le JASS chi de hien thi (giu nguyen so dong va noi dung moi dong)."""
    out, lvl = [], 0
    for ln in text.split("\n"):
        s = ln.strip()
        if _CLOSE.match(s):
            lvl = max(0, lvl - 1)
            out.append(unit * lvl + s)
        elif _MID.match(s):
            out.append(unit * max(0, lvl - 1) + s)
        else:
            out.append(unit * lvl + s)
            if _OPEN.match(s) and not s.startswith("function interface"):
                lvl += 1
    return "\n".join(out)


class LineNumbers(QWidget):
    def __init__(self, ed):
        super().__init__(ed)
        self.ed = ed

    def sizeHint(self):
        return QSize(self.ed.gutter_width(), 0)

    def paintEvent(self, ev):
        self.ed.paint_gutter(ev)


class ScriptView(QPlainTextEdit):
    """QPlainTextEdit chi doc + so dong + to mau JASS 'luoi' (chi to cac dong dang hien thi -> muot voi file 4 MB)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.setUndoRedoEnabled(False)
        f = mkfont(F_MONO, 13)
        f.setStyleHint(QFont.Monospace)
        self.setFont(f)
        self.gutter = LineNumbers(self)
        self.blockCountChanged.connect(lambda _: self.setViewportMargins(self.gutter_width(), 0, 0, 0))
        self.updateRequest.connect(self._on_update)
        self.setViewportMargins(self.gutter_width(), 0, 0, 0)
        self.matches = []      # vi tri bat dau (offset ky tu) cua cac ket qua tim
        self.match_len = []
        self.cur = -1
        self._fmt = self._make_formats()
        self._busy = False
        self._sel_key = None
        tok = r'(?P<s>"(?:[^"\\]|\\.)*"?)|(?P<c>//.*)|(?P<r>\$[0-9A-Fa-f]{8}\b|\'[^\']{4}\')|' \
              r'(?P<k>\b(?:%s)\b)|(?P<t>\b(?:%s)\b)|(?P<n>\b\d+(?:\.\d+)?\b)|(?P<f>\b[A-Za-z_]\w*(?=\())' % (
                  "|".join(JASS_KW.split()), "|".join(JASS_TYPES.split()))
        self._tok = re.compile(tok)
        self._loading = False
        self.document().contentsChange.connect(self._on_contents_change)

    def _on_contents_change(self, pos, removed, added):
        if self._loading:
            return
        doc = self.document()
        b = doc.findBlock(pos)
        end = doc.findBlock(pos + added)
        while b.isValid():
            b.setUserState(-1)
            if b == end:
                break
            b = b.next()
        if self.matches:     # vi tri ket qua tim da lech
            self.matches, self.match_len, self.cur = [], [], -1
        self.edited_by_user()

    def edited_by_user(self):
        pass

    def set_editable(self, on):
        self.setReadOnly(not on)
        self.setUndoRedoEnabled(bool(on))

    def _make_formats(self):
        def mk(color, bold=False, bg=None):
            f = QTextCharFormat()
            f.setForeground(QColor(color))
            if bold:
                f.setFontWeight(QFont.DemiBold)
            if bg:
                f.setBackground(QColor(bg))
            return f
        return {"k": mk("#e6b450", True), "t": mk("#c792ea"), "s": mk("#9ccc65"), "c": mk("#6f6650"),
                "n": mk("#f78c6c"), "f": mk("#82aaff"), "r": mk("#ffcb6b", False, "#2a1f0e")}

    # ---- noi dung
    def set_script(self, text):
        self.matches, self.match_len, self.cur = [], [], -1
        self._loading = True
        try:
            self.setPlainText(text)
        finally:
            self._loading = False
        self.document().setModified(False)
        self.setExtraSelections([])

    # ---- so dong
    def gutter_width(self):
        digits = max(4, len(str(max(1, self.blockCount()))))
        return 14 + self.fontMetrics().horizontalAdvance("9") * digits

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        cr = self.contentsRect()
        self.gutter.setGeometry(QRect(cr.left(), cr.top(), self.gutter_width(), cr.height()))

    def _on_update(self, rect, dy):
        if dy:
            self.gutter.scroll(0, dy)
        else:
            self.gutter.update(0, rect.y(), self.gutter.width(), rect.height())
        self._highlight_visible()

    def paint_gutter(self, ev):
        p = QPainter(self.gutter)
        p.setFont(self.font())
        p.fillRect(ev.rect(), QColor("#0e0b07"))
        p.setPen(QColor("#2a2012"))
        p.drawLine(self.gutter.width() - 1, ev.rect().top(), self.gutter.width() - 1, ev.rect().bottom())
        block = self.firstVisibleBlock()
        top = round(self.blockBoundingGeometry(block).translated(self.contentOffset()).top())
        cur_line = self.textCursor().blockNumber()
        fh = self.fontMetrics().height()
        while block.isValid() and top <= ev.rect().bottom():
            h = round(self.blockBoundingRect(block).height())
            if block.isVisible() and top + h >= ev.rect().top():
                p.setPen(QColor(GOLD) if block.blockNumber() == cur_line else QColor("#5d5032"))
                p.drawText(0, top, self.gutter.width() - 8, fh, Qt.AlignRight, str(block.blockNumber() + 1))
            block = block.next()
            top += h

    # ---- to mau luoi
    def _visible_blocks(self):
        block = self.firstVisibleBlock()
        top = self.blockBoundingGeometry(block).translated(self.contentOffset()).top()
        hmax = self.viewport().height()
        while block.isValid() and top <= hmax:
            yield block
            top += self.blockBoundingRect(block).height()
            block = block.next()

    def _highlight_visible(self):
        if self._busy:
            return
        self._busy = True
        try:
            self._highlight_visible_impl()
        finally:
            self._busy = False

    def _highlight_visible_impl(self):
        dirty = []
        for block in self._visible_blocks():
            if block.userState() == 1:
                continue
            text = block.text()
            if len(text) > 4000:
                text = text[:4000]
            fr = []
            for m in self._tok.finditer(text):
                r = QTextLayout.FormatRange()
                r.start, r.length, r.format = m.start(), m.end() - m.start(), self._fmt[m.lastgroup]
                fr.append(r)
            block.layout().setFormats(fr)
            block.setUserState(1)
            dirty.append(block)
        if dirty:
            a = dirty[0].position()
            b = dirty[-1].position() + dirty[-1].length()
            self.document().markContentsDirty(a, b - a)
        self._update_match_selections()

    # ---- tim kiem
    def set_matches(self, starts, lengths):
        self.matches, self.match_len, self.cur = starts, lengths, -1
        self._update_match_selections(force=True)

    def goto_match(self, i):
        if not self.matches:
            return
        self.cur = i % len(self.matches)
        c = QTextCursor(self.document())
        c.setPosition(self.matches[self.cur])
        self.setTextCursor(c)
        self.centerCursor()
        self._update_match_selections()

    def _update_match_selections(self, force=False):
        vb = list(self._visible_blocks())
        key = (vb[0].blockNumber() if vb else -1, vb[-1].blockNumber() if vb else -1, self.cur, id(self.matches),
               self.textCursor().blockNumber())
        if key == self._sel_key and not force:
            return
        self._sel_key = key
        sels = []
        if self.matches:
            if vb:
                a = vb[0].position()
                b = vb[-1].position() + vb[-1].length()
                i = bisect.bisect_left(self.matches, a)
                j = bisect.bisect_left(self.matches, b)
                fmt = QTextCharFormat()
                fmt.setBackground(QColor("#5a4620"))
                fmt.setForeground(QColor("#fff3d6"))
                curf = QTextCharFormat()
                curf.setBackground(QColor("#d9a530"))
                curf.setForeground(QColor("#1a1207"))
                for k in range(i, min(j, i + 2000)):
                    s = QTextEdit.ExtraSelection()
                    c = QTextCursor(self.document())
                    c.setPosition(self.matches[k])
                    c.setPosition(self.matches[k] + self.match_len[k], QTextCursor.KeepAnchor)
                    s.cursor = c
                    s.format = curf if k == self.cur else fmt
                    sels.append(s)
        cl = QTextEdit.ExtraSelection()
        cl.format.setBackground(QColor(42, 31, 14, 150))
        cl.format.setProperty(QTextFormat.FullWidthSelection, True)
        cl.cursor = self.textCursor()
        cl.cursor.clearSelection()
        sels.insert(0, cl)
        self.setExtraSelections(sels)


class ScriptTab(QWidget):
    edited = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.text = self.raw = ""
        self.name = ""
        self.modified = False      # da sua so voi script goc
        v = QVBoxLayout(self)
        v.setContentsMargins(22, 12, 22, 12)
        v.setSpacing(8)
        bar = QHBoxLayout()
        bar.setSpacing(8)
        self.name_lbl = lbl("Chưa có script", "secTitle")
        bar.addWidget(self.name_lbl)
        bar.addSpacing(12)
        self.q = QLineEdit()
        self.q.setPlaceholderText("Tìm trong script… (Enter = kết quả tiếp, Shift+Enter = trước)")
        self.q.setClearButtonEnabled(True)
        self.q.returnPressed.connect(self.on_enter)
        self._q_timer = QTimer(self)
        self._q_timer.setSingleShot(True)
        self._q_timer.setInterval(150)
        self._q_timer.timeout.connect(self._incremental)
        self.q.textChanged.connect(lambda _: self._q_timer.start())    # tim ngay khi go (tre 150 ms)
        bar.addWidget(self.q, 1)
        self.case = QCheckBox("Aa")
        self.case.setToolTip("Phân biệt hoa/thường")
        self.rx = QCheckBox("Regex")
        self.word = QCheckBox("Nguyên từ")
        self.indent = QCheckBox("Thụt lề")
        self.indent.setChecked(True)
        self.indent.setToolTip("Tự thụt lề khi hiển thị (script bị tối ưu thường mất thụt lề). File xuất ra không đổi.")
        self.indent.toggled.connect(lambda _: self._apply_text())
        bar.addWidget(self.indent)
        for c in (self.case, self.rx, self.word):
            c.toggled.connect(lambda _: self.run_search())
            bar.addWidget(c)
        b = QPushButton("Tìm")
        b.setObjectName("small")
        b.clicked.connect(self.run_search)
        bar.addWidget(b)
        self.prev_b = QPushButton("‹")
        self.next_b = QPushButton("›")
        self.prev_b.setToolTip("Kết quả trước (Shift+Enter)")
        self.next_b.setToolTip("Kết quả tiếp (Enter)")
        for x, st in ((self.prev_b, -1), (self.next_b, 1)):
            x.setObjectName("small")
            x.setFixedWidth(36)
            x.setStyleSheet("font-family:'%s','%s';font-size:20px;padding:0 0 3px 0;" % (F_BODY, F_SYM))
            x.clicked.connect(lambda _=False, s=st: self.step(s))
            bar.addWidget(x)
        self.info = lbl("", "searchInfo")
        self.info.setMinimumWidth(170)
        bar.addWidget(self.info)
        self.edit_btn = QPushButton("✎ Sửa script")
        self.edit_btn.setObjectName("toggle")
        self.edit_btn.setCheckable(True)
        self.edit_btn.setEnabled(False)
        self.edit_btn.setToolTip("Bật chế độ sửa script (tắt thụt lề tự động để file lưu chỉ khác ở dòng bạn sửa)")
        self.edit_btn.toggled.connect(self.set_edit_mode)
        bar.addWidget(self.edit_btn)
        v.addLayout(bar)
        # thanh thay the / den dong (chi hien khi dang sua)
        self.rbar = QFrame()
        rb = QHBoxLayout(self.rbar)
        rb.setContentsMargins(0, 0, 0, 0)
        rb.setSpacing(8)
        self.rq = QLineEdit()
        self.rq.setPlaceholderText("Thay bằng… (thay nguyên văn kết quả đang tìm)")
        self.rq.setClearButtonEnabled(True)
        rb.addWidget(self.rq, 1)
        b1 = QPushButton("Thay")
        b1.setObjectName("small")
        b1.setToolTip("Thay kết quả hiện tại rồi tới kết quả tiếp")
        b1.clicked.connect(self.replace_one)
        b2 = QPushButton("Thay tất cả")
        b2.setObjectName("small")
        b2.clicked.connect(self.replace_all)
        rb.addWidget(b1)
        rb.addWidget(b2)
        rb.addSpacing(16)
        rb.addWidget(lbl("Đến dòng:", "editKey"))
        self.gl = QLineEdit()
        self.gl.setFixedWidth(110)
        self.gl.setPlaceholderText("số dòng")
        self.gl.returnPressed.connect(lambda: self.goto_line(self.gl.text()))
        rb.addWidget(self.gl)
        b3 = QPushButton("Đi")
        b3.setObjectName("small")
        b3.clicked.connect(lambda: self.goto_line(self.gl.text()))
        rb.addWidget(b3)
        b4 = QPushButton("Kiểm tra JASS")
        b4.setObjectName("small")
        b4.setToolTip("Kiểm tra cân bằng function/if/loop/globals (chỉ cảnh báo)")
        b4.clicked.connect(self.check_jass)
        rb.addWidget(b4)
        self.edit_info = lbl("", "dirtyLbl")
        rb.addWidget(self.edit_info)
        self.rbar.hide()
        v.addWidget(self.rbar)
        self.view = ScriptView()
        self.view.edited_by_user = self._on_user_edit
        v.addWidget(self.view, 1)
        self._last = None

    # ---- sua script
    def set_edit_mode(self, on):
        on = bool(on)
        if on and self.indent.isChecked():
            # hien thi ban goc (khong thu le) de file luu chi khac o dong da sua
            self.indent.blockSignals(True)
            self.indent.setChecked(False)
            self.indent.blockSignals(False)
            if not self.modified:
                self._apply_text()
        self.indent.setEnabled(not on and not self.modified)
        self.view.set_editable(on)
        self.rbar.setVisible(on)
        self.edit_btn.setText("✓ Đang sửa" if on else "✎ Sửa script")

    def _on_user_edit(self):
        self._last = None
        if not self.modified:
            self.modified = True
            self.indent.setEnabled(False)
        self.edit_info.setText("● Script đã sửa")
        self.edited.emit()

    def current_text(self):
        return self.view.toPlainText() if self.modified else self.raw

    def _sync_text(self):
        if self.modified:
            self.text = self.view.toPlainText()

    def replace_one(self):
        if self.view.isReadOnly():
            return 0
        if not self.view.matches or self.view.cur < 0:
            if self.run_search() == 0:
                return 0
            return 0 if self.view.cur < 0 else self.replace_one()
        i = self.view.cur
        a, n = self.view.matches[i], self.view.match_len[i]
        c = QTextCursor(self.view.document())
        c.setPosition(a)
        c.setPosition(a + n, QTextCursor.KeepAnchor)
        c.insertText(self.rq.text())
        self.run_search()
        if self.view.matches:
            j = bisect.bisect_left(self.view.matches, a + len(self.rq.text()))
            self.view.goto_match(j)
            self._update_info()
        return 1

    def replace_all(self):
        if self.view.isReadOnly() or not self.q.text():
            return 0
        self._sync_text()
        ms = se.find_all(self.text, self.q.text(), self.case.isChecked(), self.rx.isChecked(), self.word.isChecked(),
                         limit=1000000)
        if not ms:
            self.info.setText("Không thấy")
            return 0
        rep = self.rq.text()
        out, last = [], 0
        for m in ms:
            out.append(self.text[last:m.index])
            out.append(rep)
            last = m.index + m.length
        out.append(self.text[last:])
        new = "".join(out)
        pos = self.view.textCursor().position()
        c = QTextCursor(self.view.document())
        c.beginEditBlock()
        c.select(QTextCursor.Document)
        c.insertText(new)
        c.endEditBlock()
        c.setPosition(min(pos, len(new)))
        self.view.setTextCursor(c)
        self.view.centerCursor()
        self._sync_text()
        self.view.set_matches([], [])
        self.info.setText("Đã thay %d chỗ" % len(ms))
        return len(ms)

    def goto_line(self, s):
        try:
            n = int(str(s).strip())
        except ValueError:
            self.info.setText("Số dòng không hợp lệ")
            return False
        doc = self.view.document()
        n = max(1, min(n, doc.blockCount()))
        c = QTextCursor(doc.findBlockByNumber(n - 1))
        self.view.setTextCursor(c)
        self.view.centerCursor()
        self.view.setFocus()
        self.info.setText("Dòng %d" % n)
        return True

    def check_jass(self):
        w = wc3_edit.jass_check(self.current_text())
        if not w:
            self.info.setText("JASS: không thấy lỗi cân bằng khối")
        else:
            self.info.setText("JASS: %d cảnh báo" % len(w))
            if "--selftest" not in " ".join(sys.argv):
                QMessageBox.warning(self, "Kiểm tra JASS", "\n".join(w[:25]))
        return w

    def set_script(self, name, text, editable=False):
        self.raw = (text or "").replace("\r\n", "\n").replace("\r", "\n")
        self.name = name
        self.modified = False
        self.edit_info.setText("")
        self.edit_btn.blockSignals(True)
        self.edit_btn.setChecked(False)
        self.edit_btn.blockSignals(False)
        self.set_edit_mode(False)
        self.indent.setEnabled(True)
        self.edit_btn.setEnabled(bool(editable and self.raw))
        self._apply_text()

    def _apply_text(self):
        self.text = jass_reindent(self.raw) if self.indent.isChecked() else self.raw
        self.view.set_script(self.text)
        name = self.name
        n = self.text.count("\n") + 1 if self.text else 0
        self.name_lbl.setText("%s · %s dòng" % (name, format(n, ",").replace(",", ".")) if self.text else "Không có script")
        self.info.setText("")
        self._last = None

    def _incremental(self):
        q = self.q.text()
        if not q:
            self.view.set_matches([], [])
            self.info.setText("")
            self._last = None
            return
        if len(q) < 2 and not self.rx.isChecked():
            return            # 1 ky tu tren script vai MB: qua nhieu ket qua -> doi go them hoac Enter
        self.run_search()

    def on_enter(self):
        self._q_timer.stop()
        mods = QApplication.keyboardModifiers()
        key = (self.q.text(), self.case.isChecked(), self.rx.isChecked(), self.word.isChecked())
        if key != self._last:
            self.run_search()
        else:
            self.step(-1 if mods & Qt.ShiftModifier else 1)

    def run_search(self, *_):
        self._sync_text()
        q = self.q.text()
        self._last = (q, self.case.isChecked(), self.rx.isChecked(), self.word.isChecked())
        if not q:
            self.view.set_matches([], [])
            self.info.setText("")
            return 0
        ms = se.find_all(self.text, q, self.case.isChecked(), self.rx.isChecked(), self.word.isChecked(), limit=100000)
        self.view.set_matches([m.index for m in ms], [m.length for m in ms])
        if ms:
            self.view.goto_match(0)
        self._update_info(len(ms))
        return len(ms)

    def _update_info(self, n=None):
        n = len(self.view.matches) if n is None else n
        if not n:
            self.info.setText("Không thấy" if self.q.text() else "")
            return
        m = self.view.cur
        line = self.text.count("\n", 0, self.view.matches[m]) + 1 if m >= 0 else 0
        self.info.setText("%d / %d%s  · dòng %d" % (m + 1, n, "+" if n >= 100000 else "", line))

    def step(self, s):
        if not self.view.matches:
            if self.q.text():
                self.run_search()
            return
        self.view.goto_match(self.view.cur + s)
        self._update_info()

    def search_for(self, pattern, regex=False):
        self.rx.blockSignals(True)
        self.rx.setChecked(regex)
        self.rx.blockSignals(False)
        self.word.blockSignals(True)
        self.word.setChecked(False)
        self.word.blockSignals(False)
        self.q.setText(pattern)
        self._q_timer.stop()
        return self.run_search()


# ---------------------------------------------------------------------------- worker
_ORPHAN_THREADS = []     # v4.10: luong khong dung kip khi dong (xem MainWindow.shutdown_workers)


class AnalyzeWorker(QThread):
    log = Signal(str)
    done = Signal(object)
    failed = Signal(str)

    def __init__(self, path, output_root, extract_all, deep, parent=None):
        super().__init__(parent)
        self.path, self.output_root, self.extract_all, self.deep = path, output_root, extract_all, deep

    def run(self):
        try:
            res = ex.analyze(self.path, output_root=self.output_root, log=self.log.emit,
                             extract_all=self.extract_all, deep=self.deep)
            self.done.emit(res)
        except Exception:
            import traceback
            self.failed.emit(traceback.format_exc())


# ---------------------------------------------------------------------------- cua so chinh
class MainWindow(QMainWindow):
    TAB_UNIT, TAB_ITEM, TAB_ABIL, TAB_SCRIPT, TAB_FILES, TAB_REPORT, TAB_LOG, TAB_TRANSLATE = range(8)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("%s v%s" % (APP_TITLE, VERSION))
        ico = os.path.join(resource_dir(), "wc3.ico")
        if os.path.isfile(ico):
            self.setWindowIcon(QIcon(ico))
        self.resize(1280, 800)
        self.setMinimumSize(980, 560)   # vua man 1280x720 logic (1920x1080 @150%) tru taskbar
        self.setAcceptDrops(True)
        self.map_path = None
        self.output_root = ex.default_output_root()
        self.result = None
        self.worker = None
        self.t0 = 0
        self.after_done = []
        self.editor = None
        self.unsaved = False
        self.last_saved = None

        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        rv = QVBoxLayout(root)
        rv.setContentsMargins(0, 0, 0, 0)
        rv.setSpacing(0)

        # ---- header
        hdr = QFrame()
        hdr.setObjectName("hdr")
        hdr.setFixedHeight(76)
        hl = QHBoxLayout(hdr)
        hl.setContentsMargins(14, 6, 22, 6)
        hl.setSpacing(14)
        hl.addWidget(Crest())
        tv = QVBoxLayout()
        tv.setSpacing(0)
        tv.addStretch(1)
        t = lbl("WC3 RPG MAP ANALYZER", "appTitle")
        self.app_title = t
        tv.addWidget(t)
        self.app_sub = lbl("Trích xuất & chỉnh sửa · unit · item · ability · script", "appSub")
        tv.addWidget(self.app_sub)
        self._hl = hl
        tv.addStretch(1)
        hl.addLayout(tv)
        hl.addStretch(1)
        self.map_box = lbl("⚑ Chưa chọn map — kéo-thả file .w3x / .w3m vào đây", "mapBox", rich=True)
        self.map_box.setMaximumWidth(520)
        self.map_box.setMinimumWidth(150)   # cua so hep: o map co lai (bi cat ben phai), khong de title bi cat
        self.map_box.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        self.map_box.setFixedHeight(36)
        hl.addWidget(self.map_box, 0, Qt.AlignVCenter)
        self.open_btn = QPushButton("Chọn map")
        self.open_btn.clicked.connect(self.select_map)
        hl.addWidget(self.open_btn)
        # tuy chon phan tich: gom vao menu ⚙ (khong chiem cho tren hang tab)
        self.opt_btn = QToolButton()
        self.opt_btn.setObjectName("optBtn")
        self.opt_btn.setText("⚙ Tuỳ chọn")
        self.opt_btn.setToolTip("Tuỳ chọn phân tích / thư mục kết quả")
        self.opt_btn.setPopupMode(QToolButton.InstantPopup)
        self.opt_btn.setToolButtonStyle(Qt.ToolButtonTextOnly)
        om = QMenu(self.opt_btn)
        om.setObjectName("optMenu")
        self.opt_all = om.addAction("Xuất đầy đủ")
        self.opt_all.setCheckable(True)
        self.opt_all.setToolTip("Mọi file: raw, terrain, import, report… (mặc định chỉ script/unit/ability/item)")
        self.opt_deep = om.addAction("Quét sâu")
        self.opt_deep.setCheckable(True)
        self.opt_deep.setToolTip("Khôi phục cả block không tên (map bảo vệ)")
        om.setToolTipsVisible(True)
        om.addSeparator()
        self.ai_set_act = om.addAction("✦ Cài đặt AI…")           # v4.7: nha cung cap, key, model tung viec
        self.ai_set_act.setToolTip("Nhà cung cấp, API key (DPAPI), model + giá, model cho Dịch map / Quét ghép đồ")
        self.ai_set_act.triggered.connect(self.open_ai_settings)
        om.addSeparator()
        self.out_btn = om.addAction("Mở thư mục kết quả")
        self.out_btn.setEnabled(False)
        self.out_btn.triggered.connect(self.open_output)
        self.opt_btn.setMenu(om)
        hl.addWidget(self.opt_btn)
        self.go_btn = QPushButton("⚔ PHÂN TÍCH")
        self.go_btn.setObjectName("gold")
        self.go_btn.setEnabled(False)
        self.go_btn.clicked.connect(self.run_analyze)
        hl.addWidget(self.go_btn)
        self.pill = lbl("", "pill")
        self.pill.hide()
        hl.addWidget(self.pill, 0, Qt.AlignVCenter)
        self.save_as_btn = QPushButton("Lưu thành…")
        self.save_as_btn.setToolTip("Chọn tên file cho map đã sửa (không ghi đè map gốc)")
        self.save_as_btn.clicked.connect(lambda: self.save_map())
        self.save_as_btn.hide()
        hl.addWidget(self.save_as_btn)
        self.save_btn = QPushButton("Lưu map…")
        self.save_btn.setToolTip("Lưu các thay đổi thành map mới (không ghi đè map gốc)")
        self.save_btn.setEnabled(False)
        self.save_btn.clicked.connect(self._save_clicked)
        hl.addWidget(self.save_btn)
        self.edit_on = False
        rv.addWidget(hdr)

        # ---- tabs
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.seg_view = QPushButton("Xem")
        self.seg_edit = QPushButton("✎ Chỉnh sửa")
        segw = QWidget()
        sg = QHBoxLayout(segw)
        sg.setContentsMargins(0, 0, 0, 0)
        sg.setSpacing(0)
        for b in (self.seg_view, self.seg_edit):
            b.setObjectName("seg")
            b.setCheckable(True)
            b.setEnabled(False)
            sg.addWidget(b)
        self.seg_view.setChecked(True)
        self.seg_view.clicked.connect(lambda: self.set_edit_mode(False))
        self.seg_edit.clicked.connect(lambda: self.set_edit_mode(True))
        self.seg_edit.setToolTip("Chế độ sửa: chỉ số unit / item / ability (bảng Thay đổi bên phải)")
        # cong tac Xem | Chinh sua: tren header (truoc o "chua luu"), khong nam tren hang tab
        hl.insertWidget(hl.indexOf(self.pill), segw, 0, Qt.AlignVCenter)
        self.seg_w = segw
        tb = self.tabs.tabBar()
        tb.setUsesScrollButtons(False)   # khong hien 2 nut truot ◂ ▸
        tb.setElideMode(Qt.ElideNone)
        tb.setExpanding(False)
        self.unit_tab = ObjectTab("unit")
        self.item_tab = ObjectTab("item")
        self.abil_tab = ObjectTab("ability")
        for tab in (self.unit_tab, self.item_tab, self.abil_tab):
            tab.jump_ability.connect(self.jump_to_ability)
            tab.jump_unit.connect(self.jump_to_unit)
            tab.jump_obj.connect(self.goto_object)
            tab.find_in_script.connect(self.find_in_script)
            tab.edited.connect(self._mark_dirty)
            tab.open_ability_edit.connect(self.open_ability_edit)
            tab.edit_toggled.connect(self.set_edit_mode)
            d = tab.diff
            d.navigate.connect(self.navigate)
            d.save.connect(self._save_clicked)
            d.save_as.connect(lambda: self.save_map())
            d.revert_all.connect(self.revert_all)
            d.undo.connect(self.undo_key)
            d.script_info = self._script_info
        self.script_tab = ScriptTab()
        self.script_tab.edited.connect(self._mark_dirty)
        self.files = QTreeWidget()
        self.files.setHeaderLabels(["Tên file", "Trạng thái", "Kích thước", "Bộ đọc", "Ghi chú / lỗi"])
        self.files.setRootIsDecorated(False)
        self.files.setAlternatingRowColors(True)
        self.files.setUniformRowHeights(True)
        self.files.header().setSectionResizeMode(4, QHeaderView.Stretch)
        for i, w in enumerate((330, 110, 120, 110)):
            self.files.setColumnWidth(i, w)
        self.show_missing = QCheckBox("Hiện cả file không có trong map")
        self.show_missing.toggled.connect(lambda _: self.fill_files())
        self.report = QPlainTextEdit()
        self.report.setReadOnly(True)
        self.report.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.logv = QPlainTextEdit()
        self.logv.setObjectName("logView")
        self.logv.setReadOnly(True)
        self.tabs.addTab(self.unit_tab, "Unit")
        self.tabs.addTab(self.item_tab, "Item")
        self.tabs.addTab(self.abil_tab, "Ability")
        self.tabs.addTab(self.script_tab, "Script")
        self.tabs.addTab(self._pad(self.files, self.show_missing), "Tệp map")
        self.tabs.addTab(self._pad(self.report), "Báo cáo")
        self.tabs.addTab(self._pad(self.logv), "Nhật ký")
        # v4.5: tab Dich AI (wizard 4 buoc)
        self.tr_tab = None
        try:
            import wc3_translate_ui
            self.tr_tab = wc3_translate_ui.TranslateTab(self)
            self.tabs.addTab(self.tr_tab, "✦ Dịch AI")
        except Exception as e:  # noqa: BLE001  (thieu module -> phan con lai van chay)
            self._tr_err = "%s" % e
        # v4.6: tab Ghep do (cay cong thuc + quet AI + sua tay)
        self.craft_tab = None
        try:
            import wc3_craft_ui
            self.craft_tab = wc3_craft_ui.CraftTab(self)
            self.tabs.addTab(self.craft_tab, "⚒ Ghép đồ")
        except Exception as e:  # noqa: BLE001
            self._craft_err = "%s" % e
        # v4.25: tab Mod Menu (nhung menu sua chi so / tao item-unit vao map, 1.31.1 Frame UI hoac 1.27 Dialog)
        self.mm_tab = None
        try:
            import wc3_modmenu_ui
            self.mm_tab = wc3_modmenu_ui.ModMenuTab(self)
            self.tabs.addTab(self.mm_tab, "🎮 Mod Menu")
        except Exception as e:  # noqa: BLE001
            self._mm_err = "%s" % e
        self._set_counts(None)
        self.tabs.currentChanged.connect(lambda _i: self._refresh_diffs())
        rv.addWidget(self.tabs, 1)

        # ---- footer
        foot = QFrame()
        foot.setObjectName("footer")
        foot.setFixedHeight(30)
        fl = QHBoxLayout(foot)
        fl.setContentsMargins(22, 0, 22, 0)
        fl.setSpacing(22)
        self.st_lbl = lbl("● Sẵn sàng")
        self.prog = QProgressBar()
        self.prog.setRange(0, 0)
        self.prog.setTextVisible(False)
        self.prog.setFixedWidth(140)
        self.prog.hide()
        self.sc_lbl = lbl("")
        self.ic_lbl = lbl("")
        self.dirty_lbl = lbl("")
        self.dirty_lbl.setObjectName("dirtyLbl")
        self.out_lbl = lbl("Kết quả lưu tại: %s" % self.output_root)
        fl.addWidget(self.st_lbl)
        fl.addWidget(self.prog)
        fl.addWidget(self.sc_lbl)
        fl.addWidget(self.ic_lbl)
        fl.addWidget(self.dirty_lbl)
        fl.addStretch(1)
        fl.addWidget(self.out_lbl)
        rv.addWidget(foot)

    @staticmethod
    def _pad(w, extra=None):
        box = QWidget()
        v = QVBoxLayout(box)
        v.setContentsMargins(22, 12, 22, 12)
        v.setSpacing(8)
        if extra is not None:
            v.addWidget(extra)
        v.addWidget(w, 1)
        return box

    def _set_counts(self, lists):
        for i, (k, lab) in enumerate((("unit", "Unit"), ("item", "Item"), ("ability", "Ability"))):
            n = len((lists or {}).get(k, [])) if lists else None
            self.tabs.setTabText(i, "%s · %d" % (lab, n) if n is not None else lab)

    # ---- keo-tha
    def _drop_path(self, ev):
        md = ev.mimeData()
        if md.hasUrls():
            for u in md.urls():
                p = u.toLocalFile()
                if p and p.lower().endswith((".w3x", ".w3m", ".w3n")):
                    return p
        return None

    def dragEnterEvent(self, ev):
        if self._drop_path(ev):
            ev.acceptProposedAction()
            self.map_box.setProperty("drag", "true")
            repolish(self.map_box)
        else:
            ev.ignore()

    def dragLeaveEvent(self, ev):
        self.map_box.setProperty("drag", "false")
        repolish(self.map_box)

    def dropEvent(self, ev):
        self.map_box.setProperty("drag", "false")
        repolish(self.map_box)
        p = self._drop_path(ev)
        if p:
            ev.acceptProposedAction()
            if not self.confirm_discard():
                return
            self.set_map(p)
            self.run_analyze()

    # ---- hanh dong
    def log(self, msg):
        self.logv.appendPlainText(msg)

    def pick_campaign_chapter(self, path):
        """v4.9: .w3n -> chon 1 chuong -> tach ra .w3x tam. -> duong dan .w3x hoac None (huy / loi)."""
        import wc3_campaign
        try:
            chs = wc3_campaign.list_chapters(path)
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "Lỗi", "Không đọc được campaign:\n%s" % e)
            return None
        if not chs:
            QMessageBox.warning(self, "Campaign", "Không tìm thấy chương (map) nào trong file campaign này.")
            return None
        labels = ["%02d · %s  (%.1f MB)" % (c["index"], c["name"], c["size"] / 1048576.0) for c in chs]
        if self._selftest() or os.environ.get("WC3_CAMPAIGN_CHAPTER"):
            k = max(0, min(len(chs) - 1, int(os.environ.get("WC3_CAMPAIGN_CHAPTER", "1")) - 1))
            shot = os.environ.get("WC3_SHOT_CAMPAIGN_PICKER")
            if shot:                  # selftest: chup hop thoai chon chuong (khong cho nguoi dung bam)
                from PySide6.QtWidgets import QInputDialog
                d = QInputDialog(self)
                d.setWindowTitle("Chọn chương trong campaign")
                d.setLabelText("%s có %d chương. Chọn chương để phân tích:" % (os.path.basename(path), len(chs)))
                d.setComboBoxItems(labels)
                d.setTextValue(labels[k])
                d.resize(560, 160)
                d.show()
                QApplication.processEvents()
                d.grab().save(shot)
                d.close()
        else:
            from PySide6.QtWidgets import QInputDialog
            item, ok = QInputDialog.getItem(self, "Chọn chương trong campaign",
                                            "%s có %d chương. Chọn chương để phân tích:" % (os.path.basename(path), len(chs)),
                                            labels, 0, False)
            if not ok:
                return None
            k = labels.index(item)
        out_dir = os.path.join(os.path.dirname(os.path.abspath(sys.argv[0])), "wc3_output", "_campaign")
        try:
            p = wc3_campaign.extract_chapter(path, chs[k], out_dir)
        except Exception:  # noqa: BLE001
            p = wc3_campaign.extract_chapter(path, chs[k])
        if p:
            if not hasattr(self, "_campaign_tmp"):
                self._campaign_tmp = []
            self._campaign_tmp.append(p)      # v4.10: xoa file chuong tam khi dong
        return p

    def set_map(self, path):
        if path and path.lower().endswith(".w3n"):
            p2 = self.pick_campaign_chapter(path)
            if not p2:
                return
            self.log("[*] Campaign %s → %s" % (os.path.basename(path), os.path.basename(p2)))
            path = p2
        self.map_path = path
        self.map_box.setText("⚑ " + html.escape(os.path.basename(path)))
        self.map_box.setToolTip(path)
        self.go_btn.setEnabled(True)
        self.log("[*] Đã chọn: %s" % path)

    # ---- sua / luu
    def _selftest(self):
        return "--selftest" in " ".join(sys.argv)

    def _mark_dirty(self):
        self.unsaved = True
        self._update_dirty()
        self._refresh_diffs()

    # ---- che do sua (v4.4)
    def _lg(self):
        if self.editor is None:
            return None
        ctx = self.unit_tab.ctx
        lg = ctx.get("edit_logic")
        if lg is None or lg.ed is not self.editor:
            lg = wc3_edit_logic.EditLogic(self.editor)
            ctx["edit_logic"] = lg
        return lg

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._compact_header()

    def _compact_header(self):
        """Cua so hep (1280 logic = 1920 @150%, 1024 = 1280 @125%): header gon lai, khong cat chu."""
        if not hasattr(self, "seg_w"):
            return
        w = self.width()
        c = w < COMPACT_W
        tiny = w < 1180
        self.app_sub.setVisible(not tiny)
        self.app_title.setStyleSheet("font-size:%dpx" % (18 if tiny else (20 if c else 22)))
        self.opt_btn.setText("⚙" if c else "⚙ Tuỳ chọn")
        self._hl.setSpacing(8 if tiny else (10 if c else 14))
        # che do sua + cua so rat hep: an o ten map (ten map van o "Lưu ra" cua bang Thay doi + thanh trang thai)
        self.map_box.setVisible(not (tiny and self.edit_on))
        self.save_as_btn.setText("Lưu thành…")

    def set_edit_mode(self, on):
        on = bool(on) and self.editor is not None
        self.edit_on = on
        self.seg_view.setChecked(not on)
        self.seg_edit.setChecked(on)
        for t in (self.unit_tab, self.item_tab, self.abil_tab):
            if t.edit_mode != on:
                t.set_edit_mode(on)
        self.setMinimumWidth(980)
        self.open_btn.setVisible(not on)
        self.go_btn.setVisible(not on)
        self.opt_btn.setVisible(not on)
        self.save_as_btn.setVisible(on)
        self._compact_header()
        self._update_dirty()
        QTimer.singleShot(0, self._refresh_diffs)

    def _script_info(self):
        st = self.script_tab
        if not st.modified:
            return None
        a = (self.result.script_text or "") if self.result else ""
        b = st.current_text()
        na, nb = ex.line_count(a), ex.line_count(b)
        return "Script đã sửa · %s dòng (gốc %s)%s" % (format(nb, ","), format(na, ","),
                                                       " · <span style='color:#ffb648'>%+d dòng</span>" % (nb - na)
                                                       if nb != na else "")

    def quick_out_path(self):
        if self.last_saved and os.path.abspath(self.last_saved) != os.path.abspath(self.map_path or ""):
            return self.last_saved
        return wc3_edit.default_out_path(self.map_path) if self.map_path else None

    def _refresh_diffs(self):
        lg = self._lg()
        n = sum(len(x) for _k, _o, x in lg.changes()) if lg else 0
        out = self.quick_out_path()
        for t in (self.unit_tab, self.item_tab, self.abil_tab):
            t.side.set_count(n)
            t.diff.out_name = os.path.basename(out) if out else ""
            t.diff.saved = not self.unsaved and bool(self.last_saved)
            if t.side.isVisible() and t.isVisible():
                t.diff.refresh()
            elif t.side.isVisible():
                QTimer.singleShot(0, t.diff.refresh) if self.tabs.currentWidget() is t else None

    def navigate(self, kind, oid, fid, lv):
        tab = {"w3u": self.unit_tab, "w3t": self.item_tab, "w3a": self.abil_tab}[kind]
        idx = {"w3u": self.TAB_UNIT, "w3t": self.TAB_ITEM, "w3a": self.TAB_ABIL}[kind]
        if not tab.select_id(oid):
            return False
        self.tabs.setCurrentIndex(idx)
        if not tab.edit_mode:
            self.set_edit_mode(True)
        QApplication.processEvents()
        return tab.focus_key((kind, oid, fid, lv))

    def undo_key(self, key):
        self._lg().undo(*key)
        self._after_global_change()

    def revert_all(self):
        lg = self._lg()
        if lg is None:
            return
        if not self._selftest() and (lg.ed.edits or lg.invalid):
            r = QMessageBox.question(self, "Hoàn tác tất cả", "Bỏ mọi thay đổi chỉ số chưa lưu (%d field)?" % (
                len(lg.ed.edits) + len(lg.invalid)), QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if r != QMessageBox.Yes:
                return
        lg.revert_all()
        self._after_global_change()

    def _after_global_change(self):
        cur = self.tabs.currentWidget()
        for t in (self.unit_tab, self.item_tab, self.abil_tab):
            if not self._lg().invalid:
                t._show_err("")
            if t is cur:
                t.refresh_all()
            else:
                t._shown_key = None
                if t._cur_rec is not None and t.edit_mode:
                    QTimer.singleShot(0, t._rerender)
        self.unsaved = True
        self._update_dirty()
        self._refresh_diffs()

    def _save_clicked(self):
        if self.edit_on or self._selftest():
            p = self.quick_out_path()
            return self.save_map(p) if p else None
        return self.save_map()

    def _update_dirty(self):
        ed = self.editor
        lg0 = self._lg()
        n = lg0.count()[0] if lg0 else 0
        if self.unsaved and (n or self.script_tab.modified):
            parts = []
            if n:
                parts.append("%d field" % n)
            if self.script_tab.modified:
                parts.append("script")
            self.dirty_lbl.setText("● Có thay đổi chưa lưu (%s)" % " + ".join(parts))
        elif self.last_saved:
            self.dirty_lbl.setText("✓ Đã lưu: %s" % os.path.basename(self.last_saved))
        else:
            self.dirty_lbl.setText("")
        self.save_btn.setEnabled(ed is not None)
        self.save_btn.setVisible(bool(self.edit_on or self.unsaved))   # che do xem, chua sua gi: an (de header gon)
        lg = self._lg()
        nerr = len(lg.invalid) if lg else 0
        nf, no = lg.count() if lg else (0, 0)
        tot = nf + (1 if self.script_tab.modified else 0)
        self.pill.setVisible(bool(self.unsaved and tot))
        self.pill.setText("● %d chưa lưu%s" % (tot, (" · %d lỗi" % nerr) if nerr else ""))
        self.pill.setToolTip("%d thay đổi chưa lưu%s" % (tot, (" · %d giá trị lỗi cần sửa" % nerr) if nerr else ""))
        self.pill.setProperty("err", "true" if nerr else "false")
        eui.repolish(self.pill)
        self.save_btn.setText("Lưu map" if self.edit_on else "Lưu map…")
        self.save_btn.setObjectName("gold" if self.edit_on else "")
        eui.repolish(self.save_btn)
        self.save_btn.setToolTip(("Còn %d giá trị lỗi — sửa hoặc hoàn tác trước khi lưu" % nerr) if nerr else
                                 "Lưu thành %s (không ghi đè map gốc)" % (os.path.basename(self.quick_out_path() or "")
                                                                          if self.edit_on else "map mới"))
        if ed is not None and nerr:
            self.dirty_lbl.setText(self.dirty_lbl.text() + " · %d lỗi cần sửa" % nerr)
        for b in (self.seg_view, self.seg_edit):
            b.setEnabled(ed is not None)
        for i, (t, name) in enumerate(((self.unit_tab, "Unit"), (self.item_tab, "Item"), (self.abil_tab, "Ability"))):
            base = self.tabs.tabText(i).split(" ●")[0]
            k = wc3_edit.KIND_OF[t.kind]
            mark = lg is not None and (any(e[0] == k for e in lg.ed.edits) or any(e[0] == k for e in lg.invalid))
            self.tabs.setTabText(i, base + (" ●" if mark and self.unsaved else ""))
        self.tabs.setTabText(self.TAB_SCRIPT, "Script" + (" ●" if self.script_tab.modified and self.unsaved else ""))

    def confirm_discard(self):
        """True = duoc phep bo thay doi chua luu."""
        if not self.unsaved or self._selftest():
            return True
        r = QMessageBox.question(self, "Thay đổi chưa lưu",
                                 "Bạn có thay đổi chưa lưu (chỉ số / script).\nBỏ các thay đổi này?",
                                 QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if r == QMessageBox.Yes:
            self.unsaved = False
            return True
        return False

    def closeEvent(self, ev):
        if self.confirm_discard():
            self.shutdown_workers()
            self.cleanup_campaign_tmp()
            ev.accept()
        else:
            ev.ignore()

    # ---- v4.10: dung luong nen khi dong (truoc day QThread con chay -> "QThread: Destroyed while thread is still
    # running" -> abort, ma thoat 9 tren Windows / 134 tren Linux; vd tab Dich AI con tach chuoi campaign)
    def running_workers(self):
        from PySide6.QtWidgets import QDialog
        ths = {t for t in self.findChildren(QThread)}
        for d in self.findChildren(QDialog):
            w = getattr(d, "worker", None)
            if isinstance(w, QThread):
                ths.add(w)
        return [t for t in ths if t.isRunning()]

    def shutdown_workers(self, timeout_ms=None):
        if timeout_ms is None:
            timeout_ms = int(os.environ.get("WC3_SHUTDOWN_MS", "60000"))
        ths = self.running_workers()
        if not ths:
            return True
        self.st_lbl.setText("● Đang dừng %d tác vụ nền…" % len(ths))
        for t in ths:
            for attr in ("scanner", "runner"):
                obj = getattr(t, attr, None)
                if obj is not None and hasattr(obj, "stop"):
                    try:
                        obj.stop("close")
                    except TypeError:
                        obj.stop()
                    except Exception:  # noqa: BLE001
                        pass
            t.requestInterruption()
            t.quit()
        deadline = time.time() + timeout_ms / 1000.0
        for t in ths:
            while t.isRunning() and time.time() < deadline:
                t.wait(100)
                QApplication.processEvents()
        left = [t for t in ths if t.isRunning()]
        for t in left:              # het gio: giu tham chieu den cuoi, run() thoat bang os._exit (khong abort)
            t.setParent(None)
            _ORPHAN_THREADS.append(t)
        return not left

    def cleanup_campaign_tmp(self):
        for p in list(getattr(self, "_campaign_tmp", [])):
            try:
                if os.path.isfile(p):
                    os.remove(p)
            except OSError:
                pass
        self._campaign_tmp = []
        d = os.path.join(os.path.dirname(os.path.abspath(sys.argv[0])), "wc3_output", "_campaign")
        try:
            if os.path.isdir(d) and not os.listdir(d):
                os.rmdir(d)
        except OSError:
            pass

    def save_map(self, out_path=None):
        """Luu map moi. Tra ve report dict hoac None."""
        ed = self.editor
        if ed is None:
            return None
        lg = self._lg()
        if lg is not None and lg.invalid:
            errs = lg.errors()
            self.log("[!] Chưa lưu: còn %d giá trị lỗi (%s)" % (len(errs), errs[0]))
            self.st_lbl.setText("● Còn %d giá trị lỗi — sửa hoặc hoàn tác trước khi lưu" % len(errs))
            if not self._selftest():
                QMessageBox.warning(self, "Chưa lưu được", "Còn %d giá trị lỗi:\n\n%s\n\nSửa hoặc hoàn tác (bảng Thay đổi) "
                                    "trước khi lưu." % (len(errs), "\n".join(errs[:10])))
            self._refresh_diffs()
            return None
        ed.set_script(self.script_tab.current_text() if self.script_tab.modified else None)
        if not ed.dirty():
            if not self._selftest():
                QMessageBox.information(self, "Lưu map", "Chưa có thay đổi nào để lưu.")
            return None
        if ed.script_text is not None:
            warns = wc3_edit.jass_check(ed.script_text)
            if warns:
                self.log("[!] Kiểm tra JASS: %d cảnh báo" % len(warns))
                for w in warns[:20]:
                    self.log("    " + w)
                if not self._selftest():
                    r = QMessageBox.warning(self, "Script có thể lỗi",
                                            "Kiểm tra JASS thấy %d cảnh báo:\n\n%s\n\nVẫn lưu?" % (
                                                len(warns), "\n".join(warns[:12])),
                                            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
                    if r != QMessageBox.Yes:
                        return None
        if out_path is None:
            out_path, _ = QFileDialog.getSaveFileName(self, "Lưu map đã sửa (không ghi đè map gốc)",
                                                      wc3_edit.default_out_path(self.map_path),
                                                      "Warcraft 3 Map (*.w3x *.w3m)")
            if not out_path:
                return None
        QApplication.setOverrideCursor(Qt.WaitCursor)
        self.st_lbl.setText("● Đang lưu map…")
        QApplication.processEvents()
        try:
            rep = ed.save(out_path, log=self.log)
        except (wc3_edit.EditError, OSError) as e:
            QApplication.restoreOverrideCursor()
            self.st_lbl.setText("● Lưu thất bại")
            self.log("[!] Không lưu được map: %s" % e)
            if not self._selftest():
                QMessageBox.critical(self, "Không lưu được map", str(e))
            return None
        QApplication.restoreOverrideCursor()
        for w in rep.get("warnings", []):
            self.log("[!] " + w)
        self.unsaved = False
        self.last_saved = out_path
        self._update_dirty()
        self._refresh_diffs()
        self.st_lbl.setText("● Đã lưu %s (%s byte, sửa %d file)" % (
            os.path.basename(out_path), format(rep["size"], ","), len(rep.get("replaced", []))))
        self.log("[+] Đã lưu map: %s" % out_path)
        if not self._selftest():
            r = QMessageBox.question(self, "Đã lưu map",
                                     "Đã lưu:\n%s\n\nSửa %d file, các file khác giữ nguyên.%s\n\n"
                                     "Mở map vừa lưu để kiểm tra?" % (
                                         out_path, len(rep.get("replaced", [])),
                                         ("\nCảnh báo: " + "; ".join(rep["warnings"])) if rep.get("warnings") else ""),
                                     QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if r == QMessageBox.Yes:
                self.set_map(out_path)
                self.run_analyze()
        return rep

    def select_map(self):
        if not self.confirm_discard():
            return
        p, _ = QFileDialog.getOpenFileName(self, "Chọn map Warcraft 3", os.path.dirname(self.map_path or ""),
                                           "Warcraft 3 Map / Campaign (*.w3x *.w3m *.w3n);;Tất cả (*.*)")
        if p:
            self.set_map(p)

    def open_ai_settings(self, page=0):
        import wc3_ai_settings_ui
        return wc3_ai_settings_ui.open_dialog(self, page=page)

    def open_output(self):
        res = self.result
        if res and res.output_dir and os.path.isdir(res.output_dir):
            try:
                import wc3_rpg_analyzer as core
                core.open_folder(res.output_dir)
            except Exception as e:
                QMessageBox.critical(self, "Lỗi", "Không mở được thư mục:\n%s" % e)

    def run_analyze(self):
        if not self.map_path or (self.worker and self.worker.isRunning()):
            return False
        if not self.confirm_discard():
            return False
        self.unsaved = False
        self.go_btn.setEnabled(False)
        self.open_btn.setEnabled(False)
        self.out_btn.setEnabled(False)
        self.logv.clear()
        self.prog.show()
        self.st_lbl.setObjectName("")
        self.st_lbl.setText("● Đang phân tích %s…" % os.path.basename(self.map_path))
        repolish(self.st_lbl)
        self.t0 = time.time()
        self.worker = AnalyzeWorker(self.map_path, self.output_root, self.opt_all.isChecked(), self.opt_deep.isChecked(), self)
        self.worker.log.connect(self.log)
        self.worker.done.connect(self._finish)
        self.worker.failed.connect(self._failed)
        self.worker.start()
        return True

    def _end(self):
        self.prog.hide()
        self.go_btn.setEnabled(bool(self.map_path))
        self.open_btn.setEnabled(True)

    def _failed(self, tb):
        self._end()
        self.log("[!] Lỗi:\n" + tb)
        self.st_lbl.setText("● Lỗi khi phân tích")
        self.tabs.setCurrentIndex(self.TAB_LOG)
        if "--selftest" not in " ".join(sys.argv):
            QMessageBox.critical(self, "Lỗi", tb.strip().splitlines()[-1])
        self._run_after()

    def _finish(self, res):
        self.result = res
        self._end()
        dt = time.time() - self.t0
        if not res.files:
            self.st_lbl.setText("● Không đọc được map")
            self.tabs.setCurrentIndex(self.TAB_LOG)
            self._run_after()
            return
        self.populate(res)
        self._icon_stats()
        if self.tr_tab is not None:
            try:
                self.tr_tab.set_map(self.map_path, res)
            except Exception as e:  # noqa: BLE001
                self.log("[!] Dịch AI: %s" % e)
        if self.craft_tab is not None:
            try:
                self.craft_tab.set_map(self.map_path, res, log=self.log)
            except Exception as e:  # noqa: BLE001
                self.log("[!] Ghép đồ: %s" % e)
        if self.mm_tab is not None:
            try:
                self.mm_tab.set_map(self.map_path, res, log=self.log)
            except Exception as e:  # noqa: BLE001
                self.log("[!] Mod Menu: %s" % e)
        self.st_lbl.setObjectName("ok")
        self.st_lbl.setText("● Đã đọc MPQ · %s s" % ("%.1f" % dt).replace(".", ","))
        repolish(self.st_lbl)
        if res.output_dir and os.path.isdir(res.output_dir):
            self.out_btn.setEnabled(True)
            self.out_lbl.setText("Lưu tại %s" % os.path.abspath(res.output_dir))
            self.log("\n[+] Kết quả đã lưu tại:\n%s" % os.path.abspath(res.output_dir))
        if self.tabs.currentIndex() in (self.TAB_LOG,) and "--selftest-translate" not in sys.argv:
            self.tabs.setCurrentIndex(self.TAB_UNIT)
        self._run_after()

    def _run_after(self):
        cbs, self.after_done = self.after_done, []
        for cb in cbs:
            cb()

    def _icon_stats(self):
        res = self.result
        if not res or not res.lists:
            self.ic_lbl.setText("")
            return
        n_map = n_bun = n_miss = 0
        for key in ("unit", "item", "ability"):
            for r in res.lists.get(key, []):
                s = ICONS.source(r.get("icon"))
                if s == "map":
                    n_map += 1
                elif s == "bundled":
                    n_bun += 1
                elif s == "missing":
                    n_miss += 1
        t = "Icon: %d từ map" % n_map
        if n_bun:
            t += " · %d từ gói đi kèm" % n_bun
        if n_miss:
            t += " · %d chưa có" % n_miss
        if not wb.available():
            t += " · không có gói icon gốc đi kèm (tùy chọn)"
            self.ic_lbl.setToolTip(wb.status_text())
        self.ic_lbl.setText(t)

    def populate(self, res):
        lists = res.lists or {}
        units, items, abils = lists.get("unit", []), lists.get("item", []), lists.get("ability", [])
        abil_by_id = {r["id"]: r for r in abils}
        users = {}
        for u in units:
            for rid, _ in (u.get("abilities") or []) + (u.get("hero_abilities") or []):
                users.setdefault(rid, []).append(u)
        script = (res.script_text or "").replace("\r\n", "\n").replace("\r", "\n")
        up = script.upper()

        def script_refs(rid, _s=script, _u=up):
            hx = rawcode_hex(rid)
            n = _s.count("'%s'" % rid) + (_u.count(hx) if hx else 0)
            pat = "'%s'" % re.escape(rid) + ("|\\%s" % hx if hx else "")
            return n, pat

        try:
            self.editor = wc3_edit.MapEditor(res)
        except Exception as e:  # noqa: BLE001
            self.editor = None
            self.log("[!] Không bật được chế độ sửa: %s" % e)
        self.last_saved = None
        self.unsaved = False
        if self.editor is None:
            self.set_edit_mode(False)
        recs = {"w3u": {r["id"]: r for r in units}, "w3t": {r["id"]: r for r in items}, "w3a": abil_by_id}
        ctx = dict(abil_by_id=abil_by_id, ability_users=users, script_refs=script_refs, script_name=res.script_name,
                   editor=self.editor, recs=recs)
        if self.editor is not None:
            lg = wc3_edit_logic.EditLogic(self.editor)
            lg.names = {(k, rid): strip_wc3_color(r.get("name") or "") for k, d in recs.items() for rid, r in d.items()
                        if r.get("name")}
            ctx["edit_logic"] = lg
        ICONS.set_map(getattr(res, "icon_data", None) or {})
        self._set_counts(lists)
        self.unit_tab.set_data(units, ctx)
        self.item_tab.set_data(items, ctx)
        self.abil_tab.set_data(abils, ctx)
        self.script_tab.set_script(res.script_name or "script", script,
                                   editable=self.editor is not None and not res.script_lossy
                                   and not (res.script_name or "").startswith("orphan_block"))
        self._update_dirty()
        nfunc = len(re.findall(r"^\s*function\s", script, re.M))
        self.sc_lbl.setText("Script: %s · %s dòng · %s hàm" % (
            res.script_name or "—", format(script.count("\n") + 1 if script else 0, ",").replace(",", "."),
            format(nfunc, ",").replace(",", ".")))
        self.report.setPlainText(res.report_text or "")
        self.fill_files()
        w3i = res.w3i or {}
        name = w3i.get("name") or os.path.splitext(os.path.basename(self.map_path))[0]
        au = w3i.get("author")
        self.map_box.setText("⚑ %s%s" % (wc3_color_html(name), ("  ·  " + html.escape(strip_wc3_color(au))) if au else ""))
        self.map_box.setToolTip(self.map_path)

    def fill_files(self):
        self.files.clear()
        res = self.result
        if not res:
            return
        order = {"ok": 0, "failed": 1, "missing": 2}
        col = {"ok": "#8fbf6a", "failed": "#ff8a70", "missing": "#6f6650"}
        items = []
        for f in sorted(res.files, key=lambda f: order.get(f.status, 3)):
            if f.status == "missing" and not self.show_missing.isChecked():
                continue
            note = f.error if f.status != "ok" else "; ".join(f.notes)
            st = {"ok": "OK", "failed": "LỖI", "missing": "không có"}.get(f.status, f.status)
            it = QTreeWidgetItem([f.name, st, format(f.size, ",") if f.size is not None else "", f.backend or "", note or ""])
            it.setForeground(1, QBrush(QColor(col.get(f.status, TEXT))))
            it.setTextAlignment(2, Qt.AlignRight | Qt.AlignVCenter)
            items.append(it)
        self.files.addTopLevelItems(items)

    def jump_to_ability(self, rid):
        if self.abil_tab.select_id(rid):
            self.tabs.setCurrentIndex(self.TAB_ABIL)

    def open_ability_edit(self, rid):
        """Tu the item/unit: mo ability gan kem o che do sua."""
        self.set_edit_mode(True)
        self.abil_tab.edit_mode = True
        if self.abil_tab.select_id(rid):
            self.abil_tab.show_detail(self.abil_tab.current(), force=True)
            self.tabs.setCurrentIndex(self.TAB_ABIL)

    def goto_object(self, kind, rid):
        """Mo object o tab cua no, giu che do Xem / Chinh sua hien tai."""
        tab, idx = {"w3u": (self.unit_tab, self.TAB_UNIT), "w3t": (self.item_tab, self.TAB_ITEM),
                    "w3a": (self.abil_tab, self.TAB_ABIL)}.get(kind, (None, None))
        if tab is None:
            return False
        if kind == "w3u" and tab.hero_btn is not None and tab.hero_btn.isChecked():
            rec = (tab.ctx.get("recs") or {}).get("w3u", {}).get(rid)
            if rec is not None and not rec.get("hero"):
                tab.hero_btn.setChecked(False)      # loc "Chỉ hero" dang bat -> bo de thay unit thuong
        if tab.search.text():
            tab.search.clear()
            tab.refilter()
        ok = tab.select_id(rid)
        if ok:
            self.tabs.setCurrentIndex(idx)
        return ok

    def jump_to_unit(self, rid):
        if self.unit_tab.select_id(rid):
            self.tabs.setCurrentIndex(self.TAB_UNIT)

    def find_in_script(self, pattern):
        self.tabs.setCurrentIndex(self.TAB_SCRIPT)
        self.script_tab.search_for(pattern, regex=True)


# ---------------------------------------------------------------------------- chay
def make_app(argv=None):
    app = QApplication.instance() or QApplication([sys.argv[0]] + list(argv or []))
    load_fonts()
    app.setFont(mkfont(F_BODY, 14))
    app.setStyle("Fusion")
    app.setStyleSheet(QSS)
    return app


def _edit_steps(win, edit_out):
    """Kich ban sua bang GUI v4.4 (dung widget moi nhu nguoi dung): hero H00X STR (nut +, go 25), mau, toc chay sai;
    Iron Sword I004 -> A008 Iatt 10->20 (the ability gan kem) + cap nhat tooltip; I08P -> A0A2 Ihpg 500->1000;
    luoi cap A02A; bang Thay doi; luu bang nut "Luu map" roi doc lai map da luu."""
    steps = []
    log = []

    def note(msg):
        log.append(msg)
        win.log("[selftest-edit] " + msg)
        try:
            print("[selftest-edit] " + msg, flush=True)
        except Exception:      # console Windows khong in duoc tieng Viet
            print(("[selftest-edit] " + msg).encode("ascii", "replace").decode(), flush=True)

    def pump():
        for _ in range(5):
            QApplication.processEvents()

    def unit_edit():
        win.set_edit_mode(True)
        win.tabs.setCurrentIndex(win.TAB_UNIT)
        u = win.unit_tab
        u.select_id("H00X")
        pump()
        st = u.widget_for(("w3u", "H00X", "ustr", 0))
        st.commit_text("25")
        note("STR go 25 -> %s" % win.editor.value("w3u", "H00X", "ustr"))
        note("uhpm=250 %s" % u.edit_field("uhpm", "250"))
        note("umvs=600 (phai bao loi do) -> %s; loi: %s" % (u.edit_field("umvs", "600"), win._lg().errors()))
        u.mini_level("A02B", 1)
        pump()
        u.scroll.verticalScrollBar().setValue(0)
    steps.append((unit_edit, "qt_unit_edit.png"))

    def item_edit():
        win.tabs.setCurrentIndex(win.TAB_ITEM)
        it = win.item_tab
        it.select_id("I004")
        pump()
        le = it.widget_for(("w3a", "A008", "Iatt", 1)) or it.widget_for(("w3a", "A008", "Iatt", 0))
        le.setFocus()
        le.commit_text("20")
        pump()
        note("I004 Iron Sword -> A008 Iatt 10->20: %s" % win.editor.value("w3a", "A008", "Iatt", 1))
        sums = it._logic().linked_sums("w3t", "I004")
        note("  tong: %s" % ["%s %s->%s" % (f, o, v) for f, _l, o, v, _a, _b in sums])
        sg = it._logic().tooltip_suggestions("w3t", "I004")
        note("  goi y tooltip: %s" % sg)
        it.refresh_all()
        pump()
        bs = list(getattr(it, "sugg_buttons", []))
        if bs:
            it.scroll.ensureWidgetVisible(bs[-1], 40, 60)
    steps.append((item_edit, "qt_item_linked_edit.png"))

    def item_tooltip():
        it = win.item_tab
        for b in list(getattr(it, "sugg_buttons", []))[-1:]:
            b.click()
        pump()
        note("  tooltip sau cap nhat: %s" % str(win.editor.value("w3t", "I004", "utub"))[-14:])
        le = it.widget_for(("w3a", "A008", "Iatt", 1))
        it._open_drawer(("w3a", "A008", "Iatt", 1))
        pump()
        it.scroll.ensureWidgetVisible(le, 40, 60)
    steps.append((item_tooltip, "qt_item_tooltip_preview.png"))

    def item_heal():
        it = win.item_tab
        it.select_id("I08P")
        pump()
        le = it.widget_for(("w3a", "A0A2", "Ihpg", 1)) or it.widget_for(("w3a", "A0A2", "Ihpg", 0))
        le.commit_text("1000")
        pump()
        note("I08P -> A0A2 Ihpg 500->1000: %s" % win.editor.value("w3a", "A0A2", "Ihpg", 1))
        it.refresh_all()
        for b in list(getattr(it, "sugg_buttons", []))[-1:]:
            b.click()
        pump()
        note("  tooltip: %s" % str(win.editor.value("w3t", "I08P", "utub"))[-44:])
        it._open_drawer(("w3a", "A0A2", "Ihpg", 1))
        it.scroll.ensureWidgetVisible(le, 40, 160)
    steps.append((item_heal, "qt_item_heal_edit.png"))

    def abil_edit():
        win.tabs.setCurrentIndex(win.TAB_ABIL)
        a = win.abil_tab
        a.select_id("A02A")
        pump()
        a.grid.edit_cell("acdn", 1, "3.5")
        pump()
        a.grid.select("acdn", 9)
        pump()
        q = a.quick
        q.r_rng.setChecked(True)
        q.ra.setValue(9)
        q.rb.setValue(10)
        q.la.setValue(8)
        q.lb.setValue(10)
        q.lx.setText("3.6")
        q.ly.setText("2.5")
        q.apply_linear()
        pump()
        a.grid.edit_cell("acdn", 7, "-1")
        pump()
        a.grid.select("acdn", 9)
        note("A02A acdn: %s" % [win.editor.value("w3a", "A02A", "acdn", lv) for lv in (1, 7, 8, 9, 10)])
        note("  loi: %s" % win._lg().errors())
    steps.append((abil_edit, "qt_ability_grid.png"))

    def diff():
        a = win.abil_tab
        a.side.show_diff()
        a.diff.refresh()
        note("bang Thay doi: %s · nut Luu map bat=%s (phai tat khi con loi)" % (a.side.b_diff.text(), a.diff.b_save.isEnabled()))
        note("luu khi con loi -> %s" % win._save_clicked())
    steps.append((diff, "qt_diff_panel.png"))

    def fix_and_save():
        a = win.abil_tab
        rows = [r for r in a.diff.rows if r[2] == "acdn" and r[3] == 7]
        win.undo_key(("w3a", "A02A", "acdn", 7))
        win.undo_key(("w3u", "H00X", "umvs", 0))
        note("hoan tac 2 o loi -> loi con lai: %s" % win._lg().errors())
        a.diff.refresh()
        if rows:
            note("bam dong Thay doi -> nhay toi: %s" % win.navigate("w3a", "A02A", "acdn", 9))
        win.last_saved = edit_out
        a.diff.refresh()
        note("nut Luu map bat=%s" % a.diff.b_save.isEnabled())
        a.diff.b_save.click()
        note("save %s" % ("OK" if win.last_saved == edit_out and not win.unsaved else "THAT BAI"))
        # doc lai map vua luu
        import wc3_extract as _ex
        e2 = wc3_edit.MapEditor(_ex.analyze(edit_out, save=False))
        note("doc lai: STR=%s uhpm=%s umvs=%s A008.Iatt=%s A0A2.Ihpg=%s A02A.acdn=%s" % (
            e2.value("w3u", "H00X", "ustr"), e2.value("w3u", "H00X", "uhpm"), e2.value("w3u", "H00X", "umvs"),
            e2.value("w3a", "A008", "Iatt", 1), e2.value("w3a", "A0A2", "Ihpg", 1),
            [e2.value("w3a", "A02A", "acdn", lv) for lv in (1, 7, 8, 9, 10)]))
        note("doc lai tooltip I004: %s | I08P: %s" % (str(e2.value("w3t", "I004", "utub"))[-14:],
                                                      str(e2.value("w3t", "I08P", "utub"))[-44:]))
        win.tabs.setCurrentIndex(win.TAB_ABIL)
    steps.append((fix_and_save, "qt_after_save.png"))

    def used_by():
        win.tabs.setCurrentIndex(win.TAB_ABIL)
        a = win.abil_tab
        a.select_id("A009")
        pump()
        chips = getattr(a, "used_by_chips", {})
        note("A009 Dung boi: %s" % ", ".join(sorted(chips)))
        w = a.shared_warn if getattr(a, "shared_warn", None) is not None else None
        note("canh bao co link: %s" % (w is not None and "href=" in w.text()))
        if chips:
            last = list(chips.values())[-1]
            a.scroll.ensureWidgetVisible(last, 10, 40)
        a.scroll.verticalScrollBar().setValue(a.scroll.verticalScrollBar().maximum())
    steps.append((used_by, "qt_ability_used_by.png"))

    def used_by_click():
        a = win.abil_tab
        chips = getattr(a, "used_by_chips", {})
        c = chips.get("I004") or (list(chips.values())[0] if chips else None)
        if c is not None:
            c.clicked.emit(c.rid)
            pump()
        cur = win.tabs.currentIndex()
        rec = win.item_tab.current() if cur == win.TAB_ITEM else None
        note("bam I004 -> tab=%s item=%s che do sua=%s" % (win.tabs.tabText(cur), rec and rec.get("id"),
                                                          win.item_tab.edit_mode))
        win.item_tab.scroll.verticalScrollBar().setValue(0)
    steps.append((used_by_click, "qt_used_by_click_item.png"))
    return steps


def _selftest_shots(win, out_dir, close=True, edit_out=None):
    """Kiem thu: sau khi phan tich xong -> chup man hinh cac tab vao out_dir roi thoat.
    edit_out: chay kich ban sua + luu map (thay cho chup cac tab thuong)."""
    os.makedirs(out_dir, exist_ok=True)
    steps = []

    def shot(name):
        QApplication.processEvents()
        win.grab().save(os.path.join(out_dir, name))
        if name in ("qt_unit_hero.png", "qt_unit_edit.png"):   # hang header + tab (kiem tra tab khong bi cat / nut truot)
            from PySide6.QtCore import QRect
            h = win.tabs.mapTo(win, win.tabs.tabBar().geometry().bottomLeft()).y() + 4
            win.grab(QRect(0, 0, win.width(), h)).save(os.path.join(out_dir, name.replace(".png", "_tabrow.png")))
            tb = win.tabs.tabBar()
            last = tb.tabRect(tb.count() - 1)
            corner = win.tabs.cornerWidget(Qt.TopRightCorner)
            cx = corner.mapTo(win.tabs, corner.rect().topLeft()).x() if corner and corner.isVisible() else win.tabs.width()
            hl_min = win._hl.minimumSize().width()
            msg = ("[selftest-tabs] header_min=%d " % hl_min) + ("%s: win=%d tabbar_right=%d corner_x=%d corner_right=%d win_right=%d scroll_btn=%s clipped=%s"
                   % (name, win.width(), tb.mapTo(win.tabs, last.topRight()).x(), cx,
                      corner.mapTo(win, corner.rect().topRight()).x() if corner else -1, win.width(),
                      tb.usesScrollButtons(),
                      any(tb.tabRect(i).width() < tb.tabSizeHint(i).width() for i in range(tb.count()))
                      or tb.mapTo(win.tabs, last.topRight()).x() > cx))
            win.log(msg)
            try:
                print(msg, flush=True)
            except Exception:
                pass
        if name == "qt_unit_hero.png":
            m = win.opt_btn.menu()
            m.popup(win.opt_btn.mapToGlobal(win.opt_btn.rect().bottomLeft()))
            QApplication.processEvents()
            m.grab().save(os.path.join(out_dir, "qt_options_menu.png"))
            m.hide()

    def unit():
        win.tabs.setCurrentIndex(win.TAB_UNIT)
        u = win.unit_tab
        u.hero_btn.setChecked(True)
        u.sort.setCurrentIndex(2)
        u.select_id("H00X")
    steps.append((unit, "qt_unit_hero.png"))
    steps.append((lambda: win.unit_tab.select_id("H004"), "qt_unit_hero2.png"))
    def builtin():
        win.unit_tab.hero_btn.setChecked(False)
        win.unit_tab.select_id("hcas")
    steps.append((builtin, "qt_unit_builtin.png"))
    steps.append((lambda: (win.tabs.setCurrentIndex(win.TAB_ITEM), win.item_tab.select_id("I00S")), "qt_item.png"))
    steps.append((lambda: win.jump_to_ability("A02A"), "qt_ability.png"))

    def used_by_view():
        win.jump_to_ability("A009")
        QApplication.processEvents()
        sb = win.abil_tab.scroll.verticalScrollBar()
        sb.setValue(sb.maximum())
    steps.append((used_by_view, "qt_ability_used_by_view.png"))
    steps.append((lambda: (win.tabs.setCurrentIndex(win.TAB_SCRIPT), win.script_tab.search_for("GetSpellAbilityId")),
                  "qt_script.png"))
    steps.append((lambda: win.tabs.setCurrentIndex(win.TAB_FILES), "qt_files.png"))
    if edit_out:
        steps = _edit_steps(win, edit_out)

    def run(i=0):
        if i >= len(steps):
            if close:
                QTimer.singleShot(200, win.close)
            return
        fn, name = steps[i]
        try:
            fn()
        except Exception as e:  # khong de kiem thu treo
            win.log("[selftest] %s: %s" % (name, e))
        QTimer.singleShot(700, lambda: (shot(name), run(i + 1)))
    win.after_done.append(lambda: QTimer.singleShot(500, run))


def run(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    app = make_app()
    win = MainWindow()
    shots = None
    if "--selftest-size" in argv:   # vd --selftest-size 1100x760
        i = argv.index("--selftest-size")
        w_, h_ = (int(x) for x in argv[i + 1].lower().split("x"))
        del argv[i:i + 2]
        win._selftest_w = w_
        win.resize(w_, h_)
    if "--selftest-shots" in argv:
        i = argv.index("--selftest-shots")
        shots = argv[i + 1] if i + 1 < len(argv) else "qt_shots"
        del argv[i:i + 2]
        edit_out = None
        if "--selftest-edit" in argv:
            j = argv.index("--selftest-edit")
            edit_out = argv[j + 1]
            del argv[j:j + 2]
        _selftest_shots(win, shots, edit_out=edit_out)
    if "--selftest-translate" in argv:     # v4.5: kiem thu tab Dich AI (mock, khong goi AI) + luu _VI
        i = argv.index("--selftest-translate")
        tdir = argv[i + 1]
        del argv[i:i + 2]
        import wc3_translate_ui
        wc3_translate_ui.selftest(win, tdir)
    if "--selftest-ai" in argv:            # v4.7: chup hop thoai Cai dat AI + dong model gon
        i = argv.index("--selftest-ai")
        adir = argv[i + 1]
        del argv[i:i + 2]
        import wc3_ai_settings_ui
        win.show()
        wc3_ai_settings_ui.selftest(win, adir)
    if "--selftest-craft" in argv:         # v4.6: kiem thu tab Ghep do (mock AI) + chup man hinh
        i = argv.index("--selftest-craft")
        cdir = argv[i + 1]
        del argv[i:i + 2]
        import wc3_craft_ui
        wc3_craft_ui.selftest(win, cdir)
    if "--selftest" in " ".join(sys.argv) or getattr(win, "_selftest_w", None):
        win.show()
    else:
        scr = QApplication.primaryScreen()
        if scr is not None:
            av = scr.availableGeometry()
            win.resize(min(1280, av.width()), min(800, av.height()))
        win.showMaximized()          # man 1920x1080 @150% = 1280x720 logic: mo toan man hinh (tru taskbar)
    maps = [a for a in argv if not a.startswith("-") and os.path.isfile(a)]
    if maps:
        win.set_map(maps[0])
        QTimer.singleShot(300, win.run_analyze)
    if "--selftest-close" in argv:
        QTimer.singleShot(4000, win.close)
    app.aboutToQuit.connect(win.shutdown_workers)
    rc = app.exec()
    if any(t.isRunning() for t in _ORPHAN_THREADS):
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(rc)           # khong de Python huy QThread dang chay (abort)
    return rc


if __name__ == "__main__":
    sys.exit(run())
