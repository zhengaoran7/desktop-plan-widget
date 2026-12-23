"""数据层单元测试：python -m unittest discover -s tests -v"""
import json
import os
import shutil
import sys
import unittest
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from todo_store import (  # noqa: E402
    DEFAULT_SETTINGS,
    MAX_HEIGHT,
    MAX_OPACITY,
    MAX_WIDTH,
    MIN_HEIGHT,
    MIN_OPACITY,
    MIN_WIDTH,
    TodoStore,
)


TMP_ROOT = Path(__file__).resolve().parent.parent / ".test_tmp"


class TodoStoreTest(unittest.TestCase):
    def setUp(self):
        # 不使用 tempfile.TemporaryDirectory：它在 Windows 上会以 0o700 创建目录，
        # 在受限沙箱中会导致后续无法访问，这里用普通 mkdir。
        TMP_ROOT.mkdir(exist_ok=True)
        self.tmp_dir = TMP_ROOT / f"c{os.getpid()}_{uuid.uuid4().hex[:8]}"
        self.tmp_dir.mkdir()
        self.path = self.tmp_dir / "plan_data.json"
        self.store = TodoStore(self.path)

    def tearDown(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)
        try:
            TMP_ROOT.rmdir()
        except OSError:
            pass

    def test_add_and_persist(self):
        task = self.store.add_task("  写周报  ")
        self.assertIsNotNone(task)
        self.assertEqual(task["text"], "写周报")
        self.assertFalse(task["done"])
        self.assertTrue(self.path.exists())

        reloaded = TodoStore(self.path)
        self.assertEqual(len(reloaded.tasks), 1)
        self.assertEqual(reloaded.tasks[0]["text"], "写周报")
        self.assertEqual(reloaded.tasks[0]["id"], task["id"])

    def test_blank_text_rejected(self):
        self.assertIsNone(self.store.add_task(""))
        self.assertIsNone(self.store.add_task("   \t"))
        self.assertEqual(self.store.tasks, [])
        self.assertFalse(self.path.exists())

    def test_toggle_and_ordering(self):
        a = self.store.add_task("A")
        b = self.store.add_task("B")
        c = self.store.add_task("C")
        self.store.toggle(b["id"])

        ordered = self.store.visible_tasks(show_completed=True)
        self.assertEqual([t["text"] for t in ordered], ["A", "C", "B"])

        visible_active_only = self.store.visible_tasks(show_completed=False)
        self.assertEqual([t["text"] for t in visible_active_only], ["A", "C"])

        self.store.toggle(b["id"])
        ordered = self.store.visible_tasks(show_completed=True)
        self.assertEqual([t["text"] for t in ordered], ["A", "B", "C"])

        self.assertEqual(self.store.stats(), (0, 3))
        self.store.toggle(a["id"])
        self.assertEqual(self.store.stats(), (1, 3))

    def test_set_text(self):
        task = self.store.add_task("旧内容")
        self.store.set_text(task["id"], " 新内容 ")
        self.assertEqual(self.store.get(task["id"])["text"], "新内容")
        self.store.set_text(task["id"], "   ")
        self.assertEqual(self.store.get(task["id"])["text"], "新内容")
        self.store.set_text("不存在", "x")
        self.assertEqual(self.store.get(task["id"])["text"], "新内容")

    def test_delete(self):
        a = self.store.add_task("A")
        b = self.store.add_task("B")
        self.store.delete(a["id"])
        self.assertEqual([t["id"] for t in self.store.tasks], [b["id"]])
        reloaded = TodoStore(self.path)
        self.assertEqual([t["id"] for t in reloaded.tasks], [b["id"]])
        self.store.delete("不存在")  # 不报错

    def test_clear_completed(self):
        a = self.store.add_task("A")
        b = self.store.add_task("B")
        c = self.store.add_task("C")
        self.store.toggle(a["id"])
        self.store.toggle(c["id"])
        removed = self.store.clear_completed()
        self.assertEqual(removed, 2)
        self.assertEqual([t["id"] for t in self.store.tasks], [b["id"]])
        self.assertEqual(self.store.clear_completed(), 0)
        self.assertEqual(TodoStore(self.path).tasks[0]["id"], b["id"])

    def test_settings_sanitize(self):
        store = TodoStore(self.path)
        store.settings["opacity"] = 5  # 超出上限
        store.settings["pin"] = "weird"
        store.settings["width"] = 10
        store.settings["height"] = 99999
        store.settings["x"] = "abc"
        store.settings["y"] = None
        store._sanitize_settings()
        self.assertEqual(store.settings["opacity"], MAX_OPACITY)
        self.assertEqual(store.settings["pin"], DEFAULT_SETTINGS["pin"])
        self.assertEqual(store.settings["width"], MIN_WIDTH)
        self.assertEqual(store.settings["height"], MAX_HEIGHT)
        self.assertIsNone(store.settings["x"])
        self.assertIsNone(store.settings["y"])

        store.settings["opacity"] = -1
        store._sanitize_settings()
        self.assertEqual(store.settings["opacity"], MIN_OPACITY)

    def test_settings_persist_and_unknown_ignored(self):
        store = TodoStore(self.path)
        store.set_setting("opacity", 0.8)
        store.set_setting("pin", "desktop")
        store.set_setting("width", 400)
        store.set_setting("x", 100)
        store.set_setting("y", 200)
        with self.assertRaises(KeyError):
            store.set_setting("not_a_setting", 1)

        payload = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertIn("settings", payload)
        self.assertIn("tasks", payload)

        reloaded = TodoStore(self.path)
        self.assertAlmostEqual(reloaded.settings["opacity"], 0.8)
        self.assertEqual(reloaded.settings["pin"], "desktop")
        self.assertEqual(reloaded.settings["width"], 400)
        self.assertEqual(reloaded.settings["x"], 100)
        self.assertEqual(reloaded.settings["y"], 200)

    def test_language_setting_and_persistence(self):
        store = TodoStore(self.path)
        self.assertEqual(store.settings["language"], "zh")
        store.set_setting("language", "en")
        self.assertEqual(TodoStore(self.path).settings["language"], "en")

        # 非法语言回退为中文
        store.settings["language"] = "fr"
        store._sanitize_settings()
        self.assertEqual(store.settings["language"], "zh")

        # 旧数据没有 language 字段时默认中文
        self.path.write_text(
            json.dumps({"tasks": [], "settings": {"pin": "normal"}}), encoding="utf-8"
        )
        self.assertEqual(TodoStore(self.path).settings["language"], "zh")

    def test_corrupt_file_backed_up(self):
        self.path.write_text("{ not valid json", encoding="utf-8")
        store = TodoStore(self.path)
        self.assertEqual(store.tasks, [])
        self.assertEqual(store.settings, DEFAULT_SETTINGS)
        backup = self.path.with_name(self.path.name + ".broken")
        self.assertTrue(backup.exists())

    def test_bad_items_skipped_and_duplicate_ids_fixed(self):
        payload = {
            "tasks": [
                {"id": "dup", "text": "一", "done": False},
                {"id": "dup", "text": "二", "done": True},
                {"id": "x", "text": "   ", "done": False},
                "not-a-dict",
                {"id": "y", "text": "三"},
            ],
            "settings": {"pin": "normal", "opacity": "0.5"},
        }
        self.path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        store = TodoStore(self.path)
        self.assertEqual([t["text"] for t in store.tasks], ["一", "二", "三"])
        ids = [t["id"] for t in store.tasks]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(store.tasks[1]["done"])
        self.assertEqual(store.settings["pin"], "normal")
        self.assertAlmostEqual(store.settings["opacity"], 0.5)

    def test_limits_constants_sane(self):
        self.assertLess(MIN_WIDTH, MAX_WIDTH)
        self.assertLess(MIN_HEIGHT, MAX_HEIGHT)
        self.assertLess(MIN_OPACITY, MAX_OPACITY)

    def test_sections_isolated(self):
        t1 = self.store.add_task("今日一", section="today")
        p1 = self.store.add_task("计划一", section="plan")
        p2 = self.store.add_task("计划二", section="plan")
        m1 = self.store.add_task("备忘一", section="memo")
        self.assertEqual(t1["section"], "today")
        self.assertEqual(p1["section"], "plan")
        self.assertEqual(m1["section"], "memo")

        self.store.toggle(p1["id"])
        self.assertEqual(
            [t["text"] for t in self.store.visible_tasks(section="plan")], ["计划二", "计划一"]
        )
        self.assertEqual([t["text"] for t in self.store.visible_tasks(section="today")], ["今日一"])
        self.assertEqual([t["text"] for t in self.store.visible_tasks(section="memo")], ["备忘一"])
        self.assertEqual(
            [t["text"] for t in self.store.visible_tasks(show_completed=False, section="plan")],
            ["计划二"],
        )

        self.assertEqual(self.store.stats(section="today"), (0, 1))
        self.assertEqual(self.store.stats(section="plan"), (1, 2))
        self.assertEqual(self.store.stats(section="memo"), (0, 1))
        self.assertEqual(self.store.stats(), (1, 4))
        self.assertEqual(
            self.store.section_stats(),
            {"today": (0, 1), "plan": (1, 2), "memo": (0, 1)},
        )

        # 持久化后分区仍在
        reloaded = TodoStore(self.path)
        self.assertEqual(
            reloaded.section_stats(), {"today": (0, 1), "plan": (1, 2), "memo": (0, 1)}
        )

    def test_clear_completed_only_one_section(self):
        a = self.store.add_task("今日完成项", section="today")
        b = self.store.add_task("今日未完成项", section="today")
        c = self.store.add_task("计划完成项", section="plan")
        self.store.toggle(a["id"])
        self.store.toggle(c["id"])
        removed = self.store.clear_completed(section="today")
        self.assertEqual(removed, 1)
        self.assertEqual([t["text"] for t in self.store.tasks], ["今日未完成项", "计划完成项"])
        self.assertEqual(self.store.clear_completed(section="plan"), 1)
        self.assertEqual([t["text"] for t in self.store.tasks], ["今日未完成项"])
        self.assertEqual(self.store.clear_completed(), 0)

    def test_invalid_section_falls_back(self):
        task = self.store.add_task("X", section="unknown")
        self.assertEqual(task["section"], "today")
        store = TodoStore(self.path)
        store.settings["section"] = "nope"
        store._sanitize_settings()
        self.assertEqual(store.settings["section"], "today")

    def test_priority_default_set_and_clamp(self):
        a = self.store.add_task("普通任务")
        self.assertEqual(a["priority"], 1)
        b = self.store.add_task("重要任务", priority=4)
        self.assertEqual(b["priority"], 4)
        c = self.store.add_task("超范围", priority=99)
        self.assertEqual(c["priority"], 5)
        d = self.store.add_task("非法", priority="abc")
        self.assertEqual(d["priority"], 1)

        self.store.set_priority(b["id"], 2)
        self.assertEqual(self.store.get(b["id"])["priority"], 2)
        self.store.set_priority(b["id"], 0)
        self.assertEqual(self.store.get(b["id"])["priority"], 1)
        self.store.set_priority("不存在", 3)

        reloaded = TodoStore(self.path)
        self.assertEqual([t["priority"] for t in reloaded.tasks], [1, 1, 5, 1])

    def test_priority_descending_order(self):
        self.store.add_task("低", priority=1, section="today")
        self.store.add_task("高1", priority=5, section="today")
        c = self.store.add_task("中", priority=3, section="today")
        self.store.add_task("高2", priority=5, section="today")
        self.store.toggle(c["id"])
        ordered = self.store.visible_tasks(section="today")
        self.assertEqual([t["text"] for t in ordered], ["高1", "高2", "低", "中"])

        self.store.add_task("计划低", section="plan", priority=2)
        self.store.add_task("计划高", section="plan", priority=4)
        self.assertEqual(
            [t["text"] for t in self.store.visible_tasks(section="plan")], ["计划高", "计划低"]
        )
        self.store.add_task("备忘低", section="memo", priority=1)
        self.store.add_task("备忘高", section="memo", priority=5)
        self.assertEqual(
            [t["text"] for t in self.store.visible_tasks(section="memo")], ["备忘高", "备忘低"]
        )

    def test_time_slot_set_and_filter(self):
        a = self.store.add_task("上午事", section="today", time_slot="morning", priority=1)
        self.store.add_task("下午高", section="today", time_slot="afternoon", priority=4)
        self.store.add_task("下午低", section="today", time_slot="afternoon", priority=2)
        self.store.add_task("上午高", section="today", time_slot="morning", priority=5)
        self.store.add_task("晚上事", section="today", time_slot="evening")

        self.assertEqual(
            [t["text"] for t in self.store.visible_tasks(section="today", time_slot="morning")],
            ["上午高", "上午事"],
        )
        self.assertEqual(
            [t["text"] for t in self.store.visible_tasks(section="today", time_slot="afternoon")],
            ["下午高", "下午低"],
        )
        self.assertEqual(
            [t["text"] for t in self.store.visible_tasks(section="today", time_slot="evening")],
            ["晚上事"],
        )
        # 修改时段后重排
        self.assertTrue(self.store.set_time_slot(a["id"], "evening"))
        self.assertEqual(
            [t["text"] for t in self.store.visible_tasks(section="today", time_slot="evening")],
            ["上午事", "晚上事"],
        )
        self.assertFalse(self.store.set_time_slot(a["id"], "noon"))
        self.assertFalse(self.store.set_time_slot("不存在", "morning"))
        auto = self.store.add_task("自动时段")
        self.assertIn(auto["time_slot"], ("morning", "afternoon", "evening"))

        reloaded = TodoStore(self.path)
        self.assertEqual(reloaded.get(a["id"])["time_slot"], "evening")
        self.assertEqual(reloaded.settings["today_sort"], "priority")

    def test_slot_manual_order_ignores_priority(self):
        self.store.add_task("上午低", section="today", priority=1, time_slot="morning")
        self.store.add_task("上午高", section="today", priority=5, time_slot="morning")
        self.store.add_task("上午中", section="today", priority=3, time_slot="morning")
        # 按时间模式下板块内保持手动顺序，不按重要程度排序
        self.assertEqual(
            [t["text"] for t in self.store.slot_tasks("morning")],
            ["上午低", "上午高", "上午中"],
        )
        # visible_tasks 仍按重要程度降序（重要程度排序 / 其他分区使用）
        self.assertEqual(
            [t["text"] for t in self.store.visible_tasks(section="today", time_slot="morning")],
            ["上午高", "上午中", "上午低"],
        )

    def test_move_task_reorders_and_changes_slot(self):
        a = self.store.add_task("A", section="today", time_slot="morning")
        b = self.store.add_task("B", section="today", time_slot="morning")
        c = self.store.add_task("C", section="today", time_slot="morning")
        d = self.store.add_task("D", section="today", time_slot="afternoon")

        self.assertTrue(self.store.move_task(c["id"], time_slot="morning", before_id=a["id"]))
        self.assertEqual(
            [t["text"] for t in self.store.slot_tasks("morning")], ["C", "A", "B"]
        )
        self.assertTrue(self.store.move_task(a["id"], time_slot="morning", before_id=None))
        self.assertEqual(
            [t["text"] for t in self.store.slot_tasks("morning")], ["C", "B", "A"]
        )
        self.assertTrue(self.store.move_task(b["id"], time_slot="afternoon", before_id=d["id"]))
        self.assertEqual([t["text"] for t in self.store.slot_tasks("morning")], ["C", "A"])
        self.assertEqual([t["text"] for t in self.store.slot_tasks("afternoon")], ["B", "D"])
        self.assertEqual(self.store.get(b["id"])["time_slot"], "afternoon")
        self.assertFalse(self.store.move_task("不存在", time_slot="evening"))
        self.assertFalse(self.store.move_task(a["id"], time_slot="noon"))

        reloaded = TodoStore(self.path)
        self.assertEqual([t["text"] for t in reloaded.slot_tasks("morning")], ["C", "A"])
        self.assertEqual([t["text"] for t in reloaded.slot_tasks("afternoon")], ["B", "D"])

    def test_legacy_time_slot_and_today_sort_sanitize(self):
        payload = {
            "tasks": [
                {"id": "a", "text": "上午创建", "done": False, "created": "2026-01-01T09:00:00"},
                {"id": "b", "text": "下午创建", "done": False, "created": "2026-01-01T14:00:00"},
                {"id": "c", "text": "晚上创建", "done": False, "created": "2026-01-01T20:00:00"},
                {"id": "d", "text": "非法时段", "done": False, "time_slot": "noon"},
            ],
            "settings": {"today_sort": "whatever"},
        }
        self.path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        store = TodoStore(self.path)
        self.assertEqual(
            [t["time_slot"] for t in store.tasks[:3]], ["morning", "afternoon", "evening"]
        )
        self.assertIn(store.tasks[3]["time_slot"], ("morning", "afternoon", "evening"))
        self.assertEqual(store.settings["today_sort"], "priority")
        store.settings["today_sort"] = "time"
        store._sanitize_settings()
        self.assertEqual(store.settings["today_sort"], "time")

    def test_legacy_priority_missing_or_invalid(self):
        payload = {
            "tasks": [
                {"id": "a", "text": "无优先级字段", "done": False},
                {"id": "b", "text": "非法优先级", "done": False, "priority": "high"},
                {"id": "c", "text": "负数优先级", "done": False, "priority": -3},
                {"id": "d", "text": "超大优先级", "done": False, "priority": 42},
            ],
        }
        self.path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        store = TodoStore(self.path)
        self.assertEqual([t["priority"] for t in store.tasks], [1, 1, 1, 5])

    def test_due_setting_and_deadline_summary(self):
        a = self.store.add_task("较早截止低星", section="plan", priority=1)
        b = self.store.add_task("较早截止高星", section="today", priority=5)
        c = self.store.add_task("较晚截止", section="memo", priority=3)
        d = self.store.add_task("无截止日期", section="today", priority=5)
        e = self.store.add_task("已完成带DDL", section="plan", priority=2)

        self.assertTrue(self.store.set_due(a["id"], "2026-01-10"))
        self.assertTrue(self.store.set_due(b["id"], "2026-01-10"))
        self.assertTrue(self.store.set_due(c["id"], "2026-01-05"))
        self.assertTrue(self.store.set_due(e["id"], "2026-01-01"))
        self.store.toggle(e["id"])
        self.assertFalse(self.store.set_due(a["id"], "2026/01/10"))
        self.assertEqual(self.store.get(a["id"])["due"], "2026-01-10")
        self.assertEqual(self.store.get(d["id"])["due"], "")

        deadlines = self.store.deadline_tasks()
        self.assertEqual([t["text"] for t in deadlines], ["较晚截止", "较早截止高星", "较早截止低星"])
        # 包含已完成时也按日期排序，完成的放进池中
        all_deadlines = self.store.deadline_tasks(include_done=True)
        self.assertEqual(len(all_deadlines), 4)
        self.assertEqual(all_deadlines[0]["text"], "已完成带DDL")

        # 清除 DDL
        self.assertTrue(self.store.set_due(c["id"], ""))
        self.assertEqual(self.store.get(c["id"])["due"], "")
        self.assertEqual([t["text"] for t in self.store.deadline_tasks()], ["较早截止高星", "较早截止低星"])

        # add_task 直接带 due，且归一化非法日期为空
        t = self.store.add_task("直接带DDL", section="plan", due="2026-02-01")
        self.assertEqual(t["due"], "2026-02-01")
        t2 = self.store.add_task("非法日期", section="plan", due="bad")
        self.assertEqual(t2["due"], "")
        reloaded = TodoStore(self.path)
        self.assertEqual(reloaded.get(a["id"])["due"], "2026-01-10")
        self.assertEqual(reloaded.get(c["id"])["due"], "")

    def test_countdown_crud_parse_and_sort(self):
        from datetime import date

        today = date(2026, 1, 10)
        self.assertIsNone(self.store.add_countdown("", "2026-01-20"))
        self.assertIsNone(self.store.add_countdown("坏日期", "2026-13-40"))
        self.assertIsNone(self.store.add_countdown("格式不对", "2026/01/20"))

        a = self.store.add_countdown("春节", "2026-01-20", "down")
        b = self.store.add_countdown("入职纪念", "2025-12-01", "up")
        c = self.store.add_countdown("考试", "2026-01-12", "down")
        d = self.store.add_countdown("未来生日", "2026-02-01", "up")
        self.assertIsNotNone(a)
        self.assertEqual([x["mode"] for x in (a, b, c, d)], ["down", "up", "down", "up"])

        self.assertEqual(
            [x["title"] for x in self.store.sorted_countdowns(today)],
            ["考试", "春节", "入职纪念", "未来生日"],
        )

        from todo_store import countdown_display

        info_a = countdown_display(a, today)
        self.assertEqual(info_a["kind"], "future")
        self.assertEqual(info_a["number"], 10)
        self.assertEqual(info_a["prefix"], "还有")
        info_b = countdown_display(b, today)
        self.assertEqual(info_b["kind"], "elapsed")
        self.assertEqual(info_b["number"], 40)
        self.assertEqual(countdown_display({"date": "2026-01-10", "mode": "down"}, today)["kind"], "today")
        past = countdown_display({"date": "2026-01-07", "mode": "down"}, today)
        self.assertEqual((past["kind"], past["number"], past["prefix"]), ("past", 3, "已过"))
        up_future = countdown_display(d, today)
        self.assertEqual((up_future["kind"], up_future["number"]), ("upcoming", 22))

        # 编辑与切换类型
        self.assertTrue(self.store.update_countdown(a["id"], title="春节假期", date_str="2026-01-25", mode="up"))
        updated = self.store.get_countdown(a["id"])
        self.assertEqual((updated["title"], updated["date"], updated["mode"]), ("春节假期", "2026-01-25", "up"))
        self.assertFalse(self.store.update_countdown(a["id"], title="  "))
        self.assertFalse(self.store.update_countdown(a["id"], date_str="bad-date"))
        self.assertTrue(self.store.toggle_countdown_mode(a["id"]))
        self.assertEqual(self.store.get_countdown(a["id"])["mode"], "down")
        self.store.toggle_countdown_mode(a["id"])

        self.store.delete_countdown(c["id"])
        self.assertIsNone(self.store.get_countdown(c["id"]))
        self.assertEqual(len(self.store.countdowns), 3)

        reloaded = TodoStore(self.path)
        self.assertEqual([x["id"] for x in reloaded.countdowns], [a["id"], b["id"], d["id"]])
        self.assertEqual(reloaded.get_countdown(a["id"])["mode"], "up")

    def test_special_section_keys_allowed_in_settings_only(self):
        self.store.set_setting("section", "ddl", save=False)
        self.assertEqual(self.store.settings["section"], "ddl")
        self.store.set_setting("section", "countdown", save=False)
        self.assertEqual(self.store.settings["section"], "countdown")
        self.store.settings["section"] = "bad"
        self.store._sanitize_settings()
        self.assertEqual(self.store.settings["section"], "today")
        # 任务不能直接归属到聚合视图分区
        task = self.store.add_task("x", section="ddl")
        self.assertEqual(task["section"], "today")

    def test_task_note_and_countdown_note_persist(self):
        t = self.store.add_task("带备注任务")
        self.assertEqual(t["note"], "")
        self.store.set_note(t["id"], "第一行\n第二行详情")
        self.assertEqual(self.store.get(t["id"])["note"], "第一行\n第二行详情")
        self.store.set_note(t["id"], "   ")
        self.assertEqual(self.store.get(t["id"])["note"], "")
        self.store.set_note(t["id"], " 详情 ")
        self.assertEqual(self.store.get(t["id"])["note"], "详情")

        c = self.store.add_countdown("纪念日", "2026-05-01", "up", note="最初的备注")
        self.assertEqual(c["note"], "最初的备注")
        self.assertTrue(self.store.update_countdown(c["id"], note="更新后的备注"))
        self.assertEqual(self.store.get_countdown(c["id"])["note"], "更新后的备注")
        self.assertFalse(self.store.update_countdown("不存在", note="x"))
        self.assertTrue(self.store.update_countdown(c["id"], note=""))
        self.assertEqual(self.store.get_countdown(c["id"])["note"], "")

        t2 = self.store.add_task("直接带备注", note="初始化备注")
        self.assertEqual(t2["note"], "初始化备注")
        reloaded = TodoStore(self.path)
        self.assertEqual(reloaded.get(t["id"])["note"], "详情")
        self.assertEqual(reloaded.get(t2["id"])["note"], "初始化备注")

        # 旧数据没有 note 字段时默认空字符串
        payload = json.loads(self.path.read_text(encoding="utf-8"))
        for task in payload["tasks"]:
            task.pop("note", None)
        for cd in payload.get("countdowns", []):
            cd.pop("note", None)
        self.path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        legacy = TodoStore(self.path)
        self.assertTrue(all(t.get("note") == "" for t in legacy.tasks))
        self.assertTrue(all(c.get("note") == "" for c in legacy.countdowns))

    def test_legacy_file_without_section_migrates_to_today(self):
        payload = {
            "tasks": [
                {"id": "old1", "text": "旧任务", "done": False, "created": "2026-01-01T09:00:00"}
            ],
            "settings": {"x": 10, "y": 20, "pin": "top"},  # 旧数据没有 section 字段
        }
        self.path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        store = TodoStore(self.path)
        self.assertEqual(len(store.tasks), 1)
        self.assertEqual(store.tasks[0]["section"], "today")
        self.assertEqual(store.tasks[0]["priority"], 1)
        self.assertEqual(store.settings["section"], "today")
        self.assertEqual([t["text"] for t in store.visible_tasks(section="today")], ["旧任务"])
        self.assertEqual(store.stats(section="plan"), (0, 0))
        # 非法分区的任务加载时归入今日待办
        payload["tasks"][0]["section"] = "weird"
        self.path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        store2 = TodoStore(self.path)
        self.assertEqual(store2.tasks[0]["section"], "today")


if __name__ == "__main__":
    unittest.main()
