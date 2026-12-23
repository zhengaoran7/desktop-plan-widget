"""桌面计划表 —— 固定在桌面一块固定区域的待办清单挂件。

零第三方依赖，仅使用 Python 标准库 (tkinter)。
启动：pythonw plan_widget.py（或双击 启动计划表.bat）
"""
from __future__ import annotations

import os
from datetime import date, datetime, timedelta
from pathlib import Path

import tkinter as tk
from tkinter import font as tkfont
from tkinter import messagebox

import i18n
from todo_store import (
    DEFAULT_SECTION,
    MAX_HEIGHT,
    MAX_OPACITY,
    MAX_WIDTH,
    MIN_HEIGHT,
    MIN_OPACITY,
    MIN_WIDTH,
    SECTION_KEYS,
    TIME_SLOT_KEYS,
    TodoStore,
    countdown_display,
    days_until,
    parse_iso_date,
)

# ------------------------------------------------------------------ 外观配色（夜航霓虹主题）
BG = "#0F1117"            # 窗口底色
PANEL = "#141824"         # 设置面板背景
CARD = "#171C28"          # 任务行悬停 / 浮起底色
FIELD = "#1B1F2B"         # 输入框 / 未选中控件背景
FIELD_HOVER = "#232938"   # 控件悬停底色
BORDER = "#262B38"        # 窗口描边 / 控件描边
TRACK = "#1A1F2C"         # 进度条 / 滑块轨道
TEXT = "#E8ECF5"          # 主文字
DIM = "#8B93A7"           # 次要文字
SUBTLE = "#5E6679"        # 弱化文字（占位符、删除按钮）
ACCENT = "#6EA8FE"        # 品牌强调色 / 今日蓝
ACCENT_SOFT = "#4E7FCC"   # 输入框聚焦描边兜底
DANGER = "#FF6B81"        # 危险操作（删除、退出）
SECTION_COLORS = {        # 分区的强调色
    "today": "#6EA8FE",
    "plan": "#B197FC",
    "memo": "#FFD43B",
    "ddl": "#FF7A6B",
    "countdown": "#5EEAD4",
}
SECTION_GLYPHS = {"today": "☀", "plan": "⚑", "memo": "✎", "ddl": "⌛", "countdown": "◷"}

# 重要程度：1~5 星对应的主题色 / 行底色混合比例
PRIORITY_COLORS = {
    1: "#9AA8C2",   # 灰蓝 · 一般
    2: "#4DA3FF",   # 蓝 · 较重要
    3: "#4ECB8D",   # 绿 · 重要
    4: "#FFB454",   # 橙 · 很重要
    5: "#FF5D7A",   # 玫红 · 最重要
}
# 色块叠加比例：一星也要明显可见，星级越高越浓（同时保持浅色文字的高对比）
PRIORITY_TINTS = {1: 0.16, 2: 0.15, 3: 0.17, 4: 0.20, 5: 0.24}
PRIORITY_MAX = 5

# 今日待办「按时间」布局：上午 / 下午 / 晚上 三个板块
BLOCK_BG = "#12151F"       # 时段板块底色
TIME_SLOT_COLORS = {
    "morning": "#FFD43B",     # 上午 · 暖黄
    "afternoon": "#FFB454",   # 下午 · 橙
    "evening": "#B197FC",     # 晚上 · 紫
}
TIME_SLOT_GLYPHS = {"morning": "☀", "afternoon": "◐", "evening": "☾"}
# 中文输入法下，某些标点（例如 - 会被 Windows 映射成 Insert 键并带 char='-'）
# 会命中 Tk Text 自带的编辑按键绑定（如 Insert 切换 overstrike）而被吞掉。
# 这些特殊按键只要带可打印字符，就由我们自己把字符插入到光标处。
TEXT_SPECIAL_KEYSYMS = (
    "Insert", "Delete", "Home", "End", "Prior", "Next", "Help", "Print",
    "Execute", "Select", "Undo", "Redo", "Pause", "Cancel", "Clear",
)
TIME_SLOT_RANGES = {
    "morning": "05:00–12:00",
    "afternoon": "12:00–18:00",
    "evening": "18:00–05:00",
}
# 板块边框：2px 时段主题色，适当混入底色降低饱和度，醒目但不刺眼
TIME_SLOT_BORDER_ALPHA = 0.62


def _slot_border_color(slot: str) -> str:
    color = TIME_SLOT_COLORS.get(slot, ACCENT)
    return _blend(BLOCK_BG, color, TIME_SLOT_BORDER_ALPHA)


def _clamp_priority(value) -> int:
    try:
        n = int(value)
    except (TypeError, ValueError):
        return 1
    return max(1, min(PRIORITY_MAX, n))


def _hex_to_rgb(color: str) -> tuple[int, int, int]:
    color = color.lstrip("#")
    if len(color) == 3:
        color = "".join(ch * 2 for ch in color)
    return int(color[0:2], 16), int(color[2:4], 16), int(color[4:6], 16)


def _blend(c1: str, c2: str, t: float) -> str:
    """在两个 #RRGGBB 颜色之间线性插值（t=0 为 c1，t=1 为 c2）。"""
    t = max(0.0, min(1.0, float(t)))
    r1, g1, b1 = _hex_to_rgb(c1)
    r2, g2, b2 = _hex_to_rgb(c2)
    r = int(round(r1 + (r2 - r1) * t))
    g = int(round(g1 + (g2 - g1) * t))
    b = int(round(b1 + (b2 - b1) * t))
    return f"#{r:02x}{g:02x}{b:02x}"


def _rounded_rect(canvas: tk.Canvas, x0, y0, x1, y1, r, fill, outline="", width=1, tags=()):
    """在 Canvas 上绘制圆角矩形（用平滑多边形近似，无第三方依赖）。"""
    r = max(0.0, min(float(r), (x1 - x0) / 2.0, (y1 - y0) / 2.0))
    pts = [
        x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r,
        x1, y1 - r, x1, y1, x1 - r, y1, x0 + r, y1,
        x0, y1, x0, y1 - r, x0, y0 + r, x0, y0,
    ]
    return canvas.create_polygon(
        pts, smooth=True, splinesteps=12, fill=fill, outline=outline, width=width, tags=tags,
    )

# 窗口很窄时 Tab 使用的短名称、星期、置顶按钮、空状态提示等文案
# 统一由 i18n 模块按当前语言提供（见 i18n.py）。

_USER32 = None
_USER32_READY = False
HWND_BOTTOM = 1
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010
GA_ROOT = 2
# 这些窗口类出现在前台时，说明当前看的是桌面（Win+D / 点击桌面空白处）
DESKTOP_CLASSES = {"Progman", "WorkerW", "SysListView32"}
DESKTOP_LAYER_POLL_MS = 250


def _enable_dpi_awareness() -> None:
    """避免高分屏下窗口模糊。必须在创建窗口前调用。"""
    if os.name != "nt":
        return
    try:
        import ctypes

        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def _user32():
    """懒加载并配置 ctypes 的 Win32 API。非 Windows 返回 None。"""
    global _USER32, _USER32_READY
    if _USER32_READY:
        return _USER32
    _USER32_READY = True
    if os.name != "nt":
        return None
    try:
        import ctypes
        from ctypes import wintypes

        u = ctypes.windll.user32
        HWND = wintypes.HWND
        UINT = wintypes.UINT
        u.GetAncestor.argtypes = [HWND, UINT]
        u.GetAncestor.restype = HWND
        u.SetWindowPos.argtypes = [
            HWND, HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, UINT,
        ]
        u.SetWindowPos.restype = wintypes.BOOL
        u.GetForegroundWindow.argtypes = []
        u.GetForegroundWindow.restype = HWND
        u.GetWindowThreadProcessId.argtypes = [HWND, ctypes.POINTER(wintypes.DWORD)]
        u.GetWindowThreadProcessId.restype = wintypes.DWORD
        u.GetClassNameW.argtypes = [HWND, wintypes.LPWSTR, ctypes.c_int]
        u.GetClassNameW.restype = ctypes.c_int
        _USER32 = u
    except Exception:
        _USER32 = None
    return _USER32


class RoundedBlock(tk.Canvas):
    """圆角时段板块容器：Canvas 画圆角底色与彩色边框，内部 Frame 承载标题和任务。"""

    def __init__(self, parent, parent_bg: str, fill: str, border: str, radius: int = 14,
                 inset: int = 6, border_width: int = 2):
        super().__init__(parent, bg=parent_bg, highlightthickness=0, bd=0, height=10)
        self._radius = radius
        self._inset = inset
        self._fill = fill
        self._border = border
        self._border_width = border_width
        self.content = tk.Frame(self, bg=fill)
        self._win = self.create_window(inset, inset, window=self.content, anchor="nw")
        self.bind("<Configure>", self._on_canvas_configure)
        self.content.bind("<Configure>", self._on_content_configure)

    def set_border(self, color: str, width: int | None = None) -> None:
        self._border = color
        if width is not None:
            self._border_width = width
        self._redraw()

    def _on_canvas_configure(self, event) -> None:
        try:
            self.itemconfigure(self._win, width=max(10, event.width - 2 * self._inset))
        except tk.TclError:
            return
        self._redraw()

    def _on_content_configure(self, _event=None) -> None:
        try:
            h = self.content.winfo_reqheight()
            self.configure(height=max(10, h + 2 * self._inset))
        except tk.TclError:
            return
        self._redraw()

    def _redraw(self) -> None:
        try:
            self.delete("bg")
            w = self.winfo_width()
            h = self.winfo_height()
        except tk.TclError:
            return
        if w <= 6 or h <= 6:
            return
        bw = self._border_width
        _rounded_rect(
            self, bw / 2 + 0.5, bw / 2 + 0.5, w - bw / 2 - 0.5, h - bw / 2 - 0.5,
            self._radius, fill=self._fill, outline=self._border, width=bw, tags=("bg",),
        )
        self.tag_lower("bg")


class RoundedRow(tk.Canvas):
    """圆角任务方块容器：Canvas 负责画圆角底色，内部 Frame 承载任务内容。"""

    def __init__(self, parent, parent_bg: str, fill: str, radius: int = 12, inset: int = 4):
        super().__init__(parent, bg=parent_bg, highlightthickness=0, bd=0, height=10)
        self._radius = radius
        self._inset = inset
        self._fill = fill
        self.content = tk.Frame(self, bg=fill)
        self._win = self.create_window(inset, inset, window=self.content, anchor="nw")
        self.bind("<Configure>", self._on_canvas_configure)
        self.content.bind("<Configure>", self._on_content_configure)

    def set_fill(self, color: str) -> None:
        self._fill = color
        try:
            self.content.configure(bg=color)
        except tk.TclError:
            pass
        self._redraw_bg()

    def _on_canvas_configure(self, event) -> None:
        try:
            self.itemconfigure(self._win, width=max(10, event.width - 2 * self._inset))
        except tk.TclError:
            return
        self._redraw_bg()

    def _on_content_configure(self, _event=None) -> None:
        try:
            h = self.content.winfo_reqheight()
            self.configure(height=max(10, h + 2 * self._inset))
        except tk.TclError:
            return
        self._redraw_bg()

    def _redraw_bg(self) -> None:
        try:
            self.delete("bg")
            w = self.winfo_width()
            h = self.winfo_height()
        except tk.TclError:
            return
        if w <= 2 or h <= 2:
            return
        _rounded_rect(self, 0, 1, w, h - 1, self._radius, fill=self._fill, tags=("bg",))
        self.tag_lower("bg")


class StarRating(tk.Canvas):
    """可点击的五角星重要程度选择器（1~5 星）。"""

    def __init__(self, parent, value: int, colors: dict, font, on_change=None,
                 bg: str = BG, dim_color: str = "#3A4254", interactive: bool = True):
        self._colors = colors
        self._font = font
        self._value = _clamp_priority(value)
        self._hover = 0
        self._on_change = on_change
        self._interactive = interactive
        self._dim_color = dim_color
        self._step = max(8, font.measure("★")) + 2
        self._pad = 1
        width = self._step * PRIORITY_MAX + self._pad * 2
        height = font.metrics("linespace") + 2
        super().__init__(parent, bg=bg, width=width, height=height,
                         highlightthickness=0, bd=0, takefocus=0,
                         cursor="hand2" if interactive else "")
        self.bind("<Configure>", lambda e: self._redraw())
        if interactive:
            self.bind("<Button-1>", self._on_click)
            self.bind("<Motion>", self._on_motion)
            self.bind("<Leave>", self._on_leave)

    def set_value(self, value: int) -> None:
        self._value = _clamp_priority(value)
        self._redraw()

    def _clamp(self, n: int) -> int:
        return max(1, min(PRIORITY_MAX, n))

    def _index_at(self, x: float) -> int:
        return max(1, min(PRIORITY_MAX, int((x - self._pad) / self._step) + 1))

    def _on_click(self, event) -> None:
        n = self._index_at(event.x)
        if self._on_change is not None:
            self._on_change(n)

    def _on_motion(self, event) -> None:
        idx = self._index_at(event.x)
        if idx != self._hover:
            self._hover = idx
            self._redraw()

    def _on_leave(self, _event=None) -> None:
        if self._hover:
            self._hover = 0
            self._redraw()

    def _redraw(self) -> None:
        try:
            self.delete("all")
            h = max(self.winfo_height(), 12)
        except tk.TclError:
            return
        shown = self._hover or self._value
        shown = self._clamp(shown)
        filled_color = self._colors.get(shown, "#FFB454")
        for i in range(1, PRIORITY_MAX + 1):
            filled = i <= shown
            cx = self._pad + (i - 0.5) * self._step
            self.create_text(
                cx, h / 2,
                text="★" if filled else "☆",
                fill=filled_color if filled else self._dim_color,
                font=self._font,
            )


class OpacitySlider(tk.Canvas):
    """自绘透明度滑块：圆角轨道 + 渐变填充 + 带光晕的滑块。"""

    def __init__(self, parent, value: float, on_change, on_release,
                 bg: str = PANEL, height: int = 30, accent: str = ACCENT):
        super().__init__(parent, bg=bg, highlightthickness=0, bd=0, height=height,
                         cursor="hand2", takefocus=0)
        self._value = min(MAX_OPACITY, max(MIN_OPACITY, float(value)))
        self._on_change = on_change
        self._on_release = on_release
        self._bg = bg
        self._accent = accent
        self.bind("<Configure>", lambda e: self._redraw())
        self.bind("<Button-1>", self._handle_press)
        self.bind("<B1-Motion>", self._handle_drag)
        self.bind("<ButtonRelease-1>", lambda e: self._on_release())

    def set_value(self, value: float) -> None:
        self._value = min(MAX_OPACITY, max(MIN_OPACITY, float(value)))
        self._redraw()

    def _fraction(self) -> float:
        span = MAX_OPACITY - MIN_OPACITY
        return 0.0 if span <= 0 else (self._value - MIN_OPACITY) / span

    def _geometry(self):
        w = max(self.winfo_width(), 40)
        pad = 12
        y = max(self.winfo_height(), 20) / 2
        return pad, w - pad, y

    def _redraw(self) -> None:
        try:
            self.delete("all")
        except tk.TclError:
            return
        x0, x1, y = self._geometry()
        th = 6.0
        r = th / 2
        # 轨道
        _rounded_rect(self, x0 - r, y - r, x1 + r, y + r, r, fill=TRACK, outline="")
        kx = x0 + (x1 - x0) * self._fraction()
        if kx > x0 + 1:
            # 已选部分：渐变（暗→亮）
            start_col = _blend(self._bg, self._accent, 0.45)
            n = max(1, int((kx - x0) / 2))
            for i in range(n):
                col = _blend(start_col, self._accent, i / max(1, n - 1))
                xa = x0 + (kx - x0) * i / n
                xb = x0 + (kx - x0) * (i + 1) / n + 0.6
                self.create_rectangle(xa, y - r, xb, y + r, fill=col, outline="")
            self.create_oval(x0 - r, y - r, x0 + r, y + r, fill=start_col, outline="")
            self.create_oval(kx - r, y - r, kx + r, y + r, fill=self._accent, outline="")
        # 滑块光晕 + 滑块
        self.create_oval(kx - 11, y - 11, kx + 11, y + 11,
                         fill=_blend(self._bg, self._accent, 0.24), outline="")
        self.create_oval(kx - 7, y - 7, kx + 7, y + 7,
                         fill=TEXT, outline=self._accent, width=2)

    def _set_from_x(self, x: float) -> None:
        x0, x1, _ = self._geometry()
        frac = (x - x0) / max(1.0, (x1 - x0))
        frac = min(1.0, max(0.0, frac))
        value = round(MIN_OPACITY + frac * (MAX_OPACITY - MIN_OPACITY), 2)
        if abs(value - self._value) >= 0.005:
            self._value = value
            self._redraw()
            self._on_change(value)

    def _handle_press(self, event) -> None:
        self._set_from_x(event.x)

    def _handle_drag(self, event) -> None:
        self._set_from_x(event.x)


class PillButton(tk.Canvas):
    """圆角胶囊小按钮（自绘，支持悬停底色与激活态）。"""

    def __init__(self, parent, text: str, command, font, bg: str = BG, width: int = 42,
                 height: int = 26, fg: str = DIM, hover_fg: str = TEXT,
                 hover_bg: str = FIELD, accent: str = ACCENT):
        super().__init__(parent, bg=bg, highlightthickness=0, bd=0, width=width,
                         height=height, cursor="hand2", takefocus=0)
        self._text = text
        self._command = command
        self._font = font
        self._bg = bg
        self._fg = fg
        self._hover_fg = hover_fg
        self._hover_bg = hover_bg
        self._accent = accent
        self._active = False
        self._hover = False
        self.bind("<Configure>", lambda e: self._redraw())
        self.bind("<Button-1>", lambda e: self._command())
        self.bind("<Enter>", lambda e: self._set_hover(True))
        self.bind("<Leave>", lambda e: self._set_hover(False))

    def cget(self, key):
        if key == "text":
            return self._text
        return super().cget(key)

    def set_state(self, text: str | None = None, active: bool | None = None,
                  active_color: str | None = None) -> None:
        if text is not None:
            self._text = text
        if active is not None:
            self._active = active
        if active_color is not None:
            self._accent = active_color
        self._redraw()

    def _set_hover(self, hover: bool) -> None:
        self._hover = hover
        self._redraw()

    def _redraw(self) -> None:
        try:
            self.delete("all")
            w = max(self.winfo_width(), 10)
            h = max(self.winfo_height(), 10)
        except tk.TclError:
            return
        if self._active:
            fill = _blend(self._bg, self._accent, 0.20)
            outline = _blend(self._bg, self._accent, 0.34)
            fg = self._accent
        elif self._hover:
            fill = self._hover_bg
            outline = BORDER
            fg = self._hover_fg
        else:
            fill = ""
            outline = ""
            fg = self._fg
        if fill:
            _rounded_rect(self, 1, 1, w - 1, h - 1, (h - 2) / 2, fill=fill, outline=outline, width=1)
        self.create_text(w / 2, h / 2, text=self._text, fill=fg, font=self._font)


class SectionTab(tk.Canvas):
    """分区 Tab：选中态为分区色浅底 + 分区色文字 + 底部指示条，带未完成数徽标。"""

    def __init__(self, parent, label: str, accent: str, font, on_click,
                 bg: str = BG, height: int = 34):
        super().__init__(parent, bg=bg, highlightthickness=0, bd=0, width=30,
                         height=height, cursor="hand2", takefocus=0)
        self._label = label
        self._display_label = label
        self._text = label
        self._accent = accent
        self._font = font
        self._on_click = on_click
        self._bg = bg
        self._selected = False
        self._hover = False
        self._count = 0
        self._show_count = False
        self.bind("<Configure>", lambda e: self._redraw())
        self.bind("<Button-1>", lambda e: self._on_click())
        self.bind("<Enter>", lambda e: self.set_hover(True))
        self.bind("<Leave>", lambda e: self.set_hover(False))

    def cget(self, key):
        if key == "text":
            return self._text
        return super().cget(key)

    def set_state(self, selected: bool, count: int, show_count: bool,
                  display_text: str, display_label: str | None = None) -> None:
        self._selected = selected
        self._count = count
        self._show_count = show_count and count > 0
        self._text = display_text
        self._display_label = display_label or self._label
        self._redraw()

    def set_hover(self, hover: bool) -> None:
        self._hover = hover
        self._redraw()

    def _redraw(self) -> None:
        try:
            self.delete("all")
            w = max(self.winfo_width(), 30)
            h = max(self.winfo_height(), 20)
        except tk.TclError:
            return
        accent = self._accent
        if self._selected:
            fill = _blend(self._bg, accent, 0.18)
            outline = _blend(self._bg, accent, 0.32)
        elif self._hover:
            fill = FIELD_HOVER
            outline = BORDER
        else:
            fill = FIELD
            outline = ""
        _rounded_rect(self, 1, 1, w - 1, h - 2, 9, fill=fill, outline=outline, width=1)
        text_y = h / 2 - 2
        label_text = self._display_label
        if self._selected:
            bar_w = min(w - 18, max(18, self._font.measure(label_text) + 4))
            _rounded_rect(self, w / 2 - bar_w / 2, h - 5, w / 2 + bar_w / 2, h - 2,
                          1.5, fill=accent)

        label_w = self._font.measure(label_text)
        count = self._count if self._show_count else 0
        badge_text = str(count)
        badge_w = self._font.measure(badge_text) + 12 if count else 0
        gap = 5 if count else 0
        total = label_w + gap + badge_w
        start = (w - total) / 2
        text_fg = accent if self._selected else (TEXT if self._hover else DIM)
        self.create_text(start + label_w / 2, text_y, text=label_text,
                         fill=text_fg, font=self._font)
        if count:
            bx0 = start + label_w + gap
            bh = 16
            _rounded_rect(self, bx0, text_y - bh / 2, bx0 + badge_w, text_y + bh / 2,
                          bh / 2, fill=accent if self._selected else _blend(self._bg, accent, 0.22))
            self.create_text(bx0 + badge_w / 2, text_y, text=badge_text,
                             fill="#0F1117" if self._selected else accent, font=self._font)


class OptionChip(tk.Canvas):
    """设置面板中的选项胶囊按钮。"""

    def __init__(self, parent, text: str, selected: bool, accent: str, font, command,
                 bg: str = PANEL, height: int = 28):
        width = font.measure(text) + 26
        super().__init__(parent, bg=bg, highlightthickness=0, bd=0, width=width,
                         height=height, cursor="hand2", takefocus=0)
        self._text = text
        self._selected = selected
        self._accent = accent
        self._font = font
        self._command = command
        self._bg = bg
        self._hover = False
        self.bind("<Configure>", lambda e: self._redraw())
        self.bind("<Button-1>", lambda e: self._command())
        self.bind("<Enter>", lambda e: self._set_hover(True))
        self.bind("<Leave>", lambda e: self._set_hover(False))

    def set_selected(self, selected: bool) -> None:
        self._selected = bool(selected)
        self._redraw()

    def set_text(self, text: str) -> None:
        self._text = text
        try:
            self.configure(width=self._font.measure(text) + 26)
        except tk.TclError:
            pass
        self._redraw()

    def _set_hover(self, hover: bool) -> None:
        self._hover = hover
        self._redraw()

    def _redraw(self) -> None:
        try:
            self.delete("all")
            w = max(self.winfo_width(), 10)
            h = max(self.winfo_height(), 10)
        except tk.TclError:
            return
        if self._selected:
            fill = _blend(self._bg, self._accent, 0.22)
            outline = _blend(self._bg, self._accent, 0.55)
            fg = self._accent
        elif self._hover:
            fill = FIELD_HOVER
            outline = BORDER
            fg = TEXT
        else:
            fill = FIELD
            outline = ""
            fg = DIM
        _rounded_rect(self, 1, 1, w - 1, h - 1, (h - 2) / 2, fill=fill, outline=outline, width=1)
        self.create_text(w / 2, h / 2, text=self._text, fill=fg, font=self._font)


class ToggleSwitch(tk.Canvas):
    """自绘开关（替代系统 Checkbutton）。"""

    def __init__(self, parent, variable: tk.BooleanVar, command, accent: str = ACCENT,
                 bg: str = PANEL, width: int = 38, height: int = 20):
        super().__init__(parent, bg=bg, highlightthickness=0, bd=0, width=width,
                         height=height, cursor="hand2", takefocus=0)
        self._var = variable
        self._command = command
        self._accent = accent
        self._bg = bg
        self._trace = variable.trace_add("write", lambda *a: self._redraw())
        self.bind("<Configure>", lambda e: self._redraw())
        self.bind("<Button-1>", self._toggle)

    def _toggle(self, _event=None) -> None:
        self._var.set(not bool(self._var.get()))
        self._command()

    def _redraw(self) -> None:
        try:
            self.delete("all")
            w = max(self.winfo_width(), 20)
            h = max(self.winfo_height(), 14)
        except tk.TclError:
            return
        on = bool(self._var.get())
        track = self._accent if on else "#2A3040"
        _rounded_rect(self, 1, 1, w - 1, h - 1, (h - 2) / 2, fill=track)
        r = (h - 6) / 2
        kx = (w - 3 - r) if on else (3 + r)
        self.create_oval(kx - r, h / 2 - r, kx + r, h / 2 + r,
                         fill=TEXT if on else "#8B93A7", outline="")

    def destroy(self) -> None:
        try:
            self._var.trace_remove("write", self._trace)
        except Exception:
            pass
        super().destroy()


class PlanApp(tk.Tk):
    """桌面计划表挂件主窗口。"""

    def __init__(self, data_path: str | Path | None = None, show: bool = True):
        _enable_dpi_awareness()
        super().__init__()

        self.data_path = (
            Path(data_path)
            if data_path is not None
            else Path(__file__).resolve().parent / "plan_data.json"
        )
        self.store = TodoStore(self.data_path)

        self._editing_id: str | None = None
        self._edit_entry: tk.Entry | None = None
        self._drag: tuple[int, int] | None = None
        self._resize: tuple[int, int, int, int] | None = None
        self._settings_frame: tk.Frame | None = None
        self._settings_open = False
        self._hwnd_cache = None
        self._bottom_job: str | None = None
        self._bottom_kick_job: str | None = None
        self._layer_mode: str | None = None  # 桌面层当前采用的层级: front / back
        self._save_job: str | None = None
        self._tick_job: str | None = None
        self._inner_job: str | None = None
        self._scroll_job: str | None = None
        self._focus_job: str | None = None
        self._edit_job: str | None = None
        self._wrap_labels: list[tk.Label] = []
        self._note_labels: list[tuple] = []  # (label, 原始备注, 额外宽度偏移)
        self._wrap_width = max(120, self.store.settings["width"] - 80)
        self._placeholder_on = True
        self._narrow = False
        self._new_priority = 1
        self._time_blocks: dict[str, dict] = {}
        self._drag_task: tuple | None = None
        self._wrap_extra = 0
        self._rail_canvas: tk.Canvas | None = None
        self._aux_panel: tk.Frame | None = None
        self._aux_open = False
        self._aux_ctx: dict = {}
        self._aux_date_var: tk.StringVar | None = None
        self._aux_name_var: tk.StringVar | None = None
        self._aux_date_entry: tk.Entry | None = None
        self._aux_name_entry: tk.Entry | None = None
        self._aux_note_text: tk.Text | None = None
        self._aux_error_lbl: tk.Label | None = None
        self._aux_mode = "down"
        self._click_task_id: str | None = None
        self._aux_mode_chips: dict[str, OptionChip] = {}
        self._tabs_layout_mode = "full_count"
        self._opacity_lbl: tk.Label | None = None
        self._opacity_slider: OpacitySlider | None = None
        self._lock_var: tk.BooleanVar | None = None
        self._show_done_var: tk.BooleanVar | None = None

        self.withdraw()
        self._setup_window()
        self._build_fonts()
        self._build_ui()
        self._bind_events()
        self._apply_window_settings()
        self.refresh()
        self._tick_job = self.after(60000, self._tick)

        if show:
            self.deiconify()
            self.update_idletasks()
            self._apply_pin(self.store.settings["pin"], save=False)
        else:
            try:
                self.attributes("-topmost", self.store.settings["pin"] == "top")
            except tk.TclError:
                pass

    # ------------------------------------------------------------ 窗口初始化
    def _setup_window(self) -> None:
        self.overrideredirect(True)
        try:
            self.attributes("-toolwindow", True)
        except tk.TclError:
            pass
        self.configure(bg=BG, highlightthickness=1, highlightbackground=BORDER, highlightcolor=BORDER)

    def _build_fonts(self) -> None:
        family = "Microsoft YaHei UI"
        self.ft_title = tkfont.Font(family=family, size=15, weight="bold")
        self.ft_date = tkfont.Font(family=family, size=9)
        self.ft_task = tkfont.Font(family=family, size=10)
        self.ft_task_done = tkfont.Font(family=family, size=10, overstrike=True)
        self.ft_small = tkfont.Font(family=family, size=9)
        self.ft_btn = tkfont.Font(family=family, size=9)
        self.ft_check = tkfont.Font(family="Segoe UI", size=9, weight="bold")
        self.ft_grip = tkfont.Font(family="Segoe UI", size=7)
        self.ft_glyph = tkfont.Font(family="Segoe UI Symbol", size=15)
        self.ft_slot_icon = tkfont.Font(family="Segoe UI Symbol", size=15)
        self.ft_slot_title = tkfont.Font(family=family, size=10, weight="bold")
        self.ft_star = tkfont.Font(family="Segoe UI Symbol", size=10)
        self.ft_star_small = tkfont.Font(family="Segoe UI Symbol", size=9)
        self.ft_tiny = tkfont.Font(family=family, size=8)
        self.ft_count_num = tkfont.Font(family="Segoe UI", size=22, weight="bold")
        self.ft_count_today = tkfont.Font(family=family, size=13, weight="bold")
        self.ft_count_unit = tkfont.Font(family=family, size=8)

    def _screen_bounds(self) -> tuple[int, int, int, int]:
        """虚拟桌面范围 (left, top, width, height)；多显示器时覆盖全部显示器。"""
        if os.name == "nt":
            try:
                import ctypes

                u = ctypes.windll.user32
                left = int(u.GetSystemMetrics(76))    # SM_XVIRTUALSCREEN
                top = int(u.GetSystemMetrics(77))     # SM_YVIRTUALSCREEN
                width = int(u.GetSystemMetrics(78))   # SM_CXVIRTUALSCREEN
                height = int(u.GetSystemMetrics(79))  # SM_CYVIRTUALSCREEN
                if width > 0 and height > 0:
                    return left, top, width, height
            except Exception:
                pass
        return 0, 0, self.winfo_screenwidth(), self.winfo_screenheight()

    def _default_pos(self, w: int, h: int) -> tuple[int, int]:
        left, top, sw, sh = self._screen_bounds()
        x = left + sw - w - 28
        y = top + 36
        x = min(max(x, left), max(left, left + sw - w))
        y = min(max(y, top), max(top, top + sh - h))
        return x, y

    def _apply_window_settings(self) -> None:
        s = self.store.settings
        w = int(s["width"])
        h = int(s["height"])
        left, top, sw, sh = self._screen_bounds()
        x, y = s["x"], s["y"]
        if x is None or y is None:
            x, y = self._default_pos(w, h)
        else:
            # 保证窗口至少有一部分位于虚拟桌面内，避免拖出屏幕后找不回来；
            # 使用虚拟桌面范围，所以放在第二块显示器上的位置也会保留。
            x = max(left + 80 - w, min(x, left + sw - 80))
            y = max(top, min(y, top + sh - 48))
        s["x"], s["y"] = x, y
        self.geometry(f"{w}x{h}+{x}+{y}")
        try:
            self.attributes("-alpha", float(s["opacity"]))
        except tk.TclError:
            pass

    # ------------------------------------------------------------ 语言
    def _lang(self) -> str:
        return i18n.normalize_language(self.store.settings.get("language"))

    def _t(self, key: str, **kwargs) -> str:
        return i18n.tr(self._lang(), key, **kwargs)

    def _plural_t(self, key: str, n: int, **kwargs) -> str:
        """英文单复数：n == 1 时使用 `key_one` 文案。"""
        if self._lang() == "en" and n == 1:
            key += "_one"
        return self._t(key, n=n, **kwargs)

    def _priority_label(self, level: int) -> str:
        return i18n.priority_label(self._lang(), level)

    def _header_button_widths(self) -> tuple[int, int, int]:
        lang = self._lang()
        if lang != "en":
            return 42, 42, 42
        pin_text = i18n.pin_short_label(lang, self.store.settings["pin"])
        lock_text = self._t("btn_locked") if self.store.settings["locked"] else self._t("btn_lock")
        gear_text = self._t("btn_settings")
        try:
            measure = self.ft_btn.measure
        except AttributeError:
            return 42, 42, 54
        return (
            max(36, measure(pin_text) + 8),
            max(36, measure(lock_text) + 8),
            max(54, measure(gear_text) + 8),
        )

    def _update_header_button_widths(self) -> None:
        pin_w, lock_w, gear_w = self._header_button_widths()
        try:
            self.pin_btn.configure(width=pin_w)
            self.lock_btn.configure(width=lock_w)
            self.gear_btn.configure(width=gear_w)
        except tk.TclError:
            pass

    def _apply_language(self) -> None:
        """语言切换后更新只构建一次的静态控件文案。"""
        if not self.ui_exists():
            return
        lang = self._lang()
        try:
            self.title_lbl.configure(text=self._t("app_title"))
            self._update_header_button_widths()
            self.pin_btn.set_state(i18n.pin_short_label(lang, self.store.settings["pin"]))
            self.lock_btn.set_state(
                self._t("btn_locked") if self.store.settings["locked"] else self._t("btn_lock")
            )
            self.gear_btn.set_state(self._t("btn_settings"))
            self.sort_title_lbl.configure(text=self._t("sort_title"))
            self._sort_chips["priority"].set_text(self._t("sort_priority"))
            self._sort_chips["time"].set_text(self._t("sort_time"))
            self.priority_title_lbl.configure(text=self._t("priority_title"))
            self._set_new_priority(self._new_priority)
            if self._placeholder_on:
                self._reset_input()
        except tk.TclError:
            pass

    def _set_language(self, lang: str) -> None:
        lang = i18n.normalize_language(lang)
        if self.store.settings.get("language", i18n.DEFAULT_LANGUAGE) == lang:
            return
        self._close_aux_panel()
        self._commit_pending_edit()
        self._editing_id = None
        self.store.set_setting("language", lang)
        self._apply_language()
        self.refresh()
        if self._settings_open:
            self._build_settings_panel()

    # ------------------------------------------------------------ 界面构建
    def _label_button(
        self,
        parent,
        text: str,
        command,
        fg: str = DIM,
        hover: str = ACCENT,
        font: tkfont.Font | None = None,
        bg: str = BG,
        reset=None,
    ) -> tk.Label:
        """用 Label 模拟的扁平按钮，带悬停变色。"""
        lbl = tk.Label(parent, text=text, bg=bg, fg=fg, font=font or self.ft_btn,
                       cursor="hand2", padx=4, pady=2)

        def on_click(_event):
            command()

        def on_enter(_event):
            try:
                lbl.configure(fg=hover)
            except tk.TclError:
                pass

        def on_leave(_event):
            try:
                lbl.configure(fg=reset() if reset else fg)
            except tk.TclError:
                pass

        lbl.bind("<Button-1>", on_click)
        lbl.bind("<Enter>", on_enter)
        lbl.bind("<Leave>", on_leave)
        return lbl

    def _build_ui(self) -> None:
        # ---- 顶部霓虹细线（随当前分区强调色渐变）
        self.topline = tk.Canvas(self, height=3, bg=BG, highlightthickness=0, bd=0)
        self.topline.pack(fill="x")

        # ---- 顶栏：标题 + 日期 + 快捷按钮
        self.header = tk.Frame(self, bg=BG)
        self.header.pack(fill="x", padx=14, pady=(10, 0))

        left = tk.Frame(self.header, bg=BG)
        left.pack(side="left", anchor="n")
        self.title_lbl = tk.Label(left, text=self._t("app_title"), bg=BG, fg=TEXT,
                                  font=self.ft_title, anchor="w")
        self.title_lbl.pack(anchor="w")
        self.date_lbl = tk.Label(left, text="", bg=BG, fg=DIM,
                                 font=self.ft_date, anchor="w")
        self.date_lbl.pack(anchor="w", pady=(2, 0))

        right = tk.Frame(self.header, bg=BG)
        right.pack(side="right", anchor="n", pady=(4, 0))
        pin_w, lock_w, gear_w = self._header_button_widths()
        self.pin_btn = PillButton(
            right, i18n.pin_short_label(self._lang(), self.store.settings["pin"]),
            self._toggle_pin, self.ft_btn, width=pin_w,
        )
        self.pin_btn.pack(side="left", padx=(0, 4))
        self.lock_btn = PillButton(right, self._t("btn_lock"), self._toggle_lock, self.ft_btn,
                                   width=lock_w)
        self.lock_btn.pack(side="left", padx=(0, 4))
        self.gear_btn = PillButton(right, self._t("btn_settings"), self._toggle_settings,
                                   self.ft_btn, width=gear_w)
        self.gear_btn.pack(side="left")

        # ---- 完成进度条（圆角轨道 + 分区色填充）
        self.progress = tk.Canvas(self, height=6, bg=BG, highlightthickness=0, bd=0)
        self.progress.pack(fill="x", padx=14, pady=(10, 4))
        self.progress.bind("<Configure>", lambda e: self._draw_progress())

        # ---- 分区切换（今日待办 / 长期计划 / 备忘录）
        self.tabs_frame = tk.Frame(self, bg=BG)
        self.tabs_frame.pack(fill="x", padx=14, pady=(2, 0))
        self._tabs_show_counts = True
        self.tab_widgets: dict[str, SectionTab] = {}
        for col, key in enumerate(SECTION_KEYS):
            label = i18n.tab_label(self._lang(), key)
            self.tabs_frame.grid_columnconfigure(col, weight=1, uniform="section_tabs")
            tab = SectionTab(
                self.tabs_frame, label, SECTION_COLORS.get(key, ACCENT), self.ft_btn,
                on_click=lambda k=key: self._switch_section(k),
            )
            tab.grid(row=0, column=col, sticky="ew", padx=(0 if col == 0 else 4, 0))
            self.tab_widgets[key] = tab
        self.tabs_frame.bind("<Configure>", self._on_tabs_configure)

        # ---- 今日待办排序切换（仅今日待办显示）
        self.sort_bar = tk.Frame(self, bg=BG)
        self.sort_title_lbl = tk.Label(self.sort_bar, text=self._t("sort_title"), bg=BG, fg=SUBTLE,
                                       font=self.ft_small)
        self.sort_title_lbl.pack(side="left")
        self._sort_chips: dict[str, OptionChip] = {}
        for mode, key in (("priority", "sort_priority"), ("time", "sort_time")):
            chip = OptionChip(
                self.sort_bar, self._t(key), False, SECTION_COLORS.get("today", ACCENT), self.ft_btn,
                command=lambda m=mode: self._set_today_sort(m), bg=BG, height=24,
            )
            chip.pack(side="left", padx=(6, 0))
            self._sort_chips[mode] = chip

        # ---- 任务滚动列表
        self.body = tk.Frame(self, bg=BG)
        self.body.pack(fill="both", expand=True, padx=(6, 0), pady=(6, 0))
        self.canvas = tk.Canvas(self.body, bg=BG, highlightthickness=0, bd=0, width=80, height=80)
        self.scrollbar = tk.Scrollbar(
            self.body, orient="vertical", command=self.canvas.yview, width=6,
            bd=0, relief="flat", elementborderwidth=0,
            troughcolor=BG, bg="#2A3142", activebackground="#3D4760", highlightthickness=0,
        )
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")
        self.inner = tk.Frame(self.canvas, bg=BG)
        self._inner_win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", self._on_inner_configure)
        self.canvas.bind("<Configure>", self._on_canvas_configure)

        # ---- 重要程度选择（添加新任务时使用）
        self.priority_bar = tk.Frame(self, bg=BG)
        self.priority_bar.pack(fill="x", padx=14, pady=(5, 0))
        self.priority_title_lbl = tk.Label(self.priority_bar, text=self._t("priority_title"),
                                           bg=BG, fg=SUBTLE, font=self.ft_small)
        self.priority_title_lbl.pack(side="left")
        self.new_priority_stars = StarRating(
            self.priority_bar, self._new_priority, PRIORITY_COLORS, self.ft_star,
            on_change=self._set_new_priority, bg=BG, dim_color="#3A4254",
        )
        self.new_priority_stars.pack(side="left", padx=(7, 6))
        self.new_priority_label = tk.Label(
            self.priority_bar, text=self._priority_label(self._new_priority),
            bg=BG, fg=PRIORITY_COLORS.get(self._new_priority, DIM), font=self.ft_small,
        )
        self.new_priority_label.pack(side="left")

        # ---- 底部：圆角输入框 + 添加按钮 + 缩放手柄
        self.footer = tk.Frame(self, bg=BG)
        self.footer.pack(fill="x", padx=14, pady=(6, 12))
        self.grip = tk.Label(self.footer, text="◢", bg=BG, fg=SUBTLE,
                             font=self.ft_grip, cursor="size_nw_se")
        self.grip.pack(side="right")
        self.add_btn = PillButton(self.footer, "＋", self._add_from_entry, self.ft_btn,
                                  width=32, height=34, fg=ACCENT, hover_fg=TEXT, hover_bg=FIELD_HOVER)
        self.add_btn.pack(side="right", padx=(4, 2))
        self.input_canvas = tk.Canvas(self.footer, height=34, bg=BG, highlightthickness=0, bd=0)
        self.input_canvas.pack(side="left", fill="x", expand=True)
        self.input = tk.Entry(self.input_canvas, bg=FIELD, fg=TEXT, insertbackground=TEXT,
                              relief="flat", bd=0, highlightthickness=0, font=self.ft_task)
        self._input_win = self.input_canvas.create_window(12, 17, window=self.input, anchor="w")
        self._input_focused = False
        self.input_canvas.bind("<Configure>", self._on_input_canvas_configure)
        self._reset_input()

    # ------------------------------------------------------------ 事件绑定
    def _bind_events(self) -> None:
        for w in (self.header, self.title_lbl, self.date_lbl):
            w.bind("<Button-1>", self._on_drag_start)
            w.bind("<B1-Motion>", self._on_drag_motion)
            w.bind("<ButtonRelease-1>", self._on_drag_end)

        self.grip.bind("<Button-1>", self._on_resize_start)
        self.grip.bind("<B1-Motion>", self._on_resize_motion)
        self.grip.bind("<ButtonRelease-1>", self._on_resize_end)

        self.input.bind("<Return>", self._on_input_enter)
        self.input.bind("<FocusIn>", self._on_input_focus_in)
        self.input.bind("<FocusOut>", self._on_input_focus_out)
        self.input.bind("<Button-1>", self._on_input_click, add="+")
        self.input.bind("<Escape>", lambda e: self.input.selection_clear() or "break")

        self.bind_all("<MouseWheel>", self._on_mousewheel)
        self.bind("<Escape>", self._on_escape)
        # 桌面层模式下，点击挂件后立刻把它压回所有窗口底部
        self.bind("<Button-1>", self._on_any_click, add="+")

    # ------------------------------------------------------------ 输入框占位符
    def _section_accent(self) -> str:
        return SECTION_COLORS.get(self.active_section(), ACCENT)

    def _priority_bg(self, priority: int, hover: bool = False, done: bool = False,
                     base: str | None = None) -> str:
        """按重要程度混出任务行底色；已完成行自动变暗，悬停略微提亮。"""
        p = _clamp_priority(priority)
        bg = base or BG
        color = _blend(bg, PRIORITY_COLORS[p], PRIORITY_TINTS[p])
        if done:
            color = _blend(color, bg, 0.38)
        if hover:
            color = _blend(color, "#FFFFFF", 0.055)
        return color

    def _set_today_sort(self, mode: str) -> None:
        if mode not in ("priority", "time"):
            return
        if self.store.settings.get("today_sort") == mode:
            return
        self._close_aux_panel()
        self._commit_pending_edit()
        self._editing_id = None
        self.store.set_setting("today_sort", mode)
        self.refresh()
        try:
            self.canvas.yview_moveto(0.0)
        except tk.TclError:
            pass

    def _refresh_sort_bar(self) -> None:
        if not self.ui_exists():
            return
        is_today = self.active_section() == "today"
        try:
            if is_today:
                if self.sort_bar.winfo_manager() != "pack":
                    self.sort_bar.pack(fill="x", padx=14, pady=(4, 0), before=self.body)
            else:
                if self.sort_bar.winfo_manager() == "pack":
                    self.sort_bar.pack_forget()
        except tk.TclError:
            pass
        mode = self.store.settings.get("today_sort", "priority")
        for key, chip in self._sort_chips.items():
            try:
                chip.set_selected(key == mode)
            except tk.TclError:
                pass

    def _refresh_input_area(self) -> None:
        """倒数日 Tab 不需要重要程度选择器；其余 Tab 显示。"""
        if not self.ui_exists():
            return
        show_priority = self.active_section() != "countdown"
        try:
            if show_priority:
                if self.priority_bar.winfo_manager() != "pack":
                    self.priority_bar.pack(fill="x", padx=14, pady=(5, 0), before=self.footer)
            else:
                if self.priority_bar.winfo_manager() == "pack":
                    self.priority_bar.pack_forget()
        except tk.TclError:
            pass

    def _set_new_priority(self, priority: int) -> None:
        n = _clamp_priority(priority)
        self._new_priority = n
        try:
            self.new_priority_stars.set_value(n)
            self.new_priority_label.configure(
                text=self._priority_label(n), fg=PRIORITY_COLORS.get(n, DIM),
            )
        except tk.TclError:
            pass

    def _set_task_priority(self, task_id: str, priority: int) -> None:
        self.store.set_priority(task_id, priority)
        self.refresh()

    def _placeholder_text(self) -> str:
        sec = self.active_section()
        if sec == "ddl":
            return self._t("placeholder_ddl")
        if sec == "countdown":
            return self._t("placeholder_countdown")
        return self._t("placeholder_add", section=self._section_label(sec))

    def _reset_input(self) -> None:
        self._placeholder_on = True
        self.input.delete(0, "end")
        self.input.insert(0, self._placeholder_text())
        self.input.configure(fg=SUBTLE)

    def _on_input_canvas_configure(self, event) -> None:
        try:
            self.input_canvas.coords(self._input_win, 12, event.height / 2)
            self.input_canvas.itemconfigure(self._input_win, width=max(20, event.width - 24))
        except tk.TclError:
            return
        self._redraw_input_box()

    def _redraw_input_box(self) -> None:
        """绘制圆角输入框底板（聚焦时描边用当前分区强调色）。"""
        if not self.ui_exists():
            return
        try:
            c = self.input_canvas
            w = c.winfo_width()
            h = c.winfo_height()
            c.delete("box")
        except tk.TclError:
            return
        if w <= 4 or h <= 4:
            return
        outline = self._section_accent() if self._input_focused else BORDER
        _rounded_rect(c, 1, 2, w - 1, h - 2, 10, fill=FIELD, outline=outline, width=1, tags=("box",))
        try:
            c.tag_lower("box")
        except tk.TclError:
            pass

    def _on_input_focus_in(self, _event=None) -> None:
        if self._placeholder_on:
            self.input.delete(0, "end")
            self.input.configure(fg=TEXT)
            self._placeholder_on = False
        self._input_focused = True
        self._redraw_input_box()

    def _on_input_focus_out(self, _event=None) -> None:
        self._input_focused = False
        self._redraw_input_box()
        if not self.input.get().strip():
            self._reset_input()

    def _on_input_click(self, _event=None) -> None:
        self._schedule_once("_focus_job", self._focus_input_later, 20)

    def _focus_input_later(self) -> None:
        self._focus_job = None
        self._ensure_input_focus()

    def _ensure_input_focus(self) -> None:
        """无边框窗口点击输入框时，确保窗口被激活且焦点在输入框上。"""
        try:
            self.focus_force()
            self.input.focus_set()
            if self._placeholder_on:
                self._on_input_focus_in()
            self.input.icursor("end")
        except tk.TclError:
            pass

    def _on_input_enter(self, _event=None):
        self._add_from_entry()
        return "break"

    def _finish_add_input(self, scroll: bool = True) -> None:
        """添加成功后清空底部输入框并保持可继续输入。"""
        self.input.delete(0, "end")
        self._placeholder_on = False
        self.input.configure(fg=TEXT)
        if scroll:
            self._schedule_once("_scroll_job", self._scroll_to_bottom)
        self._ensure_input_focus()

    def _add_from_entry(self) -> None:
        text = "" if self._placeholder_on else self.input.get().strip()
        if not text:
            self._commit_pending_edit()
            self._ensure_input_focus()
            return
        sec = self.active_section()
        if sec == "countdown":
            # 先收集名称，弹出日期/类型面板后再真正保存
            self._open_countdown_panel(name=text)
            return
        if sec == "ddl":
            # DDL 任务归入长期计划，随后弹出日期面板设置截止日期
            task = self.store.add_task(text, section="plan", priority=self._new_priority)
            if task is None:
                return
            self._finish_add_input()
            self.refresh()
            self._open_ddl_panel(task["id"])
            return
        if self.store.add_task(text, section=sec,
                               priority=self._new_priority) is None:
            return
        self.refresh()
        self._finish_add_input()

    def _scroll_to_bottom(self) -> None:
        try:
            self.canvas.update_idletasks()
            self.canvas.yview_moveto(1.0)
        except tk.TclError:
            pass

    def _on_escape(self, _event=None):
        if self._aux_open:
            self._close_aux_panel()
            return "break"
        if self._settings_open:
            self._close_settings()
            return "break"
        return None

    # ------------------------------------------------------------ 滚动与绘制
    def _on_mousewheel(self, event) -> None:
        if self._settings_open or self._aux_open:
            return
        if self.ui_exists() is False:
            return
        first, last = self.canvas.yview()
        if first <= 0.0 and last >= 1.0:
            return
        delta = int(-event.delta / 120)
        if delta:
            self.canvas.yview_scroll(delta, "units")

    def ui_exists(self) -> bool:
        """防止回调在窗口销毁后访问控件。"""
        try:
            return bool(self.winfo_exists())
        except tk.TclError:
            return False

    def _on_canvas_configure(self, event) -> None:
        try:
            self.canvas.itemconfigure(self._inner_win, width=event.width)
        except tk.TclError:
            return
        new_narrow = event.width < 278
        if new_narrow != self._narrow:
            self._narrow = new_narrow
            self._refresh_stats()
        new_wrap = max(120, event.width - 76 - self._wrap_extra)
        if abs(new_wrap - self._wrap_width) >= 2:
            self._wrap_width = new_wrap
            for lbl in list(self._wrap_labels):
                try:
                    lbl.configure(wraplength=new_wrap)
                except tk.TclError:
                    pass
            for lbl, note, offset in list(self._note_labels):
                try:
                    lbl.configure(text=self._fit_note_preview(
                        note, max(60, new_wrap - offset)
                    ))
                except tk.TclError:
                    pass

    def _on_inner_configure(self, _event=None) -> None:
        try:
            self.canvas.configure(scrollregion=self.canvas.bbox("all") or (0, 0, 0, 0))
        except tk.TclError:
            pass
        if self._time_blocks:
            self._schedule_rail_update()

    def _draw_progress(self) -> None:
        try:
            self.progress.delete("all")
            w = self.progress.winfo_width()
            h = self.progress.winfo_height()
        except tk.TclError:
            return
        if w <= 2 or h <= 2:
            return
        accent = self._section_accent()
        r = h / 2
        _rounded_rect(self.progress, 0, 0, w, h, r, fill=TRACK, outline="")
        done, total = self.store.stats(section=self.active_section())
        if total and done:
            fw = max(h, w * done / total)
            _rounded_rect(self.progress, 0, 0, fw, h, r, fill=accent, outline="")
            # 上半部分加一条浅色高光，营造渐变质感
            gloss = _blend(accent, "#FFFFFF", 0.28)
            _rounded_rect(self.progress, 1, 1, max(2, fw - 1), h / 2 + 0.5, r / 2,
                          fill=gloss, outline="")

    def _draw_topline(self) -> None:
        """顶部 3px 霓虹细线：中间亮、两端渐隐，跟随当前分区强调色。"""
        if not self.ui_exists():
            return
        try:
            self.topline.delete("all")
            w = self.topline.winfo_width()
            h = self.topline.winfo_height()
        except tk.TclError:
            return
        if w <= 2 or h <= 0:
            return
        accent = self._section_accent()
        steps = 24
        for i in range(steps):
            t = (i + 0.5) / steps
            glow = 1.0 - abs(t - 0.5) * 2.0  # 两端 0 → 中间 1
            col = _blend(BG, accent, 0.15 + 0.75 * glow)
            x0 = w * i / steps
            x1 = w * (i + 1) / steps + 0.6
            self.topline.create_rectangle(x0, 0, x1, h, fill=col, outline="")

    # ------------------------------------------------------------ 分区
    def active_section(self) -> str:
        sec = self.store.settings.get("section", DEFAULT_SECTION)
        return sec if sec in SECTION_KEYS else DEFAULT_SECTION

    def _section_label(self, key: str) -> str:
        return i18n.section_label(self._lang(), key)

    def _section_tag(self, key: str) -> str:
        return self._t("section_tag", label=self._section_label(key))

    def _switch_section(self, key: str) -> None:
        if key not in SECTION_KEYS:
            return
        if self.store.settings.get("section") == key:
            return
        self._close_aux_panel()
        self._commit_pending_edit()
        self._editing_id = None
        self.store.set_setting("section", key)
        if self._placeholder_on:
            self._reset_input()
        self.refresh()
        if self._settings_open:
            self._build_settings_panel()
        try:
            self.canvas.yview_moveto(0.0)
        except tk.TclError:
            pass

    def _tab_layout_mode(self, tabs_width: float) -> str:
        if tabs_width >= 400:
            return "full_count"
        if tabs_width >= 280:
            return "full"
        return "short"

    def _current_tabs_mode(self) -> str:
        try:
            w = self.tabs_frame.winfo_width()
        except tk.TclError:
            w = 1
        if w <= 1:
            w = max(120, int(self.store.settings["width"]) - 28)
        return self._tab_layout_mode(w)

    def _on_tabs_configure(self, event) -> None:
        mode = self._tab_layout_mode(event.width)
        if mode != self._tabs_layout_mode:
            self._tabs_layout_mode = mode
            self._tabs_show_counts = mode == "full_count"
            self._refresh_tabs()

    def _refresh_tabs(self) -> None:
        if not self.ui_exists():
            return
        mode = self._current_tabs_mode()
        self._tabs_layout_mode = mode
        self._tabs_show_counts = mode == "full_count"
        stats = self.store.section_stats()
        ddl_pending = len(self.store.deadline_tasks())
        countdown_total = len(self.store.countdowns)
        active = self.active_section()
        for key in SECTION_KEYS:
            label = i18n.tab_label(self._lang(), key)
            tab = self.tab_widgets.get(key)
            if tab is None:
                continue
            if key == "ddl":
                unfinished = ddl_pending
            elif key == "countdown":
                unfinished = countdown_total
            else:
                done, total = stats.get(key, (0, 0))
                unfinished = total - done
            show_count = mode == "full_count"
            display = f"{label} {unfinished}" if show_count and unfinished else label
            display_label = (i18n.short_tab_label(self._lang(), key)
                             if mode == "short" else label)
            try:
                tab.set_state(key == active, unfinished, show_count, display, display_label)
            except tk.TclError:
                pass

    # ------------------------------------------------------------ 刷新
    def _refresh_stats(self) -> None:
        if not self.ui_exists():
            return
        sec = self.active_section()
        now = datetime.now()
        lang = self._lang()
        width = self.winfo_width()
        if width <= 1:
            width = int(self.store.settings["width"])
        weekday = i18n.weekday_name(lang, now.weekday())
        if width < 290:
            # 窄窗口时压缩日期行，给顶栏按钮留空间
            if lang == "en":
                text = f"{weekday} {now.month}/{now.day}"
            else:
                text = f"{now.month}/{now.day} {weekday}"
        else:
            if lang == "en":
                text = f"{weekday}, {i18n.month_name(lang, now.month)} {now.day}"
            else:
                text = f"{now.month}月{now.day}日 {weekday}"
            if sec == "ddl":
                items = self.store.deadline_tasks()
                overdue = sum(
                    1 for t in items
                    if (days_until(t.get("due")) or 0) < 0
                )
                text += self._t("stats_ddl", n=len(items))
                if overdue:
                    text += self._t("stats_overdue", n=overdue)
            elif sec == "countdown":
                text += self._t("stats_countdown", n=len(self.store.countdowns))
            else:
                done, total = self.store.stats(section=sec)
                if total:
                    text += self._t("stats_done", done=done, total=total)
        s = self.store.settings
        accent = self._section_accent()
        try:
            self.date_lbl.configure(text=text)
            self.pin_btn.set_state(
                i18n.pin_short_label(lang, s["pin"]),
                active=s["pin"] in ("top", "desktop"), active_color=accent,
            )
            self.lock_btn.set_state(
                self._t("btn_locked") if s["locked"] else self._t("btn_lock"),
                active=bool(s["locked"]), active_color=accent,
            )
            self.gear_btn.set_state(self._t("btn_settings"), active_color=accent)
            self._update_header_button_widths()
            self.grip.configure(fg=BG if s["locked"] else SUBTLE)
            if self._lock_var is not None:
                self._lock_var.set(bool(s["locked"]))
        except tk.TclError:
            pass
        self._draw_progress()
        self._draw_topline()
        self._redraw_input_box()

    def refresh(self) -> None:
        """刷新顶栏、进度条、分区 Tab、今日排序条、输入区与任务列表。"""
        if not self.ui_exists():
            return
        self._refresh_stats()
        self._refresh_tabs()
        self._refresh_sort_bar()
        self._refresh_input_area()
        self._render_rows()

    def _cancel_job(self, attr: str) -> None:
        job = getattr(self, attr, None)
        if job is not None:
            try:
                self.after_cancel(job)
            except Exception:
                pass
            setattr(self, attr, None)

    def _schedule_once(self, attr: str, callback, delay: int | None = None) -> None:
        """安排一次可被 destroy() 取消的延迟回调（delay=None 表示 after_idle）。"""
        self._cancel_job(attr)
        try:
            job = self.after_idle(callback) if delay is None else self.after(delay, callback)
            setattr(self, attr, job)
        except tk.TclError:
            setattr(self, attr, None)

    def _render_rows(self) -> None:
        self._cancel_job("_edit_job")
        self._cancel_pending_click()
        self._drag_task = None
        self._time_blocks = {}
        for child in self.inner.winfo_children():
            child.destroy()
        self._rail_canvas = None
        self._wrap_labels = []
        self._note_labels = []
        self._edit_entry = None

        section = self.active_section()
        time_layout = (
            section == "today" and self.store.settings.get("today_sort", "priority") == "time"
        )
        self._wrap_extra = 56 if time_layout else 0
        canvas_w = self.canvas.winfo_width()
        if canvas_w <= 1:
            canvas_w = max(120, int(self.store.settings["width"]) - 14)
        self._wrap_width = max(120, canvas_w - 76 - self._wrap_extra)

        if section == "countdown":
            self._render_countdowns()
            self._schedule_once("_inner_job", self._on_inner_configure)
            return

        if section == "ddl":
            ddl_tasks = self.store.deadline_tasks()
            if not ddl_tasks:
                self._render_empty_state(section, 0)
                self._schedule_once("_inner_job", self._on_inner_configure)
                return
            for task in ddl_tasks:
                self._build_row(task, show_origin=True)
            self._schedule_once("_inner_job", self._on_inner_configure)
            return

        if time_layout:
            self._render_time_blocks()
            self._schedule_once("_inner_job", self._on_inner_configure)
            return

        tasks = self.store.visible_tasks(self.store.settings["show_completed"], section=section)
        if not tasks:
            _done, total_in_section = self.store.section_stats().get(section, (0, 0))
            self._render_empty_state(section, total_in_section)
            self._schedule_once("_inner_job", self._on_inner_configure)
            return

        for task in tasks:
            self._build_row(task)
        self._schedule_once("_inner_job", self._on_inner_configure)

    def _render_empty_state(self, section: str, total_in_section: int) -> None:
        empty_no_task, empty_all_done = i18n.empty_message(self._lang(), section)
        msg = empty_no_task if total_in_section == 0 else empty_all_done
        glyph = SECTION_GLYPHS.get(section, "·")
        tk.Label(self.inner, text=glyph, bg=BG, fg=self._section_accent(),
                 font=self.ft_glyph).pack(pady=(26, 2))
        tk.Label(self.inner, text=msg, bg=BG, fg=DIM, font=self.ft_small).pack(pady=(0, 24))

    # ---------------- 倒数日 / 正数日 ----------------
    def _render_countdowns(self) -> None:
        events = self.store.sorted_countdowns()
        if not events:
            self._render_empty_state("countdown", 0)
            return
        for item in events:
            self._build_countdown_card(item)

    def _build_countdown_card(self, item: dict) -> None:
        accent = SECTION_COLORS.get("countdown", ACCENT)
        info = countdown_display(item)
        kind = info["kind"]
        number = info["number"]
        mode = item.get("mode", "down")
        if mode == "down":
            if kind == "today":
                num_color = "#FFD43B"
            elif kind == "past":
                num_color = DANGER
            elif kind == "future" and number <= 3:
                num_color = "#FFB454"
            else:
                num_color = accent
        else:
            num_color = accent
        base_bg = _blend(BG, num_color, 0.11)
        hover_bg = _blend(base_bg, "#FFFFFF", 0.055)

        row = RoundedRow(self.inner, parent_bg=BG, fill=base_bg, radius=14, inset=5)
        row.pack(fill="x", padx=(6, 2), pady=(3, 3))
        content = row.content
        content.grid_columnconfigure(1, weight=1)

        left = tk.Frame(content, bg=base_bg)
        left.grid(row=0, column=0, padx=(10, 8), pady=6, sticky="n")
        cap = None
        if kind == "today":
            big = tk.Label(left, text=self._t("countdown_today_word"), bg=base_bg, fg=num_color,
                           font=self.ft_count_today)
            big.pack()
        else:
            big = tk.Label(left, text=str(number), bg=base_bg, fg=num_color,
                           font=self.ft_count_num)
            big.pack()
            if kind == "future":
                cap_key = "countdown_cap_future"
            elif kind == "upcoming":
                cap_key = "countdown_cap_upcoming"
            elif kind == "past":
                cap_key = "countdown_cap_past"
            else:
                cap_key = "countdown_cap_elapsed"
            cap = tk.Label(left, text=self._t(cap_key), bg=base_bg, fg=DIM, font=self.ft_count_unit)
            cap.pack()

        mid = tk.Frame(content, bg=base_bg)
        mid.grid(row=0, column=1, sticky="we", pady=(6, 6))
        card_wrap = max(80, self._wrap_width - 54)
        title = tk.Label(mid, text=item["title"], bg=base_bg, fg=TEXT, font=self.ft_task,
                         justify="left", anchor="w", wraplength=card_wrap)
        title.pack(anchor="w", fill="x")
        phrase_key = {
            "today": "countdown_phrase_today",
            "future": "countdown_phrase_future",
            "past": "countdown_phrase_past",
            "elapsed": "countdown_phrase_elapsed",
            "upcoming": "countdown_phrase_upcoming",
        }.get(kind)
        if phrase_key == "countdown_phrase_today":
            phrase = self._t(phrase_key, date=info["date"])
        elif phrase_key is not None:
            phrase = self._plural_t(phrase_key, number, date=info["date"])
        else:
            phrase = f"{info['prefix']} {number} {info['unit']} · {info['date']}"
        desc = tk.Label(mid, text=phrase, bg=base_bg, fg=DIM, font=self.ft_small, anchor="w")
        desc.pack(anchor="w", fill="x", pady=(2, 0))

        note = (item.get("note") or "").strip()
        if note:
            preview = self._fit_note_preview(note, max(60, card_wrap))
            note_lbl = tk.Label(mid, text=preview, bg=base_bg, fg="#A9B8D0",
                                font=self.ft_small, anchor="w", cursor="hand2")
            self._note_labels.append((note_lbl, note, 54))
        else:
            note_lbl = tk.Label(mid, text=self._t("chip_add_note"), bg=base_bg, fg=SUBTLE,
                                font=self.ft_tiny, anchor="w", cursor="hand2")
        note_lbl.pack(anchor="w", pady=(2, 0))
        note_lbl.bind("<Button-1>",
                      lambda e, cid=item["id"]: self._open_countdown_panel(existing=cid))

        mode_bg = _blend(base_bg, accent, 0.18)
        mode_hover_bg = _blend(base_bg, accent, 0.32)
        mode_label = tk.Label(mid, text=i18n.countdown_mode_label(self._lang(), mode),
                              bg=mode_bg, fg=accent, font=self.ft_tiny, padx=6, pady=1,
                              cursor="hand2")
        mode_label.pack(anchor="w", pady=(3, 0))
        mode_label.bind("<Button-1>", lambda e, cid=item["id"]: self._toggle_countdown_mode(cid))
        mode_label.bind("<Enter>", lambda e, w=mode_label, c=mode_hover_bg: w.configure(bg=c))
        mode_label.bind("<Leave>", lambda e, w=mode_label, c=mode_bg: w.configure(bg=c))

        del_btn = tk.Label(content, text="✕", bg=base_bg, fg=SUBTLE, font=self.ft_small,
                           cursor="hand2", padx=3)
        del_btn.grid(row=0, column=2, padx=(4, 8), pady=6, sticky="n")
        del_btn.bind("<Button-1>", lambda e, cid=item["id"]: self._delete_countdown(cid))
        del_btn.bind("<Enter>", lambda e, w=del_btn: w.configure(fg=DANGER))
        del_btn.bind("<Leave>", lambda e, w=del_btn: w.configure(fg=SUBTLE))

        for w in (title, desc, big, note_lbl):
            w.bind("<Double-Button-1>",
                   lambda e, cid=item["id"]: self._open_countdown_panel(existing=cid))

        plain_widgets = [left, big, mid, title, desc, note_lbl, del_btn]
        if cap is not None:
            plain_widgets.append(cap)

        def set_bg(color: str) -> None:
            row.set_fill(color)
            for w in plain_widgets:
                try:
                    w.configure(bg=color)
                except tk.TclError:
                    pass
            try:
                mode_label.configure(bg=_blend(color, accent, 0.18))
            except tk.TclError:
                pass

        hover_widgets = [row, content] + plain_widgets + [mode_label]
        for w in hover_widgets:
            w.bind("<Enter>", lambda e, c=hover_bg: set_bg(c), add="+")
            w.bind("<Leave>", lambda e, c=base_bg: set_bg(c), add="+")

    def _toggle_countdown_mode(self, cid: str) -> None:
        if self.store.toggle_countdown_mode(cid):
            self.refresh()

    def _delete_countdown(self, cid: str) -> None:
        self.store.delete_countdown(cid)
        self.refresh()

    # ---------------- DDL / 倒数日 的日期设置面板 ----------------
    def _close_aux_panel(self) -> None:
        self._aux_open = False
        self._aux_ctx = {}
        self._aux_date_var = None
        self._aux_name_var = None
        self._aux_date_entry = None
        self._aux_name_entry = None
        self._aux_note_text = None
        self._aux_error_lbl = None
        self._aux_mode_chips = {}
        if self._aux_panel is not None:
            try:
                self._aux_panel.destroy()
            except tk.TclError:
                pass
            self._aux_panel = None

    def _panel_entry_focus(self, entry, to_end: bool = False) -> None:
        """点击面板里的输入框时只保证窗口被激活、焦点落到控件上，不移动光标位置。

        to_end=True 仅用于面板刚打开时的首次聚焦，把光标放到文字末尾。
        """
        if entry is None:
            return

        def fix() -> None:
            self._focus_job = None
            try:
                self.focus_force()
                entry.focus_set()
            except tk.TclError:
                return
            if not to_end:
                return
            if isinstance(entry, tk.Text):
                try:
                    entry.mark_set("insert", "end")
                    entry.see("insert")
                except tk.TclError:
                    pass
            else:
                try:
                    entry.icursor("end")
                except tk.TclError:
                    pass

        self._schedule_once("_focus_job", fix, 30)

    def _handle_text_special_key(self, widget: tk.Text, char: str):
        """IME 把标点映射成 Insert/Help 等特殊键时，直接用 char 插入到光标处。"""
        if not char:
            return None
        try:
            if widget.tag_ranges("sel"):
                widget.delete("sel.first", "sel.last")
            widget.insert("insert", char)
            widget.see("insert")
        except tk.TclError:
            pass
        return "break"

    def _setup_note_text_bindings(self, note_text: tk.Text) -> None:
        for keysym in TEXT_SPECIAL_KEYSYMS:
            try:
                note_text.bind(
                    f"<KeyPress-{keysym}>",
                    lambda e, w=note_text: self._handle_text_special_key(w, e.char),
                )
            except tk.TclError:
                pass
        note_text.bind("<Tab>", lambda e, w=note_text: (w.insert("insert", "    "), "break")[1])
        note_text.bind("<Control-Return>", lambda e: (self._confirm_aux_panel(), "break")[1])
        note_text.bind("<Escape>", lambda e: (self._close_aux_panel(), "break")[1])
        note_text.bind("<Button-1>", lambda e, w=note_text: self._panel_entry_focus(w), add="+")

    def _open_aux_base(self, title: str) -> tk.Frame:
        self._close_aux_panel()
        if self._settings_open:
            self._close_settings()
        self._commit_pending_edit()
        self._editing_id = None
        self._aux_open = True
        f = tk.Frame(self.body, bg=PANEL)
        f.place(x=0, y=0, relwidth=1, relheight=1)
        f.lift()
        self._aux_panel = f
        accent = self._section_accent()
        head = tk.Frame(f, bg=PANEL)
        head.pack(fill="x", padx=14, pady=(6, 2))
        tk.Label(head, text=title, bg=PANEL, fg=TEXT, font=self.ft_title, anchor="w").pack(side="left")
        cancel = PillButton(head, self._t("btn_cancel"), self._close_aux_panel, self.ft_btn,
                            bg=PANEL, width=56 if self._lang() == "en" else 46, height=26,
                            fg=DIM, hover_fg=TEXT, hover_bg=FIELD, accent=accent)
        cancel.pack(side="right")
        return f

    def _build_panel_date_controls(self, parent: tk.Frame, initial_date: str, accent: str) -> None:
        self._aux_date_var = tk.StringVar(value=initial_date)
        row = tk.Frame(parent, bg=PANEL)
        row.pack(fill="x", padx=14, pady=(6, 0))
        tk.Label(row, text=self._t("label_date"), bg=PANEL, fg=DIM, font=self.ft_small,
                 width=8 if self._lang() == "en" else 4, anchor="w").pack(side="left")
        entry = tk.Entry(row, textvariable=self._aux_date_var, bg=FIELD, fg=TEXT,
                         insertbackground=TEXT, relief="flat", highlightthickness=1,
                         highlightbackground=BORDER, highlightcolor=accent,
                         font=self.ft_task, width=12)
        entry.pack(side="left", ipady=4)
        self._aux_date_entry = entry
        tk.Label(row, text="YYYY-MM-DD", bg=PANEL, fg=SUBTLE,
                 font=self.ft_small).pack(side="left", padx=(8, 0))
        entry.bind("<Return>", lambda e: (self._confirm_aux_panel(), "break")[1])
        entry.bind("<Escape>", lambda e: (self._close_aux_panel(), "break")[1])
        entry.bind("<Button-1>", lambda e, en=entry: self._panel_entry_focus(en), add="+")

        chips = tk.Frame(parent, bg=PANEL)
        chips.pack(fill="x", padx=(48, 6), pady=(5, 0))
        quick_dates = (
            ("quick_today", 0), ("quick_tomorrow", 1),
            ("quick_3d", 3), ("quick_7d", 7), ("quick_30d", 30),
        )
        for key, delta in quick_dates:
            chip = tk.Label(chips, text=self._t(key), bg=FIELD, fg=DIM, font=self.ft_small,
                            padx=6, pady=2, cursor="hand2")
            chip.pack(side="left", padx=(0, 5))
            chip.bind("<Button-1>", lambda e, d=delta: self._set_aux_quick_date(d))
            chip.bind("<Enter>", lambda e, w=chip: w.configure(fg=TEXT, bg=FIELD_HOVER))
            chip.bind("<Leave>", lambda e, w=chip: w.configure(fg=DIM, bg=FIELD))

    def _set_aux_quick_date(self, delta_days: int) -> None:
        if self._aux_date_var is not None:
            self._aux_date_var.set((date.today() + timedelta(days=delta_days)).isoformat())

    def _set_aux_error(self, msg: str) -> None:
        if self._aux_error_lbl is not None:
            try:
                self._aux_error_lbl.configure(text=msg)
            except tk.TclError:
                pass

    def _open_ddl_panel(self, task_id: str) -> None:
        task = self.store.get(task_id)
        if task is None:
            return
        accent = SECTION_COLORS.get("ddl", ACCENT)
        f = self._open_aux_base(self._t("ddl_panel_title"))
        self._aux_ctx = {"kind": "ddl", "task_id": task_id}
        tk.Label(f, text=task["text"], bg=PANEL, fg=DIM, font=self.ft_small,
                 anchor="w", justify="left", wraplength=max(120, int(self.store.settings["width"]) - 40)
                 ).pack(fill="x", padx=14, pady=(0, 4))
        initial = task.get("due") or date.today().isoformat()
        self._build_panel_date_controls(f, initial, accent)
        self._aux_error_lbl = tk.Label(f, text="", bg=PANEL, fg=DANGER, font=self.ft_small, anchor="w")
        self._aux_error_lbl.pack(fill="x", padx=14, pady=(4, 0))
        act = tk.Frame(f, bg=PANEL)
        act.pack(fill="x", padx=12, pady=(8, 8))
        if task.get("due"):
            clear = PillButton(act, self._t("ddl_clear"), self._clear_ddl, self.ft_btn, bg=PANEL,
                               width=92 if self._lang() == "en" else 78, height=28,
                               fg=DIM, hover_fg=DANGER, hover_bg=FIELD, accent=accent)
            clear.pack(side="left")
        confirm = PillButton(act, self._t("btn_ok"), self._confirm_aux_panel, self.ft_btn,
                             bg=PANEL, width=62, height=28, fg=accent, hover_fg=TEXT,
                             hover_bg=FIELD, accent=accent)
        confirm.set_state(active=True, active_color=accent)
        confirm.pack(side="right")
        self._panel_entry_focus(self._aux_date_entry, to_end=True)

    def _open_task_detail(self, task_id: str) -> None:
        """点开任务后的详情面板：可编辑任务内容与多行备注/详情。"""
        self._cancel_pending_click()
        task = self.store.get(task_id)
        if task is None:
            return
        accent = self._section_accent()
        f = self._open_aux_base(self._t("detail_title"))
        self._aux_ctx = {"kind": "task_detail", "task_id": task_id}

        sec_key = task.get("section", DEFAULT_SECTION)
        info_row = tk.Frame(f, bg=PANEL)
        info_row.pack(fill="x", padx=14, pady=(0, 2))
        tk.Label(info_row, text=self._section_tag(sec_key), bg=PANEL,
                 fg=SECTION_COLORS.get(sec_key, DIM), font=self.ft_tiny).pack(side="left")
        priority = _clamp_priority(task.get("priority", 1))
        tk.Label(info_row, text=self._t("detail_priority", label=self._priority_label(priority)),
                 bg=PANEL, fg=PRIORITY_COLORS.get(priority, DIM),
                 font=self.ft_tiny).pack(side="left", padx=(10, 0))
        due = task.get("due") or ""
        due_info = self._ddl_text(due, full=True) if due else None
        if due_info is not None:
            due_txt, due_col = due_info
            due_row = tk.Frame(f, bg=PANEL)
            due_row.pack(fill="x", padx=14, pady=(2, 0))
            tk.Label(due_row, text=due_txt, bg=PANEL, fg=due_col,
                     font=self.ft_tiny).pack(side="left")

        row = tk.Frame(f, bg=PANEL)
        row.pack(fill="x", padx=14, pady=(6, 0))
        tk.Label(row, text=self._t("label_content"), bg=PANEL, fg=DIM, font=self.ft_small,
                 width=8 if self._lang() == "en" else 4, anchor="w").pack(side="left")
        self._aux_name_var = tk.StringVar(value=task["text"])
        entry = tk.Entry(row, textvariable=self._aux_name_var, bg=FIELD, fg=TEXT,
                         insertbackground=TEXT, relief="flat", highlightthickness=1,
                         highlightbackground=BORDER, highlightcolor=accent, font=self.ft_task)
        entry.pack(side="left", fill="x", expand=True, ipady=4)
        self._aux_name_entry = entry
        entry.bind("<Return>", lambda e: (self._confirm_aux_panel(), "break")[1])
        entry.bind("<Escape>", lambda e: (self._close_aux_panel(), "break")[1])
        entry.bind("<Button-1>", lambda e, en=entry: self._panel_entry_focus(en), add="+")

        tk.Label(f, text=self._t("label_notes"), bg=PANEL, fg=DIM, font=self.ft_small,
                 anchor="w").pack(fill="x", padx=14, pady=(8, 2))
        text_frame = tk.Frame(f, bg=FIELD, highlightthickness=1,
                              highlightbackground=BORDER, highlightcolor=accent)
        text_frame.pack(fill="both", expand=True, padx=14)
        note_text = tk.Text(text_frame, bg=FIELD, fg=TEXT, insertbackground=TEXT,
                            relief="flat", bd=0, highlightthickness=0, wrap="word",
                            font=self.ft_small, height=4, padx=6, pady=5)
        note_text.pack(fill="both", expand=True)
        note_text.insert("1.0", task.get("note") or "")
        self._aux_note_text = note_text
        self._setup_note_text_bindings(note_text)

        self._aux_error_lbl = tk.Label(f, text="", bg=PANEL, fg=DANGER,
                                       font=self.ft_small, anchor="w")
        self._aux_error_lbl.pack(fill="x", padx=14, pady=(3, 0))
        act = tk.Frame(f, bg=PANEL)
        act.pack(fill="x", padx=12, pady=(6, 6))
        tk.Label(act, text=self._t("detail_save_hint"), bg=PANEL, fg=SUBTLE,
                 font=self.ft_tiny).pack(side="left", padx=4)
        confirm = PillButton(act, self._t("btn_save"), self._confirm_aux_panel, self.ft_btn,
                             bg=PANEL, width=62, height=28, fg=accent, hover_fg=TEXT,
                             hover_bg=FIELD, accent=accent)
        confirm.set_state(active=True, active_color=accent)
        confirm.pack(side="right")
        self._panel_entry_focus(note_text, to_end=True)

    def _open_countdown_panel(self, name: str = "", existing: str | None = None) -> None:
        accent = SECTION_COLORS.get("countdown", ACCENT)
        if existing is not None:
            item = self.store.get_countdown(existing)
            if item is None:
                return
            title_text = self._t("countdown_edit_title")
            initial_name = item["title"]
            initial_date = item["date"]
            initial_mode = item.get("mode", "down")
            initial_note = item.get("note", "")
            ctx = {"kind": "countdown_edit", "cid": existing}
        else:
            title_text = self._t("countdown_new_title")
            initial_name = name
            initial_date = date.today().isoformat()
            initial_mode = "down"
            initial_note = ""
            ctx = {"kind": "countdown_new"}
        self._aux_mode = initial_mode
        f = self._open_aux_base(title_text)
        self._aux_ctx = ctx

        name_row = tk.Frame(f, bg=PANEL)
        name_row.pack(fill="x", padx=14, pady=(4, 0))
        tk.Label(name_row, text=self._t("label_name"), bg=PANEL, fg=DIM, font=self.ft_small,
                 width=8 if self._lang() == "en" else 4, anchor="w").pack(side="left")
        self._aux_name_var = tk.StringVar(value=initial_name)
        name_entry = tk.Entry(name_row, textvariable=self._aux_name_var, bg=FIELD, fg=TEXT,
                              insertbackground=TEXT, relief="flat", highlightthickness=1,
                              highlightbackground=BORDER, highlightcolor=accent, font=self.ft_task)
        name_entry.pack(side="left", fill="x", expand=True, ipady=4)
        self._aux_name_entry = name_entry
        name_entry.bind("<Return>", lambda e: (self._confirm_aux_panel(), "break")[1])
        name_entry.bind("<Escape>", lambda e: (self._close_aux_panel(), "break")[1])
        name_entry.bind("<Button-1>", lambda e, en=name_entry: self._panel_entry_focus(en), add="+")

        self._build_panel_date_controls(f, initial_date, accent)

        mode_row = tk.Frame(f, bg=PANEL)
        mode_row.pack(fill="x", padx=14, pady=(8, 0))
        tk.Label(mode_row, text=self._t("label_type"), bg=PANEL, fg=DIM, font=self.ft_small,
                 width=8 if self._lang() == "en" else 4, anchor="w").pack(side="left")
        self._aux_mode_chips = {}
        for mode in ("down", "up"):
            label = i18n.countdown_mode_label(self._lang(), mode)
            chip = OptionChip(mode_row, label, mode == initial_mode, accent, self.ft_btn,
                              command=lambda m=mode: self._set_aux_mode(m), bg=PANEL, height=24)
            chip.pack(side="left", padx=(0, 6))
            self._aux_mode_chips[mode] = chip

        # 备注 / 详情
        tk.Label(f, text=self._t("label_notes"), bg=PANEL, fg=DIM, font=self.ft_small,
                 anchor="w").pack(fill="x", padx=14, pady=(8, 2))
        note_frame = tk.Frame(f, bg=FIELD, highlightthickness=1,
                              highlightbackground=BORDER, highlightcolor=accent)
        note_frame.pack(fill="x", padx=14)
        note_text = tk.Text(note_frame, bg=FIELD, fg=TEXT, insertbackground=TEXT,
                            relief="flat", bd=0, highlightthickness=0, wrap="word",
                            font=self.ft_small, height=3, padx=6, pady=4)
        note_text.pack(fill="x")
        note_text.insert("1.0", initial_note)
        self._aux_note_text = note_text
        self._setup_note_text_bindings(note_text)

        self._aux_error_lbl = tk.Label(f, text="", bg=PANEL, fg=DANGER, font=self.ft_small, anchor="w")
        self._aux_error_lbl.pack(fill="x", padx=14, pady=(4, 0))
        act = tk.Frame(f, bg=PANEL)
        act.pack(fill="x", padx=12, pady=(8, 8))
        confirm = PillButton(act, self._t("btn_ok"), self._confirm_aux_panel, self.ft_btn,
                             bg=PANEL, width=62, height=28, fg=accent, hover_fg=TEXT,
                             hover_bg=FIELD, accent=accent)
        confirm.set_state(active=True, active_color=accent)
        confirm.pack(side="right")
        self._panel_entry_focus(self._aux_name_entry, to_end=True)

    def _set_aux_mode(self, mode: str) -> None:
        if mode not in ("down", "up"):
            return
        self._aux_mode = mode
        for key, chip in self._aux_mode_chips.items():
            try:
                chip.set_selected(key == mode)
            except tk.TclError:
                pass

    def _confirm_aux_panel(self) -> None:
        ctx = dict(self._aux_ctx)
        kind = ctx.get("kind")
        if kind == "task_detail":
            task_id = ctx.get("task_id")
            title = self._aux_name_var.get().strip() if self._aux_name_var is not None else ""
            if not title:
                self._set_aux_error(self._t("err_empty_content"))
                return
            note = (self._aux_note_text.get("1.0", "end-1c").strip()
                    if self._aux_note_text is not None else "")
            if task_id is None or self.store.get(task_id) is None:
                self._close_aux_panel()
                self.refresh()
                return
            self.store.set_text(task_id, title)
            self.store.set_note(task_id, note)
            self._close_aux_panel()
            self.refresh()
            return
        date_text = self._aux_date_var.get().strip() if self._aux_date_var is not None else ""
        parsed = parse_iso_date(date_text)
        if parsed is None:
            self._set_aux_error(self._t("err_bad_date"))
            return
        date_iso = parsed.isoformat()
        if kind == "ddl":
            task_id = ctx.get("task_id")
            if task_id is None or self.store.get(task_id) is None:
                self._close_aux_panel()
                self.refresh()
                return
            self.store.set_due(task_id, date_iso)
            self._close_aux_panel()
            self.refresh()
            return
        name = self._aux_name_var.get().strip() if self._aux_name_var is not None else ""
        if not name:
            self._set_aux_error(self._t("err_empty_name"))
            return
        note = (self._aux_note_text.get("1.0", "end-1c").strip()
                if self._aux_note_text is not None else "")
        if kind == "countdown_new":
            if self.store.add_countdown(name, date_iso, self._aux_mode, note=note) is None:
                self._set_aux_error(self._t("err_save_failed"))
                return
            self._close_aux_panel()
            self._finish_add_input(scroll=False)
            self.refresh()
        elif kind == "countdown_edit":
            self.store.update_countdown(ctx.get("cid"), title=name, date_str=date_iso,
                                        mode=self._aux_mode, note=note)
            self._close_aux_panel()
            self.refresh()

    def _clear_ddl(self) -> None:
        task_id = self._aux_ctx.get("task_id")
        if task_id is not None:
            self.store.set_due(task_id, "")
        self._close_aux_panel()
        self.refresh()

    # ---------------- 今日待办「按时间」：上午 / 下午 / 晚上 三个板块 ----------------
    def _render_time_blocks(self) -> None:
        show_done = self.store.settings["show_completed"]
        for slot in TIME_SLOT_KEYS:
            # 按时间模式下板块内用手动顺序（不按重要程度排序）
            tasks = self.store.slot_tasks(slot, show_done, section="today")
            self._build_time_block(slot, i18n.time_slot_label(self._lang(), slot), tasks)
        # 左侧贯穿三个板块的时间轴连线（节点 + 渐变连线）
        try:
            self._rail_canvas = tk.Canvas(self.inner, width=30, height=10, bg=BG,
                                          highlightthickness=0, bd=0)
            self._rail_canvas.place(x=0, y=0, width=30, height=10)
        except tk.TclError:
            self._rail_canvas = None
        self._schedule_rail_update()

    def _schedule_rail_update(self) -> None:
        """防抖后重绘时间轴（等排版稳定，避免用到中间的临时坐标）。"""
        self._cancel_job("_rail_job")
        try:
            self._rail_job = self.after(30, self._update_timeline_rail_job)
        except tk.TclError:
            self._rail_job = None

    def _update_timeline_rail_job(self) -> None:
        self._rail_job = None
        self._update_timeline_rail()

    def _build_time_block(self, slot: str, label: str, tasks: list[dict]) -> None:
        color = TIME_SLOT_COLORS.get(slot, ACCENT)
        border_color = _slot_border_color(slot)
        glyph = TIME_SLOT_GLYPHS.get(slot, "●")
        # 圆角板块：Canvas 画 2px 时段主题色圆角边框 + 底色，content 内放标题与任务
        block = RoundedBlock(self.inner, parent_bg=BG, fill=BLOCK_BG, border=border_color,
                             radius=14, inset=6, border_width=2)
        # 左侧留出 30px 给时间轴（竖线 + 节点）
        block.pack(fill="x", padx=(30, 4), pady=(4, 4))
        # 板块位置/大小变化（排版完成、拖拽高亮、窗口缩放）时重新对齐时间轴
        block.bind("<Configure>", lambda e: self._schedule_rail_update(), add="+")
        content = block.content

        head = tk.Frame(content, bg=BLOCK_BG)
        head.pack(fill="x", padx=(10, 10), pady=(4, 2))
        tk.Label(head, text=glyph, bg=BLOCK_BG, fg=color,
                 font=self.ft_slot_icon).pack(side="left")
        tk.Label(head, text=label, bg=BLOCK_BG, fg=color,
                 font=self.ft_slot_title).pack(side="left", padx=(5, 0))
        tk.Label(head, text=TIME_SLOT_RANGES.get(slot, ""), bg=BLOCK_BG, fg=SUBTLE,
                 font=self.ft_small).pack(side="left", padx=(7, 0))
        tk.Label(head, text=self._plural_t("time_block_count", len(tasks)), bg=BLOCK_BG, fg=SUBTLE,
                 font=self.ft_small).pack(side="right")

        list_frame = tk.Frame(content, bg=BLOCK_BG)
        list_frame.pack(fill="x", padx=(3, 3), pady=(0, 3))
        hint = None
        rows: list[tuple[str, tk.Widget]] = []
        if tasks:
            for task in tasks:
                row = self._build_row(task, parent=list_frame, base_bg=BLOCK_BG, draggable=True)
                rows.append((task["id"], row))
        else:
            hint = tk.Label(list_frame, text=self._t("time_block_empty"), bg=BLOCK_BG,
                            fg=SUBTLE, font=self.ft_small)
            hint.pack(pady=12)
        # 拖动时显示插入位置指示线（默认不显示）
        indicator = tk.Frame(list_frame, height=3, bg=color)
        self._time_blocks[slot] = {
            "frame": block, "list": list_frame, "hint": hint,
            "color": color, "border": border_color, "header": head, "tasks": tasks,
            "rows": rows, "indicator": indicator,
        }

    def _update_timeline_rail(self) -> None:
        """绘制贯穿上午/下午/晚上的时间轴：渐变竖线 + 三个发光节点与到板块的短连线。"""
        rail = self._rail_canvas
        if rail is None or not self._time_blocks or not self.ui_exists():
            return
        try:
            if not rail.winfo_exists():
                return
            inner_h = max(10, self.inner.winfo_height())
            w = 30
            rail.place_configure(x=0, y=0, width=w, height=inner_h)
            rail.delete("all")
            inner_top = self.inner.winfo_rooty()
        except tk.TclError:
            return

        cx = 15.0
        nodes: list[tuple[float, str, float, float]] = []
        for slot, info in self._time_blocks.items():
            head = info.get("header")
            frame = info.get("frame")
            color = info.get("color", ACCENT)
            if head is None or frame is None:
                continue
            try:
                y = head.winfo_rooty() - inner_top + head.winfo_height() / 2
                block_top = frame.winfo_rooty() - inner_top
                block_bottom = block_top + frame.winfo_height()
            except tk.TclError:
                continue
            nodes.append((y, color, block_top, block_bottom))
        if not nodes:
            return

        try:
            # 顶部淡入到第一个节点
            first_y = nodes[0][0]
            if first_y > 2:
                steps = max(4, int(first_y / 3))
                for i in range(steps):
                    t0 = i / steps
                    t1 = (i + 1) / steps
                    col = _blend(BG, nodes[0][1], 0.25 + 0.6 * ((t0 + t1) / 2))
                    rail.create_line(cx, first_y * t0, cx, first_y * t1 + 0.5,
                                     fill=col, width=3)

            # 相邻节点之间：从上一个时段颜色渐变到下一个时段颜色
            for (y1, c1, *_a), (y2, c2, *_b) in zip(nodes, nodes[1:]):
                seg = max(1.0, y2 - y1)
                steps = max(8, int(seg / 5))
                for i in range(steps):
                    t0 = i / steps
                    t1 = (i + 1) / steps
                    col = _blend(c1, c2, (t0 + t1) / 2)
                    rail.create_line(cx, y1 + seg * t0, cx, y1 + seg * t1 + 0.5,
                                     fill=col, width=3)

            # 底部从最后一个节点淡出到板块底部
            last_y, last_c, _last_top, last_bottom = nodes[-1]
            end_y = min(inner_h - 1, last_bottom - 2)
            if end_y > last_y + 4:
                span = end_y - last_y
                steps = max(4, int(span / 4))
                for i in range(steps):
                    t0 = i / steps
                    t1 = (i + 1) / steps
                    col = _blend(last_c, BG, 0.15 + 0.8 * ((t0 + t1) / 2))
                    rail.create_line(cx, last_y + span * t0, cx, last_y + span * t1 + 0.5,
                                     fill=col, width=3)

            # 三个节点：光晕 + 实心圆点 + 连向板块标题的短线
            for y, color, _block_top, _block_bottom in nodes:
                rail.create_oval(cx - 11, y - 11, cx + 11, y + 11,
                                 fill=_blend(BG, color, 0.22), outline="")
                rail.create_oval(cx - 6.8, y - 6.8, cx + 6.8, y + 6.8,
                                 fill=color, outline=_blend(color, "#FFFFFF", 0.55), width=1)
                rail.create_line(cx + 11, y, w - 1, y,
                                 fill=_blend(BG, color, 0.65), width=2)
        except tk.TclError:
            pass

    def _time_slot_at(self, y_root: float) -> str | None:
        """根据屏幕纵坐标判断指针位于哪个时段板块（落在间隙时取最近的中心）。"""
        if not self._time_blocks:
            return None
        best_slot = None
        best_dist = None
        for slot, info in self._time_blocks.items():
            try:
                frame = info["frame"]
                top = frame.winfo_rooty()
                height = frame.winfo_height()
            except tk.TclError:
                continue
            bottom = top + height
            if top <= y_root <= bottom:
                return slot
            center = (top + bottom) / 2
            dist = abs(y_root - center)
            if best_dist is None or dist < best_dist:
                best_dist = dist
                best_slot = slot
        return best_slot

    def _highlight_time_target(self, target: str | None) -> None:
        for slot, info in self._time_blocks.items():
            try:
                frame = info["frame"]
                if slot == target:
                    frame.set_border(info["color"], 3)
                else:
                    frame.set_border(info.get("border", BORDER), 2)
            except (tk.TclError, AttributeError):
                pass
        if target is None:
            self._hide_drop_indicators()

    def _hide_drop_indicators(self) -> None:
        for info in self._time_blocks.values():
            ind = info.get("indicator")
            if ind is not None:
                try:
                    ind.place_forget()
                except tk.TclError:
                    pass

    def _show_drop_indicator(self, slot: str | None, y: float | None) -> None:
        self._hide_drop_indicators()
        if not slot or y is None:
            return
        info = self._time_blocks.get(slot)
        if info is None:
            return
        ind = info.get("indicator")
        try:
            lw = info["list"].winfo_width()
            y = max(0.0, min(float(y), max(0, info["list"].winfo_height() - 3)))
            ind.place(x=10, y=int(y), width=max(12, lw - 20), height=3)
            ind.lift()
        except tk.TclError:
            pass

    def _drop_target(self, y_root: float, dragged_id: str):
        """计算拖动落点：返回 (目标时段, 插入到哪个任务之前, 指示线相对 y)。"""
        slot = self._time_slot_at(y_root)
        if not slot:
            return None, None, None
        info = self._time_blocks.get(slot)
        if info is None:
            return slot, None, None
        list_frame = info["list"]
        rows = [(tid, r) for tid, r in info.get("rows", []) if tid != dragged_id]
        try:
            list_root = list_frame.winfo_rooty()
        except tk.TclError:
            return slot, None, None
        if not rows:
            hint = info.get("hint")
            if hint is not None:
                try:
                    y = hint.winfo_rooty() - list_root + hint.winfo_height() / 2
                    return slot, None, y
                except tk.TclError:
                    pass
            return slot, None, 8
        for tid, r in rows:
            try:
                top = r.winfo_rooty()
                center = top + r.winfo_height() / 2
            except tk.TclError:
                continue
            if y_root < center:
                return slot, tid, top - list_root
        last_row = rows[-1][1]
        try:
            y = last_row.winfo_rooty() - list_root + last_row.winfo_height() + 2
        except tk.TclError:
            y = None
        return slot, None, y

    def _on_row_drag_start(self, event, task_id: str, row, apply_bg,
                           base_bg: str, drag_bg: str, draggable: bool = False) -> None:
        # 新的按下会取消上一次单击触发的“打开详情”延迟
        self._cancel_pending_click()
        self._drag_task = {
            "id": task_id, "x": event.x_root, "y": event.y_root,
            "row": row, "apply_bg": apply_bg, "base_bg": base_bg, "drag_bg": drag_bg,
            "active": False, "draggable": bool(draggable),
        }

    def _on_row_drag_motion(self, event, task_id: str) -> None:
        d = self._drag_task
        if d is None or d["id"] != task_id or not d.get("draggable"):
            return
        if not d["active"]:
            if abs(event.x_root - d["x"]) < 6 and abs(event.y_root - d["y"]) < 6:
                return
            d["active"] = True
            d["apply_bg"](d["drag_bg"])
        # 拖到列表上下边缘时自动滚动，方便把任务拖到屏幕外的板块
        try:
            c_top = self.canvas.winfo_rooty()
            c_bottom = c_top + self.canvas.winfo_height()
            if event.y_root < c_top + 28:
                self.canvas.yview_scroll(-1, "units")
            elif event.y_root > c_bottom - 28:
                self.canvas.yview_scroll(1, "units")
        except tk.TclError:
            pass
        slot, _before, ind_y = self._drop_target(event.y_root, task_id)
        self._highlight_time_target(slot)
        self._show_drop_indicator(slot, ind_y)

    def _on_row_drag_end(self, event, task_id: str) -> None:
        d = self._drag_task
        self._drag_task = None
        if d is None or d["id"] != task_id:
            return
        if not d["active"]:
            # 没有拖动 = 单击：稍等片刻再打开详情，避免和双击编辑文字冲突
            self._schedule_detail_open(task_id)
            return
        if not d.get("draggable"):
            d["apply_bg"](d["base_bg"])
            return
        slot, before_id, _ind_y = self._drop_target(event.y_root, task_id)
        self._highlight_time_target(None)
        self._show_drop_indicator(None, None)
        if slot:
            self._move_task_to_slot(task_id, slot, before_id)
        else:
            d["apply_bg"](d["base_bg"])

    def _cancel_pending_click(self) -> None:
        self._cancel_job("_click_job")
        self._click_task_id = None

    def _schedule_detail_open(self, task_id: str) -> None:
        self._click_task_id = task_id
        self._schedule_once("_click_job", self._open_clicked_task, 280)

    def _open_clicked_task(self) -> None:
        self._click_job = None
        tid = self._click_task_id
        self._click_task_id = None
        if tid and self.store.get(tid) is not None and not self._aux_open:
            self._open_task_detail(tid)

    def _on_row_double_click(self, task_id: str) -> None:
        self._cancel_pending_click()
        self._begin_edit(task_id)

    def _fit_note_preview(self, note: str, max_px: float) -> str:
        """把多行备注压成一行；超过可用宽度时截断并加省略号。"""
        text = " ".join(part.strip() for part in str(note or "").splitlines() if part.strip())
        if not text:
            return ""
        font = self.ft_small
        full = f"✎ {text}"
        if font.measure(full) <= max_px:
            return full
        ell = "…"
        lo, hi = 0, len(text)
        while lo < hi:
            mid = (lo + hi + 1) // 2
            cand = f"✎ {text[:mid].rstrip()}…"
            if font.measure(cand) <= max_px:
                lo = mid
            else:
                hi = mid - 1
        if lo <= 0:
            return "✎…" if font.measure("✎…") <= max_px else ell
        return f"✎ {text[:lo].rstrip()}…"

    def _note_chip_info(self, task: dict) -> tuple[str, str]:
        """任务下方备注标签的文案与颜色。"""
        note = (task.get("note") or "").strip()
        if not note:
            return self._t("chip_add_note"), SUBTLE
        first = note.splitlines()[0].strip() or self._t("note_fallback")
        if len(first) > 10:
            first = first[:10] + "…"
        return f"✎ {first}", "#A9B8D0"

    def _move_task_to_slot(self, task_id: str, slot: str, before_id: str | None = None) -> None:
        if slot not in TIME_SLOT_KEYS or self.store.get(task_id) is None:
            return
        self._commit_pending_edit()
        self._highlight_time_target(None)
        self._hide_drop_indicators()
        if self.store.move_task(task_id, time_slot=slot, before_id=before_id):
            self.refresh()

    def _ddl_text(self, due: str, full: bool = False) -> tuple[str, str] | None:
        """返回 (DDL 文案, 颜色)；日期非法返回 None。full=True 时显示完整日期。"""
        diff = days_until(due)
        d = parse_iso_date(due)
        if diff is None or d is None:
            return None
        if full:
            label = due
        elif d.year == date.today().year:
            label = d.strftime("%m-%d")
        else:
            label = d.strftime("%Y-%m-%d")
        if diff < 0:
            return self._plural_t("ddl_overdue", -diff, date=label), DANGER
        if diff == 0:
            return self._t("ddl_today", date=label), "#FFB454"
        if diff <= 3:
            return self._plural_t("ddl_remaining", diff, date=label), "#FFB454"
        return self._plural_t("ddl_remaining", diff, date=label), "#8AB4FF"

    def _ddl_chip_info(self, task: dict) -> tuple[str, str]:
        """任务下方 DDL 小标签的文案与颜色。"""
        due = task.get("due") or ""
        if not due:
            return self._t("chip_add_ddl"), SUBTLE
        info = self._ddl_text(due, full=False)
        if info is None:
            return self._t("chip_add_ddl"), SUBTLE
        return info

    def _build_row(self, task: dict, parent: tk.Frame | None = None,
                   base_bg: str | None = None, draggable: bool = False,
                   show_origin: bool = False):
        done = bool(task["done"])
        accent = self._section_accent()
        priority = _clamp_priority(task.get("priority", 1))
        row_parent = parent if parent is not None else self.inner
        parent_bg = base_bg if base_bg is not None else BG
        normal_bg = self._priority_bg(priority, done=done, base=base_bg)
        hover_bg = self._priority_bg(priority, hover=True, done=done, base=base_bg)
        drag_bg = _blend(normal_bg, "#FFFFFF", 0.10)

        # 圆角任务方块：Canvas 画圆角底色，content 里放内容
        row = RoundedRow(row_parent, parent_bg=parent_bg, fill=normal_bg)
        row.pack(fill="x", padx=(4, 2), pady=2)
        content = row.content
        content.grid_columnconfigure(1, weight=1)

        cb = tk.Canvas(content, width=22, height=22, bg=normal_bg, highlightthickness=0, bd=0,
                       cursor="hand2")
        cb.grid(row=0, column=0, padx=(8, 6), pady=5, sticky="n")
        self._draw_checkbox(cb, done, accent)
        cb.bind("<Button-1>", lambda e, tid=task["id"]: self._toggle(tid))
        cb.bind("<Enter>", lambda e, c=cb: self._draw_checkbox(c, done, accent, hover=True), add="+")
        cb.bind("<Leave>", lambda e, c=cb: self._draw_checkbox(c, done, accent, hover=False), add="+")

        editing = self._editing_id == task["id"] and not done
        hover_widgets: list = [cb]
        if editing:
            entry = tk.Entry(
                content, bg=FIELD, fg=TEXT, insertbackground=TEXT, relief="flat",
                highlightthickness=1, highlightbackground=accent,
                highlightcolor=accent, font=self.ft_task,
            )
            entry.grid(row=0, column=1, sticky="we", pady=5, padx=(0, 4))
            entry.insert(0, task["text"])
            entry.bind("<Return>", lambda e, en=entry, tid=task["id"]: self._on_edit_enter(en, tid))
            entry.bind("<Escape>", lambda e: self._on_edit_escape())
            entry.bind("<FocusOut>", lambda e, en=entry, tid=task["id"]: self._commit_edit(en, tid))
            self._edit_entry = entry
            self._cancel_job("_edit_job")
            try:
                self._edit_job = self.after(1, lambda en=entry: self._focus_edit(en))
            except tk.TclError:
                self._edit_job = None
        else:
            mid = tk.Frame(content, bg=normal_bg)
            mid.grid(row=0, column=1, sticky="we", pady=3)
            lbl = tk.Label(
                mid, text=task["text"], bg=normal_bg, fg=SUBTLE if done else TEXT,
                font=self.ft_task_done if done else self.ft_task,
                justify="left", anchor="w", wraplength=self._wrap_width,
                cursor="fleur" if draggable else "",
            )
            lbl.pack(anchor="w", fill="x")
            lbl.bind("<Double-Button-1>", lambda e, tid=task["id"]: self._on_row_double_click(tid))
            self._wrap_labels.append(lbl)

            meta = tk.Frame(mid, bg=normal_bg)
            meta.pack(anchor="w", fill="x", pady=(1, 0))
            stars = StarRating(
                meta, priority, PRIORITY_COLORS, self.ft_star_small,
                on_change=lambda n, tid=task["id"]: self._set_task_priority(tid, n),
                bg=normal_bg, dim_color=_blend(normal_bg, "#FFFFFF", 0.20),
            )
            stars.pack(side="left")
            chip_text, chip_color = self._ddl_chip_info(task)
            ddl_chip = tk.Label(meta, text=chip_text, bg=normal_bg, fg=chip_color,
                                font=self.ft_tiny, cursor="hand2", padx=4, pady=1)
            ddl_chip.pack(side="left", padx=(8, 0))
            ddl_chip.bind("<Button-1>", lambda e, tid=task["id"]: self._open_ddl_panel(tid))
            ddl_chip.bind(
                "<Enter>",
                lambda e, w=ddl_chip, c=chip_color: w.configure(fg=_blend(c, "#FFFFFF", 0.35)),
                add="+",
            )
            ddl_chip.bind(
                "<Leave>",
                lambda e, w=ddl_chip, c=chip_color: w.configure(fg=c),
                add="+",
            )
            note = (task.get("note") or "").strip()
            if note:
                # 有备注时：在 DDL 那一行的下方单独显示一行备注预览，超长截断并省略
                preview = self._fit_note_preview(note, max(60, self._wrap_width))
                note_line = tk.Label(mid, text=preview, bg=normal_bg, fg="#A9B8D0",
                                     font=self.ft_small, anchor="w", justify="left",
                                     cursor="hand2")
                note_line.pack(anchor="w", fill="x", pady=(2, 1))
                note_line.bind("<Button-1>", lambda e, tid=task["id"]: self._open_task_detail(tid))
                note_line.bind(
                    "<Enter>", lambda e, w=note_line: w.configure(fg=TEXT), add="+",
                )
                note_line.bind(
                    "<Leave>", lambda e, w=note_line: w.configure(fg="#A9B8D0"), add="+",
                )
                self._note_labels.append((note_line, note, 0))
                hover_widgets += [mid, lbl, meta, stars, ddl_chip, note_line]
            else:
                note_text, note_color = self._note_chip_info(task)
                note_chip = tk.Label(meta, text=note_text, bg=normal_bg, fg=note_color,
                                     font=self.ft_tiny, cursor="hand2", padx=4, pady=1)
                note_chip.pack(side="left", padx=(6, 0))
                note_chip.bind("<Button-1>", lambda e, tid=task["id"]: self._open_task_detail(tid))
                note_chip.bind(
                    "<Enter>",
                    lambda e, w=note_chip, c=note_color: w.configure(fg=_blend(c, "#FFFFFF", 0.35)),
                    add="+",
                )
                note_chip.bind(
                    "<Leave>",
                    lambda e, w=note_chip, c=note_color: w.configure(fg=c),
                    add="+",
                )
                hover_widgets += [mid, lbl, meta, stars, ddl_chip, note_chip]
            if show_origin:
                sec_key = task.get("section", DEFAULT_SECTION)
                origin = tk.Label(meta, text=f"〔{self._section_label(sec_key)}〕",
                                  bg=normal_bg, fg=SECTION_COLORS.get(sec_key, DIM),
                                  font=self.ft_tiny)
                origin.pack(side="right")
                hover_widgets.append(origin)

        del_btn = tk.Label(content, text="✕", bg=normal_bg, fg=SUBTLE, font=self.ft_small,
                           cursor="hand2", padx=3)
        del_btn.grid(row=0, column=2, padx=(4, 6), pady=5, sticky="n")
        del_btn.bind("<Button-1>", lambda e, tid=task["id"]: self._delete(tid))
        del_btn.bind("<Enter>", lambda e, w=del_btn: w.configure(fg=DANGER))
        del_btn.bind("<Leave>", lambda e, w=del_btn: w.configure(fg=SUBTLE))
        hover_widgets.append(del_btn)

        # 悬停整行时浮起底色（圆角底色与内部控件同步变色）
        if not editing:
            def set_bg(color: str) -> None:
                row.set_fill(color)
                for w in hover_widgets:
                    try:
                        w.configure(bg=color)
                    except tk.TclError:
                        pass

            for w in [row, content] + hover_widgets:
                w.bind("<Enter>", lambda e, c=hover_bg: set_bg(c), add="+")
                w.bind("<Leave>", lambda e, c=normal_bg: set_bg(c), add="+")

            # 单击任务方块打开详情（延迟判定，避免和双击编辑冲突）；
            # 按时间布局下可拖动（同板块内调顺序，跨板块改时段）
            drag_handles = [row, content, mid, lbl, meta]
            for w in drag_handles:
                w.bind("<ButtonPress-1>",
                       lambda e, tid=task["id"], r=row, ap=set_bg, dr=draggable:
                       self._on_row_drag_start(e, tid, r, ap, normal_bg, drag_bg, dr),
                       add="+")
                w.bind("<B1-Motion>",
                       lambda e, tid=task["id"]: self._on_row_drag_motion(e, tid), add="+")
                w.bind("<ButtonRelease-1>",
                       lambda e, tid=task["id"]: self._on_row_drag_end(e, tid), add="+")
        return row

    def _draw_checkbox(self, canvas: tk.Canvas, done: bool, accent: str | None = None,
                       hover: bool = False) -> None:
        accent = accent or self._section_accent()
        try:
            canvas.delete("all")
        except tk.TclError:
            return
        if done:
            _rounded_rect(canvas, 3, 3, 19, 19, 5, fill=accent, outline=accent, width=1)
            canvas.create_text(11, 11, text="✓", fill="#0F1117", font=self.ft_check)
        else:
            outline = accent if hover else "#4A5266"
            _rounded_rect(canvas, 3, 3, 19, 19, 5, fill="", outline=outline,
                          width=2 if hover else 1.5)

    # ------------------------------------------------------------ 任务操作
    def _commit_pending_edit(self) -> None:
        """同步提交正在进行的行内编辑（若有），用于其他操作前的收尾。"""
        entry = self._edit_entry
        if entry is None:
            return
        try:
            text = entry.get().strip()
        except tk.TclError:
            text = ""
        tid = self._editing_id
        self._edit_entry = None
        self._editing_id = None
        if tid and text:
            self.store.set_text(tid, text)

    def _toggle(self, task_id: str) -> None:
        self._commit_pending_edit()
        self.store.toggle(task_id)
        self.refresh()

    def _delete(self, task_id: str) -> None:
        self._commit_pending_edit()
        self.store.delete(task_id)
        self.refresh()

    def _focus_edit(self, entry: tk.Entry | None) -> None:
        if entry is None:
            return
        try:
            self.lift()
            self.focus_force()
            entry.focus_set()
            entry.select_range(0, "end")
            entry.icursor("end")
        except tk.TclError:
            pass

    def _begin_edit(self, task_id: str) -> None:
        self._cancel_pending_click()
        task = self.store.get(task_id)
        if task is None or task["done"]:
            return
        self._commit_pending_edit()
        self._editing_id = task_id
        self._render_rows()
        self._focus_edit(self._edit_entry)

    def _commit_edit(self, entry: tk.Entry | None, task_id: str) -> None:
        if entry is None or entry is not self._edit_entry:
            return
        self._commit_pending_edit()
        self.refresh()

    def _on_edit_enter(self, entry: tk.Entry, task_id: str):
        self._commit_edit(entry, task_id)
        return "break"

    def _on_edit_escape(self):
        if self._edit_entry is not None:
            self._edit_entry = None
            self._editing_id = None
            self.refresh()
        return "break"

    def _clear_completed_ui(self) -> None:
        section = self.active_section()
        done, _total = self.store.stats(section=section)
        if done == 0:
            return
        label = self._section_label(section)
        prompt = self._t("confirm_clear_prompt", label=label, n=done)
        if not messagebox.askyesno(self._t("confirm_clear_title"), prompt, parent=self):
            return
        self.store.clear_completed(section=section)
        self._editing_id = None
        self.refresh()

    # ------------------------------------------------------------ 拖动与缩放
    def _on_drag_start(self, event) -> None:
        if self.store.settings["locked"]:
            return
        self._drag = (event.x_root - self.winfo_x(), event.y_root - self.winfo_y())

    def _on_drag_motion(self, event) -> None:
        if self._drag is None or self.store.settings["locked"]:
            return
        x = event.x_root - self._drag[0]
        y = event.y_root - self._drag[1]
        try:
            self.geometry(f"+{x}+{y}")
        except tk.TclError:
            pass

    def _on_drag_end(self, _event=None) -> None:
        if self._drag is None:
            return
        self._drag = None
        try:
            self.store.settings["x"] = self.winfo_x()
            self.store.settings["y"] = self.winfo_y()
            self.store.save()
        except (tk.TclError, OSError):
            pass

    def _on_resize_start(self, event) -> None:
        if self.store.settings["locked"]:
            return
        self._resize = (event.x_root, event.y_root, self.winfo_width(), self.winfo_height())

    def _on_resize_motion(self, event) -> None:
        if self._resize is None or self.store.settings["locked"]:
            return
        sx, sy, w, h = self._resize
        nw = int(min(MAX_WIDTH, max(MIN_WIDTH, w + event.x_root - sx)))
        nh = int(min(MAX_HEIGHT, max(MIN_HEIGHT, h + event.y_root - sy)))
        try:
            self.geometry(f"{nw}x{nh}")
        except tk.TclError:
            pass

    def _on_resize_end(self, _event=None) -> None:
        if self._resize is None:
            return
        self._resize = None
        try:
            self.store.settings["width"] = self.winfo_width()
            self.store.settings["height"] = self.winfo_height()
            self.store.save()
            self._refresh_stats()
        except (tk.TclError, OSError):
            pass

    def _reset_position(self) -> None:
        s = self.store.settings
        x, y = self._default_pos(int(s["width"]), int(s["height"]))
        s["x"], s["y"] = x, y
        try:
            self.geometry(f"+{x}+{y}")
        except tk.TclError:
            pass
        self.store.save()

    # ------------------------------------------------------------ 窗口层级
    def _hwnd(self):
        u = _user32()
        if u is None:
            return None
        if self._hwnd_cache:
            return self._hwnd_cache
        try:
            hwnd = u.GetAncestor(int(self.winfo_id()), GA_ROOT) or int(self.winfo_id())
            self._hwnd_cache = hwnd
            return hwnd
        except Exception:
            return None

    def _toggle_pin(self) -> None:
        current = self.store.settings["pin"]
        self._apply_pin("normal" if current == "top" else "top")

    def _set_pin_from_settings(self, mode: str) -> None:
        if mode == self.store.settings["pin"]:
            return
        self._apply_pin(mode)
        if self._settings_open:
            self._rebuild_settings_panel()

    def _apply_pin(self, pin: str, save: bool = True) -> None:
        s = self.store.settings
        if not self.ui_exists():
            return
        self._stop_bottom_timer()
        self._cancel_job("_bottom_kick_job")
        self._layer_mode = None
        s["pin"] = pin
        try:
            if pin == "top":
                self.attributes("-topmost", True)
                self.lift()
            elif pin == "normal":
                self.attributes("-topmost", False)
            else:
                # 桌面层：动态跟随“当前是否在看桌面”。
                #  - 桌面在前台（按 Win+D / 点击桌面空白处 / 正在操作挂件）：
                #    临时置顶并显示在壁纸和桌面图标之上；
                #  - 切到其他程序后：取消置顶并压到所有普通窗口之下，不遮挡工作窗口。
                # 说明：Windows 11 上把窗口 SetParent 进 Progman/WorkerW 不会被桌面
                # 合成器绘制（窗口会“消失”），单纯的 HWND_BOTTOM 又会在 Win+D 时被
                # 抬到最前的桌面盖住，所以改用这种前台感知的层级切换。
                self.attributes("-topmost", False)
                self._update_desktop_layer()
                self._start_bottom_timer()
        except tk.TclError:
            pass
        if save:
            self.store.save()
        self._refresh_stats()

    def _push_to_bottom(self) -> None:
        """把窗口移到 z 序最底部（不改变位置、大小与激活状态）。"""
        if not self.ui_exists():
            return
        u = _user32()
        if u is None:
            return
        try:
            hwnd = self._hwnd()
            if hwnd and self.winfo_viewable():
                u.SetWindowPos(hwnd, HWND_BOTTOM, 0, 0, 0, 0,
                               SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE)
        except Exception:
            pass

    def _desktop_foreground_state(self) -> str | None:
        """判断前台窗口归属：'desktop' 桌面/挂件自身，'other' 其他程序，None 未知。"""
        u = _user32()
        if u is None:
            return None
        try:
            import ctypes
            from ctypes import wintypes

            fg = u.GetForegroundWindow()
            if not fg:
                return None
            pid = wintypes.DWORD(0)
            u.GetWindowThreadProcessId(fg, ctypes.byref(pid))
            if int(pid.value) == os.getpid():
                return "desktop"  # 挂件自身（含它的对话框）在前台
            buf = ctypes.create_unicode_buffer(64)
            u.GetClassNameW(fg, buf, 64)
            if buf.value in DESKTOP_CLASSES:
                return "desktop"
            return "other"
        except Exception:
            return None

    def _update_desktop_layer(self) -> None:
        """按当前前台窗口调整桌面层挂件的层级（幂等，可频繁调用）。"""
        if not self.ui_exists():
            return
        state = self._desktop_foreground_state()
        try:
            topmost = str(self.attributes("-topmost")) == "1"
            if state == "desktop":
                if self._layer_mode != "front" or not topmost:
                    self.attributes("-topmost", True)
                    self.lift()
                    self._layer_mode = "front"
            elif state == "other":
                if self._layer_mode != "back" or topmost:
                    self.attributes("-topmost", False)
                    self._push_to_bottom()
                    self._layer_mode = "back"
                else:
                    self._push_to_bottom()
        except tk.TclError:
            pass

    def _on_any_click(self, _event=None) -> None:
        # 桌面层模式下点击挂件会把它激活为前台，需要立刻按“桌面在前台”处理
        if self.store.settings["pin"] == "desktop":
            self._schedule_once("_bottom_kick_job", self._kick_desktop_layer, 25)

    def _kick_desktop_layer(self) -> None:
        self._bottom_kick_job = None
        if self.store.settings["pin"] == "desktop" and self.ui_exists():
            self._update_desktop_layer()

    def _start_bottom_timer(self) -> None:
        self._stop_bottom_timer()
        try:
            self._bottom_job = self.after(DESKTOP_LAYER_POLL_MS, self._poll_desktop_layer)
        except tk.TclError:
            self._bottom_job = None

    def _stop_bottom_timer(self) -> None:
        if self._bottom_job is not None:
            try:
                self.after_cancel(self._bottom_job)
            except Exception:
                pass
            self._bottom_job = None

    def _poll_desktop_layer(self) -> None:
        self._bottom_job = None
        if not self.ui_exists():
            return
        if self.store.settings["pin"] != "desktop":
            return
        self._update_desktop_layer()
        try:
            self._bottom_job = self.after(DESKTOP_LAYER_POLL_MS, self._poll_desktop_layer)
        except tk.TclError:
            self._bottom_job = None

    # ------------------------------------------------------------ 锁定与设置
    def _toggle_lock(self) -> None:
        s = self.store.settings
        s["locked"] = not bool(s["locked"])
        self.store.save()
        self._refresh_stats()

    def _toggle_settings(self) -> None:
        if self._settings_open:
            self._close_settings()
        else:
            self._open_settings()

    def _open_settings(self) -> None:
        self._close_aux_panel()
        self._commit_pending_edit()
        self._settings_open = True
        self._build_settings_panel()

    def _close_settings(self) -> None:
        self._settings_open = False
        if self._settings_frame is not None:
            try:
                self._settings_frame.destroy()
            except tk.TclError:
                pass
            self._settings_frame = None
        self._lock_var = None
        self._show_done_var = None
        self._opacity_lbl = None
        self._opacity_slider = None
        self._flush_save()
        self.refresh()

    def _rebuild_settings_panel(self) -> None:
        if self._settings_open:
            self._build_settings_panel()

    def _add_toggle_row(self, parent, text: str, variable: tk.BooleanVar, command) -> tk.Frame:
        row = tk.Frame(parent, bg=PANEL)
        row.pack(fill="x", padx=14, pady=(2, 0))
        lbl = tk.Label(row, text=text, bg=PANEL, fg=TEXT, font=self.ft_small,
                       anchor="w", cursor="hand2")
        lbl.pack(side="left")
        sw = ToggleSwitch(row, variable, command, accent=self._section_accent(), bg=PANEL)
        sw.pack(side="right")
        lbl.bind("<Button-1>", lambda e, v=variable, c=command: (v.set(not bool(v.get())), c()))
        return row

    def _build_settings_panel(self) -> None:
        if not self.ui_exists():
            return
        if self._settings_frame is not None:
            try:
                self._settings_frame.destroy()
            except tk.TclError:
                pass
        self._opacity_lbl = None
        self._opacity_slider = None
        self._lock_var = None
        self._show_done_var = None
        accent = self._section_accent()

        f = tk.Frame(self.body, bg=PANEL)
        f.place(x=0, y=0, relwidth=1, relheight=1)
        f.lift()
        self._settings_frame = f

        head = tk.Frame(f, bg=PANEL)
        head.pack(fill="x", padx=14, pady=(6, 0))
        tk.Label(head, text=self._t("settings_title"), bg=PANEL, fg=TEXT,
                 font=self.ft_title, anchor="w").pack(side="left")
        done_btn = PillButton(head, self._t("settings_done"), self._close_settings, self.ft_btn,
                              bg=PANEL, width=50 if self._lang() == "en" else 46, height=26,
                              fg=accent, hover_fg=TEXT, hover_bg=FIELD, accent=accent)
        done_btn.set_state(active=True, active_color=accent)
        done_btn.pack(side="right")

        # 界面语言（中文 / English，切换后立即生效）
        lang_row = tk.Frame(head, bg=PANEL)
        lang_row.pack(side="right", padx=(0, 6))
        for code, label in (("zh", "中文"), ("en", "EN")):
            chip = OptionChip(
                lang_row, label, self._lang() == code, accent, self.ft_btn,
                command=lambda c=code: self._set_language(c), bg=PANEL, height=24,
            )
            chip.pack(side="left", padx=(0, 4))

        # 窗口位置（胶囊按钮自解释，不再单独占一行小标题）
        pin_row = tk.Frame(f, bg=PANEL)
        pin_row.pack(fill="x", padx=14, pady=(6, 0))
        for mode in ("top", "desktop", "normal"):
            chip = OptionChip(
                pin_row, i18n.pin_mode_label(self._lang(), mode),
                self.store.settings["pin"] == mode, accent, self.ft_btn,
                command=lambda m=mode: self._set_pin_from_settings(m), bg=PANEL,
                height=24 if self._lang() == "en" else 28,
            )
            chip.pack(side="left", padx=(0, 5))
        pin_hint = tk.Label(
            f, text=self._t("settings_pin_hint"),
            bg=PANEL, fg=SUBTLE, font=self.ft_small, anchor="w", justify="left",
            wraplength=max(120, int(self.store.settings["width"]) - 28),
        )
        pin_hint.pack(fill="x", padx=14, pady=(3, 0))

        # 透明度（标题与滑块同一行，节省纵向空间）
        op_row = tk.Frame(f, bg=PANEL)
        op_row.pack(fill="x", padx=14, pady=(6, 0))
        tk.Label(op_row, text=self._t("settings_opacity"), bg=PANEL, fg=SUBTLE,
                 font=self.ft_small, anchor="w",
                 width=8 if self._lang() == "en" else 5).pack(side="left")
        self._opacity_lbl = tk.Label(
            op_row, text=f"{int(round(self.store.settings['opacity'] * 100))}%",
            bg=PANEL, fg=TEXT, font=self.ft_small, width=4, anchor="e",
        )
        self._opacity_lbl.pack(side="right", padx=(6, 0))
        self._opacity_slider = OpacitySlider(
            op_row, self.store.settings["opacity"], self._on_opacity_value, self._flush_save,
            bg=PANEL, accent=accent,
        )
        self._opacity_slider.pack(side="left", fill="x", expand=True)

        # 窗口行为（自绘开关）
        self._lock_var = tk.BooleanVar(value=bool(self.store.settings["locked"]))
        self._add_toggle_row(f, self._t("settings_lock"), self._lock_var, self._on_lock_check)
        self._show_done_var = tk.BooleanVar(value=bool(self.store.settings["show_completed"]))
        self._add_toggle_row(f, self._t("settings_show_done"), self._show_done_var,
                             self._on_show_done_check)

        # 操作
        act = tk.Frame(f, bg=PANEL)
        act.pack(fill="x", padx=10, pady=(6, 2))
        self._label_button(act, self._t("settings_clear_done"), self._clear_completed_ui,
                           fg=DIM, hover=DANGER, bg=PANEL).pack(side="left", padx=3)
        self._label_button(act, self._t("settings_reset_pos"), self._reset_position,
                           fg=DIM, hover=accent, bg=PANEL).pack(side="left", padx=3)
        self._label_button(act, self._t("settings_quit"), self._quit_app,
                           fg=DIM, hover=DANGER, bg=PANEL).pack(side="right", padx=3)

    def _on_opacity_value(self, value) -> None:
        v = max(MIN_OPACITY, min(MAX_OPACITY, round(float(value), 2)))
        self.store.settings["opacity"] = v
        try:
            self.attributes("-alpha", v)
        except tk.TclError:
            pass
        if self._opacity_lbl is not None:
            try:
                self._opacity_lbl.configure(text=f"{int(round(v * 100))}%")
            except tk.TclError:
                pass
        self._schedule_save()

    def _schedule_save(self, delay: int = 450) -> None:
        if self._save_job is not None:
            try:
                self.after_cancel(self._save_job)
            except Exception:
                pass
        try:
            self._save_job = self.after(delay, self._flush_save)
        except tk.TclError:
            self._save_job = None

    def _flush_save(self) -> None:
        if self._save_job is not None:
            try:
                self.after_cancel(self._save_job)
            except Exception:
                pass
        self._save_job = None
        try:
            self.store.save()
        except OSError:
            pass

    def _on_lock_check(self) -> None:
        if self._lock_var is None:
            return
        self.store.settings["locked"] = bool(self._lock_var.get())
        self.store.save()
        self._refresh_stats()

    def _on_show_done_check(self) -> None:
        if self._show_done_var is None:
            return
        self.store.settings["show_completed"] = bool(self._show_done_var.get())
        self.store.save()
        self._render_rows()

    def _quit_app(self) -> None:
        if not messagebox.askyesno(self._t("confirm_quit_title"),
                                   self._t("confirm_quit_message"), parent=self):
            return
        try:
            self.store.save()
        except OSError:
            pass
        self.destroy()

    def _tick(self) -> None:
        self._tick_job = None
        if not self.ui_exists():
            return
        self._refresh_stats()
        try:
            self._tick_job = self.after(60000, self._tick)
        except tk.TclError:
            self._tick_job = None

    def destroy(self) -> None:
        self._stop_bottom_timer()
        self._cancel_job("_bottom_kick_job")
        for attr in ("_save_job", "_tick_job", "_inner_job", "_scroll_job", "_focus_job",
                     "_edit_job", "_rail_job", "_click_job"):
            self._cancel_job(attr)
        try:
            self.unbind_all("<MouseWheel>")
        except tk.TclError:
            pass
        super().destroy()


def _acquire_single_instance():
    """单实例互斥锁。已存在实例时返回 False；非 Windows 返回 None。"""
    if os.name != "nt":
        return None
    try:
        import ctypes

        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
        k32.CreateMutexW.restype = ctypes.c_void_p
        handle = k32.CreateMutexW(None, False, "Local\\DesktopPlanWidgetMutex")
        if not handle or ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
            return False
        return handle
    except Exception:
        return None


def main() -> None:
    mutex = _acquire_single_instance()
    if mutex is False:
        return
    app = PlanApp()
    app.mainloop()


if __name__ == "__main__":
    main()
