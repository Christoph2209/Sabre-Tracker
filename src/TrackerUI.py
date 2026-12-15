import tkinter as tk
from tkinter import ttk, messagebox
from PIL import Image, ImageTk
from io import BytesIO
import requests
from dotenv import load_dotenv

from LeagueTracker import get_player_stats, get_puuid, get_item_icons, get_item_data, session
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator, FuncFormatter
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
import threading
import time
import sys
import os
load_dotenv()
api_key = os.environ.get('riot_api_key')

# -------------------------------
# Theme
# -------------------------------
PAGE = "#0f1012"        # window background
SURFACE = "#18191c"     # cards, panels and chart backgrounds
RAISED = "#232428"      # inputs, selected tab, empty item slots
BORDER = "#2c2d32"
INK = "#efefef"         # primary text
INK_2 = "#9c9c9c"       # secondary text, axis labels
GRID = "#303030"
AXIS = "#474747"
ACCENT = "#338ced"
ACCENT_HOVER = "#519ced"
GOOD = "#0aac23"        # win
BAD = "#dc3c3d"         # loss
FONT = "Segoe UI"

CDRAGON = "https://raw.communitydragon.org/latest/plugins/rcp-be-lol-game-data/global/default"
CHAMP_ICON_SIZE = (44, 44)
ITEM_ICON_SIZE = (26, 26)

ROLE_NAMES = {"TOP": "Top", "JUNGLE": "Jungle", "MIDDLE": "Mid", "BOTTOM": "Bot", "UTILITY": "Support"}
QUEUE_NAMES = {
    420: "Ranked Solo", 440: "Ranked Flex", 400: "Normal Draft", 430: "Normal Blind",
    490: "Quickplay", 450: "ARAM", 1700: "Arena", 1900: "URF", 900: "ARURF", 0: "Custom",
}
# Wards and trinkets are left out of the "most bought" chart
IGNORED_ITEMS = {2055, 3340, 3363, 3364}

# -------------------------------
# Caches
# -------------------------------
image_cache = {}      # Tk PhotoImages (only touched on the main thread)
pil_image_cache = {}  # Downloaded, resized PIL images (filled by background threads)
player_cache = {}


def resource_path(relative_path):
    """Get absolute path to resource, works for dev and for PyInstaller"""
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")

    return os.path.join(base_path, relative_path)


def find_asset(name):
    """Finds a file next to this script, or where PyInstaller put it."""
    for path in (resource_path(os.path.join("src", name)),
                 os.path.join(os.path.dirname(os.path.abspath(__file__)), name)):
        if os.path.exists(path):
            return path
    return None


# -------------------------------
# Small formatting helpers
# -------------------------------
def compact(value):
    """1,284 / 12.9K / 4.2M"""
    if value >= 1_000_000:
        return f"{value / 1_000_000:.1f}M"
    if value >= 10_000:
        return f"{value / 1_000:.1f}K"
    return f"{value:,.0f}"


def format_duration(seconds):
    seconds = int(seconds or 0)
    return f"{seconds // 60}:{seconds % 60:02d}"


def time_ago(timestamp_ms):
    if not timestamp_ms:
        return ""
    delta = max(0, time.time() - timestamp_ms / 1000)
    if delta < 3600:
        return f"{int(delta // 60)}m ago"
    if delta < 86400:
        return f"{int(delta // 3600)}h ago"
    days = int(delta // 86400)
    return f"{days}d ago" if days < 30 else f"{days // 30}mo ago"


# -------------------------------
# Tooltip
# -------------------------------
class ToolTip:
    def __init__(self, widget, text):
        self.widget = widget
        self.text = text
        self.tooltip = None
        self.widget.bind("<Enter>", self.show_tooltip)
        self.widget.bind("<Leave>", self.hide_tooltip)

    def show_tooltip(self, event):
        self.hide_tooltip()
        self.tooltip = tk.Toplevel(self.widget)
        self.tooltip.wm_overrideredirect(True)
        self.tooltip.wm_geometry(f"+{event.x_root + 12}+{event.y_root + 16}")
        tk.Label(self.tooltip, text=self.text, bg=RAISED, fg=INK, font=(FONT, 9),
                 padx=8, pady=4, highlightthickness=1, highlightbackground=BORDER).pack()

    def hide_tooltip(self, event=None):
        if self.tooltip:
            self.tooltip.destroy()
            self.tooltip = None


# -------------------------------
# Images
# -------------------------------
def download_image(url, size=(40, 40)):
    """
    Downloads and resizes an image. Safe to call from a background thread.
    Returns a PIL image, or None if it fails.
    """
    cache_key = f"{url}_{size[0]}x{size[1]}"
    if cache_key in pil_image_cache:
        return pil_image_cache[cache_key]

    try:
        response = session.get(url, timeout=5)
        if response.status_code != 200:
            return None

        img = Image.open(BytesIO(response.content)).convert("RGBA")
        img = img.resize(size, Image.Resampling.LANCZOS)
        pil_image_cache[cache_key] = img
        return img
    except (requests.RequestException, OSError) as e:
        print(f"Failed to load image: {url} -> {e}")
        return None


def prefetch_images(urls, size=(40, 40)):
    """Downloads many images at once in a background thread, before the UI needs them."""
    todo = [u for u in set(urls) if f"{u}_{size[0]}x{size[1]}" not in pil_image_cache]
    if not todo:
        return
    with ThreadPoolExecutor(max_workers=16) as executor:
        list(executor.map(lambda u: download_image(u, size), todo))


def load_image_from_url(url, size=(40, 40)):
    """
    Returns a Tk image for a URL (main thread only). Uses the prefetched image when there is one.
    Returns a placeholder if the URL fails or is invalid.
    """
    cache_key = f"{url}_{size[0]}x{size[1]}"
    if cache_key in image_cache:
        return image_cache[cache_key]

    img = download_image(url, size)
    if img is None:
        return placeholder_image(size)

    photo = ImageTk.PhotoImage(img)
    image_cache[cache_key] = photo
    return photo


def placeholder_image(size=(40, 40)):
    cache_key = f"placeholder_{size[0]}x{size[1]}"
    if cache_key in image_cache:
        return image_cache[cache_key]

    img = Image.new("RGBA", size, RAISED)
    photo = ImageTk.PhotoImage(img)
    image_cache[cache_key] = photo
    return photo


def champion_icon_url(champion_id):
    try:
        return f"{CDRAGON}/v1/champion-icons/{int(champion_id)}.png"
    except (TypeError, ValueError):
        return None


# -------------------------------
# Item names
# -------------------------------
_item_name_cache = None


def get_item_name(item_id):
    """Returns the item name for a given item ID"""
    global _item_name_cache

    if _item_name_cache is None:
        # Reuses the item list LeagueTracker already downloads, instead of fetching it a second time
        items_data = get_item_data()
        if not items_data:
            return "Unknown Item"  # Try again next time instead of caching an empty list
        _item_name_cache = {int(item["id"]): item.get("name", "Unknown Item") for item in items_data}

    return _item_name_cache.get(int(item_id), "Unknown Item")


def preload_data():
    """Preloads item and character data in background"""

    def load():
        try:
            get_item_name(1001)  # Load item cache

            # Preload character data by making a dummy call
            import pandas as pd
            from LeagueTracker import make_it_pretty
            make_it_pretty(pd.DataFrame({'champion': [1]}))

            print("Data preloaded successfully!")
        except Exception as e:
            print(f"Preload error: {e}")

    threading.Thread(target=load, daemon=True).start()


# -------------------------------
# Charts
# -------------------------------
def clear(frame):
    for widget in frame.winfo_children():
        widget.destroy()


def style_axes(ax, title):
    ax.set_facecolor(SURFACE)
    ax.set_title(title, loc="left", color=INK, fontsize=11, fontweight="bold", pad=14)
    ax.tick_params(colors=INK_2, labelsize=8, length=0, pad=6)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(AXIS)
    ax.set_axisbelow(True)


def embed(fig, parent):
    canvas = FigureCanvasTkAgg(fig, master=parent)
    widget = canvas.get_tk_widget()
    widget.configure(bg=SURFACE, highlightthickness=0)
    widget.pack(fill="both", expand=True)
    canvas.draw()
    return canvas


def make_annotation(ax):
    annot = ax.annotate("", xy=(0, 0), xytext=(12, 12), textcoords="offset points",
                        bbox=dict(boxstyle="round,pad=0.5", fc=RAISED, ec=BORDER),
                        color=INK, fontsize=9, zorder=20)
    annot.set_visible(False)
    return annot


def create_trend_chart(df, parent, column, title, value_name, fmt, derive=None):
    """
    One line chart per stat, oldest game on the left. Each game's marker shows
    the result: a green circle for a win, a red triangle for a loss.
    """
    clear(parent)

    rows = df.iloc[::-1]  # oldest -> newest
    values = [derive(r) if derive else float(r[column]) for _, r in rows.iterrows()]
    wins = [bool(w) for w in rows["win"]]
    games = list(range(1, len(values) + 1))
    average = sum(values) / len(values)

    fig = Figure(figsize=(4.8, 4.4), dpi=100, facecolor=SURFACE)
    ax = fig.add_subplot(111)
    style_axes(ax, title)

    ax.plot(games, values, color=ACCENT, linewidth=2, solid_capstyle="round",
            solid_joinstyle="round", zorder=3)

    win_pts = [(g, v) for g, v, w in zip(games, values, wins) if w]
    loss_pts = [(g, v) for g, v, w in zip(games, values, wins) if not w]
    if win_pts:
        ax.scatter(*zip(*win_pts), s=70, marker="o", c=GOOD, edgecolors=SURFACE, linewidths=2, zorder=5)
    if loss_pts:
        ax.scatter(*zip(*loss_pts), s=80, marker="v", c=BAD, edgecolors=SURFACE, linewidths=2, zorder=5)

    # Average reference line, named at its end
    ax.axhline(average, color=INK_2, linestyle=(0, (6, 4)), linewidth=1.5, zorder=2)
    ax.annotate(f"Avg {fmt(average)}", xy=(1, average), xycoords=("axes fraction", "data"),
                xytext=(0, 4), textcoords="offset points", ha="right", va="bottom",
                color=INK_2, fontsize=8)

    ax.yaxis.grid(True, color=GRID, linewidth=1)
    ax.set_ylim(bottom=0, top=max(values + [average]) * 1.15 or 1)
    ax.set_xlim(0.5, len(games) + 0.5)
    ax.xaxis.set_major_locator(MaxNLocator(integer=True, nbins=10))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: fmt(v)))
    ax.set_xlabel("Games, oldest → newest", color=INK_2, fontsize=8, labelpad=6)

    legend = [
        Line2D([], [], marker="o", linestyle="", markerfacecolor=GOOD, markeredgecolor=SURFACE,
               markersize=8, label="Win"),
        Line2D([], [], marker="v", linestyle="", markerfacecolor=BAD, markeredgecolor=SURFACE,
               markersize=8, label="Loss"),
    ]
    ax.legend(handles=legend, loc="lower right", bbox_to_anchor=(1, 1.0), ncol=2, frameon=False,
              fontsize=8, labelcolor=INK_2, borderaxespad=0.4, handletextpad=0.3, columnspacing=1)

    fig.tight_layout()

    highlight = ax.scatter([], [], s=220, facecolors="none", edgecolors=INK, linewidths=1.5, zorder=6)
    highlight.set_visible(False)
    annot = make_annotation(ax)

    def on_hover(event):
        if event.inaxes != ax:
            if annot.get_visible():
                annot.set_visible(False)
                highlight.set_visible(False)
                fig.canvas.draw_idle()
            return

        closest, closest_dist = None, 24  # pixels
        for g, v, w in zip(games, values, wins):
            px, py = ax.transData.transform((g, v))
            dist = ((px - event.x) ** 2 + (py - event.y) ** 2) ** 0.5
            if dist < closest_dist:
                closest, closest_dist = (g, v, w), dist

        if closest:
            g, v, w = closest
            highlight.set_offsets([[g, v]])
            highlight.set_visible(True)
            annot.xy = (g, v)
            annot.set_text(f"Game {g} · {'Win' if w else 'Loss'}\n{value_name}: {fmt(v)}")
            annot.set_position((-110, 12) if g > len(games) * 0.6 else (12, 12))
            annot.set_visible(True)
        else:
            highlight.set_visible(False)
            annot.set_visible(False)
        fig.canvas.draw_idle()

    canvas = embed(fig, parent)
    canvas.mpl_connect("motion_notify_event", on_hover)


def create_kd_graph(df, parent):
    create_trend_chart(df, parent, None, "K/D ratio per game", "K/D", lambda v: f"{v:.2f}",
                       derive=lambda r: r["kills"] / max(r["deaths"], 1))


def create_damage_graph(df, parent):
    create_trend_chart(df, parent, "total_damage_dealt", "Damage to champions", "Damage", compact)


def create_creep_graph(df, parent):
    create_trend_chart(df, parent, "minions", "Creep score per game", "CS", lambda v: f"{v:.0f}")


def common_item_graph(df, parent):
    """Horizontal bar chart of the items bought most often"""
    clear(parent)

    counts = Counter()
    for _, row in df.iterrows():
        for i in range(7):
            try:
                item_id = int(row[f"item{i}"])
            except (KeyError, ValueError, TypeError):
                continue
            if item_id and item_id not in IGNORED_ITEMS:
                counts[item_id] += 1

    top = counts.most_common(12)
    if not top:
        tk.Label(parent, text="No items found", bg=SURFACE, fg=INK_2, font=(FONT, 10)).pack(pady=40)
        return

    names = [get_item_name(item_id) for item_id, _ in top]
    short = [n if len(n) <= 22 else n[:21] + "…" for n in names]
    freqs = [c for _, c in top]

    fig = Figure(figsize=(4.8, 4.4), dpi=100, facecolor=SURFACE)
    ax = fig.add_subplot(111)
    style_axes(ax, "Most bought items")
    ax.spines["bottom"].set_visible(False)

    bars = ax.barh(range(len(top)), freqs, height=0.6, color=ACCENT, zorder=3)
    for i, f in enumerate(freqs):
        ax.text(f, i, f"  {f}", va="center", color=INK, fontsize=8)

    ax.set_yticks(range(len(top)))
    ax.set_yticklabels(short, color=INK, fontsize=8)
    ax.invert_yaxis()
    ax.xaxis.grid(True, color=GRID, linewidth=1)
    ax.xaxis.set_major_locator(MaxNLocator(integer=True))
    ax.set_xlim(0, max(freqs) * 1.15)
    ax.set_xlabel("Times bought (wards and trinkets not counted)", color=INK_2, fontsize=8, labelpad=6)
    fig.tight_layout()

    annot = make_annotation(ax)

    def on_hover(event):
        hit = None
        if event.inaxes == ax:
            for i, bar in enumerate(bars):
                if bar.contains(event)[0]:
                    hit = i
                    break
        if hit is None:
            if annot.get_visible():
                annot.set_visible(False)
                fig.canvas.draw_idle()
            return
        annot.xy = (freqs[hit], hit)
        annot.set_text(f"{names[hit]}\nBought in {freqs[hit]} of {len(df)} games")
        annot.set_position((-150, 10) if freqs[hit] > max(freqs) * 0.5 else (12, 10))
        annot.set_visible(True)
        fig.canvas.draw_idle()

    canvas = embed(fig, parent)
    canvas.mpl_connect("motion_notify_event", on_hover)


def show_chart_message(text):
    for tab in chart_tabs:
        clear(tab)
        tk.Label(tab, text=text, bg=SURFACE, fg=INK_2, font=(FONT, 10)).pack(expand=True)


# -------------------------------
# Summary tiles
# -------------------------------
def stat_tile(parent, label, value, sub, column):
    tile = tk.Frame(parent, bg=SURFACE, padx=16, pady=12)
    tile.grid(row=0, column=column, sticky="nsew", padx=(0 if column == 0 else 8, 0))
    tk.Label(tile, text=label, bg=SURFACE, fg=INK_2, font=(FONT, 9)).pack(anchor="w")
    tk.Label(tile, text=value, bg=SURFACE, fg=INK, font=(FONT, 18, "bold")).pack(anchor="w")
    tk.Label(tile, text=sub, bg=SURFACE, fg=INK_2, font=(FONT, 9)).pack(anchor="w")
    return tile


def win_loss_bar(parent, wins, losses):
    """Thin bar split into wins (green) and losses (red)."""
    bar = tk.Canvas(parent, height=6, bg=SURFACE, highlightthickness=0)
    bar.pack(fill="x", pady=(8, 0))

    def draw(event):
        bar.delete("all")
        total = wins + losses
        if not total:
            return
        w = event.width
        split = round(w * wins / total)
        if wins:
            bar.create_rectangle(0, 0, split - (2 if losses else 0), 6, fill=GOOD, width=0)
        if losses:
            bar.create_rectangle(split, 0, w, 6, fill=BAD, width=0)

    bar.bind("<Configure>", draw)


def build_summary(df):
    clear(summary_frame)

    games = len(df)
    wins = int(df["win"].sum())
    losses = games - wins
    kills, deaths, assists = df["kills"].sum(), df["deaths"].sum(), df["assists"].sum()
    minutes = max(df["game_duration"].sum() / 60, 1)

    champ_counts = df["champion"].value_counts()
    top_champ = champ_counts.index[0]
    top_games = int(champ_counts.iloc[0])
    top_wins = int(df[df["champion"] == top_champ]["win"].sum())

    tile = stat_tile(summary_frame, "Win rate", f"{wins / games:.0%}", f"{wins}W  {losses}L", 0)
    win_loss_bar(tile, wins, losses)
    stat_tile(summary_frame, "KDA", f"{(kills + assists) / max(deaths, 1):.2f}",
              f"{kills / games:.1f} / {deaths / games:.1f} / {assists / games:.1f}", 1)
    stat_tile(summary_frame, "CS per minute", f"{df['minions'].sum() / minutes:.1f}",
              f"{df['minions'].mean():.0f} CS per game", 2)
    stat_tile(summary_frame, "Damage per game", compact(df["total_damage_dealt"].mean()),
              f"{df['total_damage_dealt'].sum() / minutes:,.0f} per minute", 3)
    stat_tile(summary_frame, "Most played", str(top_champ),
              f"{top_games} games · {top_wins / top_games:.0%} win rate", 4)

    for col in range(5):
        summary_frame.columnconfigure(col, weight=1, uniform="tiles")


# -------------------------------
# Match cards
# -------------------------------
def create_match_card(row):
    win = bool(row["win"])
    card = tk.Frame(results_frame, bg=SURFACE)
    card.pack(fill="x", pady=(0, 8))

    tk.Frame(card, bg=GOOD if win else BAD, width=4).pack(side="left", fill="y")

    body = tk.Frame(card, bg=SURFACE, padx=12, pady=10)
    body.pack(side="left", fill="both", expand=True)
    body.columnconfigure(1, weight=1)

    # Champion icon
    url = champion_icon_url(row.get("champion_id"))
    img = load_image_from_url(url, CHAMP_ICON_SIZE) if url else placeholder_image(CHAMP_ICON_SIZE)
    icon = tk.Label(body, image=img, bg=SURFACE)
    icon.image = img
    icon.grid(row=0, column=0, rowspan=3, padx=(0, 12))

    # Line 1: champion and result
    name_row = tk.Frame(body, bg=SURFACE)
    name_row.grid(row=0, column=1, sticky="w")
    tk.Label(name_row, text=str(row["champion"]), bg=SURFACE, fg=INK,
             font=(FONT, 11, "bold")).pack(side="left")
    tk.Label(name_row, text="●", bg=SURFACE, fg=GOOD if win else BAD,
             font=(FONT, 8)).pack(side="left", padx=(10, 3))
    tk.Label(name_row, text="Win" if win else "Loss", bg=SURFACE, fg=INK,
             font=(FONT, 9, "bold")).pack(side="left")

    # Lines 2 and 3: mode and role, then length and when it was played
    role = ROLE_NAMES.get(row.get("role"), "")
    queue = QUEUE_NAMES.get(row.get("queue_id"), "Game")
    when = " · ".join(p for p in (format_duration(row.get("game_duration")), time_ago(row.get("game_end"))) if p)
    tk.Label(body, text=" · ".join(p for p in (queue, role) if p), bg=SURFACE, fg=INK_2,
             font=(FONT, 9)).grid(row=1, column=1, sticky="w")
    tk.Label(body, text=when, bg=SURFACE, fg=INK_2, font=(FONT, 9)).grid(row=2, column=1, sticky="w")

    # K/D/A
    k, d, a = int(row["kills"]), int(row["deaths"]), int(row["assists"])
    kda = tk.Frame(body, bg=SURFACE)
    kda.grid(row=0, column=2, rowspan=3, padx=10)
    tk.Label(kda, text=f"{k} / {d} / {a}", bg=SURFACE, fg=INK, font=(FONT, 12, "bold")).pack()
    tk.Label(kda, text=f"{(k + a) / max(d, 1):.2f} KDA", bg=SURFACE, fg=INK_2, font=(FONT, 9)).pack()

    # CS
    minutes = max((row.get("game_duration") or 0) / 60, 1)
    cs = tk.Frame(body, bg=SURFACE, width=76)
    cs.grid(row=0, column=3, rowspan=3, padx=10)
    tk.Label(cs, text=f"{int(row['minions'])} CS", bg=SURFACE, fg=INK, font=(FONT, 11, "bold")).pack()
    tk.Label(cs, text=f"{row['minions'] / minutes:.1f} / min", bg=SURFACE, fg=INK_2, font=(FONT, 9)).pack()

    # Items: one slot per inventory position, empty slots shown as dark squares
    items = tk.Frame(body, bg=SURFACE)
    items.grid(row=0, column=4, rowspan=3, padx=(10, 0))
    icon_urls = dict(get_item_icons(row))
    for i in range(7):
        try:
            item_id = int(row[f"item{i}"])
        except (KeyError, ValueError, TypeError):
            item_id = 0
        url = icon_urls.get(item_id)
        img = load_image_from_url(url, ITEM_ICON_SIZE) if url else placeholder_image(ITEM_ICON_SIZE)
        lbl = tk.Label(items, image=img, bg=SURFACE, bd=0)
        lbl.image = img
        lbl.pack(side="left", padx=(0, 3) if i < 6 else 0)
        if url:
            ToolTip(lbl, get_item_name(item_id))


def show_empty_state(text):
    clear(results_frame)
    tk.Label(results_frame, text=text, bg=PAGE, fg=INK_2, font=(FONT, 10),
             justify="center").pack(pady=60)


# -------------------------------
# Fetch Player Stats and Build UI
# -------------------------------
def set_loading(loading, text=""):
    fetch_btn.config(state="disabled" if loading else "normal",
                     text="Loading…" if loading else "Search",
                     bg=RAISED if loading else ACCENT)
    status_label.config(text=text)


def fetch_data(event=None):
    name = name_entry.value()
    tag = tag_entry.value().lstrip("#")

    if not name or not tag:
        messagebox.showwarning("Missing info", "Enter both your Riot ID and tagline (the part after #).")
        return
    try:
        matches = int(match_entry.get())
        if not 1 <= matches <= 100:
            raise ValueError
    except ValueError:
        messagebox.showwarning("Games", "Enter a number of games from 1 to 100.")
        return

    if str(fetch_btn["state"]) == "disabled":
        return
    set_loading(True, f"Loading {matches} games for {name}#{tag}…")

    def fetch_thread():
        try:
            cache_key = f"{name}#{tag}_{matches}".lower()
            if cache_key in player_cache:
                df = player_cache[cache_key]
            else:
                puuid = get_puuid(gameName=name, tagLine=tag, api_key=api_key)
                if not puuid:
                    root.after(0, lambda: messagebox.showerror(
                        "Player not found", f"Couldn't find {name}#{tag}. Check the spelling and tagline."))
                    root.after(0, lambda: set_loading(False))
                    return
                df = get_player_stats(puuid, match_count=matches)
                player_cache[cache_key] = df

            if df.empty:
                root.after(0, lambda: messagebox.showinfo("No games", "No recent games found."))
                root.after(0, lambda: set_loading(False))
                return

            # Download every icon and item name now, off the main thread, so the window never freezes
            item_urls = [url for _, row in df.iterrows() for _, url in get_item_icons(row)]
            champ_urls = [u for u in map(champion_icon_url, df.get("champion_id", [])) if u]
            prefetch_images(item_urls, size=ITEM_ICON_SIZE)
            prefetch_images(champ_urls, size=CHAMP_ICON_SIZE)
            get_item_name(0)

            root.after(0, lambda: display_results(df, name, tag))
        except Exception as e:
            message = str(e)
            root.after(0, lambda: messagebox.showerror("Error", message))
            root.after(0, lambda: set_loading(False))

    threading.Thread(target=fetch_thread, daemon=True).start()


def display_results(df, name, tag):
    """Display the fetched results"""
    player_label.config(text=f"{name}#{tag}")
    games_label.config(text=f"Last {len(df)} games")
    build_summary(df)

    clear(results_frame)
    for _, row in df.iterrows():
        create_match_card(row)
    list_canvas.yview_moveto(0)

    show_chart_message("Drawing chart…")
    set_loading(False)

    def draw_charts():
        create_kd_graph(df, kd_tab)
        create_damage_graph(df, damage_tab)
        create_creep_graph(df, cs_tab)
        common_item_graph(df, item_tab)

    root.after(50, draw_charts)


# -------------------------------
# Widgets
# -------------------------------
class PlaceholderEntry(tk.Entry):
    """A flat text box that shows grey hint text while it is empty."""

    def __init__(self, master, placeholder, width):
        super().__init__(master, width=width, bg=RAISED, fg=INK, insertbackground=INK,
                         relief="flat", font=(FONT, 10), highlightthickness=1,
                         highlightbackground=BORDER, highlightcolor=ACCENT)
        self.placeholder = placeholder
        self.showing_placeholder = False
        self.bind("<FocusIn>", self._clear)
        self.bind("<FocusOut>", self._restore)
        self._restore()

    def _clear(self, _=None):
        if self.showing_placeholder:
            self.delete(0, "end")
            self.config(fg=INK)
            self.showing_placeholder = False

    def _restore(self, _=None):
        if not self.get():
            self.insert(0, self.placeholder)
            self.config(fg=INK_2)
            self.showing_placeholder = True

    def value(self):
        return "" if self.showing_placeholder else self.get().strip()


# -------------------------------
# UI Setup
# -------------------------------
root = tk.Tk()
root.title("Sabre Tracker")
root.geometry("1280x800")
root.minsize(1100, 640)
root.configure(bg=PAGE)

icon_path = find_asset("icon.png")
if icon_path:
    try:
        icon_image = tk.PhotoImage(file=icon_path)
        root.iconphoto(False, icon_image)
    except tk.TclError:
        icon_path = None

style = ttk.Style()
style.theme_use("clam")
style.configure("TFrame", background=SURFACE)
style.configure("TNotebook", background=SURFACE, borderwidth=0, tabmargins=(8, 8, 8, 0),
                bordercolor=SURFACE, lightcolor=SURFACE, darkcolor=SURFACE)
style.configure("TNotebook.Tab", background=SURFACE, foreground=INK_2, padding=(14, 6),
                borderwidth=0, font=(FONT, 10), lightcolor=SURFACE, darkcolor=SURFACE, bordercolor=SURFACE)
style.map("TNotebook.Tab",
          background=[("selected", RAISED), ("active", RAISED)],
          foreground=[("selected", INK), ("active", INK)],
          lightcolor=[("selected", RAISED)])
# Remove the dotted focus ring around the selected tab
style.layout("TNotebook.Tab", [("Notebook.tab", {"sticky": "nswe", "children": [
    ("Notebook.padding", {"side": "top", "sticky": "nswe", "children": [
        ("Notebook.label", {"side": "top", "sticky": ""})]})]})])
style.configure("Vertical.TScrollbar", background=RAISED, troughcolor=PAGE, bordercolor=PAGE,
                arrowcolor=INK_2, lightcolor=RAISED, darkcolor=RAISED, gripcount=0)
style.map("Vertical.TScrollbar", background=[("active", BORDER)])

# --- Header ---
header = tk.Frame(root, bg=PAGE, padx=20, pady=16)
header.pack(fill="x")

brand = tk.Frame(header, bg=PAGE)
brand.pack(side="left")
if icon_path:
    logo = ImageTk.PhotoImage(Image.open(icon_path).convert("RGBA").resize((32, 32), Image.Resampling.LANCZOS))
    tk.Label(brand, image=logo, bg=PAGE).pack(side="left", padx=(0, 10))
brand_text = tk.Frame(brand, bg=PAGE)
brand_text.pack(side="left")
tk.Label(brand_text, text="Sabre Tracker", bg=PAGE, fg=INK, font=(FONT, 15, "bold")).pack(anchor="w")
tk.Label(brand_text, text="League of Legends", bg=PAGE, fg=INK_2, font=(FONT, 9)).pack(anchor="w")

search = tk.Frame(header, bg=PAGE)
search.pack(side="right")

name_entry = PlaceholderEntry(search, "Riot ID", width=18)
name_entry.pack(side="left", ipady=6)
tk.Label(search, text="#", bg=PAGE, fg=INK_2, font=(FONT, 12)).pack(side="left", padx=4)
tag_entry = PlaceholderEntry(search, "Tag", width=7)
tag_entry.pack(side="left", ipady=6)

tk.Label(search, text="Games", bg=PAGE, fg=INK_2, font=(FONT, 9)).pack(side="left", padx=(14, 6))
match_entry = tk.Spinbox(search, from_=1, to=100, width=4, bg=RAISED, fg=INK, insertbackground=INK,
                         buttonbackground=RAISED, relief="flat", font=(FONT, 10), highlightthickness=1,
                         highlightbackground=BORDER, highlightcolor=ACCENT, justify="center")
match_entry.delete(0, "end")
match_entry.insert(0, "10")
match_entry.pack(side="left", ipady=5)

fetch_btn = tk.Button(search, text="Search", command=fetch_data, bg=ACCENT, fg="#ffffff",
                      activebackground=ACCENT_HOVER, activeforeground="#ffffff",
                      disabledforeground=INK_2, relief="flat", bd=0, padx=18, pady=6,
                      font=(FONT, 10, "bold"), cursor="hand2")
fetch_btn.pack(side="left", padx=(12, 0))
fetch_btn.bind("<Enter>", lambda e: str(fetch_btn["state"]) == "normal" and fetch_btn.config(bg=ACCENT_HOVER))
fetch_btn.bind("<Leave>", lambda e: str(fetch_btn["state"]) == "normal" and fetch_btn.config(bg=ACCENT))

for entry in (name_entry, tag_entry, match_entry):
    entry.bind("<Return>", fetch_data)

tk.Frame(root, bg=BORDER, height=1).pack(fill="x")

# --- Player line and summary tiles ---
main = tk.Frame(root, bg=PAGE, padx=20, pady=16)
main.pack(fill="both", expand=True)

title_row = tk.Frame(main, bg=PAGE)
title_row.pack(fill="x")
player_label = tk.Label(title_row, text="Search for a player", bg=PAGE, fg=INK, font=(FONT, 14, "bold"))
player_label.pack(side="left")
games_label = tk.Label(title_row, text="", bg=PAGE, fg=INK_2, font=(FONT, 10))
games_label.pack(side="left", padx=10, pady=(4, 0))
status_label = tk.Label(title_row, text="", bg=PAGE, fg=INK_2, font=(FONT, 9))
status_label.pack(side="right")

summary_frame = tk.Frame(main, bg=PAGE)
summary_frame.pack(fill="x", pady=(12, 16))

# --- Match list (left) and charts (right) ---
content = tk.Frame(main, bg=PAGE)
content.pack(fill="both", expand=True)
content.columnconfigure(0, weight=5)
content.columnconfigure(1, weight=3, minsize=420)
content.rowconfigure(0, weight=1)

list_column = tk.Frame(content, bg=PAGE)
list_column.grid(row=0, column=0, sticky="nsew", padx=(0, 16))

list_canvas = tk.Canvas(list_column, bg=PAGE, highlightthickness=0)
scrollbar = ttk.Scrollbar(list_column, orient="vertical", command=list_canvas.yview)
results_frame = tk.Frame(list_canvas, bg=PAGE)
results_window = list_canvas.create_window((0, 0), window=results_frame, anchor="nw")

results_frame.bind("<Configure>", lambda e: list_canvas.configure(scrollregion=list_canvas.bbox("all")))
list_canvas.bind("<Configure>", lambda e: list_canvas.itemconfigure(results_window, width=e.width))
list_canvas.configure(yscrollcommand=scrollbar.set)
list_canvas.pack(side="left", fill="both", expand=True)
scrollbar.pack(side="right", fill="y", padx=(8, 0))


def _on_mousewheel(event):
    list_canvas.yview_scroll(int(-event.delta / 120), "units")


# Scroll the match list with the mouse wheel while the pointer is over it
list_column.bind("<Enter>", lambda e: list_canvas.bind_all("<MouseWheel>", _on_mousewheel))
list_column.bind("<Leave>", lambda e: list_canvas.unbind_all("<MouseWheel>"))

chart_panel = tk.Frame(content, bg=SURFACE)
chart_panel.grid(row=0, column=1, sticky="nsew")

notebook = ttk.Notebook(chart_panel)
notebook.pack(fill="both", expand=True)

kd_tab = ttk.Frame(notebook)
damage_tab = ttk.Frame(notebook)
cs_tab = ttk.Frame(notebook)
item_tab = ttk.Frame(notebook)
chart_tabs = (kd_tab, damage_tab, cs_tab, item_tab)

notebook.add(kd_tab, text="K/D")
notebook.add(damage_tab, text="Damage")
notebook.add(cs_tab, text="CS")
notebook.add(item_tab, text="Items")

show_empty_state("Enter a Riot ID and tagline above, then press Search\n"
                 "to see recent games, trends and the items you build most.")
show_chart_message("Charts appear here after a search")

# Preload data when app starts
preload_data()

root.mainloop()
