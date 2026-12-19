#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WC3 RPG Map Analyzer - GIAO DIEN CU (tkinter), giu lai lam du phong.
Giao dien mac dinh moi (PySide6, phong cach Warcraft) nam o wc3_qt_gui.py / wc3_rpg_analyzer.py.
Chay ban nay:  python wc3_rpg_analyzer_tk.py   hoac   python wc3_rpg_analyzer.py --tk
- Giu nguyen cach dung cua v2 (GUI tkinter: Log / Script / Object Data, ket qua o wc3_output/<ten_map>_data/)
- v3: bo doc MPQ tu viet (wc3_mpq) chiu duoc map bao ve; mpyq chi la fallback
- v3: parse object data dung chuan (v1/2/3, level/data-pointer, TRIGSTR, ten field)
- v3: tab danh sach file, tim kiem trong script co highlight, nut mo thu muc ket qua, chay nen (khong dung UI)

Cac module can nam cung thu muc: wc3_mpq.py, wc3_objdata.py, wc3_extract.py, wc3_search.py
"""
import os
import queue
import subprocess
import sys
import threading

import wc3_extract as ex
import wc3_search as se
import wc3_lists as wl

VERSION = "4.8"

# ---------------------------------------------------------------------------
# Tuong thich v2: analyze_map(map_path, log_callback) -> (output_dir, script_text, summary, "")
# ---------------------------------------------------------------------------


def analyze_map(map_path, log_callback=None):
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


MAX_SCRIPT_CHARS = 12_000_000


class AnalyzerGUI:
    def __init__(self, root):
        import tkinter as tk
        from tkinter import ttk, scrolledtext
        self.tk, self.ttk = tk, ttk
        self.root = root
        root.title("WC3 RPG Map Analyzer v%s" % VERSION)
        root.geometry("1100x760")
        root.minsize(900, 560)
        try:
            ttk.Style().theme_use("clam")
        except Exception:
            pass

        self.map_path = None
        self.output_root = ex.default_output_root()
        self.result = None
        self.q = queue.Queue()
        self.running = False
        self.matches = []
        self.cur = -1

        top = ttk.Frame(root, padding=10)
        top.pack(fill=tk.X)
        ttk.Label(top, text="WC3 RPG Map Analyzer", font=("Segoe UI", 14, "bold")).pack(side=tk.LEFT)
        bf = ttk.Frame(top)
        bf.pack(side=tk.RIGHT)
        ttk.Button(bf, text="Chọn Map (.w3x/.w3m)", command=self.select_map).pack(side=tk.LEFT, padx=4)
        self.analyze_btn = ttk.Button(bf, text="Phân tích", command=self.run_analyze, state=tk.DISABLED)
        self.analyze_btn.pack(side=tk.LEFT, padx=4)
        self.open_btn = ttk.Button(bf, text="Mở thư mục kết quả", command=self.open_output, state=tk.DISABLED)
        self.open_btn.pack(side=tk.LEFT, padx=4)

        opt = ttk.Frame(root)
        opt.pack(fill=tk.X, padx=10)
        self.opt_all = tk.BooleanVar(value=False)
        self.opt_deep = tk.BooleanVar(value=False)
        ttk.Checkbutton(opt, text="Xuất đầy đủ (mọi file: raw, terrain, import, report... - mặc định chỉ script/unit/ability/item)",
                        variable=self.opt_all).pack(side=tk.LEFT)
        ttk.Checkbutton(opt, text="Quét sâu (khôi phục block không tên)", variable=self.opt_deep).pack(side=tk.LEFT, padx=12)
        self.path_var = tk.StringVar(value="Chưa chọn file")
        ttk.Label(root, textvariable=self.path_var, foreground="gray").pack(fill=tk.X, padx=10, pady=(4, 0))
        self.progress = ttk.Progressbar(root, mode="indeterminate")
        self.progress.pack(fill=tk.X, padx=10, pady=(4, 0))

        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # Log
        self.log_text = scrolledtext.ScrolledText(self.notebook, wrap=tk.WORD, font=("Consolas", 10))
        self.notebook.add(self.log_text, text="Log")

        # Files
        ff = ttk.Frame(self.notebook)
        self.notebook.add(ff, text="Danh sách file")
        cols = ("name", "status", "size", "backend", "note")
        self.tree = ttk.Treeview(ff, columns=cols, show="headings")
        for c, t, w in (("name", "Tên file", 300), ("status", "Trạng thái", 90), ("size", "Kích thước", 110),
                        ("backend", "Bộ đọc", 110), ("note", "Ghi chú / lỗi", 420)):
            self.tree.heading(c, text=t)
            self.tree.column(c, width=w, anchor=tk.W)
        sb = ttk.Scrollbar(ff, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree.tag_configure("ok", foreground="#116611")
        self.tree.tag_configure("failed", foreground="#aa1111")
        self.tree.tag_configure("missing", foreground="#888888")
        self.show_missing = tk.BooleanVar(value=False)

        # Script + search
        sf = ttk.Frame(self.notebook)
        self.notebook.add(sf, text="Script")
        bar = ttk.Frame(sf, padding=(0, 4))
        bar.pack(fill=tk.X)
        ttk.Label(bar, text="Tìm:").pack(side=tk.LEFT)
        self.search_var = tk.StringVar()
        ent = ttk.Entry(bar, textvariable=self.search_var, width=34)
        ent.pack(side=tk.LEFT, padx=4)
        ent.bind("<Return>", lambda e: self.on_search())
        self.case_var = tk.BooleanVar(value=False)
        self.regex_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(bar, text="Aa", variable=self.case_var).pack(side=tk.LEFT)
        ttk.Checkbutton(bar, text="Regex", variable=self.regex_var).pack(side=tk.LEFT)
        ttk.Button(bar, text="Tìm", command=self.on_search).pack(side=tk.LEFT, padx=2)
        ttk.Button(bar, text="◀", width=3, command=lambda: self.goto(-1)).pack(side=tk.LEFT)
        ttk.Button(bar, text="▶", width=3, command=lambda: self.goto(1)).pack(side=tk.LEFT)
        self.search_info = tk.StringVar(value="")
        ttk.Label(bar, textvariable=self.search_info, foreground="gray").pack(side=tk.LEFT, padx=8)
        self.script_text = scrolledtext.ScrolledText(sf, wrap=tk.NONE, font=("Consolas", 9), undo=False)
        xs = ttk.Scrollbar(sf, orient=tk.HORIZONTAL, command=self.script_text.xview)
        self.script_text.configure(xscrollcommand=xs.set)
        xs.pack(side=tk.BOTTOM, fill=tk.X)
        self.script_text.pack(fill=tk.BOTH, expand=True)
        self.script_text.tag_configure("hit", background="#fff3a0")
        self.script_text.tag_configure("cur", background="#ff9f43")
        self.script_text.bind("<Control-f>", lambda e: (ent.focus_set(), "break")[1])

        # Danh sach toi gian (id / ten / mo ta)
        lf = ttk.Frame(self.notebook)
        self.notebook.add(lf, text="Object Data")
        lb = ttk.Frame(lf, padding=(0, 4))
        lb.pack(fill=tk.X)
        ttk.Label(lb, text="Danh sách:").pack(side=tk.LEFT)
        self.list_var = tk.StringVar(value="Item")
        self.list_cb = ttk.Combobox(lb, textvariable=self.list_var, state="readonly", width=22,
                                    values=["Item", "Unit", "Ability"])
        self.list_cb.pack(side=tk.LEFT, padx=4)
        self.list_cb.bind("<<ComboboxSelected>>", lambda e: self.show_list())
        ttk.Label(lb, text="Lọc:").pack(side=tk.LEFT, padx=(12, 0))
        self.filter_var = tk.StringVar()
        fe = ttk.Entry(lb, textvariable=self.filter_var, width=34)
        fe.pack(side=tk.LEFT, padx=4)
        self.filter_var.trace_add("write", lambda *a: self.show_list())
        self.hero_only = tk.BooleanVar(value=False)
        self.hero_cb = ttk.Checkbutton(lb, text="Chỉ hero", variable=self.hero_only, command=self.show_list)
        self.hero_cb.pack(side=tk.LEFT, padx=(8, 0))
        self.list_info = tk.StringVar(value="")
        ttk.Label(lb, textvariable=self.list_info, foreground="gray").pack(side=tk.LEFT, padx=8)
        pw = ttk.PanedWindow(lf, orient=tk.VERTICAL)
        pw.pack(fill=tk.BOTH, expand=True)
        tf = ttk.Frame(pw)
        self.list_tree = ttk.Treeview(tf, columns=("id", "name", "hero", "hp", "mana", "dmg", "armor", "description"),
                                      show="headings")
        for c, t, w in (("id", "ID", 70), ("name", "Tên", 240), ("hero", "Hero", 50), ("hp", "HP", 80),
                        ("mana", "Mana", 70), ("dmg", "Dmg", 80), ("armor", "Giáp", 60), ("description", "Mô tả", 600)):
            self.list_tree.heading(c, text=t)
            self.list_tree.column(c, width=w, anchor=tk.W, stretch=(c == "description"))
        lsb = ttk.Scrollbar(tf, orient=tk.VERTICAL, command=self.list_tree.yview)
        self.list_tree.configure(yscrollcommand=lsb.set)
        self.list_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        lsb.pack(side=tk.RIGHT, fill=tk.Y)
        self.list_tree.bind("<<TreeviewSelect>>", lambda e: self.show_record())
        self.rec_text = scrolledtext.ScrolledText(pw, wrap=tk.WORD, font=("Consolas", 10), height=8)
        pw.add(tf, weight=4)
        pw.add(self.rec_text, weight=1)
        self._shown = []

        # Object data chi tiet (dump day du)
        of = ttk.Frame(self.notebook)
        self.notebook.add(of, text="Object Data (chi tiết)")
        ob = ttk.Frame(of, padding=(0, 4))
        ob.pack(fill=tk.X)
        ttk.Label(ob, text="Loại:").pack(side=tk.LEFT)
        self.kind_var = tk.StringVar(value="Tổng quan")
        self.kind_cb = ttk.Combobox(ob, textvariable=self.kind_var, state="readonly", width=34, values=["Tổng quan"])
        self.kind_cb.pack(side=tk.LEFT, padx=4)
        self.kind_cb.bind("<<ComboboxSelected>>", lambda e: self.show_kind())
        self.obj_text = scrolledtext.ScrolledText(of, wrap=tk.WORD, font=("Consolas", 10))
        self.obj_text.pack(fill=tk.BOTH, expand=True)

        # Report
        self.report_text = scrolledtext.ScrolledText(self.notebook, wrap=tk.NONE, font=("Consolas", 10))
        self.notebook.add(self.report_text, text="Báo cáo")
        self._kind_map = {}

    # ---- helpers
    def log(self, msg):
        self.log_text.insert(self.tk.END, msg + "\n")
        self.log_text.see(self.tk.END)

    def select_map(self):
        from tkinter import filedialog
        path = filedialog.askopenfilename(title="Chọn map Warcraft 3",
                                          filetypes=[("Warcraft 3 Map", "*.w3x *.w3m"), ("All files", "*.*")])
        if path:
            self.map_path = path
            self.path_var.set(path)
            self.analyze_btn.config(state=self.tk.NORMAL)
            self.log("[*] Đã chọn: %s" % os.path.basename(path))

    def open_output(self):
        if self.result and self.result.output_dir and os.path.isdir(self.result.output_dir):
            try:
                open_folder(self.result.output_dir)
            except Exception as e:
                from tkinter import messagebox
                messagebox.showerror("Lỗi", "Không mở được thư mục:\n%s" % e)

    # ---- analysis in thread
    def run_analyze(self):
        if not self.map_path or self.running:
            return
        self.running = True
        self.analyze_btn.config(state=self.tk.DISABLED)
        self.open_btn.config(state=self.tk.DISABLED)
        self.log_text.delete("1.0", self.tk.END)
        self.script_text.delete("1.0", self.tk.END)
        self.obj_text.delete("1.0", self.tk.END)
        self.report_text.delete("1.0", self.tk.END)
        self.tree.delete(*self.tree.get_children())
        self.result = None
        self.progress.start(12)
        t = threading.Thread(target=self._worker, args=(self.map_path, self.opt_all.get(), self.opt_deep.get()),
                             daemon=True)
        t.start()
        self.root.after(80, self._poll)

    def _worker(self, path, extract_all=False, deep=False):
        # KHONG goi tk Variable.get() trong thread (tkinter khong thread-safe)
        try:
            res = ex.analyze(path, output_root=self.output_root, log=lambda m: self.q.put(("log", m)),
                             extract_all=extract_all, deep=deep)
            self.q.put(("done", res))
        except Exception as e:  # khong de thread chet im lang
            import traceback
            self.q.put(("error", traceback.format_exc()))

    def _poll(self):
        try:
            while True:
                kind, payload = self.q.get_nowait()
                if kind == "log":
                    self.log(payload)
                elif kind == "done":
                    self._finish(payload)
                elif kind == "error":
                    self.log("[!] Lỗi:\n" + payload)
                    self._end_run()
                    from tkinter import messagebox
                    messagebox.showerror("Lỗi", payload.splitlines()[-1])
        except queue.Empty:
            pass
        if self.running:
            self.root.after(80, self._poll)

    def _end_run(self):
        self.running = False
        self.progress.stop()
        self.analyze_btn.config(state=self.tk.NORMAL if self.map_path else self.tk.DISABLED)

    def _finish(self, res):
        self.result = res
        self._end_run()
        self.populate(res)
        if res.output_dir and os.path.isdir(res.output_dir):
            self.open_btn.config(state=self.tk.NORMAL)
            self.log("\n[+] Kết quả đã lưu tại:\n%s" % os.path.abspath(res.output_dir))

    def populate(self, res):
        tk = self.tk
        # files
        order = {"ok": 0, "failed": 1, "missing": 2}
        for f in sorted(res.files, key=lambda f: order[f.status]):
            if f.status == "missing" and not self.show_missing.get():
                continue
            note = f.error if f.status != "ok" else "; ".join(f.notes)
            st = {"ok": "OK", "failed": "LỖI", "missing": "không có"}[f.status]
            self.tree.insert("", tk.END, values=(f.name, st, format(f.size, ",") if f.size is not None else "",
                                                 f.backend or "", note or ""), tags=(f.status,))
        # script
        self.script_text.delete("1.0", tk.END)
        txt = res.script_text
        if txt:
            if len(txt) > MAX_SCRIPT_CHARS:
                self.script_text.insert(tk.END, txt[:MAX_SCRIPT_CHARS] + "\n\n... (cắt bớt; xem file đầy đủ trong thư mục output)")
            else:
                self.script_text.insert(tk.END, txt)
            self.search_info.set("%d dòng" % (txt.count("\n") + 1))
        # objects
        names = ["Tổng quan"]
        self._kind_map = {"Tổng quan": None}
        for k, p in res.objects.items():
            lab = "%s (%s) - %d+%d" % (p["label"], k, len(p["original"]), len(p["custom"]))
            names.append(lab)
            self._kind_map[lab] = k
        self.kind_cb.configure(values=names)
        self.kind_var.set("Tổng quan")
        self.show_kind()
        self.show_list()
        self.report_text.delete("1.0", tk.END)
        self.report_text.insert(tk.END, res.report_text)

    def _current_list(self):
        res = self.result
        if not res or not res.lists:
            return []
        return res.lists.get(self.list_var.get().lower(), [])

    def show_list(self):
        tree = self.list_tree
        tree.delete(*tree.get_children())
        recs = self._current_list()
        is_unit = self.list_var.get().lower() == "unit"
        tree.configure(displaycolumns=("id", "name", "hero", "hp", "mana", "dmg", "armor", "description") if is_unit
                       else ("id", "name", "description"))
        if is_unit and self.hero_only.get():
            recs = [r for r in recs if r.get("hero")]
        q = self.filter_var.get().strip().lower()
        if q:
            recs = [r for r in recs if q in r["id"].lower() or q in r["name"].lower() or q in r["description"].lower()]
        self._shown = recs
        for i, r in enumerate(recs):
            d = " ".join(r["description"].split())
            if is_unit:
                st = r.get("stats", {})
                vals = (r["id"], r["name"], "Có" if r.get("hero") else "", wl.fmt_num(st["hp"]) if st.get("hp") else "",
                        wl.fmt_num(st["mana"]) if st.get("mana") else "", wl.unit_damage(r),
                        wl.fmt_num(st["armor"]) if st.get("armor") is not None else "", d[:300])
            else:
                vals = (r["id"], r["name"], "", "", "", "", "", d[:300])
            tree.insert("", self.tk.END, iid=str(i), values=vals)
        total = len(self._current_list())
        self.list_info.set("%d / %d mục" % (len(recs), total) if (q or (is_unit and self.hero_only.get()))
                           else "%d mục" % total)
        self.rec_text.delete("1.0", self.tk.END)
        return len(recs)

    def show_record(self):
        sel = self.list_tree.selection()
        self.rec_text.delete("1.0", self.tk.END)
        if not sel:
            return
        r = self._shown[int(sel[0])]
        if "stats" in r:
            self.rec_text.insert(self.tk.END, wl.unit_block(r))
        else:
            self.rec_text.insert(self.tk.END, "[%s] %s\n\n%s" % (r["id"], r["name"], r["description"]))

    def show_kind(self):
        tk = self.tk
        res = self.result
        self.obj_text.delete("1.0", tk.END)
        if not res:
            return
        k = self._kind_map.get(self.kind_var.get())
        if k is None:
            self.obj_text.insert(tk.END, res.summary_text or "(không có object data)")
        else:
            txt = res.object_text.get(k, "")
            if len(txt) > 3_000_000:
                txt = txt[:3_000_000] + "\n\n... (cắt bớt; xem parsed/%s.txt)" % k
            self.obj_text.insert(tk.END, txt)

    # ---- search
    def do_search(self, query, case_sensitive=False, regex=False):
        tk = self.tk
        st = self.script_text
        st.tag_remove("hit", "1.0", tk.END)
        st.tag_remove("cur", "1.0", tk.END)
        text = self.result.script_text if self.result else st.get("1.0", "end-1c")
        self.matches = se.find_all(text, query, case_sensitive, regex, limit=20000)
        self.cur = -1
        for m in self.matches:
            st.tag_add("hit", "%d.%d" % (m.line, m.col - 1), "%d.%d" % (m.line, m.col - 1 + m.length))
        if self.matches:
            self.goto(1)
        return len(self.matches)

    def on_search(self):
        n = self.do_search(self.search_var.get(), self.case_var.get(), self.regex_var.get())
        if n == 0:
            self.search_info.set("Không thấy" if self.search_var.get() else "")
        elif n >= 20000:
            self.search_info.set("20000+ kết quả")

    def goto(self, step):
        if not self.matches:
            return
        tk = self.tk
        st = self.script_text
        st.tag_remove("cur", "1.0", tk.END)
        self.cur = (self.cur + step) % len(self.matches)
        m = self.matches[self.cur]
        a = "%d.%d" % (m.line, m.col - 1)
        st.tag_add("cur", a, "%s+%dc" % (a, m.length))
        st.see(a)
        self.search_info.set("%d / %d  (dòng %d)" % (self.cur + 1, len(self.matches), m.line))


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


def main(argv=None):
    """- `--cli map.w3x [tuy chon]`: chay CLI (ca ban .exe).
    - Ban .py: `map.w3x` (khong co --cli) cung chay CLI nhu v2.
    - Ban .exe: keo-tha map len file .exe -> mo GUI va tu phan tich map do."""
    argv = sys.argv[1:] if argv is None else list(argv)
    frozen = getattr(sys, "frozen", False)
    if argv and argv[0] == "--cli":
        if frozen and sys.stdout is None:
            return _cli_in_windowed_exe(argv[1:])
        return ex.main(argv[1:])
    if argv and not argv[0].startswith("-") and not frozen:
        return ex.main(argv)
    import tkinter as tk
    root = tk.Tk()
    app = AnalyzerGUI(root)
    if argv and not argv[0].startswith("-") and os.path.isfile(argv[0]):
        app.map_path = argv[0]
        app.path_var.set(argv[0])
        app.analyze_btn.config(state=tk.NORMAL)
        root.after(300, app.run_analyze)
    if "--selftest-close" in argv:  # dung khi kiem thu: tu dong dong sau vai giay
        root.after(4000, root.destroy)
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
