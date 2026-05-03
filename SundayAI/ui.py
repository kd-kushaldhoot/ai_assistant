"""
ui.py — SUNDAY AI Assistant — Redesigned UI v2
================================================
Fixes:
  - Fully responsive / scales correctly at any window size (maximized, half-screen, etc.)
  - Canvas and all widgets redrawn on <Configure> (resize event)
  - Theme toggle actually redraws every widget
  - Placeholder text logic fixed (no ghost text on submit)
  - Log auto-scroll always works
  - Status bar always on top
  - Mute / theme buttons use proper canvas IDs to avoid stacking
  - _draw() uses instance variables for colors (no stale global references)
  - No double-bind on <Return>
  - Clock label updated via after() chain only (no memory leak)
  - All font/color references go through self.C_* so theme changes apply live

New UI:
  - Glassmorphism side panel with real-time log
  - Neon-scan face ring with reactive pulse
  - Full-width responsive bottom bar
  - Smooth animated waveform
  - Crisp status badge
  - Quick-action pills
  - Proper layout manager (place with relx/rely) so it scales
"""

import os
import json
import time
import math
import random
import threading
import tkinter as tk
from collections import deque
from pathlib import Path
import sys

try:
    from PIL import Image, ImageTk, ImageDraw, ImageFilter
    _PIL = True
except ImportError:
    _PIL = False


# ── Path helpers ──────────────────────────────────────────────────────────────

def get_base_dir():
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent


BASE_DIR   = get_base_dir()
CONFIG_DIR = BASE_DIR / "config"
API_FILE   = CONFIG_DIR / "api_keys.json"


# ── Themes ────────────────────────────────────────────────────────────────────

THEMES = {
    "dark": {
        "bg":      "#080c14",
        "panel":   "#0d1117",
        "border":  "#1a2535",
        "pri":     "#00e5ff",
        "mid":     "#0090aa",
        "dim":     "#00556a",
        "dimmer":  "#0a1825",
        "acc":     "#ff6b35",
        "acc2":    "#ffd23f",
        "text":    "#d0eeff",
        "text2":   "#6a8fa8",
        "green":   "#00ff88",
        "red":     "#ff4060",
        "muted":   "#ff4060",
        "orb":     "#002233",
        "scan":    "#00e5ff",
    },
    "light": {
        "bg":      "#f0f4f8",
        "panel":   "#ffffff",
        "border":  "#cbd5e0",
        "pri":     "#0077aa",
        "mid":     "#005580",
        "dim":     "#80aec7",
        "dimmer":  "#e2eaf0",
        "acc":     "#e05a20",
        "acc2":    "#cc9900",
        "text":    "#1a2535",
        "text2":   "#4a6a85",
        "green":   "#00875a",
        "red":     "#cc0033",
        "muted":   "#cc0033",
        "orb":     "#c0d8e8",
        "scan":    "#0077aa",
    }
}


# ── Helpers ───────────────────────────────────────────────────────────────────

def _hex_with_alpha(hex_color: str, alpha: int) -> str:
    """Return a hex color dimmed by alpha (0-255)."""
    hex_color = hex_color.lstrip("#")
    r, g, b = int(hex_color[0:2], 16), int(hex_color[2:4], 16), int(hex_color[4:6], 16)
    f = alpha / 255.0
    return f"#{int(r*f):02x}{int(g*f):02x}{int(b*f):02x}"


def _blend(hex1: str, hex2: str, t: float) -> str:
    """Blend two hex colors by factor t (0=hex1, 1=hex2)."""
    h1, h2 = hex1.lstrip("#"), hex2.lstrip("#")
    r1, g1, b1 = int(h1[0:2],16), int(h1[2:4],16), int(h1[4:6],16)
    r2, g2, b2 = int(h2[0:2],16), int(h2[2:4],16), int(h2[4:6],16)
    r = int(r1 + (r2-r1)*t)
    g = int(g1 + (g2-g1)*t)
    b = int(b1 + (b2-b1)*t)
    return f"#{r:02x}{g:02x}{b:02x}"


# ══════════════════════════════════════════════════════════════════════════════
#  SundayUI
# ══════════════════════════════════════════════════════════════════════════════

class SundayUI:

    QUICK_COMMANDS = [
        ("🌐", "Open Chrome"),
        ("🎵", "Play music on Spotify"),
        ("🌤", "What's the weather?"),
        ("📸", "Take a screenshot"),
        ("🔍", "Search latest AI news"),
        ("💻", "Show running processes"),
    ]

    def __init__(self, face_path: str, size=None):
        self.root = tk.Tk()
        self.root.title("SUNDAY  ·  AI Assistant")
        self.root.resizable(True, True)
        self.root.minsize(760, 520)

        # Center window
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        W = min(int(sw * 0.82), 1280)
        H = min(int(sh * 0.82), 920)
        self.root.geometry(f"{W}x{H}+{(sw-W)//2}+{(sh-H)//2}")

        # State
        self.W = W
        self.H = H
        self.muted       = False
        self.speaking    = False
        self._jarvis_state = "INITIALISING"
        self.status_text   = "INITIALISING"
        self.status_blink  = False
        self.tick          = 0
        self.last_t        = time.time()

        # Animation state
        self.scale         = 1.0
        self.target_scale  = 1.0
        self.halo_a        = 30.0
        self.target_halo   = 30.0
        self.rings_spin    = [0.0, 120.0, 240.0]
        self.scan_angle    = 0.0
        self.scan2_angle   = 180.0
        self.pulse_r       = []
        self.waveform      = [0.0] * 48

        # Typing queue
        self.typing_queue  = deque()
        self.is_typing     = False

        # Callbacks
        self.on_text_command = None

        # Theme
        self.current_theme = "dark"
        self._apply_theme_vars("dark")

        # API key check
        self._api_key_ready = API_FILE.exists()

        # Face image
        self._face_pil         = None
        self._has_face         = False
        self._face_cache       = {}   # scale → PhotoImage
        self._load_face(face_path)

        # Build UI
        self._build()

        # Kick off
        self._animate()
        self._update_clock()

        self.root.protocol("WM_DELETE_WINDOW", lambda: os._exit(0))
        self.root.bind("<Configure>", self._on_resize)

    # ── Theme ────────────────────────────────────────────────────────────────

    def _apply_theme_vars(self, name: str):
        t = THEMES.get(name, THEMES["dark"])
        self.C_BG     = t["bg"]
        self.C_PANEL  = t["panel"]
        self.C_BORDER = t["border"]
        self.C_PRI    = t["pri"]
        self.C_MID    = t["mid"]
        self.C_DIM    = t["dim"]
        self.C_DIMMER = t["dimmer"]
        self.C_ACC    = t["acc"]
        self.C_ACC2   = t["acc2"]
        self.C_TEXT   = t["text"]
        self.C_TEXT2  = t["text2"]
        self.C_GREEN  = t["green"]
        self.C_RED    = t["red"]
        self.C_MUTED  = t["muted"]
        self.C_ORB    = t["orb"]
        self.C_SCAN   = t["scan"]
        self.current_theme = name

    def _toggle_theme(self):
        new = "light" if self.current_theme == "dark" else "dark"
        self._apply_theme_vars(new)
        self._refresh_all_colors()

    def _refresh_all_colors(self):
        self.root.configure(bg=self.C_BG)
        self.bg.configure(bg=self.C_BG)
        # Log panel
        self.log_frame.configure(bg=self.C_PANEL, highlightbackground=self.C_BORDER)
        self.log_title.configure(bg=self.C_PANEL, fg=self.C_PRI)
        self.log_text.configure(fg=self.C_TEXT, bg=self.C_BG)
        # Input
        self.input_frame.configure(bg=self.C_BG)
        self._input_entry.configure(
            fg=self.C_TEXT, bg=self.C_DIMMER,
            insertbackground=self.C_PRI,
            highlightbackground=self.C_DIM,
            highlightcolor=self.C_PRI,
        )
        self._send_btn.configure(bg=self.C_PRI, fg=self.C_BG, activebackground=self.C_ACC)
        # Quick panel
        self.quick_frame.configure(bg=self.C_PANEL, highlightbackground=self.C_BORDER)
        self.quick_title.configure(bg=self.C_PANEL, fg=self.C_PRI)
        for btn in self._quick_btns:
            btn.configure(bg=self.C_DIMMER, fg=self.C_TEXT,
                          activebackground=self.C_DIM, activeforeground=self.C_TEXT)
        # Bottom bar
        self.bottom_bar.configure(bg=self.C_PANEL)
        self._redraw_mute_btn()
        self._redraw_theme_btn()

    # ── Build ─────────────────────────────────────────────────────────────────

    def _build(self):
        self.root.configure(bg=self.C_BG)

        # Full-window canvas for animation
        self.bg = tk.Canvas(self.root, bg=self.C_BG, highlightthickness=0)
        self.bg.place(x=0, y=0, relwidth=1.0, relheight=1.0)

        self._build_right_panel()
        self._build_bottom_bar()
        self._build_header_overlay()

        if not self._api_key_ready:
            self._show_setup_ui()

    def _build_header_overlay(self):
        """Transparent overlay for header so it sits above the canvas."""
        self.header_canvas = tk.Canvas(
            self.root, bg=self.C_BG, highlightthickness=0, height=60
        )
        self.header_canvas.place(x=0, y=0, relwidth=1.0, height=60)

    def _build_right_panel(self):
        """Right panel: log + quick actions. Uses place with relx/rely."""
        PANEL_W = 340

        # Outer container
        self.right_panel = tk.Frame(self.root, bg=self.C_BG)
        self.right_panel.place(relx=1.0, rely=0.0, x=-PANEL_W-10,
                                y=68, width=PANEL_W, relheight=1.0,
                                height=-68-90)   # leave room for header + bottom

        # ── Live Console ──
        self.log_frame = tk.Frame(
            self.right_panel, bg=self.C_PANEL,
            highlightbackground=self.C_BORDER, highlightthickness=1
        )
        self.log_frame.place(x=0, y=0, relwidth=1.0, relheight=0.62)

        self.log_title = tk.Label(
            self.log_frame, text="▸  LIVE CONSOLE",
            bg=self.C_PANEL, fg=self.C_PRI,
            font=("Courier New", 9, "bold"), anchor="w"
        )
        self.log_title.pack(anchor="w", padx=12, pady=(10, 2))

        # Separator line
        sep = tk.Frame(self.log_frame, bg=self.C_BORDER, height=1)
        sep.pack(fill="x", padx=12, pady=(0, 4))

        # Scrollable text
        log_scroll = tk.Scrollbar(self.log_frame, bg=self.C_PANEL,
                                   troughcolor=self.C_BG, width=6)
        log_scroll.pack(side="right", fill="y", padx=(0, 4), pady=4)

        self.log_text = tk.Text(
            self.log_frame,
            fg=self.C_TEXT, bg=self.C_BG,
            insertbackground=self.C_TEXT,
            borderwidth=0, wrap="word",
            font=("Consolas", 10),
            padx=10, pady=6,
            relief="flat", highlightthickness=0,
            yscrollcommand=log_scroll.set,
            cursor="arrow",
        )
        self.log_text.pack(fill="both", expand=True, padx=(8, 0), pady=(0, 8))
        log_scroll.configure(command=self.log_text.yview)
        self.log_text.configure(state="disabled")

        # Tags
        self.log_text.tag_config("you",  foreground=self.C_ACC2, font=("Consolas", 10, "bold"))
        self.log_text.tag_config("ai",   foreground=self.C_PRI,  font=("Consolas", 10))
        self.log_text.tag_config("sys",  foreground=self.C_GREEN, font=("Consolas", 9))
        self.log_text.tag_config("err",  foreground=self.C_RED,  font=("Consolas", 10, "bold"))
        self.log_text.tag_config("time", foreground=self.C_TEXT2, font=("Consolas", 8))

        # ── Quick Actions ──
        self.quick_frame = tk.Frame(
            self.right_panel, bg=self.C_PANEL,
            highlightbackground=self.C_BORDER, highlightthickness=1
        )
        self.quick_frame.place(x=0, rely=0.64, relwidth=1.0, relheight=0.36)

        self.quick_title = tk.Label(
            self.quick_frame, text="⚡  QUICK ACTIONS",
            bg=self.C_PANEL, fg=self.C_PRI,
            font=("Courier New", 9, "bold"), anchor="w"
        )
        self.quick_title.pack(anchor="w", padx=12, pady=(10, 2))

        sep2 = tk.Frame(self.quick_frame, bg=self.C_BORDER, height=1)
        sep2.pack(fill="x", padx=12, pady=(0, 6))

        btn_area = tk.Frame(self.quick_frame, bg=self.C_PANEL)
        btn_area.pack(fill="both", expand=True, padx=10, pady=(0, 8))

        self._quick_btns = []
        for icon, cmd in self.QUICK_COMMANDS:
            row = tk.Frame(btn_area, bg=self.C_DIMMER, cursor="hand2")
            row.pack(fill="x", pady=2)
            lbl_icon = tk.Label(row, text=icon, bg=self.C_DIMMER, fg=self.C_PRI,
                                 font=("Segoe UI Emoji", 10), width=3)
            lbl_icon.pack(side="left", padx=(6, 0), pady=4)
            lbl_text = tk.Label(row, text=cmd, bg=self.C_DIMMER, fg=self.C_TEXT,
                                 font=("Segoe UI", 9), anchor="w")
            lbl_text.pack(side="left", padx=(4, 6), pady=4, fill="x", expand=True)
            for widget in (row, lbl_icon, lbl_text):
                widget.bind("<Button-1>", lambda e, c=cmd: self._quick_click(c))
                widget.bind("<Enter>",   lambda e, r=row: r.configure(bg=self.C_DIM))
                widget.bind("<Leave>",   lambda e, r=row: r.configure(bg=self.C_DIMMER))
            self._quick_btns.append(row)

        # ── Input bar (inside right panel, at the bottom) ──
        self.input_frame = tk.Frame(self.right_panel, bg=self.C_BG)
        self.input_frame.place(x=0, rely=1.0, y=4, relwidth=1.0, height=50,
                                anchor="sw")

        self._placeholder = "Type a command or ask anything…"
        self._input_var = tk.StringVar()

        self._input_entry = tk.Entry(
            self.input_frame,
            textvariable=self._input_var,
            fg=self.C_TEXT2, bg=self.C_DIMMER,
            insertbackground=self.C_PRI,
            borderwidth=0,
            font=("Segoe UI", 10),
            highlightthickness=1,
            highlightbackground=self.C_DIM,
            highlightcolor=self.C_PRI,
            relief="flat",
        )
        self._input_entry.place(x=0, y=6, relwidth=1.0, width=-76, height=36)
        self._input_entry.insert(0, self._placeholder)
        self._input_entry.bind("<FocusIn>",  self._on_entry_focus_in)
        self._input_entry.bind("<FocusOut>", self._on_entry_focus_out)
        self._input_entry.bind("<Return>",   self._on_submit)

        self._send_btn = tk.Button(
            self.input_frame, text="SEND",
            command=self._on_submit,
            fg=self.C_BG, bg=self.C_PRI,
            activeforeground=self.C_BG, activebackground=self.C_ACC,
            font=("Courier New", 9, "bold"),
            borderwidth=0, cursor="hand2",
            highlightthickness=0, relief="flat",
        )
        self._send_btn.place(relx=1.0, x=-70, y=6, width=68, height=36)

    def _build_bottom_bar(self):
        """Bottom bar: mute + theme + status + clock."""
        self.bottom_bar = tk.Frame(self.root, bg=self.C_PANEL, height=56)
        self.bottom_bar.place(x=0, rely=1.0, y=0, relwidth=1.0, height=56, anchor="sw")

        # Separator line at top of bottom bar
        tk.Frame(self.bottom_bar, bg=self.C_BORDER, height=1).pack(
            side="top", fill="x"
        )

        # Left: mute + theme canvases
        left = tk.Frame(self.bottom_bar, bg=self.C_PANEL)
        left.pack(side="left", padx=14, pady=4)

        self._mute_canvas = tk.Canvas(
            left, width=110, height=36,
            bg=self.C_PANEL, highlightthickness=0, cursor="hand2"
        )
        self._mute_canvas.pack(side="left", padx=(0, 8))
        self._mute_canvas.bind("<Button-1>", lambda e: self._toggle_mute())
        self.root.bind("<F4>", lambda e: self._toggle_mute())

        self._theme_canvas = tk.Canvas(
            left, width=90, height=36,
            bg=self.C_PANEL, highlightthickness=0, cursor="hand2"
        )
        self._theme_canvas.pack(side="left")
        self._theme_canvas.bind("<Button-1>", lambda e: self._toggle_theme())

        # Center: status text
        self._status_var = tk.StringVar(value="INITIALISING")
        self._status_lbl = tk.Label(
            self.bottom_bar,
            textvariable=self._status_var,
            bg=self.C_PANEL, fg=self.C_PRI,
            font=("Courier New", 11, "bold")
        )
        self._status_lbl.pack(side="left", expand=True)

        # Right: F4 hint + clock
        right = tk.Frame(self.bottom_bar, bg=self.C_PANEL)
        right.pack(side="right", padx=14)

        tk.Label(right, text="[F4] MUTE", bg=self.C_PANEL, fg=self.C_TEXT2,
                  font=("Courier New", 8)).pack(side="right", padx=(8, 0))

        self._clock_var = tk.StringVar(value=time.strftime("%H:%M:%S"))
        tk.Label(right, textvariable=self._clock_var,
                  bg=self.C_PANEL, fg=self.C_PRI,
                  font=("Courier New", 12, "bold")).pack(side="right")

        self._redraw_mute_btn()
        self._redraw_theme_btn()

    # ── Button drawing ────────────────────────────────────────────────────────

    def _redraw_mute_btn(self):
        c = self._mute_canvas
        c.delete("all")
        if self.muted:
            bg_col, border, icon, label, fg = "#1a0510", self.C_MUTED, "🔇", "MUTED", self.C_MUTED
        else:
            bg_col, border, icon, label, fg = self.C_DIMMER, self.C_DIM, "🎙", "LIVE", self.C_GREEN
        c.configure(bg=self.C_PANEL)
        c.create_rectangle(0, 2, 110, 34, fill=bg_col, outline=border, width=1)
        c.create_text(55, 18, text=f"{icon}  {label}",
                      fill=fg, font=("Courier New", 9, "bold"))

    def _redraw_theme_btn(self):
        c = self._theme_canvas
        c.delete("all")
        c.configure(bg=self.C_PANEL)
        icon  = "🌙" if self.current_theme == "dark" else "☀️"
        label = "DARK" if self.current_theme == "dark" else "LIGHT"
        c.create_rectangle(0, 2, 90, 34, fill=self.C_DIMMER, outline=self.C_DIM, width=1)
        c.create_text(45, 18, text=f"{icon} {label}",
                      fill=self.C_TEXT, font=("Segoe UI", 9, "bold"))

    # ── Resize ────────────────────────────────────────────────────────────────

    def _on_resize(self, event=None):
        if event and event.widget != self.root:
            return
        self.W = self.root.winfo_width()
        self.H = self.root.winfo_height()
        self.bg.configure(width=self.W, height=self.H)
        # Move bottom bar
        self.bottom_bar.place(x=0, rely=1.0, y=0, relwidth=1.0, height=56, anchor="sw")
        # Move right panel
        PANEL_W = min(340, max(260, int(self.W * 0.26)))
        self.right_panel.place(
            relx=1.0, rely=0.0,
            x=-PANEL_W - 10, y=68,
            width=PANEL_W,
            relheight=1.0, height=-68 - 60
        )

    # ── Clock ─────────────────────────────────────────────────────────────────

    def _update_clock(self):
        self._clock_var.set(time.strftime("%H:%M:%S"))
        self.root.after(1000, self._update_clock)

    # ── API key ───────────────────────────────────────────────────────────────

    def _api_keys_exist(self):
        return API_FILE.exists()

    def wait_for_api_key(self):
        while not self._api_key_ready:
            time.sleep(0.1)

    def _show_setup_ui(self):
        overlay = tk.Frame(self.root, bg="#00000088")
        overlay.place(relx=0, rely=0, relwidth=1, relheight=1)

        card = tk.Frame(overlay, bg=self.C_PANEL,
                         highlightbackground=self.C_PRI, highlightthickness=1)
        card.place(relx=0.5, rely=0.5, anchor="center")

        tk.Label(card, text="SUNDAY  —  SETUP REQUIRED",
                  fg=self.C_PRI, bg=self.C_PANEL,
                  font=("Courier New", 13, "bold")).pack(pady=(20, 4), padx=30)
        tk.Label(card, text="Enter your Gemini API key to activate.",
                  fg=self.C_TEXT2, bg=self.C_PANEL,
                  font=("Segoe UI", 9)).pack(pady=(0, 12))

        tk.Label(card, text="GEMINI API KEY",
                  fg=self.C_DIM, bg=self.C_PANEL,
                  font=("Courier New", 8)).pack()
        entry = tk.Entry(card, width=52, fg=self.C_TEXT, bg=self.C_DIMMER,
                          insertbackground=self.C_TEXT,
                          borderwidth=0, font=("Consolas", 10), show="*",
                          highlightthickness=1, highlightcolor=self.C_PRI,
                          highlightbackground=self.C_DIM)
        entry.pack(pady=(4, 12), padx=20)

        def save():
            key = entry.get().strip()
            if not key:
                return
            os.makedirs(CONFIG_DIR, exist_ok=True)
            with open(API_FILE, "w") as f:
                json.dump({"gemini_api_key": key}, f, indent=4)
            self._api_key_ready = True
            overlay.destroy()
            self.set_state("LISTENING")
            self.write_log("SYS: SUNDAY online.")

        tk.Button(card, text="INITIALISE  ▸",
                   command=save, bg=self.C_PRI, fg=self.C_BG,
                   activebackground=self.C_ACC, activeforeground=self.C_BG,
                   font=("Courier New", 10, "bold"),
                   borderwidth=0, cursor="hand2", pady=8,
                   highlightthickness=0).pack(pady=(0, 20), padx=20, fill="x")
        entry.bind("<Return>", lambda e: save())

    # ── Face loading ──────────────────────────────────────────────────────────

    def _load_face(self, path: str):
        if not _PIL:
            self._has_face = False
            return
        try:
            img = Image.open(path).convert("RGBA")
            sz  = min(img.width, img.height)
            img = img.crop(((img.width-sz)//2, (img.height-sz)//2,
                             (img.width+sz)//2, (img.height+sz)//2))
            self._face_pil = img
            self._has_face = True
        except Exception as e:
            print(f"[UI] Face load failed: {e}")
            self._has_face = False

    def _get_face_tk(self, size: int) -> "ImageTk.PhotoImage | None":
        if not self._has_face:
            return None
        cached = self._face_cache.get(size)
        if cached:
            return cached
        img  = self._face_pil.resize((size, size), Image.LANCZOS)
        mask = Image.new("L", (size, size), 0)
        ImageDraw.Draw(mask).ellipse((2, 2, size-2, size-2), fill=255)
        img.putalpha(mask)
        tk_img = ImageTk.PhotoImage(img)
        # Keep last 4 sizes cached
        if len(self._face_cache) > 4:
            self._face_cache.pop(next(iter(self._face_cache)))
        self._face_cache[size] = tk_img
        return tk_img

    # ── State management ──────────────────────────────────────────────────────

    def set_state(self, state: str):
        self._jarvis_state = state
        icon_map = {
            "LISTENING":   "◉ LISTENING",
            "SPEAKING":    "◎ SPEAKING",
            "THINKING":    "◈ THINKING",
            "MUTED":       "⊘ MUTED",
            "PROCESSING":  "⟳ PROCESSING",
            "INITIALISING":"◌ INITIALISING",
            "ONLINE":      "● ONLINE",
        }
        label = icon_map.get(state.upper(), f"● {state.upper()}")
        self._status_var.set(label)

        color_map = {
            "LISTENING":   self.C_GREEN,
            "SPEAKING":    self.C_ACC,
            "THINKING":    self.C_ACC2,
            "MUTED":       self.C_MUTED,
            "PROCESSING":  self.C_ACC2,
        }
        fg = color_map.get(state.upper(), self.C_PRI)
        self._status_lbl.configure(fg=fg)

        self.speaking = (state.upper() == "SPEAKING")
        self.status_text = state.upper()

    # ── Mute ─────────────────────────────────────────────────────────────────

    def _toggle_mute(self):
        self.muted = not self.muted
        self._redraw_mute_btn()
        if self.muted:
            self.set_state("MUTED")
            self.write_log("SYS: Microphone muted.")
        else:
            self.set_state("LISTENING")
            self.write_log("SYS: Microphone active.")

    # ── Input bar ─────────────────────────────────────────────────────────────

    def _on_entry_focus_in(self, event=None):
        if self._input_var.get() == self._placeholder:
            self._input_entry.delete(0, tk.END)
            self._input_entry.configure(fg=self.C_TEXT)

    def _on_entry_focus_out(self, event=None):
        if not self._input_var.get().strip():
            self._input_entry.insert(0, self._placeholder)
            self._input_entry.configure(fg=self.C_TEXT2)

    def _on_submit(self, event=None):
        text = self._input_var.get().strip()
        if not text or text == self._placeholder:
            return
        self._input_var.set("")
        self._input_entry.configure(fg=self.C_TEXT)
        self.write_log(f"You: {text}")
        if self.on_text_command:
            threading.Thread(target=self.on_text_command, args=(text,), daemon=True).start()

    def _quick_click(self, cmd: str):
        self.write_log(f"You: {cmd}")
        if self.on_text_command:
            threading.Thread(target=self.on_text_command, args=(cmd,), daemon=True).start()

    # ── Log ───────────────────────────────────────────────────────────────────

    def write_log(self, text: str):
        self.typing_queue.append(text)
        tl = text.lower()
        if tl.startswith("you:"):
            self.set_state("PROCESSING")
        elif any(tl.startswith(p) for p in ("sunday:", "ai:", "jarvis:")):
            self.set_state("SPEAKING")
        if not self.is_typing:
            self._start_typing()

    def _start_typing(self):
        if not self.typing_queue:
            self.is_typing = False
            if not self.speaking and not self.muted:
                self.set_state("LISTENING")
            return
        self.is_typing = True
        text = self.typing_queue.popleft()
        tl   = text.lower()
        if tl.startswith("you:"):
            tag = "you"
        elif any(tl.startswith(p) for p in ("sunday:", "ai:", "jarvis:")):
            tag = "ai"
        elif "err" in tl or "error" in tl or "failed" in tl:
            tag = "err"
        else:
            tag = "sys"

        # Timestamp prefix
        ts = time.strftime("%H:%M")
        self.log_text.configure(state="normal")
        self.log_text.insert(tk.END, f"{ts} ", "time")
        self._type_char(text, 0, tag)

    def _type_char(self, text: str, i: int, tag: str):
        if i < len(text):
            self.log_text.insert(tk.END, text[i], tag)
            self.log_text.see(tk.END)
            self.root.after(6, self._type_char, text, i + 1, tag)
        else:
            self.log_text.insert(tk.END, "\n")
            self.log_text.see(tk.END)
            self.log_text.configure(state="disabled")
            self.root.after(20, self._start_typing)

    # ── Compat methods (main.py calls these) ──────────────────────────────────

    def start_speaking(self):
        self.set_state("SPEAKING")

    def stop_speaking(self):
        if not self.muted:
            self.set_state("LISTENING")

    # ── Animation ─────────────────────────────────────────────────────────────

    def _animate(self):
        self.tick += 1
        t   = self.tick
        now = time.time()

        # Target updates
        interval = 0.12 if self.speaking else 0.5
        if now - self.last_t > interval:
            if self.speaking:
                self.target_scale = random.uniform(1.06, 1.13)
                self.target_halo  = random.uniform(140, 190)
            elif self.muted:
                self.target_scale = random.uniform(0.998, 1.001)
                self.target_halo  = random.uniform(15, 28)
            elif self._jarvis_state == "THINKING":
                self.target_scale = random.uniform(1.002, 1.008)
                self.target_halo  = random.uniform(55, 80)
            else:
                self.target_scale = random.uniform(1.001, 1.006)
                self.target_halo  = random.uniform(40, 62)
            self.last_t = now

        sp = 0.32 if self.speaking else 0.14
        self.scale  += (self.target_scale - self.scale)  * sp
        self.halo_a += (self.target_halo  - self.halo_a) * sp

        speeds = [1.4, -0.9, 2.1] if self.speaking else [0.55, -0.32, 0.95]
        for i, spd in enumerate(speeds):
            self.rings_spin[i] = (self.rings_spin[i] + spd) % 360

        self.scan_angle  = (self.scan_angle  + (3.2 if self.speaking else 1.4)) % 360
        self.scan2_angle = (self.scan2_angle + (-2.1 if self.speaking else -0.9)) % 360

        # Pulse waves
        pspd  = 4.2 if self.speaking else 2.0
        limit = self._face_radius() * 0.85
        self.pulse_r = [r + pspd for r in self.pulse_r if r + pspd < limit]
        prob = 0.07 if self.speaking else 0.025
        if len(self.pulse_r) < 4 and random.random() < prob:
            self.pulse_r.append(0.0)

        # Waveform
        for i in range(len(self.waveform)):
            if self.speaking:
                target = random.uniform(0.2, 1.0)
            elif self._jarvis_state == "THINKING":
                target = 0.15 + 0.2 * abs(math.sin(t * 0.04 + i * 0.4))
            else:
                target = 0.04 + 0.06 * abs(math.sin(t * 0.025 + i * 0.35))
            self.waveform[i] += (target - self.waveform[i]) * 0.25

        if t % 35 == 0:
            self.status_blink = not self.status_blink

        self._draw()
        self.root.after(16, self._animate)

    def _face_radius(self) -> float:
        return min(self.W * 0.22, self.H * 0.38, 210)

    def _face_center(self) -> tuple:
        # Face center: left of the right panel, vertically centered
        PANEL_W = min(340, max(260, int(self.W * 0.26)))
        avail_w = self.W - PANEL_W - 20
        cx = avail_w * 0.5
        cy = (self.H - 56) * 0.52  # slightly above center, leaving room for header+bottom
        return cx, cy

    # ── Drawing ───────────────────────────────────────────────────────────────

    def _draw(self):
        c  = self.bg
        W, H = self.W, self.H
        t    = self.tick
        c.delete("all")

        FCX, FCY = self._face_center()
        FW = self._face_radius()

        # ── Background ──
        c.create_rectangle(0, 0, W, H, fill=self.C_BG, outline="")

        # Subtle radial glow behind face
        glow_steps = 8
        for i in range(glow_steps, 0, -1):
            r = FW * (0.6 + i * 0.25)
            a = max(0, int(self.halo_a * 0.018 * (i / glow_steps)))
            col = _hex_with_alpha(self.C_SCAN if not self.muted else self.C_MUTED, a)
            c.create_oval(FCX-r, FCY-r, FCX+r, FCY+r, fill=col, outline="")

        # Dot grid
        grid_spacing = 44
        dot_col = _hex_with_alpha(self.C_PRI, 18 if self.current_theme == "dark" else 25)
        for x in range(0, W, grid_spacing):
            for y in range(60, H - 60, grid_spacing):
                c.create_rectangle(x, y, x+1, y+1, fill=dot_col, outline="")

        # ── Pulse rings ──
        for pr in self.pulse_r:
            pa = max(0, int(200 * (1.0 - pr / (FW * 0.85))))
            r  = int(pr)
            col = _hex_with_alpha(self.C_MUTED if self.muted else self.C_SCAN, pa)
            c.create_oval(FCX-r, FCY-r, FCX+r, FCY+r, outline=col, width=2)

        # ── Halo rings ──
        for r_frac in (0.62, 0.52, 0.42):
            ring_r = int(FW * r_frac)
            a_val  = max(0, min(255, int(self.halo_a * 0.08)))
            col    = _hex_with_alpha(self.C_MUTED if self.muted else self.C_SCAN, a_val)
            c.create_oval(FCX-ring_r, FCY-ring_r, FCX+ring_r, FCY+ring_r,
                          outline=col, width=1)

        # ── Spinning arc rings ──
        arc_defs = [(0.56, 3, 100, 80), (0.46, 2, 70, 60), (0.36, 1, 50, 45)]
        for idx, (r_frac, w_ring, arc_l, gap) in enumerate(arc_defs):
            ring_r = int(FW * r_frac)
            base_a = self.rings_spin[idx]
            a_val  = max(0, min(255, int(self.halo_a * (1.05 - idx * 0.2))))
            col    = _hex_with_alpha(self.C_MUTED if self.muted else self.C_SCAN, int(a_val))
            for s in range(360 // (arc_l + gap) + 1):
                start = (base_a + s * (arc_l + gap)) % 360
                c.create_arc(FCX-ring_r, FCY-ring_r, FCX+ring_r, FCY+ring_r,
                             start=start, extent=arc_l,
                             outline=col, width=w_ring, style="arc")

        # ── Scanner arcs ──
        sr = int(FW * 0.58)
        scan_a = min(255, int(self.halo_a * 1.5))
        arc_ext = 72 if self.speaking else 44
        scan_col = _hex_with_alpha(self.C_MUTED if self.muted else self.C_SCAN, scan_a)
        c.create_arc(FCX-sr, FCY-sr, FCX+sr, FCY+sr,
                     start=self.scan_angle, extent=arc_ext,
                     outline=scan_col, width=3, style="arc")
        acc_col = _hex_with_alpha(self.C_ACC, scan_a // 2)
        c.create_arc(FCX-sr, FCY-sr, FCX+sr, FCY+sr,
                     start=self.scan2_angle, extent=arc_ext,
                     outline=acc_col, width=2, style="arc")

        # ── Tick marks ──
        t_out = int(FW * 0.595)
        t_in  = int(FW * 0.570)
        mk_a  = max(0, min(255, int(self.halo_a * 1.2)))
        mk_col = _hex_with_alpha(self.C_SCAN, mk_a)
        for deg in range(0, 360, 10):
            rad = math.radians(deg)
            inn = t_in - (4 if deg % 30 == 0 else 0)
            c.create_line(
                FCX + t_out * math.cos(rad), FCY - t_out * math.sin(rad),
                FCX + inn   * math.cos(rad), FCY - inn   * math.sin(rad),
                fill=mk_col, width=1
            )

        # ── Crosshair ──
        ch_r = int(FW * 0.61)
        gap  = int(FW * 0.18)
        ch_a = max(0, min(255, int(self.halo_a * 0.6)))
        ch_col = _hex_with_alpha(self.C_SCAN, ch_a)
        for x1, y1, x2, y2 in [
            (FCX-ch_r, FCY, FCX-gap, FCY), (FCX+gap, FCY, FCX+ch_r, FCY),
            (FCX, FCY-ch_r, FCX, FCY-gap), (FCX, FCY+gap, FCX, FCY+ch_r),
        ]:
            c.create_line(x1, y1, x2, y2, fill=ch_col, width=1)

        # ── Corner brackets ──
        blen = max(16, int(FW * 0.14))
        bc_a = max(0, min(255, int(self.halo_a * 1.8)))
        bc   = _hex_with_alpha(self.C_SCAN, bc_a)
        hl   = FCX - FW; hr = FCX + FW
        ht   = FCY - FW; hb = FCY + FW
        for bx, by, sdx, sdy in [(hl,ht,1,1),(hr,ht,-1,1),(hl,hb,1,-1),(hr,hb,-1,-1)]:
            c.create_line(bx, by, bx+sdx*blen, by,           fill=bc, width=2)
            c.create_line(bx, by, bx,           by+sdy*blen, fill=bc, width=2)

        # ── Face / orb ──
        face_sz = int(FW * 2 * self.scale)
        face_sz = max(60, face_sz)
        if self._has_face and _PIL:
            tk_img = self._get_face_tk(face_sz)
            if tk_img:
                c.create_image(FCX, FCY, image=tk_img)
        else:
            # Fallback orb
            orb_r = int(FW * 0.32 * self.scale)
            for i in range(6, 0, -1):
                r2   = int(orb_r * i / 6)
                frac = i / 6
                a    = max(0, min(255, int(self.halo_a * 1.1 * frac)))
                if self.muted:
                    col = _hex_with_alpha(self.C_MUTED, a)
                else:
                    col = _hex_with_alpha(self.C_ORB, int(180 * frac))
                c.create_oval(FCX-r2, FCY-r2, FCX+r2, FCY+r2, fill=col, outline="")
            c.create_text(FCX, FCY, text="SUNDAY",
                          fill=_hex_with_alpha(self.C_SCAN, min(255, int(self.halo_a*2))),
                          font=("Courier New", 12, "bold"))

        # ── Header bar ──
        HDR = 58
        c.create_rectangle(0, 0, W, HDR, fill=self.C_PANEL, outline="")
        c.create_line(0, HDR, W, HDR, fill=self.C_BORDER, width=1)

        # SUNDAY wordmark
        c.create_text(22, 30, text="SUNDAY", fill=self.C_PRI,
                      font=("Courier New", 20, "bold"), anchor="w")
        c.create_text(110, 43, text="AI ASSISTANT", fill=self.C_DIM,
                      font=("Courier New", 8), anchor="w")

        # Version badge
        badge_x = min(220, int(W * 0.17))
        c.create_rectangle(badge_x, 22, badge_x+80, 38,
                           fill=self.C_DIMMER, outline=self.C_DIM)
        c.create_text(badge_x+40, 30, text="GEMINI 2.5",
                      fill=self.C_DIM, font=("Courier New", 8))

        # API status dot
        api_col = self.C_GREEN if self._api_key_ready else self.C_RED
        c.create_oval(W-160, 26, W-148, 38, fill=api_col, outline="")
        api_lbl = "API READY" if self._api_key_ready else "API SETUP"
        c.create_text(W-140, 32, text=api_lbl,
                      fill=self.C_TEXT2, font=("Courier New", 8), anchor="w")

        # ── Waveform ──
        wy     = FCY + FW + 28
        N      = len(self.waveform)
        BH     = max(14, int(FW * 0.12))
        bw     = max(6, int(FW * 0.052))
        total_bw = N * bw
        wx0    = FCX - total_bw // 2

        for i, amp in enumerate(self.waveform):
            h_bar = max(2, int(amp * BH))
            bx    = wx0 + i * bw
            t_frac = i / max(1, N - 1)
            # Gradient: cyan → blue
            col = _blend(self.C_SCAN, self.C_MID, t_frac) if not self.muted else self.C_MUTED
            col = _hex_with_alpha(col, 200)
            c.create_rectangle(bx, wy+BH-h_bar, bx+bw-1, wy+BH,
                               fill=col, outline="")

        # ── State label under face ──
        sy = FCY + FW + 14
        if self.muted:
            stat, sc = "⊘  MUTED", self.C_MUTED
        elif self.speaking:
            stat, sc = "◎  SPEAKING", self.C_ACC
        elif self._jarvis_state == "THINKING":
            sym  = "◈" if self.status_blink else "◇"
            stat, sc = f"{sym}  THINKING", self.C_ACC2
        elif self._jarvis_state == "PROCESSING":
            sym  = "⟳" if self.status_blink else "○"
            stat, sc = f"{sym}  PROCESSING", self.C_ACC2
        elif self._jarvis_state in ("LISTENING", "ONLINE"):
            sym  = "◉" if self.status_blink else "○"
            stat, sc = f"{sym}  LISTENING", self.C_GREEN
        else:
            sym  = "●" if self.status_blink else "○"
            stat, sc = f"{sym}  {self.status_text}", self.C_PRI

        c.create_text(FCX, sy, text=stat, fill=sc,
                      font=("Courier New", 10, "bold"))
