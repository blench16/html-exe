"""HTML2EXE 打包器：选一个 HTML，生成可双击运行的独立 exe。"""
import os, sys, io, re, json, zipfile, threading, subprocess, urllib.request, tempfile
from pathlib import Path
from urllib.parse import urlparse
import payload
from exe_icon import icon_images, make_icon_stub
from windows_shell import known_folder, create_shortcut
from web_assets import collect

MAX_TOTAL = 300 * 1024 * 1024
SKIP_DIRS = {"__pycache__", "node_modules", ".git"}


def resource(name):
    for base in (getattr(sys, "_MEIPASS", None), os.path.dirname(os.path.abspath(__file__)),
                 os.path.join(os.path.dirname(os.path.abspath(__file__)), "dist")):
        if base and os.path.exists(os.path.join(base, name)):
            return os.path.join(base, name)
    return None


def fetch_url(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        size = r.headers.get("Content-Length")
        if size and int(size) > MAX_TOTAL:
            raise RuntimeError("在线资源超过 300MB。")
        data = r.read(MAX_TOTAL + 1)
        if len(data) > MAX_TOTAL:
            raise RuntimeError("在线资源超过 300MB。")
        return data


def localize(text, log, fetch=fetch_url):
    """把网页里的在线 <script src> / <link rel=stylesheet> 下载到本地，实现离线可用。"""
    extra, cache = {}, {}

    def grab(url, ext):
        if url in cache:
            return cache[url]
        try:
            data = fetch(url)
        except Exception as e:
            log(f"  下载失败，保留在线链接：{url}（{e}）")
            cache[url] = None
            return None
        if sum(map(len, extra.values())) + len(data) > MAX_TOTAL:
            log(f"  跳过过大的在线资源：{url}")
            cache[url] = None
            return None
        base = re.sub(r"[^\w.\-]", "_", os.path.basename(urlparse(url).path) or "file")
        if not os.path.splitext(base)[1]:
            base += ext
        name = f"_offline_libs/{len(extra)}_{base}"
        extra[name] = data
        cache[url] = name
        log(f"  已下载：{url}")
        return name

    def fix(m, attr, ext, need=None):
        tag = m.group(0)
        if need and need not in tag.lower():
            return tag
        am = re.search(r"(?<![\w-])" + attr + r"""\s*=\s*(["'])(https?://[^"']+)\1""", tag, re.I)
        if not am:
            return tag
        local = grab(am.group(2), ext)
        if not local:
            return tag
        tag = tag[:am.start(2)] + local + tag[am.end(2):]
        # file:// 下 crossorigin / integrity 可能导致脚本加载失败，去掉
        return re.sub(r"""\s(?:integrity|crossorigin)(?:\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+))?""", "", tag, flags=re.I)

    text = re.sub(r"<script\b[^>]*>", lambda m: fix(m, "src", ".js"), text, flags=re.I)
    text = re.sub(r"<link\b[^>]*>", lambda m: fix(m, "href", ".css", "stylesheet"), text, flags=re.I)
    return text, extra


def build_zip(html_path, include_folder, offline, title, width, height, log, skip_paths=(), additional_paths=()):
    html_path = Path(html_path).resolve()
    if html_path.suffix.lower() not in (".html", ".htm") or not html_path.is_file():
        raise RuntimeError("请选择存在的 .html 或 .htm 文件。")
    folder = html_path.parent
    raw = html_path.read_bytes()
    if len(raw) > MAX_TOTAL:
        raise RuntimeError("HTML 文件超过 300MB。")
    extra = {}
    if offline:
        try:
            text = raw.decode("utf-8-sig")
            log("正在检查网页里的在线资源……")
            new_text, extra = localize(text, log)
            if extra:
                if len(raw) + sum(map(len, extra.values())) > MAX_TOTAL:
                    raise RuntimeError("网页和下载的在线资源总大小超过 300MB。")
                raw = new_text.encode("utf-8")
            else:
                log("  没有需要下载的在线资源。")
        except UnicodeDecodeError:
            log("  网页不是 UTF-8 编码，跳过离线化。")
    entry = html_path.name
    files = collect(html_path, include_folder, skip_paths, MAX_TOTAL - sum(map(len, extra.values())), additional_paths)
    if any(p.relative_to(folder).as_posix().casefold() == "app.json" for p in files):
        raise RuntimeError("网页资源中存在保留文件名 app.json，请先重命名该文件。")
    log(f"已收集 {len(files)} 个本地文件，共 {sum(p.stat().st_size for p in files) / 1048576:.1f} MB。")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for p in files:
            if p != html_path:
                z.write(p, p.relative_to(folder).as_posix())
        z.writestr(entry, raw)
        for name, data in extra.items():
            z.writestr(name, data)
        z.writestr("app.json", json.dumps(
            {"title": title, "width": width, "height": height, "entry": entry}, ensure_ascii=False))
    return buf.getvalue()


def do_build(html, out, title, width, height, include_folder, offline, log,
             icon=None, lightweight=True, additional_paths=()):
    stub = resource("stub_browser.exe" if lightweight else "stub.exe")
    if not stub:
        raise RuntimeError("缺少所选模式的启动器，请用 build_all.bat 重新生成本软件。")
    if not os.path.isfile(html):
        raise RuntimeError("请先选择一个存在的 HTML 文件。")
    log("正在收集文件……")
    data = build_zip(html, include_folder, offline, title, width, height, log,
                     skip_paths=[out], additional_paths=additional_paths)
    stub_mb = os.path.getsize(stub) / 1048576
    log(f"启动器 {stub_mb:.1f} MB + 网页数据 {len(data) / 1024:.0f} KB，正在生成 exe……")
    if icon:
        log("正在设置 EXE 图标……")
        with tempfile.TemporaryDirectory(prefix="html2exe-icon-") as temp:
            custom_stub = make_icon_stub(stub, icon, temp)
            payload.pack(custom_stub, data, out)
    else:
        payload.pack(stub, data, out)
    log(f"成品大小 {os.path.getsize(out) / 1048576:.1f} MB")
    log("正在自检……")
    flags = 0x08000000 if os.name == "nt" else 0
    try:
        r = subprocess.run([out, "--selftest"], timeout=90, creationflags=flags)
        ok = r.returncode == 0
    except Exception as e:
        log(f"自检出错：{e}")
        ok = False
    log(f"完成：{out}" if ok else f"警告：已生成，但自检未通过：{out}")
    return ok


def main_gui():
    try:  # 高分屏下文字更清晰
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox, font as tkfont

    BG, FG, DIM, LINE = "#ffffff", "#18181b", "#71717a", "#e4e4e7"
    PANEL, HOVER, DISABLED = "#f5f5f6", "#3f3f46", "#a1a1aa"

    root = tk.Tk()
    root.title("HTML 转 EXE")
    root.configure(bg=BG)
    scale = max(1.0, root.winfo_fpixels("1i") / 96)

    def px(n):
        return int(n * scale)

    root.geometry(f"{px(620)}x{px(830)}")
    root.minsize(px(540), px(740))

    fams = set(tkfont.families())
    ui = next((f for f in ("Microsoft YaHei UI", "Segoe UI") if f in fams), "TkDefaultFont")
    mono = next((f for f in ("Cascadia Mono", "Consolas") if f in fams), "TkFixedFont")
    for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont"):
        tkfont.nametofont(name).configure(family=ui, size=10)

    st = ttk.Style(root)
    st.theme_use("clam")
    st.configure(".", background=BG, foreground=FG, font=(ui, 10))
    st.configure("TFrame", background=BG)
    st.configure("TLabel", background=BG, foreground=FG)
    st.configure("Dim.TLabel", foreground=DIM, font=(ui, 9))
    st.configure("Title.TLabel", font=(ui, 20, "bold"))
    st.configure("TEntry", fieldbackground=BG, foreground=FG, bordercolor=LINE, lightcolor=LINE,
                 darkcolor=LINE, borderwidth=1, padding=(px(8), px(6)))
    st.map("TEntry", bordercolor=[("focus", FG)], lightcolor=[("focus", FG)], darkcolor=[("focus", FG)])
    st.configure("TButton", background=BG, foreground=FG, bordercolor=LINE, lightcolor=BG, darkcolor=BG,
                 borderwidth=1, focusthickness=0, focuscolor=BG, padding=(px(14), px(6)))
    st.map("TButton", background=[("active", PANEL)], bordercolor=[("active", DISABLED)])
    st.configure("Primary.TButton", background=FG, foreground="#ffffff", bordercolor=FG, lightcolor=FG,
                 darkcolor=FG, padding=(px(14), px(10)), font=(ui, 10, "bold"))
    st.map("Primary.TButton", background=[("disabled", DISABLED), ("active", HOVER)],
           bordercolor=[("disabled", DISABLED), ("active", HOVER)],
           lightcolor=[("disabled", DISABLED), ("active", HOVER)],
           darkcolor=[("disabled", DISABLED), ("active", HOVER)],
           foreground=[("disabled", "#ffffff")])
    st.configure("TCheckbutton", background=BG, foreground=FG, focuscolor=BG, indicatorbackground=BG,
                 indicatorforeground="#ffffff", upperbordercolor=DISABLED, lowerbordercolor=DISABLED)
    st.map("TCheckbutton", background=[("active", BG)],
           indicatorbackground=[("selected", FG), ("active", PANEL)],
           upperbordercolor=[("selected", FG)], lowerbordercolor=[("selected", FG)])
    st.configure("Thin.Horizontal.TProgressbar", troughcolor=PANEL, background=FG, bordercolor=PANEL,
                 lightcolor=FG, darkcolor=FG, thickness=px(3))

    v_html, v_name = tk.StringVar(), tk.StringVar(value="我的应用")
    downloads = known_folder("downloads")
    v_dir = tk.StringVar(value=str(downloads if downloads.is_dir() else Path.home()))
    v_shortcut = tk.BooleanVar(value=True)
    v_w, v_h = tk.StringVar(value="1280"), tk.StringVar(value="800")
    v_folder, v_off = tk.BooleanVar(value=False), tk.BooleanVar(value=True)
    v_icon, v_light = tk.StringVar(), tk.BooleanVar(value=True)
    additional_files = []
    additional_label = tk.StringVar(value="未添加补充文件")

    def filename_for(name):
        name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip().rstrip(". ") or "app"
        if re.fullmatch(r"(?i:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?", name):
            name = "_" + name
        return name + ".exe"

    wrap = ttk.Frame(root, padding=(px(32), px(28), px(32), px(20)))
    wrap.pack(fill="both", expand=True)

    ttk.Label(wrap, text="HTML 转 EXE", style="Title.TLabel").pack(anchor="w")
    ttk.Label(wrap, text="把单个网页打包成双击即可运行的软件", style="Dim.TLabel").pack(anchor="w", pady=(px(2), px(22)))

    def label(parent, text):
        ttk.Label(parent, text=text, style="Dim.TLabel").pack(anchor="w", pady=(0, px(4)))

    def pick_html():
        p = filedialog.askopenfilename(title="选择 HTML 文件", filetypes=[("HTML", "*.html *.htm")])
        if p:
            v_html.set(p)
            v_name.set(Path(p).stem)
            additional_files.clear()
            additional_label.set("未添加补充文件")

    def pick_additional():
        if not v_html.get() or not Path(v_html.get()).is_file():
            return messagebox.showinfo("补充文件", "请先选择 HTML 文件。")
        folder = Path(v_html.get()).resolve().parent
        files = filedialog.askopenfilenames(title="选择网页动态加载的本地文件", initialdir=str(folder))
        if not files:
            return
        if any(not Path(p).resolve().is_relative_to(folder) for p in files):
            return messagebox.showerror("补充文件", "请选择 HTML 所在文件夹内的文件。")
        additional_files[:] = list(dict.fromkeys([*additional_files, *files]))
        additional_label.set(f"已添加 {len(additional_files)} 个文件")

    def clear_additional():
        additional_files.clear()
        additional_label.set("未添加补充文件")

    def pick_dir():
        p = filedialog.askdirectory(title="选择 EXE 保存目录", initialdir=v_dir.get() or str(Path.home()))
        if p:
            v_dir.set(p)

    def pick_icon():
        p = filedialog.askopenfilename(title="选择 EXE 图标", filetypes=[("图标或 PNG", "*.ico *.png")])
        if p:
            v_icon.set(p)

    def path_row(text, var, btn_text, cmd, top=0):
        box = ttk.Frame(wrap)
        box.pack(fill="x", pady=(top, 0))
        label(box, text)
        line = ttk.Frame(box)
        line.pack(fill="x")
        ttk.Button(line, text=btn_text, command=cmd).pack(side="right", padx=(px(8), 0))
        entry = ttk.Entry(line, textvariable=var)
        entry.pack(side="left", fill="x", expand=True)
        return entry

    path_row("HTML 文件", v_html, "选择", pick_html)

    row = ttk.Frame(wrap)
    row.pack(fill="x", pady=(px(16), 0))
    lf = ttk.Frame(row)
    lf.pack(side="left", fill="x", expand=True)
    label(lf, "软件名称")
    ttk.Entry(lf, textvariable=v_name).pack(fill="x")
    rf = ttk.Frame(row)
    rf.pack(side="left", padx=(px(16), 0))
    label(rf, "窗口大小")
    sz = ttk.Frame(rf)
    sz.pack(anchor="w")
    ttk.Entry(sz, textvariable=v_w, width=6).pack(side="left")
    ttk.Label(sz, text="×", style="Dim.TLabel").pack(side="left", padx=px(6))
    ttk.Entry(sz, textvariable=v_h, width=6).pack(side="left")

    path_row("下载目录（EXE 保存位置）", v_dir, "选择", pick_dir, top=px(16))
    icon_box = ttk.Frame(wrap)
    icon_box.pack(fill="x", pady=(px(16), 0))
    label(icon_box, "EXE 图标")
    icon_line = ttk.Frame(icon_box)
    icon_line.pack(fill="x")
    icon_display = tk.StringVar(value="内置 HTML2EXE 图标")
    v_icon.trace_add("write", lambda *_: icon_display.set(v_icon.get() or "内置 HTML2EXE 图标"))
    ttk.Entry(icon_line, textvariable=icon_display, state="readonly").pack(side="left", fill="x", expand=True)
    ttk.Button(icon_line, text="选择", command=pick_icon).pack(side="left", padx=(px(8), 0))
    ttk.Button(icon_line, text="恢复默认", command=lambda: v_icon.set("")).pack(side="left", padx=(px(8), 0))

    opts = ttk.Frame(wrap)
    opts.pack(fill="x", pady=(px(20), 0))
    ttk.Checkbutton(opts, text="打包后创建桌面快捷方式", variable=v_shortcut).pack(anchor="w")
    ttk.Checkbutton(opts, text="轻量模式（使用系统 Edge 或 Chrome）", variable=v_light).pack(anchor="w")
    ttk.Checkbutton(opts, text="打包整个 HTML 文件夹（高级）", variable=v_folder).pack(anchor="w")
    ttk.Label(opts, text="默认自动收集网页引用的本地资源。勾选后会包含文件夹中的其他文件。",
              style="Dim.TLabel").pack(anchor="w", padx=(px(24), 0), pady=(0, px(10)))
    extra_line = ttk.Frame(opts)
    extra_line.pack(fill="x", padx=(px(24), 0), pady=(0, px(10)))
    ttk.Button(extra_line, text="补充资源", command=pick_additional).pack(side="left")
    ttk.Button(extra_line, text="清空", command=clear_additional).pack(side="left", padx=px(6))
    ttk.Label(extra_line, textvariable=additional_label, style="Dim.TLabel").pack(side="left")
    ttk.Checkbutton(opts, text="把在线脚本和样式下载到本地", variable=v_off).pack(anchor="w")
    ttk.Label(opts, text="尝试保存在线脚本和样式，其他网络服务仍需联网。",
              style="Dim.TLabel").pack(anchor="w", padx=(px(24), 0))

    btn = ttk.Button(wrap, text="开始打包", style="Primary.TButton")
    btn.pack(fill="x", pady=(px(24), px(10)))
    bar = ttk.Progressbar(wrap, mode="indeterminate", style="Thin.Horizontal.TProgressbar")
    bar.pack(fill="x", pady=(0, px(14)))

    foot = ttk.Frame(wrap)
    foot.pack(side="bottom", fill="x", pady=(px(10), 0))
    open_btn = ttk.Button(foot, text="在文件夹中显示")

    logbox = tk.Text(wrap, height=8, state="disabled", bg=PANEL, fg=FG, relief="flat", bd=0,
                     highlightthickness=0, font=(mono, 9), padx=px(12), pady=px(10), wrap="word")
    logbox.pack(fill="both", expand=True)
    logbox.tag_config("ok", foreground="#15803d")
    logbox.tag_config("err", foreground="#b91c1c")

    def log(text):
        tag = "ok" if text.startswith("完成") else ("err" if text.startswith(("失败", "警告")) else "")

        def w():
            logbox.config(state="normal")
            logbox.insert("end", text + "\n", tag)
            logbox.see("end")
            logbox.config(state="disabled")
        root.after(0, w)

    def start():
        try:
            w, h = int(v_w.get()), int(v_h.get())
        except ValueError:
            return messagebox.showerror("HTML 转 EXE", "窗口大小请填数字。")
        name = v_name.get().strip()
        if not v_html.get() or not name:
            return messagebox.showerror("HTML 转 EXE", "请选择 HTML 文件并填写软件名称。")
        if len(name) > 100:
            return messagebox.showerror("HTML 转 EXE", "软件名称不能超过 100 个字符。")
        if not v_dir.get().strip() or not Path(v_dir.get().strip()).is_dir():
            return messagebox.showerror("HTML 转 EXE", "请选择存在的下载目录。")
        out = str((Path(v_dir.get().strip()) / filename_for(name)).resolve())
        icon = v_icon.get().strip() or None
        if icon:
            try:
                icon_images(icon)
            except (OSError, ValueError) as e:
                return messagebox.showerror("HTML 转 EXE", f"图标无法使用：{e}")
        if not (320 <= w <= 7680 and 240 <= h <= 4320):
            return messagebox.showerror("HTML 转 EXE", "窗口宽度需为 320–7680，高度需为 240–4320。")
        if os.path.isdir(out):
            return messagebox.showerror("HTML 转 EXE", "输出位置指向一个文件夹，请选择 .exe 文件路径。")
        if os.path.exists(out) and not messagebox.askyesno("覆盖现有文件", f"文件已存在：\n{out}\n\n要覆盖它吗？"):
            return
        if v_folder.get():
            if not messagebox.askokcancel("HTML 转 EXE", "整个文件夹可能包含与网页无关的大文件。\n\n确定要全部打包吗？"):
                return
        open_btn.pack_forget()
        btn.config(state="disabled", text="正在打包…")
        bar.start(12)
        html, include_folder, offline, lightweight = v_html.get(), v_folder.get(), v_off.get(), v_light.get()
        want_shortcut = v_shortcut.get()
        extra_files = tuple(additional_files)

        def work():
            ok = False
            shortcut = None
            shortcut_error = None
            try:
                ok = do_build(html, out, name, w, h, include_folder, offline, log,
                              icon=icon, lightweight=lightweight, additional_paths=extra_files)
                if ok and want_shortcut:
                    try:
                        shortcut = create_shortcut(out)
                        log(f"快捷方式：{shortcut}")
                    except (OSError, subprocess.SubprocessError) as exc:
                        shortcut_error = str(exc)
                        log(f"警告：{shortcut_error}")
            except Exception as e:
                log(f"失败：{e}")

            def done():
                bar.stop()
                btn.config(state="normal", text="开始打包")
                if ok:
                    open_btn.config(command=lambda: subprocess.Popen(["explorer", "/select,", os.path.normpath(out)]))
                    open_btn.pack(anchor="e")
                    detail = f"EXE 已保存到：\n{out}"
                    if shortcut:
                        detail += f"\n\n桌面快捷方式：\n{shortcut}"
                    elif shortcut_error:
                        detail += f"\n\n快捷方式创建失败：\n{shortcut_error}"
                    messagebox.showinfo("打包完成", detail)
            root.after(0, done)
        threading.Thread(target=work, daemon=True).start()

    btn.config(command=start)
    root.mainloop()


def _crash(text):
    import ctypes, tempfile
    p = os.path.join(tempfile.gettempdir(), "html2exe_error.txt")
    open(p, "w", encoding="utf-8").write(text)
    try:
        ctypes.windll.user32.MessageBoxW(0, "程序出错了，详情已保存到：\n" + p + "\n\n" + text[-800:], "HTML2EXE", 0x10)
    except Exception:
        print(text)


if __name__ == "__main__":
    try:
        main_gui()
    except Exception:
        import traceback
        _crash(traceback.format_exc())
