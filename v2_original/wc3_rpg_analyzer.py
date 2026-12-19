#!/usr/bin/env python3
"""
WC3 RPG Map Analyzer v2
- Trích xuất script + object data
- Hỗ trợ map mã hóa nhẹ (thiếu listfile, Scripts\\war3map.j, ...)
- Có GUI (tkinter)
- Kết quả lưu vào wc3_output/<tên_map>_data/
"""

import sys
import os
import struct
import json
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
from io import BytesIO
from mpyq import MPQArchive

# Danh sách file chuẩn (bao gồm path bảo vệ phổ biến)
KNOWN_SCRIPT_NAMES = [
    "war3map.j",
    "war3map.lua",
    "Scripts\\war3map.j",
    "Scripts/war3map.j",
    "scripts\\war3map.j",
    "scripts/war3map.j",
]

OBJECT_FILES = {
    "war3map.w3u": "Units",
    "war3map.w3t": "Items",
    "war3map.w3a": "Abilities",
    "war3map.w3b": "Destructables",
    "war3map.w3d": "Doodads",
    "war3map.w3h": "Buffs",
    "war3map.w3q": "Upgrades",
}


def read_cstring(data, offset):
    end = data.find(b'\x00', offset)
    if end == -1:
        return data[offset:].decode('utf-8', errors='replace'), len(data)
    return data[offset:end].decode('utf-8', errors='replace'), end + 1


def parse_object_data(data):
    if len(data) < 8:
        return {"error": "File quá nhỏ"}
    try:
        version = struct.unpack_from('<I', data, 0)[0]
        offset = 4
        result = {"version": version, "original": [], "custom": []}

        for table_name in ("original", "custom"):
            if offset + 4 > len(data):
                break
            count = struct.unpack_from('<I', data, offset)[0]
            offset += 4
            objects = []
            for _ in range(min(count, 5000)):  # giới hạn an toàn
                if offset + 12 > len(data):
                    break
                old_id = data[offset:offset+4].decode('latin1', errors='replace').rstrip('\x00')
                new_id = data[offset+4:offset+8].decode('latin1', errors='replace').rstrip('\x00')
                mod_count = struct.unpack_from('<I', data, offset+8)[0]
                offset += 12

                mods = []
                for __ in range(min(mod_count, 200)):
                    if offset + 16 > len(data):
                        break
                    mod_id = data[offset:offset+4].decode('latin1', errors='replace').rstrip('\x00')
                    typ = struct.unpack_from('<I', data, offset+4)[0]
                    level = struct.unpack_from('<I', data, offset+8)[0]
                    offset += 16

                    value = None
                    if typ == 0 and offset + 4 <= len(data):
                        value = struct.unpack_from('<i', data, offset)[0]
                        offset += 4
                    elif typ in (1, 2) and offset + 4 <= len(data):
                        value = round(struct.unpack_from('<f', data, offset)[0], 4)
                        offset += 4
                    elif typ == 3:
                        value, offset = read_cstring(data, offset)
                    else:
                        if offset + 4 <= len(data):
                            offset += 4

                    if offset + 4 <= len(data):
                        offset += 4  # end marker

                    mods.append({"id": mod_id, "type": typ, "level": level, "value": value})

                objects.append({
                    "old_id": old_id,
                    "new_id": new_id if new_id and new_id != old_id else None,
                    "modifications": mods
                })
            result[table_name] = objects
        return result
    except Exception as e:
        return {"error": str(e)}


def open_map(filepath):
    with open(filepath, 'rb') as f:
        data = f.read()

    if data[:4] == b'HM3W':
        mpq_data = data[512:]
    elif data[:4] == b'MPQ\x1a':
        mpq_data = data
    else:
        pos = data.find(b'MPQ\x1a')
        if 0 <= pos < 4096:
            mpq_data = data[pos:]
        else:
            mpq_data = data

    return MPQArchive(BytesIO(mpq_data), listfile=False)


def extract_file(archive, filename):
    try:
        return archive.read_file(filename)
    except Exception:
        return None


def analyze_map(map_path, log_callback=None):
    """Phân tích map, trả về (output_dir, script_text, object_summary, log)"""
    def log(msg):
        if log_callback:
            log_callback(msg)
        else:
            print(msg)

    base_name = os.path.splitext(os.path.basename(map_path))[0]
    safe_name = "".join(c if c.isalnum() or c in "._- " else "_" for c in base_name).strip()
    output_dir = os.path.join("wc3_output", f"{safe_name}_data")
    os.makedirs(output_dir, exist_ok=True)

    log(f"[*] Phân tích: {os.path.basename(map_path)}")
    log(f"[*] Lưu vào: {output_dir}")

    try:
        archive = open_map(map_path)
    except Exception as e:
        log(f"[!] Lỗi mở map: {e}")
        return None, "", "", ""

    # Script
    script = None
    script_name = None
    for name in KNOWN_SCRIPT_NAMES:
        data = extract_file(archive, name)
        if data and len(data) > 100:
            script = data
            script_name = name
            break

    script_text = ""
    if script:
        out_path = os.path.join(output_dir, os.path.basename(script_name.replace("\\", "_").replace("/", "_")))
        with open(out_path, 'wb') as f:
            f.write(script)
        try:
            script_text = script.decode('utf-8', errors='replace')
        except:
            script_text = script.decode('latin1', errors='replace')
        log(f"[+] Script: {script_name} ({len(script):,} bytes)")
    else:
        log("[-] Không tìm thấy script")

    # Object data
    all_objects = {}
    summary_lines = []
    for filename, label in OBJECT_FILES.items():
        data = extract_file(archive, filename)
        if data:
            parsed = parse_object_data(data)
            all_objects[label] = parsed
            raw_path = os.path.join(output_dir, filename)
            with open(raw_path, 'wb') as f:
                f.write(data)

            orig = len(parsed.get("original", []))
            custom = len(parsed.get("custom", []))
            log(f"[+] {label}: Original={orig}, Custom={custom}")
            summary_lines.append(f"=== {label} ===")
            summary_lines.append(f"  Original: {orig} | Custom: {custom}")
            for table in ("original", "custom"):
                for obj in parsed.get(table, [])[:30]:
                    ids = obj["old_id"]
                    if obj.get("new_id"):
                        ids += f" → {obj['new_id']}"
                    summary_lines.append(f"  • {ids} ({len(obj['modifications'])} mods)")
            if orig + custom > 30:
                summary_lines.append("  ... (xem JSON đầy đủ)")
            summary_lines.append("")
        else:
            log(f"[-] Không có {filename}")

    # Lưu JSON + summary
    with open(os.path.join(output_dir, "object_data.json"), 'w', encoding='utf-8') as f:
        json.dump(all_objects, f, indent=2, ensure_ascii=False)

    summary_text = "\n".join(summary_lines)
    with open(os.path.join(output_dir, "summary.txt"), 'w', encoding='utf-8') as f:
        f.write(summary_text)

    log("[*] Hoàn tất!")
    return output_dir, script_text, summary_text, "\n".join([])  # log đã được callback


class AnalyzerGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("WC3 RPG Map Analyzer")
        self.root.geometry("1000x700")
        self.root.minsize(800, 500)

        # Style
        style = ttk.Style()
        style.theme_use('clam')

        # Top frame
        top = ttk.Frame(root, padding=10)
        top.pack(fill=tk.X)

        ttk.Label(top, text="WC3 RPG Map Analyzer", font=("Segoe UI", 14, "bold")).pack(side=tk.LEFT)

        btn_frame = ttk.Frame(top)
        btn_frame.pack(side=tk.RIGHT)
        ttk.Button(btn_frame, text="Chọn Map (.w3x)", command=self.select_map).pack(side=tk.LEFT, padx=5)
        self.analyze_btn = ttk.Button(btn_frame, text="Phân tích", command=self.run_analyze, state=tk.DISABLED)
        self.analyze_btn.pack(side=tk.LEFT, padx=5)

        self.path_var = tk.StringVar(value="Chưa chọn file")
        ttk.Label(root, textvariable=self.path_var, foreground="gray").pack(fill=tk.X, padx=10)

        # Notebook
        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # Log tab
        self.log_text = scrolledtext.ScrolledText(self.notebook, wrap=tk.WORD, font=("Consolas", 10))
        self.notebook.add(self.log_text, text="Log")

        # Script tab
        self.script_text = scrolledtext.ScrolledText(self.notebook, wrap=tk.NONE, font=("Consolas", 9))
        self.notebook.add(self.script_text, text="Script")

        # Objects tab
        self.obj_text = scrolledtext.ScrolledText(self.notebook, wrap=tk.WORD, font=("Consolas", 10))
        self.notebook.add(self.obj_text, text="Object Data")

        self.map_path = None

    def log(self, msg):
        self.log_text.insert(tk.END, msg + "\n")
        self.log_text.see(tk.END)
        self.root.update_idletasks()

    def select_map(self):
        path = filedialog.askopenfilename(
            title="Chọn map Warcraft 3",
            filetypes=[("Warcraft 3 Map", "*.w3x *.w3m"), ("All files", "*.*")]
        )
        if path:
            self.map_path = path
            self.path_var.set(path)
            self.analyze_btn.config(state=tk.NORMAL)
            self.log(f"[*] Đã chọn: {os.path.basename(path)}")

    def run_analyze(self):
        if not self.map_path:
            return
        self.analyze_btn.config(state=tk.DISABLED)
        self.log_text.delete(1.0, tk.END)
        self.script_text.delete(1.0, tk.END)
        self.obj_text.delete(1.0, tk.END)

        try:
            output_dir, script_text, summary, _ = analyze_map(self.map_path, self.log)
            if script_text:
                # Hiển thị 2000 dòng đầu để không lag
                preview = "\n".join(script_text.splitlines()[:2000])
                if len(script_text.splitlines()) > 2000:
                    preview += f"\n\n... (còn {len(script_text.splitlines())-2000} dòng, xem file đầy đủ trong thư mục output)"
                self.script_text.insert(tk.END, preview)
            if summary:
                self.obj_text.insert(tk.END, summary)
            self.log(f"\n[+] Kết quả đã lưu tại:\n{os.path.abspath(output_dir)}")
            messagebox.showinfo("Xong", f"Phân tích hoàn tất!\nKết quả lưu tại:\n{output_dir}")
        except Exception as e:
            self.log(f"[!] Lỗi: {e}")
            messagebox.showerror("Lỗi", str(e))
        finally:
            self.analyze_btn.config(state=tk.NORMAL)


def main():
    if len(sys.argv) > 1 and not sys.argv[1].startswith("-"):
        # CLI mode
        map_path = sys.argv[1]
        analyze_map(map_path)
    else:
        # GUI mode
        root = tk.Tk()
        app = AnalyzerGUI(root)
        root.mainloop()


if __name__ == "__main__":
    main()
