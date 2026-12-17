import tkinter as tk
from tkinter import ttk, messagebox
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
import sqlite3
import threading
import queue
import webbrowser
import os
import re
from pathlib import Path
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

APP_NAME = "COD Intel"
REFRESH_SECONDS = 15 * 60
USER_AGENT = "CODIntelDesktop/2.0 (RSS news reader)"

SOURCES = [
    ("Call of Duty Official", "official", "https://news.google.com/rss/search?" + urllib.parse.urlencode({
        "q": "site:callofduty.com/blog Call of Duty", "hl": "en-US", "gl": "US", "ceid": "US:en"})),
    ("Activision Official", "official", "https://news.google.com/rss/search?" + urllib.parse.urlencode({
        "q": "site:activision.com/blog OR site:blog.activision.com", "hl": "en-US", "gl": "US", "ceid": "US:en"})),
    ("Activision Press Releases", "official", "https://investor.activision.com/rss/news-releases.xml"),
    ("Gaming News", "news", "https://news.google.com/rss/search?" + urllib.parse.urlencode({
        "q": "Call of Duty OR Activision gaming news", "hl": "en-US", "gl": "US", "ceid": "US:en"})),
    ("Community Coverage", "community", "https://news.google.com/rss/search?" + urllib.parse.urlencode({
        "q": '"Call of Duty" (community OR players OR Reddit OR discussion)', "hl": "en-US", "gl": "US", "ceid": "US:en"})),
]

def app_data_dir():
    root = Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local" / "share"))
    folder = root / "CODIntel"
    folder.mkdir(parents=True, exist_ok=True)
    return folder

DB_PATH = app_data_dir() / "codintel.db"

def clean_text(value):
    return re.sub(r"\s+", " ", value or "").strip()

def parse_date(value):
    if not value:
        return ""
    try:
        dt = parsedate_to_datetime(value)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone().strftime("%d %b %Y · %H:%M")
    except Exception:
        return value

def fetch_feed(source_name, source_kind, url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=18) as response:
        data = response.read(3_000_000)
    root = ET.fromstring(data)
    entries = []
    # RSS 2.0 and Atom
    for item in root.findall(".//item"):
        title = clean_text(item.findtext("title"))
        link = clean_text(item.findtext("link"))
        desc = clean_text(item.findtext("description"))
        pub = clean_text(item.findtext("pubDate"))
        guid = clean_text(item.findtext("guid")) or link or title
        if title and link:
            entries.append((guid, title, link, desc, pub))
    ns = {"a": "http://www.w3.org/2005/Atom"}
    if not entries:
        for item in root.findall(".//a:entry", ns):
            title = clean_text(item.findtext("a:title", default="", namespaces=ns))
            link_el = item.find("a:link", ns)
            link = link_el.get("href", "") if link_el is not None else ""
            desc = clean_text(item.findtext("a:summary", default="", namespaces=ns))
            pub = clean_text(item.findtext("a:published", default="", namespaces=ns) or
                             item.findtext("a:updated", default="", namespaces=ns))
            guid = clean_text(item.findtext("a:id", default="", namespaces=ns)) or link or title
            if title and link:
                entries.append((guid, title, link, desc, pub))
    return entries

class Store:
    def __init__(self):
        self.db = sqlite3.connect(DB_PATH)
        self.db.execute("""CREATE TABLE IF NOT EXISTS articles(
            id TEXT PRIMARY KEY, title TEXT NOT NULL, url TEXT NOT NULL,
            summary TEXT, published TEXT, source TEXT, category TEXT,
            fetched_at TEXT NOT NULL)""")
        self.db.commit()

    def save(self, rows):
        added = 0
        for guid, title, url, summary, published, source, category in rows:
            try:
                self.db.execute("INSERT INTO articles VALUES(?,?,?,?,?,?,?,?)",
                    (guid, title, url, summary, published, source, category,
                     datetime.now(timezone.utc).isoformat()))
                added += 1
            except sqlite3.IntegrityError:
                pass
        self.db.commit()
        return added

    def list(self, category="All", query=""):
        sql = "SELECT title,url,summary,published,source,category FROM articles"
        args = []
        if category != "All":
            sql += " WHERE category=?"
            args.append(category)
        sql += " ORDER BY COALESCE(published,'') DESC, fetched_at DESC LIMIT 500"
        rows = self.db.execute(sql, args).fetchall()
        q = query.lower().strip()
        if q:
            rows = [r for r in rows if q in " ".join(str(x or "") for x in r).lower()]
        return rows

class CODIntelApp:
    def __init__(self, root):
        self.root = root
        self.root.title("COD Intel — Desktop News Desk")
        self.root.geometry("1120x720")
        self.root.minsize(820, 560)
        self.root.configure(bg="#090e14")
        self.store = Store()
        self.events = queue.Queue()
        self.busy = False
        self.selected_url = None
        self._style()
        self._build()
        self.refresh_view()
        self.root.after(250, self.process_events)
        self.root.after(1200, self.refresh_async)
        self.root.after(REFRESH_SECONDS * 1000, self.periodic_refresh)

    def _style(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Treeview", background="#121c27", foreground="#e9f0f5",
                        fieldbackground="#121c27", rowheight=34, borderwidth=0)
        style.configure("Treeview.Heading", background="#1b2a36", foreground="#d8ff3e",
                        font=("Segoe UI", 9, "bold"), relief="flat")
        style.map("Treeview", background=[("selected", "#344a31")],
                  foreground=[("selected", "#ffffff")])
        style.configure("TCombobox", fieldbackground="#17232e", background="#17232e",
                        foreground="#edf3f7")
        style.configure("Vertical.TScrollbar", background="#17232e")

    def _build(self):
        top = tk.Frame(self.root, bg="#0d151e", padx=22, pady=17)
        top.pack(fill="x")
        mark = tk.Label(top, text="⌖", bg="#d8ff3e", fg="#10170b",
                        font=("Segoe UI", 22, "bold"), width=2, height=1)
        mark.pack(side="left", padx=(0, 12))
        brand = tk.Frame(top, bg="#0d151e")
        brand.pack(side="left")
        tk.Label(brand, text="COD INTEL", bg="#0d151e", fg="#edf3f7",
                 font=("Segoe UI", 19, "bold")).pack(anchor="w")
        tk.Label(brand, text="CALL OF DUTY  /  ACTIVISION  /  COMMUNITY",
                 bg="#0d151e", fg="#9aaab7", font=("Segoe UI", 8, "bold")).pack(anchor="w")
        self.status = tk.Label(top, text="● STARTING", bg="#0d151e", fg="#d8ff3e",
                               font=("Segoe UI", 9, "bold"))
        self.status.pack(side="right")

        hero = tk.Frame(self.root, bg="#090e14", padx=22, pady=17)
        hero.pack(fill="x")
        tk.Label(hero, text="THE LATEST INTEL.", bg="#090e14", fg="#d8ff3e",
                 font=("Segoe UI", 27, "bold")).pack(anchor="w")
        tk.Label(hero, text="A locally stored news desk. Checks sources automatically every 15 minutes.",
                 bg="#090e14", fg="#9aaab7", font=("Segoe UI", 10)).pack(anchor="w", pady=(4, 0))

        controls = tk.Frame(self.root, bg="#090e14", padx=22, pady=8)
        controls.pack(fill="x")
        self.search_var = tk.StringVar()
        search = tk.Entry(controls, textvariable=self.search_var, bg="#17232e", fg="#edf3f7",
                          insertbackground="#edf3f7", relief="flat", font=("Segoe UI", 10))
        search.pack(side="left", fill="x", expand=True, ipady=10, padx=(0, 10))
        search.insert(0, "Search headlines, sources and topics…")
        search.bind("<FocusIn>", lambda e: search.delete(0, "end") if search.get().startswith("Search headlines") else None)
        search.bind("<KeyRelease>", lambda e: self.refresh_view())
        self.filter_var = tk.StringVar(value="All")
        filt = ttk.Combobox(controls, textvariable=self.filter_var, values=["All", "Official", "Gaming News", "Community / Unverified"],
                            state="readonly", width=21)
        filt.pack(side="left", padx=(0, 10), ipady=5)
        filt.bind("<<ComboboxSelected>>", lambda e: self.refresh_view())
        self.refresh_btn = tk.Button(controls, text="↻  REFRESH NOW", command=self.refresh_async,
                                     bg="#d8ff3e", fg="#10170b", activebackground="#c7ed32",
                                     relief="flat", padx=16, pady=9, font=("Segoe UI", 9, "bold"))
        self.refresh_btn.pack(side="left")

        bar = tk.Frame(self.root, bg="#090e14", padx=22, pady=(12, 8))
        bar.pack(fill="x")
        tk.Label(bar, text="◈  NEWS BRIEFINGS", bg="#090e14", fg="#edf3f7",
                 font=("Segoe UI", 10, "bold")).pack(side="left")
        self.count_label = tk.Label(bar, text="0 ARTICLES", bg="#090e14", fg="#9aaab7",
                                    font=("Segoe UI", 8))
        self.count_label.pack(side="right")

        table_frame = tk.Frame(self.root, bg="#090e14", padx=22, pady=5)
        table_frame.pack(fill="both", expand=True)
        cols = ("category", "title", "source", "published")
        self.tree = ttk.Treeview(table_frame, columns=cols, show="headings", selectmode="browse")
        self.tree.heading("category", text="CLASSIFICATION")
        self.tree.heading("title", text="HEADLINE")
        self.tree.heading("source", text="SOURCE")
        self.tree.heading("published", text="PUBLISHED")
        self.tree.column("category", width=145, minwidth=120, stretch=False)
        self.tree.column("title", width=560, minwidth=260)
        self.tree.column("source", width=155, minwidth=110)
        self.tree.column("published", width=145, minwidth=120)
        scroll = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", self.open_selected)

        bottom = tk.Frame(self.root, bg="#0d151e", padx=22, pady=12)
        bottom.pack(fill="x")
        self.last_check = tk.Label(bottom, text="Opening news sources…", bg="#0d151e",
                                   fg="#9aaab7", font=("Segoe UI", 8))
        self.last_check.pack(side="left")
        tk.Button(bottom, text="OPEN ARTICLE ↗", command=self.open_selected,
                  bg="#17232e", fg="#d8ff3e", activebackground="#263744",
                  relief="flat", padx=13, pady=8, font=("Segoe UI", 8, "bold")).pack(side="right")
        tk.Label(self.root, text="Community coverage is user-generated and unverified until independently confirmed. "
                 "COD Intel is an independent fan project, not affiliated with Activision.",
                 bg="#090e14", fg="#7f909d", font=("Segoe UI", 8), pady=8).pack()

    def refresh_async(self):
        if self.busy:
            return
        self.busy = True
        self.status.config(text="● SCANNING SOURCES", fg="#ffb45c")
        self.refresh_btn.config(state="disabled", text="SCANNING…")
        threading.Thread(target=self._fetch_worker, daemon=True).start()

    def _fetch_worker(self):
        all_rows = []
        errors = []
        for source, kind, url in SOURCES:
            try:
                entries = fetch_feed(source, kind, url)
                for guid, title, link, desc, pub in entries:
                    category = "Community / Unverified" if kind == "community" else (
                        "Gaming News" if kind == "news" else "Official")
                    # Stable key combines source and feed identifier.
                    key = source + "|" + (guid or link)
                    all_rows.append((key, title, link, desc, parse_date(pub), source, category))
            except Exception as exc:
                errors.append(f"{source}: {exc}")
        self.events.put(("done", all_rows, errors))

    def process_events(self):
        try:
            while True:
                event = self.events.get_nowait()
                if event[0] == "done":
                    _, rows, errors = event
                    added = self.store.save(rows)
                    self.busy = False
                    self.refresh_btn.config(state="normal", text="↻  REFRESH NOW")
                    self.status.config(text="● ONLINE", fg="#d8ff3e")
                    now = datetime.now().astimezone().strftime("%d %b %Y · %H:%M")
                    if errors:
                        self.last_check.config(text=f"Checked {now} · {added} new · {len(errors)} source issue(s)")
                    else:
                        self.last_check.config(text=f"Last check: {now} · {added} new articles")
                    self.refresh_view()
        except queue.Empty:
            pass
        self.root.after(250, self.process_events)

    def periodic_refresh(self):
        self.refresh_async()
        self.root.after(REFRESH_SECONDS * 1000, self.periodic_refresh)

    def refresh_view(self):
        mapping = {"All": "All", "Official": "Official", "Gaming News": "Gaming News",
                   "Community / Unverified": "Community / Unverified"}
        rows = self.store.list(mapping.get(self.filter_var.get(), "All"), self.search_var.get())
        self.tree.delete(*self.tree.get_children())
        self.row_urls = {}
        for i, row in enumerate(rows):
            title, url, summary, published, source, category = row
            iid = str(i)
            self.tree.insert("", "end", iid=iid, values=(category.upper(), title, source, published))
            self.row_urls[iid] = (url, title, summary)
        self.count_label.config(text=f"{len(rows)} ARTICLES")

    def open_selected(self, event=None):
        selected = self.tree.selection()
        if not selected:
            messagebox.showinfo("COD Intel", "Select an article first.")
            return
        url, title, summary = self.row_urls[selected[0]]
        webbrowser.open(url)

def main():
    root = tk.Tk()
    CODIntelApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()
