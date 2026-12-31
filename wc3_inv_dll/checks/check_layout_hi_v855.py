#!/usr/bin/env python3
"""v8.55 layout check cho bang F11 (wc3hi_BuildUI): moi frame nam trong panel 0.62 x 0.40, khong chong lan (tru header nen)."""
import re, sys
from pathlib import Path
W, H = 0.62, 0.40
src = Path(sys.argv[1]).read_text(encoding="utf-8")
m = re.search(r"^function wc3hi_BuildUI takes[\s\S]*?^endfunction$", src, re.M)
body = m[0]
if re.search(r"\bBlzFrameSetLevel\s*\(", re.sub(r"(?m)//.*$", "", src)):
    sys.exit("BlzFrameSetLevel is banned")
num = r"(-?\d*\.\d+|-?\d+)"
rects = []
for mm in re.finditer(r'wc3hi_(Txt|Btn)\("(\w+)", "[^"]*", ' + num + ", " + num + ", " + num + ", " + num, body):
    rects.append((mm[1] + ":" + mm[2] + "@" + mm[3] + "," + mm[4], *map(float, mm.groups()[2:6])))
for mm in re.finditer(r"wc3hi_PlaceT\((wc3hi_\w+), " + num + ", " + num + ", " + num + ", " + num + r"\)", body):
    rects.append((mm[1], *map(float, mm.groups()[1:5])))
for k in range(30):
    rects.append((f"slot{k}", 0.026 + (k % 6) * 0.044, 0.054 + (k // 6) * 0.044, 0.040, 0.040))
header = (0.014, 0.014, 0.592, 0.032)
bad = 0
for name, x, y, w, h in rects:
    if x < 0.012 or y < 0.012 or x + w > W - 0.012 + 1e-9 or y + h > H - 0.008 + 1e-9:
        print("OUTSIDE", name, x, y, w, h); bad += 1
# msg overlay trung vung luoi (chi hien khi luoi an) -> bo qua khi so chong lan
rects = [r for r in rects if not r[0].startswith("Txt:WC3MM_LabelCenter")]
for i in range(len(rects)):
    for j in range(i + 1, len(rects)):
        a, b = rects[i], rects[j]
        if a[1] < b[1] + b[3] - 1e-9 and b[1] < a[1] + a[3] - 1e-9 and a[2] < b[2] + b[4] - 1e-9 and b[2] < a[2] + a[4] - 1e-9:
            print("OVERLAP", a[0], b[0]); bad += 1
print(f"check_layout_hi_v855: {len(rects)} frames, {bad} issues")
sys.exit(1 if bad else 0)
