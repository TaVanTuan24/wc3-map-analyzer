# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec: 1 file .exe, GUI PySide6 (khong console).  Build:  pyinstaller --clean WC3_RPG_Analyzer.spec
# Chi giu QtCore/QtGui/QtWidgets + plugin can thiet; bo translations, opengl32sw, QtNetwork/Qml/Quick/Pdf/Svg...
import os
here = os.path.abspath(SPECPATH)
fonts = os.path.join(here, "assets", "fonts")

datas = [(os.path.join(here, "wc3_fields.json"), "."),
         (os.path.join(here, "assets", "wc3.ico"), "assets")]
# icon + du lieu goc WC3 1.31.1 (xem README) - TUY CHON: clone sach tu GitHub khong co file nay (khong dua tai san game
# vao repo). Thieu -> van build duoc, chi bao cho nguoi build biet; co -> dong goi nhu truoc.
builtin_pack = os.path.join(here, "assets", "wc3_builtin.zip")
if os.path.isfile(builtin_pack):
    datas += [(builtin_pack, "assets")]
    print("[spec] assets/wc3_builtin.zip: co -> dong goi icon + du lieu goc WC3 1.31.1 vao exe.")
else:
    print("[spec] CANH BAO: khong co assets/wc3_builtin.zip (tuy chon) -> build tiep KHONG co goi icon goc. "
          "Tool van chay; icon goc cua game se hien chu cai. Muon co icon goc: tao goi tu ban WC3 1.31.1 cua ban bang\n"
          "       python tools/build_builtin_pack.py \"<thu muc Warcraft III 1.31.1>\" assets/wc3_builtin.zip\n"
          "       roi build lai. Khong dua goi nay vao repo.")
datas += [(os.path.join(fonts, f), os.path.join("assets", "fonts")) for f in os.listdir(fonts)]
# v4.5 Dich AI: goi wc3tr + common.j / blizzard.j (1.27, 1.31.1) cho kiem tra JASS. KHONG dong goi file pjass (ELF Linux)
# v4.6 Ghep do: wc3_craft (backend tinh), wc3_craft_ai (quet AI + doi chieu), wc3_craft_ui (tab Ghep do)
# v4.7 Cai dat AI: wc3_ai_settings (tai khoan/model/du phong, key DPAPI), wc3_ai_settings_ui (hop thoai + dong model gon)
tr_data = os.path.join(here, "wc3tr", "data")
datas += [(os.path.join(tr_data, f), os.path.join("wc3tr", "data")) for f in sorted(os.listdir(tr_data)) if f.lower().endswith(".j")]

QT_EXCLUDE_MODULES = [
    "PySide6.QtNetwork", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtQuickWidgets", "PySide6.QtQuickControls2",
    "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick", "PySide6.QtWebChannel",
    "PySide6.QtWebSockets", "PySide6.Qt3DCore", "PySide6.Qt3DRender", "PySide6.Qt3DExtras", "PySide6.Qt3DInput",
    "PySide6.QtMultimedia", "PySide6.QtMultimediaWidgets", "PySide6.QtSql", "PySide6.QtTest", "PySide6.QtPdf",
    "PySide6.QtPdfWidgets", "PySide6.QtSvg", "PySide6.QtSvgWidgets", "PySide6.QtOpenGL", "PySide6.QtOpenGLWidgets",
    "PySide6.QtPrintSupport", "PySide6.QtDBus", "PySide6.QtXml", "PySide6.QtConcurrent", "PySide6.QtHelp",
    "PySide6.QtDesigner", "PySide6.QtUiTools", "PySide6.QtCharts", "PySide6.QtDataVisualization",
    "PySide6.QtBluetooth", "PySide6.QtPositioning", "PySide6.QtSerialPort", "PySide6.QtSensors",
]

# Pillow: chi can giai ma BLP/DDS/JPEG/PNG/TGA -> bo cac extension nang (AVIF, WebP, FreeType, LittleCMS...)
PIL_EXCLUDE = ["PIL._avif", "PIL.AvifImagePlugin", "PIL._webp", "PIL.WebPImagePlugin", "PIL._imagingft",
               "PIL.ImageFont", "PIL._imagingcms", "PIL.ImageCms", "PIL._imagingmath", "PIL.ImageMath",
               "PIL._imagingmorph", "PIL.ImageMorph", "PIL._imagingtk", "PIL.ImageTk", "PIL.ImageQt",
               "PIL.ImageShow", "PIL.ImageGrab", "numpy"]

a = Analysis(
    [os.path.join(here, "wc3_rpg_analyzer.py")],
    pathex=[here],
    datas=datas,
    hiddenimports=["wc3_craft_embed", "wc3_modmenu", "wc3_modmenu_jass", "wc3_modmenu_ui", "wc3_mpq", "wc3_objdata", "wc3_extract", "wc3_search", "wc3_slk", "wc3_lists", "wc3_qt_gui",
                   "wc3_icons", "wc3_builtin", "wc3_objwriter", "wc3_mpq_writer", "wc3_edit", "wc3_edit_logic", "wc3_edit_ui", "wc3_slkwriter", "wc3_translate", "wc3_translate_ui", "wc3_craft", "wc3_craft_ai", "wc3_craft_ui", "wc3_lua", "wc3_campaign", "wc3_ai_settings", "wc3_ai_settings_ui", "wc3tr", "wc3tr.extract", "wc3tr.textfmt", "wc3tr.jassx", "wc3tr.objdata", "wc3tr.binspans", "wc3tr.wts", "wc3tr.glossary", "wc3tr.llm", "sqlite3", "ssl", "_ssl", "csv", "concurrent.futures", "mpyq", "PIL.Image", "PIL.BlpImagePlugin", "PIL.DdsImagePlugin", "PIL.JpegImagePlugin",
                   "PIL.PngImagePlugin", "PIL.TgaImagePlugin", "PySide6.QtCore", "PySide6.QtGui", "PySide6.QtWidgets"],
    # ban exe dung GUI Qt; GUI tkinter cu van co o dang .py (wc3_rpg_analyzer_tk.py) nhung khong dong goi
    excludes=["unittest", "pydoc", "test", "tkinter", "_tkinter", "wc3_rpg_analyzer_tk"] + QT_EXCLUDE_MODULES + PIL_EXCLUDE,   # v4.5: giu ssl/_ssl/_hashlib (https toi API AI)
    noarchive=False,
)

KEEP_PLUGINS = ("platforms/qwindows", "imageformats/qico")   # dung style Fusion co san -> khong can plugin styles
DROP_DLL = ("opengl32sw", "qt6network", "qt6qml", "qt6quick", "qt6pdf", "qt6svg", "qt6opengl", "qt6virtualkeyboard",
            "d3dcompiler", "qt6dbus")   # v4.5: giu libcrypto/libssl (OpenSSL cho https)


def _keep(entry):
    dest = entry[0].replace("\\", "/").lower()
    if "/translations/" in dest or dest.endswith(".qm"):
        return False
    if "/plugins/" in dest:
        return any(k in dest for k in KEEP_PLUGINS)
    base = dest.rsplit("/", 1)[-1]
    return not any(base.startswith(d) for d in DROP_DLL)


a.binaries = [b for b in a.binaries if _keep(b)]
a.datas = [d for d in a.datas if _keep(d)]

pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, a.binaries, a.datas, [],
    name="WC3_RPG_Analyzer",
    console=False,
    icon=os.path.join(here, "assets", "wc3.ico"),
    upx=False,
    runtime_tmpdir=None,
)
