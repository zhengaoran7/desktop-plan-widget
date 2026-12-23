"""数据层：待办任务的读写与业务操作。

所有数据保存在单个 JSON 文件里（默认同目录 plan_data.json），
结构为 {"tasks": [...], "settings": {...}}，写入采用原子替换，避免损坏。
"""
from __future__ import annotations

import json
import os
import uuid
from datetime import date, datetime
from pathlib import Path

from i18n import DEFAULT_LANGUAGE, SUPPORTED_LANGUAGES, normalize_language

# 分区：(内部键, 显示名称)。顺序即界面 Tab 顺序
# 前三个是任务分区（任务带 section 字段）；后两个是聚合视图：
#   ddl       = 所有分区的截止日期汇总
#   countdown = 倒数日 / 正数日
TASK_SECTIONS: tuple[tuple[str, str], ...] = (
    ("today", "今日待办"),
    ("plan", "长期计划"),
    ("memo", "备忘录"),
)
SECTIONS: tuple[tuple[str, str], ...] = TASK_SECTIONS + (
    ("ddl", "DDL汇总"),
    ("countdown", "倒数日"),
)
SECTION_LABELS = dict(SECTIONS)
SECTION_KEYS = tuple(key for key, _label in SECTIONS)
TASK_SECTION_KEYS = tuple(key for key, _label in TASK_SECTIONS)
DEFAULT_SECTION = "today"

# 倒数日 / 正数日
COUNTDOWN_MODES = ("down", "up")
COUNTDOWN_MODE_LABELS = {"down": "倒数日", "up": "正数日"}
DEFAULT_COUNTDOWN_MODE = "down"


def parse_iso_date(value) -> date | None:
    """解析 YYYY-MM-DD 日期字符串，非法返回 None。"""
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        return datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        return None


def normalize_due(value) -> str:
    """把 DDL 统一成 YYYY-MM-DD；空值或非法值返回空字符串。"""
    d = parse_iso_date(value)
    return d.isoformat() if d else ""


def days_until(due, today: date | None = None) -> int | None:
    """距离 DDL 还有多少天（今天=0，逾期为负）；日期非法返回 None。"""
    d = parse_iso_date(due)
    if d is None:
        return None
    today = today or date.today()
    return (d - today).days


def countdown_display(item: dict, today: date | None = None) -> dict:
    """计算倒数日 / 正数日的展示文案。"""
    today = today or date.today()
    d = parse_iso_date(item.get("date"))
    mode = item.get("mode", DEFAULT_COUNTDOWN_MODE)
    if d is None:
        return {"kind": "invalid", "number": 0, "prefix": "", "unit": "", "date": "", "mode": mode}
    diff = (d - today).days
    if mode == "down":
        if diff > 0:
            return {"kind": "future", "number": diff, "prefix": "还有", "unit": "天",
                    "date": d.isoformat(), "mode": mode}
        if diff == 0:
            return {"kind": "today", "number": 0, "prefix": "", "unit": "",
                    "date": d.isoformat(), "mode": mode}
        return {"kind": "past", "number": -diff, "prefix": "已过", "unit": "天",
                "date": d.isoformat(), "mode": mode}
    # 正数日：已经过去的天数；若日期在未来则提示还有几天开始
    if diff <= 0:
        return {"kind": "elapsed", "number": -diff, "prefix": "已经", "unit": "天",
                "date": d.isoformat(), "mode": mode}
    return {"kind": "upcoming", "number": diff, "prefix": "还有", "unit": "天后开始",
            "date": d.isoformat(), "mode": mode}

# 重要程度：1~5 星，默认 1 星
DEFAULT_PRIORITY = 1
MAX_PRIORITY = 5
PRIORITY_LEVELS = (1, 2, 3, 4, 5)


def _clamp_priority(value) -> int:
    try:
        n = int(value)
    except (TypeError, ValueError):
        return DEFAULT_PRIORITY
    return max(1, min(MAX_PRIORITY, n))

DEFAULT_SETTINGS = {
    "x": None,              # 窗口左上角屏幕坐标，None 表示使用默认位置
    "y": None,
    "width": 328,
    "height": 480,
    "opacity": 0.96,        # 窗口不透明度 0.40 ~ 1.00
    "pin": "top",           # top=始终置顶 / desktop=桌面层 / normal=普通窗口
    "locked": False,        # 锁定后不可拖动、不可调整大小
    "show_completed": True, # 是否显示已完成任务
    "section": DEFAULT_SECTION,  # 当前选中的分区 Tab
    "today_sort": "priority",    # 今日待办排序：priority=重要程度 / time=按时间（上午/下午/晚上）
    "language": DEFAULT_LANGUAGE,  # 界面语言：zh=中文 / en=English
}

TODAY_SORT_MODES = ("priority", "time")
DEFAULT_TODAY_SORT = "priority"

# 今日待办按时间排列时的三个板块
TIME_SLOTS: tuple[tuple[str, str], ...] = (
    ("morning", "上午"),
    ("afternoon", "下午"),
    ("evening", "晚上"),
)
TIME_SLOT_LABELS = dict(TIME_SLOTS)
TIME_SLOT_KEYS = tuple(key for key, _label in TIME_SLOTS)
DEFAULT_TIME_SLOT = "morning"


def _slot_for_hour(hour: int) -> str:
    """按小时给出默认时段：5~12 上午，12~18 下午，其余晚上。"""
    hour = int(hour) % 24
    if 5 <= hour < 12:
        return "morning"
    if 12 <= hour < 18:
        return "afternoon"
    return "evening"


def _slot_from_created(created) -> str:
    """旧数据没有 time_slot 时，根据创建时间推断时段。"""
    if created:
        try:
            return _slot_for_hour(datetime.fromisoformat(str(created)).hour)
        except (ValueError, TypeError):
            pass
    return _slot_for_hour(datetime.now().hour)

PIN_MODES = ("top", "desktop", "normal")

MIN_WIDTH = 240
MAX_WIDTH = 900
MIN_HEIGHT = 260
MAX_HEIGHT = 1400
MIN_OPACITY = 0.40
MAX_OPACITY = 1.00


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


class TodoStore:
    """待办清单的数据仓库。"""

    def __init__(self, path: str | os.PathLike):
        self.path = Path(path)
        self.tasks: list[dict] = []
        self.countdowns: list[dict] = []
        self.settings: dict = dict(DEFAULT_SETTINGS)
        self._load()

    # ---------------- 持久化 ----------------
    def _load(self) -> None:
        if not self.path.exists():
            return
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            # 文件损坏时保留备份并重新开始，避免程序打不开
            try:
                self.path.replace(self.path.with_name(self.path.name + ".broken"))
            except OSError:
                pass
            return
        if not isinstance(raw, dict):
            return

        tasks = raw.get("tasks", [])
        if isinstance(tasks, list):
            used_ids: set[str] = set()
            for item in tasks:
                if not isinstance(item, dict):
                    continue
                text = item.get("text")
                if not isinstance(text, str) or not text.strip():
                    continue
                task_id = str(item.get("id") or "")
                if not task_id or task_id in used_ids:
                    task_id = self._new_id(used_ids)
                used_ids.add(task_id)
                # 旧数据没有 section 字段时归入“今日待办”，保证向后兼容；
                # 任务只能属于 today / plan / memo 三个任务分区
                section = item.get("section")
                if section not in TASK_SECTION_KEYS:
                    section = DEFAULT_SECTION
                # 旧数据没有 time_slot 时按创建时间推断时段
                time_slot = item.get("time_slot")
                if time_slot not in TIME_SLOT_KEYS:
                    time_slot = _slot_from_created(item.get("created"))
                self.tasks.append(
                    {
                        "id": task_id,
                        "text": text,
                        "done": bool(item.get("done", False)),
                        "section": section,
                        "priority": _clamp_priority(item.get("priority", DEFAULT_PRIORITY)),
                        "time_slot": time_slot,
                        "due": normalize_due(item.get("due")),
                        "note": str(item.get("note") or "").strip(),
                        "created": str(item.get("created") or _now()),
                    }
                )

        # 倒数日 / 正数日
        raw_cd = raw.get("countdowns", [])
        if isinstance(raw_cd, list):
            used_cids: set[str] = set()
            for item in raw_cd:
                if not isinstance(item, dict):
                    continue
                title = item.get("title")
                if not isinstance(title, str) or not title.strip():
                    continue
                d = parse_iso_date(item.get("date"))
                if d is None:
                    continue
                cid = str(item.get("id") or "")
                if not cid or cid in used_cids:
                    cid = self._new_cid(used_cids)
                used_cids.add(cid)
                mode = item.get("mode")
                if mode not in COUNTDOWN_MODES:
                    mode = DEFAULT_COUNTDOWN_MODE
                self.countdowns.append(
                    {
                        "id": cid,
                        "title": title.strip(),
                        "date": d.isoformat(),
                        "mode": mode,
                        "note": str(item.get("note") or "").strip(),
                        "created": str(item.get("created") or _now()),
                    }
                )

        settings = raw.get("settings", {})
        if isinstance(settings, dict):
            for key in DEFAULT_SETTINGS:
                if key in settings:
                    self.settings[key] = settings[key]
        self._sanitize_settings()

    def _sanitize_settings(self) -> None:
        s = self.settings
        try:
            s["opacity"] = round(
                min(MAX_OPACITY, max(MIN_OPACITY, float(s["opacity"]))), 2
            )
        except (TypeError, ValueError):
            s["opacity"] = DEFAULT_SETTINGS["opacity"]

        if s["pin"] not in PIN_MODES:
            s["pin"] = DEFAULT_SETTINGS["pin"]

        s["locked"] = bool(s["locked"])
        s["show_completed"] = bool(s["show_completed"])

        for key, lo, hi in (("width", MIN_WIDTH, MAX_WIDTH), ("height", MIN_HEIGHT, MAX_HEIGHT)):
            try:
                s[key] = int(min(hi, max(lo, int(s[key]))))
            except (TypeError, ValueError):
                s[key] = DEFAULT_SETTINGS[key]

        for key in ("x", "y"):
            try:
                s[key] = None if s[key] is None else int(s[key])
            except (TypeError, ValueError):
                s[key] = None

        if s.get("section") not in SECTION_KEYS:
            s["section"] = DEFAULT_SECTION
        if s.get("today_sort") not in TODAY_SORT_MODES:
            s["today_sort"] = DEFAULT_TODAY_SORT
        if s.get("language") not in SUPPORTED_LANGUAGES:
            s["language"] = DEFAULT_LANGUAGE
        else:
            s["language"] = normalize_language(s["language"])

    def save(self) -> None:
        """原子写入：先写临时文件再替换。"""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"tasks": self.tasks, "countdowns": self.countdowns, "settings": self.settings}
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self.path)

    # ---------------- 任务操作 ----------------
    def _new_id(self, used: set[str] | None = None) -> str:
        used = used or set()
        while True:
            candidate = uuid.uuid4().hex[:8]
            if candidate not in used and all(t["id"] != candidate for t in self.tasks):
                return candidate

    def get(self, task_id: str) -> dict | None:
        for task in self.tasks:
            if task["id"] == task_id:
                return task
        return None

    def add_task(self, text: str, section: str = DEFAULT_SECTION,
                 priority: int = DEFAULT_PRIORITY,
                 time_slot: str | None = None, due: str | None = None,
                 note: str = "") -> dict | None:
        text = (text or "").strip()
        if not text:
            return None
        if section not in TASK_SECTION_KEYS:
            section = DEFAULT_SECTION
        if time_slot not in TIME_SLOT_KEYS:
            # 未指定时段时按当前钟点落到上午 / 下午 / 晚上
            time_slot = _slot_for_hour(datetime.now().hour)
        task = {
            "id": self._new_id(),
            "text": text,
            "done": False,
            "section": section,
            "priority": _clamp_priority(priority),
            "time_slot": time_slot,
            "due": normalize_due(due),
            "note": str(note or "").strip(),
            "created": _now(),
        }
        self.tasks.append(task)
        self.save()
        return task

    def set_note(self, task_id: str, note: str) -> None:
        """设置任务备注 / 详情（支持多行，空字符串表示清空）。"""
        task = self.get(task_id)
        if task is None:
            return
        value = str(note or "").strip()
        if task.get("note", "") != value:
            task["note"] = value
            self.save()

    def set_due(self, task_id: str, due) -> bool:
        """设置或清除任务截止日期（DDL）。due 为空表示清除；格式非法返回 False。"""
        task = self.get(task_id)
        if task is None:
            return False
        if due in (None, ""):
            value = ""
        else:
            parsed = parse_iso_date(due)
            if parsed is None:
                return False
            value = parsed.isoformat()
        if task.get("due", "") != value:
            task["due"] = value
            self.save()
        return True

    def deadline_tasks(self, include_done: bool = False) -> list[dict]:
        """DDL 汇总：所有分区中带截止日期的任务，按 DDL 升序、同日期按重要程度降序。"""
        result = [
            t for t in self.tasks
            if t.get("due") and parse_iso_date(t.get("due")) is not None
            and (include_done or not t["done"])
        ]
        # 稳定排序：先按重要程度（次要），再按截止日期（主要）
        result.sort(key=lambda t: -_clamp_priority(t.get("priority", DEFAULT_PRIORITY)))
        result.sort(key=lambda t: t.get("due", ""))
        return result

    def set_priority(self, task_id: str, priority: int) -> None:
        task = self.get(task_id)
        if task is None:
            return
        value = _clamp_priority(priority)
        if task.get("priority", DEFAULT_PRIORITY) != value:
            task["priority"] = value
            self.save()

    def set_time_slot(self, task_id: str, time_slot: str) -> bool:
        """修改任务所属时段（上午 / 下午 / 晚上）。非法时段返回 False。"""
        task = self.get(task_id)
        if task is None or time_slot not in TIME_SLOT_KEYS:
            return False
        if task.get("time_slot", DEFAULT_TIME_SLOT) != time_slot:
            task["time_slot"] = time_slot
            self.save()
        return True

    def toggle(self, task_id: str) -> None:
        task = self.get(task_id)
        if task is not None:
            task["done"] = not task["done"]
            self.save()

    def set_text(self, task_id: str, text: str) -> None:
        text = (text or "").strip()
        task = self.get(task_id)
        if task is not None and text:
            task["text"] = text
            self.save()

    def delete(self, task_id: str) -> None:
        before = len(self.tasks)
        self.tasks = [t for t in self.tasks if t["id"] != task_id]
        if len(self.tasks) != before:
            self.save()

    def clear_completed(self, section: str | None = None) -> int:
        """清除已完成任务；section 为 None 时清除所有分区，否则只清指定分区。"""
        before = len(self.tasks)
        if section is None:
            self.tasks = [t for t in self.tasks if not t["done"]]
        else:
            self.tasks = [
                t for t in self.tasks
                if not (t["done"] and t.get("section", DEFAULT_SECTION) == section)
            ]
        removed = before - len(self.tasks)
        if removed:
            self.save()
        return removed

    def visible_tasks(self, show_completed: bool = True, section: str | None = None,
                      time_slot: str | None = None) -> list[dict]:
        """返回可见任务：未完成在前、已完成沉底，同组内按重要程度从高到低（同星级保持创建顺序）。

        section 为 None 时返回全部分区；time_slot 不为 None 时只保留该时段（上午/下午/晚上）的任务。
        """
        if section is None:
            pool = self.tasks
        else:
            pool = [t for t in self.tasks if t.get("section", DEFAULT_SECTION) == section]
        if time_slot is not None:
            pool = [t for t in pool if t.get("time_slot", DEFAULT_TIME_SLOT) == time_slot]
        active = [t for t in pool if not t["done"]]
        done = [t for t in pool if t["done"]]
        # Python 排序稳定：同星级任务保持原本的创建顺序
        active.sort(key=lambda t: -_clamp_priority(t.get("priority", DEFAULT_PRIORITY)))
        done.sort(key=lambda t: -_clamp_priority(t.get("priority", DEFAULT_PRIORITY)))
        if not show_completed:
            return active
        return active + done

    def slot_tasks(self, time_slot: str, show_completed: bool = True,
                   section: str = DEFAULT_SECTION) -> list[dict]:
        """“按时间”模式下某个板块内的任务，按手动顺序（列表中的先后）排列，不按重要程度排序。

        未完成在前、已完成沉底；同组内保持任务列表里的相对顺序。
        """
        pool = [
            t for t in self.tasks
            if t.get("section", DEFAULT_SECTION) == section
            and t.get("time_slot", DEFAULT_TIME_SLOT) == time_slot
        ]
        active = [t for t in pool if not t["done"]]
        done = [t for t in pool if t["done"]]
        if not show_completed:
            return active
        return active + done

    def move_task(self, task_id: str, time_slot: str | None = None,
                  before_id: str | None = None) -> bool:
        """拖动排序：把任务移动到指定时段，并放到 before_id 之前（None 表示放到最后）。

        任务在列表中的先后顺序就是同一时段板块内的手动显示顺序。
        """
        task = self.get(task_id)
        if task is None:
            return False
        if time_slot is not None and time_slot not in TIME_SLOT_KEYS:
            return False
        if before_id == task_id:
            before_id = None
        if time_slot is not None:
            task["time_slot"] = time_slot
        self.tasks = [t for t in self.tasks if t["id"] != task_id]
        if before_id is not None:
            idx = next((i for i, t in enumerate(self.tasks) if t["id"] == before_id), None)
            if idx is None:
                self.tasks.append(task)
            else:
                self.tasks.insert(idx, task)
        else:
            self.tasks.append(task)
        self.save()
        return True

    def stats(self, section: str | None = None) -> tuple[int, int]:
        """返回 (已完成数, 总数)；section 为 None 时统计全部分区。"""
        if section is None:
            pool = self.tasks
        else:
            pool = [t for t in self.tasks if t.get("section", DEFAULT_SECTION) == section]
        total = len(pool)
        done = sum(1 for t in pool if t["done"])
        return done, total

    def section_stats(self) -> dict[str, tuple[int, int]]:
        """返回每个任务分区的 (已完成数, 总数)，按 TASK_SECTIONS 顺序。"""
        counts = {key: [0, 0] for key in TASK_SECTION_KEYS}
        for t in self.tasks:
            sec = t.get("section", DEFAULT_SECTION)
            if sec not in counts:
                sec = DEFAULT_SECTION
            counts[sec][1] += 1
            if t["done"]:
                counts[sec][0] += 1
        return {key: (value[0], value[1]) for key, value in counts.items()}

    # ---------------- 倒数日 / 正数日 ----------------
    def _new_cid(self, used: set[str] | None = None) -> str:
        used = used or set()
        while True:
            candidate = uuid.uuid4().hex[:8]
            if candidate not in used and all(c["id"] != candidate for c in self.countdowns):
                return candidate

    def get_countdown(self, cid: str) -> dict | None:
        for item in self.countdowns:
            if item["id"] == cid:
                return item
        return None

    def add_countdown(self, title: str, date_str, mode: str = DEFAULT_COUNTDOWN_MODE,
                      note: str = "") -> dict | None:
        title = (title or "").strip()
        d = parse_iso_date(date_str)
        if not title or d is None:
            return None
        if mode not in COUNTDOWN_MODES:
            mode = DEFAULT_COUNTDOWN_MODE
        item = {
            "id": self._new_cid(),
            "title": title,
            "date": d.isoformat(),
            "mode": mode,
            "note": str(note or "").strip(),
            "created": _now(),
        }
        self.countdowns.append(item)
        self.save()
        return item

    def update_countdown(self, cid: str, title: str | None = None,
                         date_str=None, mode: str | None = None,
                         note: str | None = None) -> bool:
        item = self.get_countdown(cid)
        if item is None:
            return False
        changed = False
        if title is not None:
            title = title.strip()
            if not title:
                return False
            if title != item["title"]:
                item["title"] = title
                changed = True
        if date_str is not None:
            d = parse_iso_date(date_str)
            if d is None:
                return False
            if d.isoformat() != item["date"]:
                item["date"] = d.isoformat()
                changed = True
        if mode is not None:
            if mode not in COUNTDOWN_MODES:
                return False
            if mode != item["mode"]:
                item["mode"] = mode
                changed = True
        if note is not None:
            value = str(note).strip()
            if value != item.get("note", ""):
                item["note"] = value
                changed = True
        if changed:
            self.save()
        return True

    def toggle_countdown_mode(self, cid: str) -> bool:
        item = self.get_countdown(cid)
        if item is None:
            return False
        item["mode"] = "up" if item.get("mode", DEFAULT_COUNTDOWN_MODE) == "down" else "down"
        self.save()
        return True

    def delete_countdown(self, cid: str) -> None:
        before = len(self.countdowns)
        self.countdowns = [c for c in self.countdowns if c["id"] != cid]
        if len(self.countdowns) != before:
            self.save()

    def sorted_countdowns(self, today: date | None = None) -> list[dict]:
        """按与今天的距离排序：近期在前的倒数日 / 已经过几天在前的正数日优先。"""
        today = today or date.today()

        def metric(item: dict) -> tuple:
            d = parse_iso_date(item.get("date"))
            if d is None:
                return (9, 0, 0)
            diff = (d - today).days
            mode = item.get("mode", DEFAULT_COUNTDOWN_MODE)
            if mode == "down":
                if diff >= 0:
                    return (0, diff, 0)       # 倒数日：越近越前
                return (1, -diff, 1)          # 已过的倒数日：刚过的在前
            if diff <= 0:
                return (0, -diff, 0)          # 正数日：已开始，数得少的前
            return (1, diff, 1)               # 未来的正数日：越近的前

        return sorted(self.countdowns, key=metric)

    # ---------------- 设置 ----------------
    def set_setting(self, key: str, value, save: bool = True) -> None:
        if key not in DEFAULT_SETTINGS:
            raise KeyError(key)
        self.settings[key] = value
        self._sanitize_settings()
        if save:
            self.save()
