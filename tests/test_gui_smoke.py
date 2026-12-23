"""界面冒烟测试（窗口以隐藏状态创建，不会打扰桌面）。
运行：python -m unittest discover -s tests -v
"""
import os
import shutil
import sys
import unittest
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


TMP_ROOT = Path(__file__).resolve().parent.parent / ".test_tmp"


class GuiSmokeTest(unittest.TestCase):
    def setUp(self):
        # 不使用 tempfile.TemporaryDirectory：Windows 上 0o700 目录在受限沙箱中无法访问
        TMP_ROOT.mkdir(exist_ok=True)
        self._tmp_dir = TMP_ROOT / f"g{os.getpid()}_{uuid.uuid4().hex[:8]}"
        self._tmp_dir.mkdir()
        data_path = self._tmp_dir / "plan_data.json"
        try:
            import plan_widget

            self.app = plan_widget.PlanApp(data_path=data_path, show=False)
        except Exception as exc:  # tkinter 不可用时跳过
            shutil.rmtree(self._tmp_dir, ignore_errors=True)
            self.skipTest(f"无法创建 Tk 窗口: {exc}")

    def tearDown(self):
        try:
            self.app.destroy()
        except Exception:
            pass
        shutil.rmtree(self._tmp_dir, ignore_errors=True)
        try:
            TMP_ROOT.rmdir()
        except OSError:
            pass

    def test_add_toggle_delete(self):
        app = self.app
        app.update_idletasks()

        app._on_input_focus_in()
        app.input.delete(0, "end")
        app.input.insert(0, "任务一")
        app._add_from_entry()
        app.update()
        self.assertEqual([t["text"] for t in app.store.tasks], ["任务一"])
        self.assertEqual(app.input.get(), "")

        tid = app.store.tasks[0]["id"]
        app._toggle(tid)
        app.update()
        self.assertTrue(app.store.tasks[0]["done"])

        app._on_input_focus_in()
        app.input.insert(0, "任务二")
        app._add_from_entry()
        app.update()
        self.assertEqual(len(app.store.tasks), 2)
        self.assertIn("已完成", app.date_lbl.cget("text"))

        app._delete(tid)
        app.update()
        self.assertEqual([t["text"] for t in app.store.tasks], ["任务二"])

    def test_settings_panel_and_pin_modes(self):
        app = self.app
        app._open_settings()
        app.update()
        self.assertTrue(app._settings_open)
        self.assertIsNotNone(app._settings_frame)

        # 切换普通窗口 / 回到置顶
        app._set_pin_from_settings("normal")
        app.update()
        self.assertEqual(app.store.settings["pin"], "normal")
        app._set_pin_from_settings("top")
        app.update()
        self.assertEqual(app.store.settings["pin"], "top")
        self.assertEqual(str(app.attributes("-topmost")), "1")
        self.assertIsNone(app._bottom_job)

        # 桌面层：按前台窗口动态切换层级，且启动轮询定时器
        app._desktop_foreground_state = lambda: "other"
        app._set_pin_from_settings("desktop")
        app.update()
        self.assertEqual(app.store.settings["pin"], "desktop")
        self.assertEqual(str(app.attributes("-topmost")), "0")
        self.assertEqual(app._layer_mode, "back")
        self.assertIsNotNone(app._bottom_job)

        # 桌面在前台（Win+D / 点击桌面）时临时置顶，保证壁纸上可见
        app._desktop_foreground_state = lambda: "desktop"
        app._update_desktop_layer()
        app.update()
        self.assertEqual(str(app.attributes("-topmost")), "1")
        self.assertEqual(app._layer_mode, "front")

        # 切回其他应用后取消置顶并退回窗口下方
        app._desktop_foreground_state = lambda: "other"
        app._update_desktop_layer()
        app.update()
        self.assertEqual(str(app.attributes("-topmost")), "0")
        self.assertEqual(app._layer_mode, "back")

        app._set_pin_from_settings("top")
        app.update()
        self.assertEqual(app.store.settings["pin"], "top")
        self.assertEqual(str(app.attributes("-topmost")), "1")
        self.assertIsNone(app._bottom_job)

        # 显示已完成开关
        app._show_done_var.set(False)
        app._on_show_done_check()
        app.update()
        self.assertFalse(app.store.settings["show_completed"])

        # 透明度
        app._on_opacity_value(0.75)
        self.assertAlmostEqual(app.store.settings["opacity"], 0.75)
        self.assertEqual(app._opacity_lbl.cget("text"), "75%")
        self.assertIsNotNone(app._opacity_slider)
        app._opacity_slider.set_value(0.66)
        self.assertAlmostEqual(app.store.settings["opacity"], 0.75)
        app._close_settings()
        app.update()
        self.assertFalse(app._settings_open)
        self.assertIsNone(app._settings_frame)

        # 锁定
        app._toggle_lock()
        self.assertTrue(app.store.settings["locked"])
        self.assertEqual(app.lock_btn.cget("text"), "已锁")
        app._toggle_lock()
        self.assertFalse(app.store.settings["locked"])

    def test_inline_edit(self):
        app = self.app
        task = app.store.add_task("待修改")
        app.refresh()
        app.update()
        app._begin_edit(task["id"])
        app.update()
        entry = app._edit_entry
        self.assertIsNotNone(entry)
        entry.delete(0, "end")
        entry.insert(0, "已修改")
        app._on_edit_enter(entry, task["id"])
        app.update()
        self.assertEqual(app.store.get(task["id"])["text"], "已修改")
        self.assertIsNone(app._edit_entry)

        # 编辑中直接切换到另一个任务编辑，应先提交前者
        app._begin_edit(task["id"])
        app.update()
        entry = app._edit_entry
        entry.delete(0, "end")
        entry.insert(0, "再次修改")
        app._begin_edit(task["id"])
        app.update()
        self.assertEqual(app.store.get(task["id"])["text"], "再次修改")

    def test_sections_switch_and_isolation(self):
        app = self.app
        # 今日待办添加一条
        app._on_input_focus_in()
        app.input.insert(0, "今日任务")
        app._add_from_entry()
        app.update()

        # 切到长期计划
        app._switch_section("plan")
        app.update()
        self.assertEqual(app.store.settings["section"], "plan")
        self.assertEqual(app.active_section(), "plan")
        app._on_input_focus_out()
        self.assertIn("长期计划", app.input.get())
        app._on_input_focus_in()
        app.input.insert(0, "长期目标：学完 Python 异步")
        app._add_from_entry()
        app.update()
        self.assertEqual(app.store.tasks[-1]["section"], "plan")

        # 切到备忘录
        app._switch_section("memo")
        app.update()
        app._on_input_focus_in()
        app.input.insert(0, "门禁密码 1234")
        app._add_from_entry()
        app.update()
        self.assertEqual(app.store.tasks[-1]["section"], "memo")

        # Tab 上的未完成数量（徽标是否显示受窗口宽度控制，计数本身始终更新）
        self.assertEqual(app.tab_widgets["today"]._count, 1)
        self.assertEqual(app.tab_widgets["plan"]._count, 1)
        self.assertEqual(app.tab_widgets["memo"]._count, 1)
        self.assertTrue(app.tab_widgets["today"].cget("text").startswith("今日待办"))
        self.assertTrue(app.tab_widgets["plan"].cget("text").startswith("长期计划"))
        self.assertTrue(app.tab_widgets["memo"].cget("text").startswith("备忘录"))

        # 各分区任务互不串
        self.assertEqual([t["text"] for t in app.store.visible_tasks(section="today")], ["今日任务"])
        self.assertEqual(
            [t["text"] for t in app.store.visible_tasks(section="plan")], ["长期目标：学完 Python 异步"]
        )
        self.assertEqual([t["text"] for t in app.store.visible_tasks(section="memo")], ["门禁密码 1234"])

        # 当前分区（备忘录）的统计
        self.assertIn("0/1", app.date_lbl.cget("text"))
        app._switch_section("today")
        app.update()
        self.assertIn("0/1", app.date_lbl.cget("text"))

    def test_clear_completed_only_current_section(self):
        import plan_widget

        app = self.app
        t1 = app.store.add_task("今日完成项", section="today")
        app.store.add_task("今日未完成项", section="today")
        t3 = app.store.add_task("计划完成项", section="plan")
        app.store.toggle(t1["id"])
        app.store.toggle(t3["id"])
        app._switch_section("today")
        app.update()

        orig = plan_widget.messagebox.askyesno
        plan_widget.messagebox.askyesno = lambda *a, **k: True
        try:
            app._clear_completed_ui()
        finally:
            plan_widget.messagebox.askyesno = orig
        app.update()
        self.assertEqual(
            [t["text"] for t in app.store.tasks], ["今日未完成项", "计划完成项"]
        )

    def test_priority_colors_and_setting(self):
        import plan_widget

        app = self.app
        # 所选星数用于新添加的任务
        app._set_new_priority(5)
        self.assertEqual(app.new_priority_label.cget("text"), "最重要")
        app._on_input_focus_in()
        app.input.insert(0, "五颗星任务")
        app._add_from_entry()
        app.update()
        task = app.store.tasks[-1]
        self.assertEqual(task["priority"], 5)
        self.assertEqual(task["section"], "today")

        # 添加 1~4 星任务，五种重要程度的行底色应互不相同
        for p in (1, 2, 3, 4):
            app.store.add_task(f"任务{p}", priority=p)
        app.refresh()
        app.update()
        rows = list(app.inner.winfo_children())
        self.assertEqual(len(rows), 5)
        bgs = {r._fill for r in rows}  # 圆角任务方块的底色
        self.assertEqual(len(bgs), 5)
        self.assertEqual(bgs, {app._priority_bg(p) for p in range(1, 6)})

        # 行内星星点击 → 修改任务重要程度并持久化
        app._set_task_priority(task["id"], 2)
        app.update()
        self.assertEqual(app.store.get(task["id"])["priority"], 2)
        reloaded = plan_widget.TodoStore(app.data_path)
        reloaded_map = {t["id"]: t["priority"] for t in reloaded.tasks}
        self.assertEqual(reloaded_map[task["id"]], 2)
        # 越界星数自动收敛到 1~5
        app._set_new_priority(99)
        self.assertEqual(app._new_priority, 5)
        app._set_new_priority(-2)
        self.assertEqual(app._new_priority, 1)

    def test_time_layout_blocks_and_move(self):
        import plan_widget

        app = self.app
        a = app.store.add_task("上午低", section="today", priority=1, time_slot="morning")
        app.store.add_task("上午高", section="today", priority=4, time_slot="morning")
        app.store.add_task("下午事", section="today", priority=2, time_slot="afternoon")

        app._set_today_sort("time")
        app.update()
        self.assertEqual(app.store.settings["today_sort"], "time")
        self.assertTrue(app._sort_chips["time"]._selected)
        self.assertEqual(set(app._time_blocks.keys()), {"morning", "afternoon", "evening"})
        # 板块内按手动顺序（不按重要程度）
        self.assertEqual(
            [t["text"] for t in app._time_blocks["morning"]["tasks"]],
            ["上午低", "上午高"],
        )
        # 任务方块采用圆角容器
        rows = app._time_blocks["morning"]["rows"]
        self.assertEqual(len(rows), 2)
        self.assertIsInstance(rows[0][1], plan_widget.RoundedRow)
        # 左侧时间轴画布存在
        self.assertIsNotNone(app._rail_canvas)
        # 空的晚上板块也有拖放提示
        self.assertIsNotNone(app._time_blocks["evening"]["hint"])
        self.assertIsNotNone(app._time_blocks["evening"]["frame"])

        # 同板块内拖动排序：把“上午低”移到“上午高”后面
        app._move_task_to_slot(a["id"], "morning", before_id=None)
        app.update()
        self.assertEqual(
            [t["text"] for t in app._time_blocks["morning"]["tasks"]],
            ["上午高", "上午低"],
        )

        # 跨板块移动到晚上时段
        app._move_task_to_slot(a["id"], "evening")
        app.update()
        self.assertEqual(app.store.get(a["id"])["time_slot"], "evening")
        self.assertEqual(
            [t["text"] for t in app._time_blocks["evening"]["tasks"]],
            ["上午低"],
        )

        # 排序条只在今日待办显示
        app._switch_section("plan")
        app.update()
        self.assertNotEqual(app.sort_bar.winfo_manager(), "pack")
        app._switch_section("today")
        app.update()
        self.assertEqual(app.sort_bar.winfo_manager(), "pack")

        # 切回按重要程度：时间板块消失
        app._set_today_sort("priority")
        app.update()
        self.assertEqual(app.store.settings["today_sort"], "priority")
        self.assertTrue(app._sort_chips["priority"]._selected)
        self.assertEqual(len(app._time_blocks), 0)
        self.assertIsNone(app._rail_canvas)

    def test_ddl_summary_and_setting(self):
        app = self.app
        t1 = app.store.add_task("计划低星远", section="plan", priority=1, due="2026-06-01")
        t2 = app.store.add_task("今日高星近", section="today", priority=5, due="2026-01-05")
        t3 = app.store.add_task("备忘无DDL", section="memo", priority=3)

        app._switch_section("ddl")
        app.update()
        self.assertEqual(app.active_section(), "ddl")
        self.assertEqual(app.tab_widgets["ddl"]._count, 2)
        self.assertEqual([t["id"] for t in app.store.deadline_tasks()], [t2["id"], t1["id"]])
        self.assertEqual(len(app.inner.winfo_children()), 2)

        # 在 DDL Tab 下输入任务：归入长期计划并弹出设置 DDL 面板
        app._on_input_focus_in()
        app.input.insert(0, "提交方案")
        app._add_from_entry()
        app.update()
        new_task = app.store.tasks[-1]
        self.assertEqual(new_task["text"], "提交方案")
        self.assertEqual(new_task["section"], "plan")
        self.assertTrue(app._aux_open)
        self.assertIsNotNone(app._aux_panel)

        app._aux_date_var.set("2026/01/01")
        app._confirm_aux_panel()
        self.assertTrue(app._aux_open)
        self.assertIn("YYYY-MM-DD", app._aux_error_lbl.cget("text"))

        app._aux_date_var.set("2026-03-15")
        app._confirm_aux_panel()
        app.update()
        self.assertFalse(app._aux_open)
        self.assertIsNone(app._aux_panel)
        self.assertEqual(app.store.get(new_task["id"])["due"], "2026-03-15")
        self.assertEqual(app.tab_widgets["ddl"]._count, 3)

        # 直接修改 / 清除 DDL
        app._open_ddl_panel(t2["id"])
        self.assertTrue(app._aux_open)
        app._aux_date_var.set("2026-01-20")
        app._confirm_aux_panel()
        self.assertEqual(app.store.get(t2["id"])["due"], "2026-01-20")
        app._open_ddl_panel(t2["id"])
        app._clear_ddl()
        self.assertEqual(app.store.get(t2["id"])["due"], "")

        # 已完成任务不再出现在 DDL 汇总里
        app.store.set_due(t3["id"], "2026-01-08")
        app.store.toggle(t3["id"])
        app.refresh()
        app.update()
        self.assertNotIn(t3["id"], [t["id"] for t in app.store.deadline_tasks()])

    def test_countdown_tab_and_panels(self):
        app = self.app
        app.store.add_countdown("春节", "2099-01-01", "down")
        app.store.add_countdown("入职纪念", "2020-05-01", "up")
        app._switch_section("countdown")
        app.update()
        self.assertEqual(app.active_section(), "countdown")
        self.assertEqual(app.tab_widgets["countdown"]._count, 2)
        self.assertNotEqual(app.priority_bar.winfo_manager(), "pack")
        self.assertEqual(len(app.inner.winfo_children()), 2)

        # 输入框新建倒数日：名称 → 面板 → 日期/类型 → 确定
        app._on_input_focus_in()
        app.input.insert(0, "毕业纪念日")
        app._add_from_entry()
        app.update()
        self.assertTrue(app._aux_open)
        self.assertEqual(app._aux_name_var.get(), "毕业纪念日")
        app._set_aux_mode("up")
        self.assertEqual(app._aux_mode, "up")
        app._aux_note_text.insert("1.0", "带详细说明")
        app._aux_date_var.set("2021-06-30")
        app._confirm_aux_panel()
        app.update()
        self.assertFalse(app._aux_open)
        created = app.store.countdowns[-1]
        self.assertEqual(created["title"], "毕业纪念日")
        self.assertEqual(created["date"], "2021-06-30")
        self.assertEqual(created["mode"], "up")
        self.assertEqual(created["note"], "带详细说明")
        self.assertEqual(len(app.inner.winfo_children()), 3)

        # 切换类型 / 编辑（含备注）/ 删除
        app._toggle_countdown_mode(created["id"])
        self.assertEqual(app.store.get_countdown(created["id"])["mode"], "down")
        app._open_countdown_panel(existing=created["id"])
        self.assertTrue(app._aux_open)
        self.assertEqual(app._aux_note_text.get("1.0", "end-1c"), "带详细说明")
        app._aux_name_var.set("毕业周年")
        app._aux_date_var.set("2021-07-01")
        app._aux_note_text.delete("1.0", "end")
        app._aux_note_text.insert("1.0", "更新后的备注")
        app._confirm_aux_panel()
        app.update()
        updated = app.store.get_countdown(created["id"])
        self.assertEqual((updated["title"], updated["date"]), ("毕业周年", "2021-07-01"))
        self.assertEqual(updated["note"], "更新后的备注")
        app._delete_countdown(created["id"])
        app.update()
        self.assertIsNone(app.store.get_countdown(created["id"]))
        self.assertEqual(len(app.inner.winfo_children()), 2)

        # 切回任务分区后重要程度选择器恢复显示
        app._switch_section("today")
        app.update()
        self.assertEqual(app.priority_bar.winfo_manager(), "pack")

    def test_task_detail_notes_panel(self):
        import plan_widget

        app = self.app
        task = app.store.add_task("写详细方案", section="plan", priority=4)
        self.assertEqual(app._note_chip_info(task), ("＋ 备注", plan_widget.SUBTLE))

        app._open_task_detail(task["id"])
        app.update()
        self.assertTrue(app._aux_open)
        self.assertEqual(app._aux_name_var.get(), "写详细方案")
        self.assertIsNotNone(app._aux_note_text)

        app._aux_name_var.set("写详细方案 v2")
        app._aux_note_text.insert("1.0", "第一行备注\n第二行详情")
        app._confirm_aux_panel()
        app.update()
        self.assertFalse(app._aux_open)

        saved = app.store.get(task["id"])
        self.assertEqual(saved["text"], "写详细方案 v2")
        self.assertEqual(saved["note"], "第一行备注\n第二行详情")
        chip_text, _color = app._note_chip_info(saved)
        self.assertTrue(chip_text.startswith("✎ "))
        self.assertIn("第一行备注", chip_text)

        # 内容不能为空
        app._open_task_detail(task["id"])
        app._aux_name_var.set("   ")
        app._confirm_aux_panel()
        self.assertTrue(app._aux_open)
        self.assertIn("不能为空", app._aux_error_lbl.cget("text"))
        app._close_aux_panel()

        reloaded = plan_widget.TodoStore(app.data_path)
        self.assertEqual(reloaded.get(task["id"])["note"], "第一行备注\n第二行详情")

    def test_detail_field_cursor_and_ime_minus(self):
        import time

        app = self.app
        task = app.store.add_task("带备注", section="today", note="已有备注内容")
        app._open_task_detail(task["id"])
        app.update()
        nt = app._aux_note_text
        self.assertIsNotNone(nt)

        # 中文输入法把 '-' 映射成 Insert 键 + char='-'：应手动插入到光标处
        self.assertTrue(nt.bind("<KeyPress-Insert>"))
        nt.mark_set("insert", "1.2")
        result = app._handle_text_special_key(nt, "-")
        self.assertEqual(result, "break")
        self.assertEqual(nt.get("1.0", "end-1c"), "已有-备注内容")
        # 真正的 Insert 键（无字符）不拦截
        self.assertIsNone(app._handle_text_special_key(nt, ""))

        # 点击字段后聚焦不应把光标移到末尾（备注 Text）
        nt.mark_set("insert", "1.4")
        app._panel_entry_focus(nt)
        time.sleep(0.06)
        app.update()
        self.assertEqual(nt.index("insert"), "1.4")

        # 标题 Entry 同样不应跳到末尾
        app._aux_name_var.set("测试标题")
        app._aux_name_entry.icursor(2)
        app._panel_entry_focus(app._aux_name_entry)
        time.sleep(0.06)
        app.update()
        self.assertEqual(app._aux_name_entry.index("insert"), 2)
        app._close_aux_panel()

    def test_note_preview_single_line_below_ddl(self):
        app = self.app
        long_note = "第一行很长的备注内容" * 10 + "\n第二行不应显示"
        app.store.add_task("带长备注", section="today", priority=3, note=long_note)
        app.store.add_task("无备注", section="today", priority=1)
        app.store.add_task("带DDL和备注", section="today", priority=4, due="2099-01-01",
                           note="短备注")
        app.refresh()
        app.update()

        previews = {lbl.cget("text"): note for lbl, note, _offset in app._note_labels}
        self.assertEqual(len(app._note_labels), 2)

        long_lbl = next(lbl for lbl, note, _o in app._note_labels if note == long_note)
        long_text = long_lbl.cget("text")
        self.assertTrue(long_text.startswith("✎ "))
        self.assertTrue(long_text.endswith("…"))
        self.assertNotIn("\n", long_text)
        self.assertNotIn("第二行", long_text)
        self.assertLessEqual(
            app.ft_small.measure(long_text), max(80, app._wrap_width) + 1
        )

        short_lbl = next(lbl for lbl, note, _o in app._note_labels if note == "短备注")
        self.assertEqual(short_lbl.cget("text"), "✎ 短备注")
        # 备注预览显示在 DDL 那行的下方（同一 mid 父容器中，pack 顺序在后）
        mid = short_lbl.master
        children = mid.winfo_children()
        idx_meta = next(i for i, w in enumerate(children) if w is not short_lbl
                        and w.winfo_class() == "Frame")
        self.assertGreater(children.index(short_lbl), idx_meta)

    def test_language_switch_updates_ui_and_persists(self):
        import tkinter as tk

        import plan_widget

        app = self.app
        task = app.store.add_task("Plan A", section="today", priority=4,
                                  due="2099-01-01", note="detail")
        app.store.add_countdown("Trip", "2099-02-01", "down")
        app.refresh()
        app.update()
        app._open_settings()
        app.update()
        self.assertTrue(app._settings_open)

        app._set_language("en")
        app.update()
        self.assertEqual(app.store.settings["language"], "en")
        self.assertTrue(app._settings_open)
        self.assertIsNotNone(app._settings_frame)
        self.assertEqual(app.title_lbl.cget("text"), "Planner")
        self.assertIn("done", app.date_lbl.cget("text"))
        self.assertEqual(app.pin_btn.cget("text"), "Top")
        self.assertEqual(app.lock_btn.cget("text"), "Lock")
        self.assertEqual(app.gear_btn.cget("text"), "Settings")
        self.assertTrue(app.tab_widgets["today"].cget("text").startswith("Today"))
        self.assertTrue(app.tab_widgets["plan"].cget("text").startswith("Plans"))
        self.assertTrue(app.tab_widgets["memo"].cget("text").startswith("Memos"))
        self.assertTrue(app.tab_widgets["ddl"].cget("text").startswith("DDLs"))
        self.assertTrue(app.tab_widgets["countdown"].cget("text").startswith("Dates"))
        self.assertEqual(app._sort_chips["priority"]._text, "Priority")
        self.assertEqual(app._sort_chips["time"]._text, "By time")
        self.assertEqual(app.priority_title_lbl.cget("text"), "Priority")
        self.assertEqual(app.new_priority_label.cget("text"), "Low")
        self.assertIn("Add to Today", app.input.get())
        chip_text, _color = app._ddl_chip_info(task)
        self.assertIn("days left", chip_text)
        self.assertNotIn("还剩", chip_text)

        def collect_texts(widget):
            texts = []
            try:
                if hasattr(widget, "_text"):
                    texts.append(widget._text)
                elif widget.winfo_class() in ("Label", "Button"):
                    texts.append(widget.cget("text"))
            except tk.TclError:
                pass
            for child in widget.winfo_children():
                texts.extend(collect_texts(child))
            return texts

        panel_texts = collect_texts(app._settings_frame)
        self.assertIn("Settings", panel_texts)
        self.assertIn("Always on top", panel_texts)
        self.assertIn("Lock position & size", panel_texts)
        self.assertIn("EN", panel_texts)

        # 详情面板与校验提示也使用英文
        app._close_settings()
        app.update()
        app._open_task_detail(task["id"])
        app.update()
        self.assertTrue(app._aux_open)
        detail_texts = collect_texts(app._aux_panel)
        self.assertIn("Task details", detail_texts)
        self.assertIn("Notes / Details", detail_texts)
        app._aux_name_var.set("")
        app._confirm_aux_panel()
        self.assertIn("cannot be empty", app._aux_error_lbl.cget("text"))
        app._close_aux_panel()

        # 倒数日页面的日期行与占位符
        app._switch_section("countdown")
        app.update()
        self.assertIn("1 countdowns", app.date_lbl.cget("text"))
        self.assertIn("Enter a name", app.input.get())

        # 切回中文
        app._set_language("zh")
        app.update()
        self.assertEqual(app.title_lbl.cget("text"), "计划表")
        self.assertEqual(app.tab_widgets["today"].cget("text").split(" ")[0], "今日待办")
        app._switch_section("today")
        app.update()
        self.assertIn("已完成", app.date_lbl.cget("text"))

        # 语言设置持久化，重启后仍为英文
        app._set_language("en")
        app._flush_save()
        data_path = app.data_path
        app.destroy()
        app2 = plan_widget.PlanApp(data_path=data_path, show=False)
        try:
            self.assertEqual(app2.store.settings["language"], "en")
            self.assertEqual(app2.title_lbl.cget("text"), "Planner")
            self.assertIn("done", app2.date_lbl.cget("text"))
        finally:
            app2.destroy()

    def test_persisted_after_restart(self):
        app = self.app
        app._on_input_focus_in()
        app.input.insert(0, "记住我")
        app._add_from_entry()
        app.update()
        app._on_opacity_value(0.8)
        app._flush_save()
        app.destroy()

        import plan_widget

        app2 = plan_widget.PlanApp(data_path=app.data_path, show=False)
        try:
            self.assertEqual([t["text"] for t in app2.store.tasks], ["记住我"])
            self.assertAlmostEqual(app2.store.settings["opacity"], 0.8)
        finally:
            app2.destroy()


if __name__ == "__main__":
    unittest.main()
