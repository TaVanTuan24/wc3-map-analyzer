"""Dung assets/wc3_builtin.zip tu ban Warcraft III 1.30+ (CASC) cua nguoi dung - chay luc DEV, KHONG nam trong exe.
  python tools/build_builtin_pack.py "<thu muc Warcraft 1.31.1>" [assets/wc3_builtin.zip]
Noi dung zip:
  meta.json                      thong tin nguon
  data/Units/<file>              SLK + *Func/*Strings.txt goc (lop co ban + de len bang _Balance/Custom_V0 + chuoi enUS)
  icons/<thu_muc>/<ten>.jpg      icon 64x64 (CommandButtons, PassiveButtons), ten chu thuong, bo DIS*
"""
import io
import json
import os
import re
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import casc_local  # noqa: E402
import wc3_icons  # noqa: E402

DATA_RX = re.compile(r"^(unitdata|unitui|unitbalance|unitweapons|unitabilities|abilitydata|itemdata|unitmetadata|abilitymetadata)\.slk$|"
                     r"^(\w*unit|\w*ability|item|command)(func|strings)\.txt$", re.I)
JPEG_Q = 88


def main(game_dir, out_zip):
    from PIL import Image
    g = casc_local.Casc(game_dir)
    ents = {}
    for l in g.root_data().decode("utf-8", "replace").splitlines():
        p = l.split("|")
        if len(p) >= 2:
            ents[p[0]] = bytes.fromhex(p[1])
    layers = [("War3.w3mod:Units/", "base"), ("War3.w3mod:_Balance/Custom_V0.w3mod:Units/", "custom_v0"),
              ("War3.w3mod:_Locales/enUS.w3mod:Units/", "enUS")]
    data = {}
    for pre, tag in layers:
        for n, ck in ents.items():
            if n.startswith(pre) and "/" not in n[len(pre):] and DATA_RX.match(n[len(pre):]):
                d = g.read_ckey(ck)
                if d is not None:
                    data[n[len(pre):].lower()] = (n[len(pre):], d, tag)
    # ten field cua World Editor (WESTRING_AEVAL_IATT=Attack Bonus...) -> nhan field trong che do sua (chi giu dong *EVAL_*)
    wes = ents.get("War3.w3mod:_Locales/enUS.w3mod:UI/WorldEditStrings.txt")
    if wes:
        t = g.read_ckey(wes).decode("utf-8", "replace")
        keep = [ln for ln in t.splitlines() if re.match(r"^WESTRING_(?:[AUIBDGH]EVAL|UNITCLASS|AE?_|ITEMCLASS)", ln)]
        data["__wes"] = ("../UI/WorldEditStrings.txt", ("\r\n".join(keep) + "\r\n").encode("utf-8"), "enUS")
    icons = {}
    pre = "war3.w3mod:replaceabletextures/"
    for n, ck in ents.items():
        low = n.lower()
        if not low.startswith(pre):
            continue
        rest = low[len(pre):]
        m = re.match(r"^(commandbuttons|passivebuttons)/([^/]+)\.blp$", rest)
        if not m or m.group(2).startswith("dis"):
            continue
        d = g.read_ckey(ck)
        im = wc3_icons.decode_icon(d).convert("RGB")
        if im.size != (64, 64):
            im = im.resize((64, 64), Image.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=JPEG_Q, optimize=True)
        icons["icons/%s/%s.jpg" % (m.group(1), m.group(2))] = buf.getvalue()
    meta = {"source": "Warcraft III %s (CASC), ban cua nguoi dung" % g.version,
            "layers": ["War3.w3mod:Units", "_Balance/Custom_V0 (de len)", "_Locales/enUS (chuoi)"],
            "icons": len(icons), "data_files": len(data), "icon_format": "JPEG q%d 64x64" % JPEG_Q}
    os.makedirs(os.path.dirname(os.path.abspath(out_zip)), exist_ok=True)
    with zipfile.ZipFile(out_zip, "w") as z:
        z.writestr("meta.json", json.dumps(meta, indent=1), zipfile.ZIP_DEFLATED)
        for k, (nm, d, tag) in sorted(data.items()):
            z.writestr(os.path.normpath("data/Units/" + nm).replace(os.sep, "/"), d, zipfile.ZIP_DEFLATED, 9)
        for k, d in sorted(icons.items()):
            z.writestr(k, d, zipfile.ZIP_STORED)
    print(meta, os.path.getsize(out_zip))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(HERE), "assets", "wc3_builtin.zip"))
