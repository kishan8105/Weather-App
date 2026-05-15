import tkinter as tk
from tkinter import ttk, messagebox
from PIL import Image, ImageTk, ImageDraw, ImageFilter
import requests
from io import BytesIO
import matplotlib
matplotlib.use("TkAgg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import threading
import time

from api_handler import search_cities, get_weather_by_coords, get_weather_by_city
from utils import (get_gps_location, format_time, format_day, format_full_date,
                   get_unit_symbol, get_wind_unit, get_weather_gradient)

# ── Palette ──────────────────────────────────────────────────────────────────
BG         = "#fafbff"
CARD       = "#111827"
CARD2      = "#0c0c0c"
ACCENT     = "#4f9cf9"
ACCENT2    = "#f4f7f8"
TEXT       = "#f0f4ff"
TEXT2      = "#e6e8ed"
TEXT3      = "#f0f2f7"
GOLD       = "#f5c842"
GREEN      = "#4ade80"
RED        = "#f87171"
BORDER     = "#1e2d45"

FONT_TITLE  = ("Segoe UI", 28, "bold")
FONT_TEMP   = ("Segoe UI Light", 72)
FONT_MED    = ("Segoe UI", 13)
FONT_SMALL  = ("Segoe UI", 10)
FONT_LABEL  = ("Segoe UI", 9)
FONT_BOLD   = ("Segoe UI Semibold", 12)
FONT_CITY   = ("Segoe UI", 20, "bold")

class RoundedFrame(tk.Canvas):
    """A canvas that draws a rounded rectangle as background."""
    def __init__(self, parent, radius=16, bg=CARD, border=BORDER, **kwargs):
        super().__init__(parent, highlightthickness=0, bg=parent["bg"], **kwargs)
        self._radius = radius
        self._fill   = bg
        self._border = border
        self.bind("<Configure>", self._redraw)

    def _redraw(self, e=None):
        self.delete("bg")
        w, h, r = self.winfo_width(), self.winfo_height(), self._radius
        self._round_rect(0, 0, w, h, r, fill=self._fill, outline=self._border, tags="bg")
        self.tag_lower("bg")

    def _round_rect(self, x1, y1, x2, y2, r, **kw):
        pts = [x1+r,y1, x2-r,y1, x2,y1, x2,y1+r, x2,y2-r, x2,y2,
               x2-r,y2, x1+r,y2, x1,y2, x1,y2-r, x1,y1+r, x1,y1]
        self.create_polygon(pts, smooth=True, **kw)


class AutocompleteEntry(tk.Frame):
    """Search entry with live city suggestions dropdown."""
    def __init__(self, parent, on_select, **kwargs):
        super().__init__(parent, bg=CARD2, **kwargs)
        self.on_select   = on_select
        self._suggestions = []
        self._after_id   = None
        self._suppress   = False

        # Search icon + entry row
        row = tk.Frame(self, bg=CARD2)
        row.pack(fill="x")

        tk.Label(row, text="⌕", font=("Segoe UI", 16), bg=CARD2,
                 fg=TEXT2).pack(side="left", padx=(12, 4), pady=8)

        self.entry = tk.Entry(row, font=FONT_MED, bg=CARD2, fg=TEXT,
                              insertbackground=ACCENT, relief="flat",
                              bd=0, highlightthickness=0)
        self.entry.pack(side="left", fill="x", expand=True, pady=8)
        self.entry.bind("<KeyRelease>", self._on_key)
        self.entry.bind("<Return>",     self._on_enter)
        self.entry.bind("<Escape>",     lambda e: self._hide())
        self.entry.bind("<Down>",       self._focus_list)

        tk.Label(row, text="🔍", font=("Segoe UI", 12), bg=CARD2,
                 fg=TEXT2, cursor="hand2").pack(side="right", padx=10)

        # Dropdown listbox (hidden by default)
        self._list_win = None

    def _on_key(self, e):
        if self._suppress:
            return
        if self._after_id:
            self.after_cancel(self._after_id)
        self._after_id = self.after(300, self._fetch)

    def _fetch(self):
        q = self.entry.get().strip()
        if len(q) < 2:
            self._hide()
            return
        threading.Thread(target=self._do_fetch, args=(q,), daemon=True).start()

    def _do_fetch(self, q):
        results = search_cities(q)
        self.after(0, lambda: self._show(results))

    def _show(self, results):
        self._suggestions = results
        self._hide()
        if not results:
            return

        # Build popup window
        x = self.winfo_rootx()
        y = self.winfo_rooty() + self.winfo_height()
        w = self.winfo_width()

        self._list_win = tk.Toplevel(self)
        self._list_win.wm_overrideredirect(True)
        self._list_win.geometry(f"{w}x{min(len(results)*36+4, 200)}+{x}+{y}")
        self._list_win.configure(bg=BORDER)

        lb = tk.Listbox(self._list_win, font=FONT_MED, bg="#151f30", fg=TEXT,
                        selectbackground=ACCENT, selectforeground="white",
                        relief="flat", bd=0, highlightthickness=0,
                        activestyle="none")
        lb.pack(fill="both", expand=True, padx=1, pady=1)

        for r in results:
            lb.insert("end", "  " + r["label"])

        lb.bind("<ButtonRelease-1>", self._pick)
        lb.bind("<Return>",          self._pick)
        lb.bind("<Escape>",          lambda e: self._hide())
        self._lb = lb

        self._list_win.bind("<FocusOut>", lambda e: self.after(200, self._hide))

    def _pick(self, e=None):
        if not self._lb.curselection():
            return
        idx = self._lb.curselection()[0]
        city = self._suggestions[idx]
        self._suppress = True
        self.entry.delete(0, "end")
        self.entry.insert(0, city["label"])
        self._suppress = False
        self._hide()
        self.on_select(city["lat"], city["lon"], city["name"])

    def _focus_list(self, e=None):
        if self._list_win and self._lb:
            self._lb.focus_set()
            self._lb.selection_set(0)

    def _on_enter(self, e=None):
        q = self.entry.get().strip()
        if q:
            self.on_select(None, None, q)

    def _hide(self):
        if self._list_win:
            self._list_win.destroy()
            self._list_win = None


class WeatherApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Atmosphere — Weather")
        self.geometry("960x760")
        self.minsize(800, 680)
        self.configure(bg=BG)
        self.resizable(True, True)

        self.units      = tk.StringVar(value="metric")
        self._data      = None
        self._icon_refs = {}   # prevent GC
        self._chart_canvas = None

        self._build_ui()
        self.after(500, self._auto_location)

    # ── UI Construction ───────────────────────────────────────────────────────
    def _build_ui(self):
        # Header
        header = tk.Frame(self, bg=BG)
        header.pack(fill="x", padx=24, pady=(20, 0))

        tk.Label(header, text="A T M O S P H E R E", font=("Segoe UI Black", 13),
                 bg=BG, fg=ACCENT).pack(side="left")

        # Unit toggle
        unit_frame = tk.Frame(header, bg=CARD2, bd=0)
        unit_frame.pack(side="right")
        for val, txt in [("metric","°C"), ("imperial","°F")]:
            rb = tk.Radiobutton(unit_frame, text=txt, variable=self.units,
                                value=val, command=self._on_unit_change,
                                bg=CARD2, fg=TEXT2, selectcolor=ACCENT,
                                activebackground=CARD2, activeforeground=TEXT,
                                font=FONT_BOLD, bd=0, highlightthickness=0,
                                indicatoron=False, padx=14, pady=6,
                                relief="flat", cursor="hand2")
            rb.pack(side="left")

        # Search bar
        search_wrap = tk.Frame(self, bg=CARD2, bd=1, relief="flat",
                               highlightbackground=BORDER, highlightthickness=1)
        search_wrap.pack(fill="x", padx=12, pady=16)

        self.search = AutocompleteEntry(search_wrap, on_select=self._on_city_select)
        self.search.pack(fill="x")

        # GPS button
        gps_btn = tk.Label(search_wrap, text="  📍 Use my location  ",
                           font=FONT_SMALL, bg=CARD2, fg=ACCENT2,
                           cursor="hand2", pady=4)
        gps_btn.pack(anchor="e", padx=8, pady=(0, 6))
        gps_btn.bind("<Button-1>", lambda e: self._auto_location())

        # Main content area (scrollable-ish via two columns)
        self.content = tk.Frame(self, bg=BG)
        self.content.pack(fill="both", expand=True, padx=24, pady=(0, 16))

        # Left column
        self.left = tk.Frame(self.content, bg=BG)
        self.left.pack(side="left", fill="both", expand=True, padx=(0, 8))

        # Right column
        self.right = tk.Frame(self.content, bg=BG)
        self.right.pack(side="right", fill="both", expand=True, padx=(8, 0))

        # Placeholder
        self._show_placeholder()

    def _show_placeholder(self):
        ph = tk.Label(self.left, text="🌍\n\nFetching your location…",
                      font=("Segoe UI", 16), bg=BG, fg=TEXT3,
                      justify="center")
        ph.pack(expand=True, pady=80)
        self._placeholder = ph

    # ── Data Loading ──────────────────────────────────────────────────────────
    def _auto_location(self):
        threading.Thread(target=self._fetch_gps, daemon=True).start()

    def _fetch_gps(self):
        try:
            lat, lon, city = get_gps_location()
            self.after(0, lambda: self._load_coords(lat, lon, city))
        except Exception as e:
            self.after(0, lambda: self._show_error(
                "Could not detect location. Please search manually."))

    def _on_city_select(self, lat, lon, name):
        if lat is not None:
            self._load_coords(lat, lon, name)
        else:
            threading.Thread(target=self._fetch_city, args=(name,), daemon=True).start()

    def _fetch_city(self, name):
        try:
            data = get_weather_by_city(name, self.units.get())
            self.after(0, lambda: self._render(data))
        except Exception as e:
            self.after(0, lambda: self._show_error(str(e)))

    def _load_coords(self, lat, lon, city_name=""):
        threading.Thread(target=self._fetch_coords,
                         args=(lat, lon), daemon=True).start()

    def _fetch_coords(self, lat, lon):
        try:
            data = get_weather_by_coords(lat, lon, self.units.get())
            self.after(0, lambda: self._render(data))
        except Exception as e:
            self.after(0, lambda: self._show_error(str(e)))

    def _on_unit_change(self):
        if self._data:
            self._render(self._data)

    def _show_error(self, msg):
        messagebox.showerror("Weather Error", msg)

    # ── Rendering ─────────────────────────────────────────────────────────────
    def _render(self, data):
        self._data = data
        # Clear columns
        for w in self.left.winfo_children():
            w.destroy()
        for w in self.right.winfo_children():
            w.destroy()
        self._icon_refs.clear()

        cur = data["current"]
        fc  = data["forecast"]

        self._render_hero(cur)
        self._render_details(cur)
        self._render_hourly_chart(fc)
        self._render_forecast(fc)
        self._render_sun(cur)

    def _render_hero(self, cur):
        """Big current weather card."""
        condition = cur["weather"][0]["description"]
        top, bot  = get_weather_gradient(condition)
        sym       = get_unit_symbol(self.units.get())
        temp      = round(cur["main"]["temp"])
        feels     = round(cur["main"]["feels_like"])
        city      = cur["name"]
        country   = cur["sys"]["country"]

        # Gradient canvas
        card = tk.Canvas(self.left, height=220, bg=BG,
                         highlightthickness=0)
        card.pack(fill="x", pady=(0, 10))
        card.bind("<Configure>", lambda e: self._draw_hero_bg(
            card, top, bot, city, country, temp, sym, feels, condition,
            cur["weather"][0]["icon"]))

        self._hero_card = card
        self._hero_args = (top, bot, city, country, temp, sym,
                           feels, condition, cur["weather"][0]["icon"])

    def _draw_hero_bg(self, card, top, bot, city, country,
                      temp, sym, feels, condition, icon_code):
        card.delete("all")
        w = card.winfo_width()
        h = card.winfo_height()
        if w < 2:
            return

        # Gradient via stacked lines
        steps = 60
        tc = self._hex_to_rgb(top)
        bc = self._hex_to_rgb(bot)
        for i in range(steps):
            t  = i / steps
            r  = int(tc[0] + (bc[0]-tc[0])*t)
            g  = int(tc[1] + (bc[1]-tc[1])*t)
            b  = int(tc[2] + (bc[2]-tc[2])*t)
            y0 = int(h * i / steps)
            y1 = int(h * (i+1) / steps)
            card.create_rectangle(0, y0, w, y1,
                                   fill=f"#{r:02x}{g:02x}{b:02x}", outline="")

        # Decorative circle
        card.create_oval(w-180, -60, w+60, 180,
                         fill=self._lighten(top, 0.12), outline="")

        # City & date
        card.create_text(24, 28, text=f"{city}, {country}",
                         font=FONT_CITY, fill="white", anchor="w")
        card.create_text(24, 56, text=format_full_date(
                            __import__("time").time()),
                         font=FONT_SMALL, fill="#f0f2f4", anchor="w")

        # Temperature
        card.create_text(24, 145, text=f"{temp}{sym}",
                         font=FONT_TEMP, fill="white", anchor="w")

        # Description
        card.create_text(24, 190, text=condition.title(),
                         font=FONT_MED, fill="#ccddf5", anchor="w")
        card.create_text(24, 210, text=f"Feels like {feels}{sym}",
                         font=FONT_SMALL, fill="#8899cc", anchor="w")

        # Icon (top-right)
        self._load_icon_to_canvas(card, icon_code, w-72, 30, size=90)

    def _load_icon_to_canvas(self, canvas, code, x, y, size=60):
        url = f"https://openweathermap.org/img/wn/{code}@2x.png"
        def fetch():
            try:
                resp = requests.get(url, timeout=5)
                img  = Image.open(BytesIO(resp.content)).resize(
                    (size, size), Image.LANCZOS).convert("RGBA")
                photo = ImageTk.PhotoImage(img)
                self._icon_refs[code+str(size)] = photo
                canvas.after(0, lambda: canvas.create_image(
                    x, y, image=photo, anchor="nw"))
            except Exception:
                pass
        threading.Thread(target=fetch, daemon=True).start()

    def _render_details(self, cur):
        """4-stat row: humidity, wind, pressure, visibility."""
        stats = [
            ("💧", "Humidity",   f"{cur['main']['humidity']}%"),
            ("💨", "Wind",       f"{cur['wind']['speed']} {get_wind_unit(self.units.get())}"),
            ("🌡", "Pressure",   f"{cur['main']['pressure']} hPa"),
            ("👁", "Visibility", f"{cur.get('visibility',0)//1000} km"),
        ]
        row = tk.Frame(self.left, bg=BG)
        row.pack(fill="x", pady=(0, 10))

        for icon, label, val in stats:
            cell = tk.Frame(row, bg=CARD, bd=0)
            cell.pack(side="left", fill="both", expand=True, padx=3)
            self._add_border_radius(cell)
            tk.Label(cell, text=icon, font=("Segoe UI", 16),
                     bg=CARD, fg=TEXT).pack(pady=(12, 2))
            tk.Label(cell, text=val, font=FONT_BOLD,
                     bg=CARD, fg=TEXT).pack()
            tk.Label(cell, text=label, font=FONT_LABEL,
                     bg=CARD, fg=TEXT2).pack(pady=(0, 12))

    def _render_hourly_chart(self, forecast):
        """24-hour temperature line chart."""
        items = forecast["list"][:8]
        times = [format_time(i["dt"], "%I%p") for i in items]
        temps = [i["main"]["temp"] for i in items]
        sym   = get_unit_symbol(self.units.get())

        fig, ax = plt.subplots(figsize=(5.6, 2.4))
        fig.patch.set_facecolor(CARD)
        ax.set_facecolor(CARD)

        # Fill under curve
        ax.fill_between(range(len(temps)), temps,
                        min(temps)-2, alpha=0.18, color=ACCENT)

        # Line & dots
        ax.plot(range(len(temps)), temps, color=ACCENT,
                linewidth=2.2, zorder=3)
        ax.scatter(range(len(temps)), temps, color=ACCENT,
                   s=40, zorder=4, edgecolors="white", linewidths=0.8)

        # Temp labels
        for i, v in enumerate(temps):
            ax.text(i, v+0.8, f"{round(v)}{sym}",
                    ha="center", va="bottom", fontsize=7.5,
                    color="white", fontweight="bold")

        ax.set_xticks(range(len(times)))
        ax.set_xticklabels(times, color=TEXT2, fontsize=8)
        ax.set_yticks([])
        ax.set_title("24-hour forecast", color=TEXT2,
                     fontsize=9, pad=8, loc="left")

        for sp in ax.spines.values():
            sp.set_visible(False)
        ax.tick_params(axis="x", colors=TEXT2, length=0)
        fig.tight_layout(pad=0.6)

        # Embed
        frame = tk.Frame(self.left, bg=CARD, pady=6)
        frame.pack(fill="x", pady=(0, 10))

        if self._chart_canvas:
            self._chart_canvas.get_tk_widget().destroy()

        self._chart_canvas = FigureCanvasTkAgg(fig, frame)
        self._chart_canvas.draw()
        self._chart_canvas.get_tk_widget().configure(
            bg=CARD, highlightthickness=0)
        self._chart_canvas.get_tk_widget().pack(fill="x", padx=6)
        plt.close(fig)

    def _render_forecast(self, forecast):
        """5-day daily forecast cards in the right column."""
        seen, days = set(), []
        for item in forecast["list"]:
            day = format_day(item["dt"])
            if day not in seen:
                seen.add(day)
                days.append(item)
            if len(days) == 5:
                break

        sym = get_unit_symbol(self.units.get())

        header = tk.Label(self.right, text="5-DAY FORECAST",
                          font=("Segoe UI", 9, "bold"), bg=BG, fg=TEXT3)
        header.pack(anchor="w", pady=(0, 8))

        for i, day in enumerate(days):
            card = tk.Frame(self.right, bg=CARD, pady=10)
            card.pack(fill="x", pady=3)
            self._add_border_radius(card)

            inner = tk.Frame(card, bg=CARD)
            inner.pack(fill="x", padx=14)

            # Day name
            tk.Label(inner, text=format_day(day["dt"]).upper(),
                     font=("Segoe UI", 10, "bold"),
                     bg=CARD, fg=TEXT2, width=4,
                     anchor="w").pack(side="left")

            # Icon
            icon_lbl = tk.Label(inner, bg=CARD)
            icon_lbl.pack(side="left", padx=8)
            self._load_icon_to_label(icon_lbl,
                                     day["weather"][0]["icon"], 32)

            # Description
            tk.Label(inner,
                     text=day["weather"][0]["description"].title(),
                     font=FONT_SMALL, bg=CARD, fg=TEXT2,
                     anchor="w", width=16).pack(side="left")

            # Temps
            tk.Label(inner,
                     text=f"{round(day['main']['temp_min'])}{sym}",
                     font=FONT_MED, bg=CARD,
                     fg=TEXT3).pack(side="right")
            tk.Label(inner, text=" — ",
                     font=FONT_MED, bg=CARD,
                     fg=TEXT3).pack(side="right")
            tk.Label(inner,
                     text=f"{round(day['main']['temp_max'])}{sym}",
                     font=FONT_BOLD, bg=CARD,
                     fg=TEXT).pack(side="right")

    def _render_sun(self, cur):
        """Sunrise / sunset card."""
        sunrise = format_time(cur["sys"]["sunrise"])
        sunset  = format_time(cur["sys"]["sunset"])

        card = tk.Frame(self.right, bg=CARD, pady=14)
        card.pack(fill="x", pady=(8, 3))
        self._add_border_radius(card)

        inner = tk.Frame(card, bg=CARD)
        inner.pack(fill="x", padx=14)

        for icon, label, val in [
            ("🌅", "Sunrise", sunrise),
            ("🌇", "Sunset",  sunset),
        ]:
            col = tk.Frame(inner, bg=CARD)
            col.pack(side="left", expand=True)
            tk.Label(col, text=icon, font=("Segoe UI", 18),
                     bg=CARD).pack()
            tk.Label(col, text=val, font=FONT_BOLD,
                     bg=CARD, fg=TEXT).pack()
            tk.Label(col, text=label, font=FONT_LABEL,
                     bg=CARD, fg=TEXT2).pack()

    # ── Helpers ───────────────────────────────────────────────────────────────
    def _load_icon_to_label(self, label, code, size=40):
        url = f"https://openweathermap.org/img/wn/{code}@2x.png"
        def fetch():
            try:
                resp  = requests.get(url, timeout=5)
                img   = Image.open(BytesIO(resp.content)).resize(
                    (size, size), Image.LANCZOS)
                photo = ImageTk.PhotoImage(img)
                key   = code + str(size) + str(id(label))
                self._icon_refs[key] = photo
                label.after(0, lambda: label.config(image=photo))
            except Exception:
                pass
        threading.Thread(target=fetch, daemon=True).start()

    def _add_border_radius(self, frame):
        """Give a frame a subtle left accent border."""
        frame.configure(highlightbackground=BORDER,
                        highlightthickness=1)

    @staticmethod
    def _hex_to_rgb(h):
        h = h.lstrip("#")
        return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))

    @staticmethod
    def _lighten(hex_color, amount=0.2):
        r, g, b = WeatherApp._hex_to_rgb(hex_color)
        r = min(255, int(r + (255-r)*amount))
        g = min(255, int(g + (255-g)*amount))
        b = min(255, int(b + (255-b)*amount))
        return f"#{r:02x}{g:02x}{b:02x}"