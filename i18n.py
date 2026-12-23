"""界面文案（中文 / English）。

界面文字集中放在这里，`todo_store` 与 `plan_widget` 共用同一套语言设置。
默认语言为中文；数据文件 settings.language 为 "en" 时切换为英文。
"""
from __future__ import annotations

DEFAULT_LANGUAGE = "zh"
SUPPORTED_LANGUAGES = ("zh", "en")

# ------------------------------------------------------------------ 界面文案
_STRINGS: dict[str, dict[str, str]] = {
    "zh": {
        "app_title": "计划表",
        "btn_lock": "锁定",
        "btn_locked": "已锁",
        "btn_settings": "设置",
        "btn_cancel": "取消",
        "btn_ok": "确定",
        "btn_save": "保存",
        "sort_title": "排序",
        "sort_priority": "重要程度",
        "sort_time": "按时间",
        "priority_title": "重要程度",
        "placeholder_ddl": "添加计划任务，回车后设 DDL",
        "placeholder_countdown": "输入名称，回车后选日期",
        "placeholder_add": "添加到{section}，按 Enter 确认",
        "pin_top_short": "置顶",
        "pin_desktop_short": "桌面",
        "pin_normal_short": "普通",
        "pin_top_mode": "始终置顶",
        "pin_desktop_mode": "桌面层",
        "pin_normal_mode": "普通窗口",
        "stats_done": " · {done}/{total} 已完成",
        "stats_ddl": " · {n} 个待截止",
        "stats_overdue": " · 逾期 {n}",
        "stats_countdown": " · {n} 个倒数日",
        "time_block_count": "{n} 项",
        "time_block_count_one": "{n} 项",
        "time_block_empty": "拖到这里 · 暂无安排",
        "chip_add_ddl": "＋ DDL",
        "chip_add_note": "＋ 备注",
        "note_fallback": "备注",
        "ddl_overdue": "DDL {date} · 已逾期 {n} 天",
        "ddl_overdue_one": "DDL {date} · 已逾期 1 天",
        "ddl_today": "DDL {date} · 今天截止",
        "ddl_remaining": "DDL {date} · 还剩 {n} 天",
        "ddl_remaining_one": "DDL {date} · 还剩 1 天",
        "countdown_today_word": "今天",
        "countdown_cap_future": "天后",
        "countdown_cap_upcoming": "天后",
        "countdown_cap_past": "天前",
        "countdown_cap_elapsed": "天",
        "countdown_phrase_today": "就是今天 · {date}",
        "countdown_phrase_future": "还有 {n} 天 · {date}",
        "countdown_phrase_future_one": "还有 1 天 · {date}",
        "countdown_phrase_past": "已过 {n} 天 · {date}",
        "countdown_phrase_past_one": "已过 1 天 · {date}",
        "countdown_phrase_elapsed": "已经 {n} 天 · {date}",
        "countdown_phrase_elapsed_one": "已经 1 天 · {date}",
        "countdown_phrase_upcoming": "还有 {n} 天开始 · {date}",
        "countdown_phrase_upcoming_one": "还有 1 天开始 · {date}",
        "countdown_new_title": "新建倒数日",
        "countdown_edit_title": "编辑倒数日 / 正数日",
        "detail_title": "事件详情",
        "detail_priority": "重要程度：{label}",
        "label_date": "日期",
        "label_name": "名称",
        "label_type": "类型",
        "label_content": "内容",
        "label_notes": "备注 / 详情",
        "detail_save_hint": "Ctrl+Enter 保存",
        "ddl_panel_title": "设置 DDL",
        "ddl_clear": "清除 DDL",
        "quick_today": "今天",
        "quick_tomorrow": "明天",
        "quick_3d": "3天后",
        "quick_7d": "7天后",
        "quick_30d": "30天后",
        "err_empty_content": "内容不能为空",
        "err_bad_date": "日期格式应为 YYYY-MM-DD，例如 2026-01-01",
        "err_empty_name": "请输入名称",
        "err_save_failed": "保存失败，请检查名称与日期",
        "confirm_clear_title": "清除已完成",
        "confirm_clear_prompt": "确定删除「{label}」中 {n} 项已完成任务吗？\n其他分区的任务不受影响。",
        "confirm_quit_title": "退出程序",
        "confirm_quit_message": "确定退出桌面计划表吗？\n所有数据均已自动保存。",
        "settings_title": "设置",
        "settings_done": "完成",
        "settings_pin_hint": "桌面层：显示桌面时可见，会被其他窗口盖住",
        "settings_opacity": "透明度",
        "settings_lock": "锁定位置和大小",
        "settings_show_done": "显示已完成任务",
        "settings_language": "语言",
        "settings_clear_done": "清除已完成",
        "settings_reset_pos": "回到右上角",
        "settings_quit": "退出程序",
        "section_tag": "〔{label}〕",
    },
    "en": {
        "app_title": "Planner",
        "btn_lock": "Lock",
        "btn_locked": "Locked",
        "btn_settings": "Settings",
        "btn_cancel": "Cancel",
        "btn_ok": "OK",
        "btn_save": "Save",
        "sort_title": "Sort",
        "sort_priority": "Priority",
        "sort_time": "By time",
        "priority_title": "Priority",
        "placeholder_ddl": "Add a task, Enter to set DDL",
        "placeholder_countdown": "Enter a name, then pick a date",
        "placeholder_add": "Add to {section}, press Enter",
        "pin_top_short": "Top",
        "pin_desktop_short": "Desk",
        "pin_normal_short": "Normal",
        "pin_top_mode": "Always on top",
        "pin_desktop_mode": "Desktop layer",
        "pin_normal_mode": "Normal",
        "stats_done": " · {done}/{total} done",
        "stats_ddl": " · {n} due",
        "stats_overdue": " · {n} overdue",
        "stats_countdown": " · {n} countdowns",
        "time_block_count": "{n} items",
        "time_block_count_one": "{n} item",
        "time_block_empty": "Drop here · nothing planned",
        "chip_add_ddl": "+ DDL",
        "chip_add_note": "+ Note",
        "note_fallback": "Note",
        "ddl_overdue": "DDL {date} · {n} days overdue",
        "ddl_overdue_one": "DDL {date} · 1 day overdue",
        "ddl_today": "DDL {date} · Due today",
        "ddl_remaining": "DDL {date} · {n} days left",
        "ddl_remaining_one": "DDL {date} · 1 day left",
        "countdown_today_word": "Today",
        "countdown_cap_future": "days left",
        "countdown_cap_upcoming": "days to go",
        "countdown_cap_past": "days ago",
        "countdown_cap_elapsed": "days",
        "countdown_phrase_today": "It's today · {date}",
        "countdown_phrase_future": "{n} days left · {date}",
        "countdown_phrase_future_one": "1 day left · {date}",
        "countdown_phrase_past": "{n} days ago · {date}",
        "countdown_phrase_past_one": "1 day ago · {date}",
        "countdown_phrase_elapsed": "{n} days since · {date}",
        "countdown_phrase_elapsed_one": "1 day since · {date}",
        "countdown_phrase_upcoming": "Starts in {n} days · {date}",
        "countdown_phrase_upcoming_one": "Starts in 1 day · {date}",
        "countdown_new_title": "New countdown",
        "countdown_edit_title": "Edit countdown",
        "detail_title": "Task details",
        "detail_priority": "Priority: {label}",
        "label_date": "Date",
        "label_name": "Name",
        "label_type": "Type",
        "label_content": "Content",
        "label_notes": "Notes / Details",
        "detail_save_hint": "Ctrl+Enter to save",
        "ddl_panel_title": "Set DDL",
        "ddl_clear": "Clear DDL",
        "quick_today": "Today",
        "quick_tomorrow": "Tomorrow",
        "quick_3d": "+3d",
        "quick_7d": "+7d",
        "quick_30d": "+30d",
        "err_empty_content": "Content cannot be empty",
        "err_bad_date": "Date must be YYYY-MM-DD, e.g. 2026-01-01",
        "err_empty_name": "Please enter a name",
        "err_save_failed": "Save failed — check the name and date",
        "confirm_clear_title": "Clear completed",
        "confirm_clear_prompt": "Delete all completed tasks in “{label}”?\nOther tabs are not affected.",
        "confirm_quit_title": "Exit",
        "confirm_quit_message": "Quit Planner?\nAll data is saved automatically.",
        "settings_title": "Settings",
        "settings_done": "Done",
        "settings_pin_hint": "Desktop layer: shown on the desktop, behind other windows",
        "settings_opacity": "Opacity",
        "settings_lock": "Lock position & size",
        "settings_show_done": "Show completed tasks",
        "settings_language": "Language",
        "settings_clear_done": "Clear completed",
        "settings_reset_pos": "Reset position",
        "settings_quit": "Quit",
        "section_tag": "[{label}]",
    },
}

# ------------------------------------------------------------------ 分区 / 星级 / 时段等映射
_SECTION_LABELS: dict[str, dict[str, str]] = {
    "zh": {
        "today": "今日待办",
        "plan": "长期计划",
        "memo": "备忘录",
        "ddl": "DDL汇总",
        "countdown": "倒数日",
    },
    "en": {
        "today": "Today",
        "plan": "Long-term",
        "memo": "Memo",
        "ddl": "DDLs",
        "countdown": "Countdown",
    },
}
# Tab 上使用的紧凑名称（英文下 5 个 Tab 并排才能放下）
_TAB_LABELS: dict[str, dict[str, str]] = {
    "zh": {
        "today": "今日待办",
        "plan": "长期计划",
        "memo": "备忘录",
        "ddl": "DDL汇总",
        "countdown": "倒数日",
    },
    "en": {
        "today": "Today",
        "plan": "Plans",
        "memo": "Memos",
        "ddl": "DDLs",
        "countdown": "Dates",
    },
}
_SHORT_TAB_LABELS: dict[str, dict[str, str]] = {
    "zh": {"today": "今日", "plan": "计划", "memo": "备忘", "ddl": "DDL", "countdown": "倒数"},
    "en": {"today": "Today", "plan": "Plan", "memo": "Memo", "ddl": "DDL", "countdown": "Dates"},
}
_PRIORITY_LABELS: dict[str, dict[int, str]] = {
    "zh": {1: "一般", 2: "较重要", 3: "重要", 4: "很重要", 5: "最重要"},
    "en": {1: "Low", 2: "Medium", 3: "High", 4: "Very High", 5: "Critical"},
}
_PIN_SHORT: dict[str, dict[str, str]] = {
    "zh": {"top": "置顶", "desktop": "桌面", "normal": "普通"},
    "en": {"top": "Top", "desktop": "Desk", "normal": "Normal"},
}
_PIN_MODE_KEYS: dict[str, dict[str, str]] = {
    "zh": {"top": "pin_top_mode", "desktop": "pin_desktop_mode", "normal": "pin_normal_mode"},
    "en": {"top": "pin_top_mode", "desktop": "pin_desktop_mode", "normal": "pin_normal_mode"},
}
_TIME_SLOT_LABELS: dict[str, dict[str, str]] = {
    "zh": {"morning": "上午", "afternoon": "下午", "evening": "晚上"},
    "en": {"morning": "Morning", "afternoon": "Afternoon", "evening": "Evening"},
}
_COUNTDOWN_MODE_LABELS: dict[str, dict[str, str]] = {
    "zh": {"down": "倒数日", "up": "正数日"},
    "en": {"down": "Countdown", "up": "Count-up"},
}
_EMPTY_MESSAGES: dict[str, dict[str, tuple[str, str]]] = {
    "zh": {
        "today": ("还没有今日待办，先添加一项吧", "当前没有待办，太棒了"),
        "plan": ("还没有长期计划，添加一条计划吧", "计划都完成了，真不错"),
        "memo": ("备忘录是空的，记点什么吧", "当前没有可显示的备忘录"),
        "ddl": ("还没有 DDL，在任务下方点「＋ DDL」设置截止日期", "当前没有待截止的 DDL"),
        "countdown": ("还没有倒数日，输入名称记录一个重要日子吧", "当前没有可显示的倒数日"),
    },
    "en": {
        "today": ("No tasks for today yet — add one!", "Nothing pending — nice work!"),
        "plan": ("No long-term plans yet — add one!", "All plans are done — great!"),
        "memo": ("Your memo is empty — jot something down!", "Nothing to show in Memo"),
        "ddl": ("No DDLs yet — tap “+ DDL” under a task to set a due date", "No pending DDLs"),
        "countdown": ("No countdowns yet — enter a name to save an important date", "Nothing to show in Countdown"),
    },
}
_WEEKDAYS: dict[str, list[str]] = {
    "zh": ["周一", "周二", "周三", "周四", "周五", "周六", "周日"],
    "en": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
}
_MONTHS: dict[str, list[str]] = {
    "zh": [f"{i}月" for i in range(1, 13)],
    "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
}


# ------------------------------------------------------------------ 访问函数
def normalize_language(value) -> str:
    """非法或未知语言回退为默认中文。"""
    return value if value in SUPPORTED_LANGUAGES else DEFAULT_LANGUAGE


def tr(lang: str, key: str, **kwargs) -> str:
    """按语言取文案并格式化；缺少键时回退中文，最后回退键名。"""
    lang = normalize_language(lang)
    template = _STRINGS[lang].get(key)
    if template is None:
        template = _STRINGS[DEFAULT_LANGUAGE].get(key, key)
    if kwargs:
        try:
            return template.format(**kwargs)
        except (KeyError, IndexError, ValueError):
            return template
    return template


def section_label(lang: str, key: str) -> str:
    labels = _SECTION_LABELS[normalize_language(lang)]
    return labels.get(key, labels["today"])


def tab_label(lang: str, key: str) -> str:
    labels = _TAB_LABELS[normalize_language(lang)]
    return labels.get(key, key)


def short_tab_label(lang: str, key: str) -> str:
    labels = _SHORT_TAB_LABELS[normalize_language(lang)]
    return labels.get(key, key)


def priority_label(lang: str, level: int) -> str:
    labels = _PRIORITY_LABELS[normalize_language(lang)]
    return labels.get(level, labels[1])


def pin_short_label(lang: str, mode: str) -> str:
    labels = _PIN_SHORT[normalize_language(lang)]
    return labels.get(mode, labels["top"])


def pin_mode_label(lang: str, mode: str) -> str:
    lang = normalize_language(lang)
    key = _PIN_MODE_KEYS[lang].get(mode, "pin_top_mode")
    return tr(lang, key)


def time_slot_label(lang: str, slot: str) -> str:
    labels = _TIME_SLOT_LABELS[normalize_language(lang)]
    return labels.get(slot, slot)


def countdown_mode_label(lang: str, mode: str) -> str:
    labels = _COUNTDOWN_MODE_LABELS[normalize_language(lang)]
    return labels.get(mode, labels["down"])


def empty_message(lang: str, section: str) -> tuple[str, str]:
    messages = _EMPTY_MESSAGES[normalize_language(lang)]
    return messages.get(section, messages["today"])


def weekday_name(lang: str, index: int) -> str:
    return _WEEKDAYS[normalize_language(lang)][index]


def month_name(lang: str, month: int) -> str:
    return _MONTHS[normalize_language(lang)][month - 1]
