#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Linux 快捷键管理器 - tkinter GUI 主程序
兼容 Python 3.7+, 支持 UOS (DDE) 和 Kylin (UKUI) 桌面环境
零第三方依赖: 仅使用 Python 标准库 + tkinter

功能:
    - 图形化勾选开关系统快捷键
    - 齿轮窗口图标（纯 Python 生成，无外部文件）
    - 自动检测桌面环境并加载对应快捷键配置
    - 支持批量禁用/启用/恢复默认
    - Windows 开发环境自动以模拟模式运行
"""

import os
import sys
import tkinter as tk
from tkinter import ttk, messagebox

# 将项目目录加入路径
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

from shortcut_core import (
    detect_desktop_environment,
    ShortcutStateManager,
    is_simulation_mode,
    DE_NAMES,
)
from icon_gear import set_app_icon

# ============================================================
# 平台适配
# ============================================================

IS_WIN = sys.platform.startswith('win')

if IS_WIN:
    FONT_UI   = 'Microsoft YaHei UI'
    FONT_MONO = 'Consolas'
else:
    FONT_UI   = 'Sans'
    FONT_MONO = 'Monospace'

# ============================================================
# 颜色与样式常量
# ============================================================

COLOR_PRIMARY       = '#1565C0'
COLOR_ACCENT        = '#1E88E5'
COLOR_SUCCESS       = '#2E7D32'
COLOR_DANGER        = '#C62828'
COLOR_WARNING       = '#E65100'
COLOR_MUTED         = '#78909C'
COLOR_HINT          = '#90A4AE'
COLOR_TEXT          = '#263238'
COLOR_BG            = '#FAFAFA'
COLOR_CARD_BG       = '#FFFFFF'
COLOR_BORDER        = '#E0E0E0'
COLOR_BINDING_TAG   = '#E3F2FD'
COLOR_BINDING_TEXT  = '#1565C0'
COLOR_BTN_PRIMARY   = '#1565C0'
COLOR_BTN_HOVER     = '#1E88E5'
COLOR_BTN_PRESS     = '#0D47A1'


# ============================================================
# 主应用类
# ============================================================

class ShortcutManagerApp:
    """快捷键管理器 GUI 应用"""

    def __init__(self, root):
        self.root = root
        self.root.title('Linux 快捷键管理器')
        self.root.geometry('720x640')
        self.root.minsize(620, 480)
        self.root.configure(bg=COLOR_BG)

        # 齿轮窗口图标
        set_app_icon(self.root)

        # 初始化后端
        self.de_type = detect_desktop_environment()
        self.simulation = is_simulation_mode()
        self.platform_label = self._get_platform_label()
        self.manager = ShortcutStateManager(self.de_type)
        self.summary = self.manager.probe_shortcuts()

        # 勾选状态跟踪 {shortcut_id: tk.BooleanVar}
        self.check_vars = {}

        # 构建界面
        self._build_header()
        self._build_info_bar()
        self._build_shortcut_area()
        self._build_action_bar()
        self._build_status_bar()
        self._refresh_shortcut_list()
        self._set_initial_status()
        self._center_window()

    # ── 平台标签 ──────────────────────────────────────────

    def _get_platform_label(self):
        if IS_WIN:
            return 'Windows'
        if self.simulation:
            return 'Linux (无 gsettings)'
        return 'Linux'

    # ── 界面构建: 顶栏 ────────────────────────────────────

    def _build_header(self):
        """顶部标题栏（白底卡片）"""
        header = tk.Frame(
            self.root, bg=COLOR_CARD_BG,
            highlightbackground=COLOR_BORDER, highlightthickness=0
        )
        header.pack(fill=tk.X, padx=0, pady=0)

        inner = tk.Frame(header, bg=COLOR_CARD_BG)
        inner.pack(fill=tk.X, padx=16, pady=(10, 8))

        # 标题
        title_lbl = tk.Label(
            inner, text='Linux 快捷键管理器',
            font=(FONT_UI, 12, 'bold'),
            fg=COLOR_PRIMARY, bg=COLOR_CARD_BG,
        )
        title_lbl.pack(side=tk.LEFT)

        # 模拟模式标记
        if self.simulation:
            badge = tk.Label(
                inner,
                text=' {} '.format(self.platform_label),
                font=(FONT_UI, 8, 'bold'),
                fg=COLOR_WARNING, bg='#FFF3E0',
                padx=6, pady=1,
            )
            badge.pack(side=tk.LEFT, padx=(8, 4))

            hint = tk.Label(
                inner, text='模拟模式',
                font=(FONT_UI, 8),
                fg=COLOR_HINT, bg=COLOR_CARD_BG,
            )
            hint.pack(side=tk.LEFT)

        # 刷新按钮
        refresh_btn = tk.Button(
            inner, text='刷新检测',
            font=(FONT_UI, 9),
            fg=COLOR_TEXT, bg=COLOR_CARD_BG,
            relief=tk.GROOVE, bd=1,
            padx=8, pady=2,
            command=self._on_refresh,
            activebackground=COLOR_BG,
        )
        refresh_btn.pack(side=tk.RIGHT)

        # 底部分隔线
        tk.Frame(
            header, bg=COLOR_BORDER, height=1
        ).pack(fill=tk.X)

    # ── 界面构建: 信息栏 ──────────────────────────────────

    def _build_info_bar(self):
        """DE / Python / 平台信息栏"""
        bar = tk.Frame(self.root, bg=COLOR_BG)
        bar.pack(fill=tk.X, padx=16, pady=(6, 2))

        de_name = DE_NAMES.get(self.de_type, self.de_type)
        text = '桌面环境: {}  |  Python {}  |  {}'.format(
            de_name, sys.version.split()[0], self.platform_label,
        )
        info = tk.Label(
            bar, text=text,
            font=(FONT_UI, 8),
            fg=COLOR_MUTED, bg=COLOR_BG,
        )
        info.pack(side=tk.LEFT)

    # ── 界面构建: 滚动区域 ────────────────────────────────

    def _build_shortcut_area(self):
        """可滚动的快捷键卡片列表"""
        outer = tk.Frame(self.root, bg=COLOR_BG)
        outer.pack(fill=tk.BOTH, expand=True, padx=0, pady=(4, 0))

        self.canvas = tk.Canvas(
            outer, bg=COLOR_BG, highlightthickness=0, bd=0,
        )
        scrollbar = ttk.Scrollbar(
            outer, orient=tk.VERTICAL, command=self.canvas.yview,
        )

        self.scrollable_frame = tk.Frame(self.canvas, bg=COLOR_BG)

        self.scrollable_frame.bind(
            '<Configure>',
            lambda e: self.canvas.configure(
                scrollregion=self.canvas.bbox('all')
            ),
        )

        self.canvas_window = self.canvas.create_window(
            (0, 0), window=self.scrollable_frame, anchor='nw',
        )

        def _on_canvas_conf(event):
            self.canvas.itemconfig(self.canvas_window, width=event.width)

        self.canvas.bind('<Configure>', _on_canvas_conf)
        self.canvas.configure(yscrollcommand=scrollbar.set)

        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # 滚轮
        self.canvas.bind_all(
            '<MouseWheel>',
            lambda e: self.canvas.yview_scroll(int(-1 * (e.delta / 120)), 'units'),
        )
        self.canvas.bind_all(
            '<Button-4>',
            lambda e: self.canvas.yview_scroll(-1, 'units'),
        )
        self.canvas.bind_all(
            '<Button-5>',
            lambda e: self.canvas.yview_scroll(1, 'units'),
        )

    # ── 界面构建: 操作栏 ──────────────────────────────────

    def _build_action_bar(self):
        """底部操作按钮栏（白底卡片）"""
        # 分隔线
        tk.Frame(
            self.root, bg=COLOR_BORDER, height=1
        ).pack(fill=tk.X)

        bar = tk.Frame(self.root, bg=COLOR_CARD_BG)
        bar.pack(fill=tk.X)

        inner = tk.Frame(bar, bg=COLOR_CARD_BG)
        inner.pack(fill=tk.X, padx=16, pady=(8, 8))

        # 左侧: 批量操作按钮
        btn_config = {
            'font': (FONT_UI, 9),
            'fg': COLOR_TEXT,
            'bg': COLOR_CARD_BG,
            'relief': tk.GROOVE,
            'bd': 1,
            'padx': 8,
            'pady': 3,
            'activebackground': COLOR_BG,
        }

        self.btn_disable_all = tk.Button(
            inner, text='全部禁用',
            command=self._on_disable_all, **btn_config,
        )
        self.btn_disable_all.pack(side=tk.LEFT, padx=(0, 4))

        self.btn_enable_all = tk.Button(
            inner, text='全部启用',
            command=self._on_enable_all, **btn_config,
        )
        self.btn_enable_all.pack(side=tk.LEFT, padx=4)

        self.btn_restore = tk.Button(
            inner, text='恢复默认',
            command=self._on_restore_defaults, **btn_config,
        )
        self.btn_restore.pack(side=tk.LEFT, padx=4)

        # 右侧: 蓝色强调「应用更改」按钮
        self.btn_apply = tk.Button(
            inner, text='应用更改',
            font=(FONT_UI, 10, 'bold'),
            fg='#FFFFFF',
            bg=COLOR_BTN_PRIMARY,
            relief=tk.FLAT,
            padx=16, pady=4,
            bd=0,
            command=self._on_apply,
            activebackground=COLOR_BTN_HOVER,
            activeforeground='#FFFFFF',
            cursor='hand2',
        )
        self.btn_apply.pack(side=tk.RIGHT)

    # ── 界面构建: 状态栏 ──────────────────────────────────

    def _build_status_bar(self):
        """状态栏"""
        tk.Frame(
            self.root, bg=COLOR_BORDER, height=1
        ).pack(fill=tk.X)

        bar = tk.Frame(self.root, bg=COLOR_CARD_BG)
        bar.pack(fill=tk.X)

        inner = tk.Frame(bar, bg=COLOR_CARD_BG)
        inner.pack(fill=tk.X, padx=16, pady=(4, 6))

        self.status_label = tk.Label(
            inner, text='就绪',
            font=(FONT_UI, 9),
            fg=COLOR_MUTED, bg=COLOR_CARD_BG,
        )
        self.status_label.pack(side=tk.LEFT)

        self.count_label = tk.Label(
            inner, text='',
            font=(FONT_UI, 9),
            fg=COLOR_MUTED, bg=COLOR_CARD_BG,
        )
        self.count_label.pack(side=tk.RIGHT)

    # ── 快捷键列表渲染 ────────────────────────────────────

    def _refresh_shortcut_list(self):
        """重建快捷键卡片列表"""
        # 清除旧内容
        for w in self.scrollable_frame.winfo_children():
            w.destroy()
        self.check_vars.clear()

        # 分类分组
        categories = {}
        cat_order = ['系统', '桌面与窗口', '工作区', '截图', '文件与启动器']
        for item in self.summary:
            cat = item['category']
            categories.setdefault(cat, []).append(item)

        ordered = [c for c in cat_order if c in categories]
        ordered += [c for c in sorted(categories) if c not in ordered]

        total_enabled = 0
        total_available = 0

        for cat in ordered:
            items = categories[cat]

            # ── 卡片容器（白底 + 细边框） ──
            card = tk.Frame(
                self.scrollable_frame,
                bg=COLOR_CARD_BG,
                highlightbackground=COLOR_BORDER,
                highlightthickness=1,
            )
            card.pack(fill=tk.X, padx=12, pady=(0, 8))

            # 卡片标题
            title = tk.Label(
                card, text='  {}  '.format(cat),
                font=(FONT_UI, 10, 'bold'),
                fg=COLOR_PRIMARY, bg=COLOR_CARD_BG,
                anchor=tk.W,
            )
            title.pack(fill=tk.X, padx=12, pady=(10, 4))

            # 标题下分隔线
            tk.Frame(
                card, bg=COLOR_BORDER, height=1,
            ).pack(fill=tk.X, padx=12)

            # 内容区
            content = tk.Frame(card, bg=COLOR_CARD_BG)
            content.pack(fill=tk.X, padx=8, pady=(4, 8))

            for item in items:
                total_available += 1
                if item['enabled']:
                    total_enabled += 1

                # ── 单行 ──
                row = tk.Frame(content, bg=COLOR_CARD_BG)
                row.pack(fill=tk.X, pady=2)

                # 勾选框
                var = tk.BooleanVar(value=item['enabled'])
                self.check_vars[item['id']] = var
                cb = tk.Checkbutton(
                    row, variable=var,
                    bg=COLOR_CARD_BG,
                    activebackground=COLOR_CARD_BG,
                    highlightthickness=0,
                    state='normal' if item['available'] else 'disabled',
                )
                cb.pack(side=tk.LEFT)

                # 快捷键名称
                name_lbl = tk.Label(
                    row, text=item['name'],
                    font=(FONT_UI, 10),
                    fg=COLOR_TEXT, bg=COLOR_CARD_BG,
                    width=12, anchor=tk.W,
                )
                name_lbl.pack(side=tk.LEFT, padx=(2, 0))

                # 默认键位标签（蓝底 badge）
                binding = item.get('default_binding', '')
                if binding:
                    tag = tk.Label(
                        row,
                        text=' {} '.format(binding),
                        font=(FONT_MONO, 8),
                        fg=COLOR_BINDING_TEXT,
                        bg=COLOR_BINDING_TAG,
                        padx=4, pady=1,
                    )
                    tag.pack(side=tk.LEFT, padx=(6, 0))

                # 描述（自动拉伸）
                desc_lbl = tk.Label(
                    row, text=item.get('description', ''),
                    font=(FONT_UI, 8),
                    fg=COLOR_HINT, bg=COLOR_CARD_BG,
                    anchor=tk.W,
                )
                desc_lbl.pack(side=tk.LEFT, padx=(8, 0), fill=tk.X, expand=True)

                # 状态标签
                if not item['available']:
                    st_text = '(不可用)'
                    st_color = COLOR_HINT
                elif item['enabled']:
                    st_text = '已启用'
                    st_color = COLOR_SUCCESS
                else:
                    st_text = '已禁用'
                    st_color = COLOR_DANGER

                st_lbl = tk.Label(
                    row, text=st_text,
                    font=(FONT_UI, 8),
                    fg=st_color, bg=COLOR_CARD_BG,
                    width=6,
                )
                st_lbl.pack(side=tk.RIGHT, padx=(4, 0))

        self.count_label.configure(
            text='已启用 {}/{} 项快捷键'.format(total_enabled, total_available),
        )

    # ── 事件处理 ──────────────────────────────────────────

    def _on_refresh(self):
        self._set_status('正在刷新...')
        self.root.update_idletasks()

        self.de_type = detect_desktop_environment()
        self.simulation = is_simulation_mode()
        self.platform_label = self._get_platform_label()
        self.manager = ShortcutStateManager(self.de_type)
        self.summary = self.manager.probe_shortcuts()

        # 重建窗口
        for w in self.root.winfo_children():
            w.destroy()
        self._build_header()
        self._build_info_bar()
        self._build_shortcut_area()
        self._build_action_bar()
        self._build_status_bar()
        self._refresh_shortcut_list()
        self._set_status(
            '刷新完成 - 桌面环境: {}'.format(
                DE_NAMES.get(self.de_type, self.de_type)
            ),
        )

    def _on_disable_all(self):
        if not self._confirm('全部禁用', '确定要禁用所有快捷键吗？'):
            return
        self.manager.disable_all()
        self.summary = self.manager.get_summary()
        self._refresh_shortcut_list()
        self._set_status('已禁用全部快捷键，点击「应用更改」使设置生效')

    def _on_enable_all(self):
        if not self._confirm('全部启用', '确定要启用（恢复）所有快捷键吗？'):
            return
        self.manager.enable_all()
        self.summary = self.manager.get_summary()
        self._refresh_shortcut_list()
        self._set_status('已启用全部快捷键，点击「应用更改」使设置生效')

    def _on_restore_defaults(self):
        if not self._confirm(
            '恢复默认',
            '确定要将所有快捷键恢复为系统默认值吗？\n\n'
            '此操作会重置所有快捷键为系统原始设置。',
        ):
            return
        count = self.manager.restore_all_defaults()
        self.summary = self.manager.get_summary()
        self._refresh_shortcut_list()
        self._set_status(
            '已恢复 {} 项快捷键为默认值，点击「应用更改」使设置生效'.format(count),
        )

    def _on_apply(self):
        enabled_map = {}
        for sc_id, var in self.check_vars.items():
            for item in self.summary:
                if item['id'] == sc_id:
                    if var.get() != item['enabled']:
                        enabled_map[sc_id] = var.get()
                    break

        if not enabled_map:
            self._set_status('没有检测到更改，无需应用')
            return

        changes = []
        for sc_id, enable in enabled_map.items():
            name = sc_id
            for item in self.summary:
                if item['id'] == sc_id:
                    name = item['name']
                    break
            changes.append(
                '  {}: {}'.format('启用' if enable else '禁用', name),
            )

        if not self._confirm(
            '应用更改',
            '将应用以下更改:\n\n{}\n\n确定要继续吗？'.format('\n'.join(changes)),
        ):
            return

        self._set_status('正在应用更改...')
        self.root.update_idletasks()

        success, fail = self.manager.apply_changes(enabled_map)
        self.summary = self.manager.get_summary()
        self._refresh_shortcut_list()

        if fail == 0:
            self._set_status('应用成功 - {} 项更改已生效'.format(success))
        else:
            self._set_status(
                '应用完成 - 成功 {} 项, 失败 {} 项'.format(success, fail),
            )
            messagebox.showwarning(
                '部分失败',
                '{} 项更改应用成功，{} 项失败。\n\n'
                '请检查快捷键对应的 gsettings schema 是否存在。'.format(
                    success, fail,
                ),
                parent=self.root,
            )

    # ── 辅助方法 ──────────────────────────────────────────

    def _set_status(self, msg):
        self.status_label.configure(text=msg)

    def _set_initial_status(self):
        if self.simulation:
            self._set_status(
                '{} 模拟模式 - 在 Linux 上运行以管理系统快捷键'.format(
                    self.platform_label,
                ),
            )
        else:
            self._set_status(
                '就绪 - 已检测到 {} 桌面环境'.format(
                    DE_NAMES.get(self.de_type, self.de_type),
                ),
            )

    def _confirm(self, title, message):
        return messagebox.askyesno(
            title, message, parent=self.root, icon='question',
        )

    def _center_window(self):
        self.root.update_idletasks()
        w = self.root.winfo_width()
        h = self.root.winfo_height()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = (sw - w) // 2
        y = (sh - h) // 2
        self.root.geometry('{}x{}+{}+{}'.format(w, h, x, y))


# ============================================================
# 应用入口
# ============================================================

def main():
    try:
        import tkinter  # noqa: F401
    except ImportError:
        print('=' * 60)
        print('错误: 未找到 tkinter 模块')
        print('')
        print('请安装 tkinter:')
        print('  Ubuntu/Debian/UOS: sudo apt install python3-tk')
        print('  Kylin:             sudo apt install python3-tk')
        print('=' * 60)
        sys.exit(1)

    root = tk.Tk()
    app = ShortcutManagerApp(root)
    root.mainloop()


if __name__ == '__main__':
    main()
