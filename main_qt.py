#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Linux 快捷键管理器 - PyQt5 GUI 主程序
兼容 Python 3.7+, 支持 UOS (DDE) 和 Kylin (UKUI) 桌面环境
Windows/Linux 双平台兼容

功能:
    - 图形化勾选开关系统快捷键
    - 程序化齿轮图标（无需外部文件）
    - 自动检测桌面环境并加载对应快捷键配置
    - 支持批量禁用/启用/恢复默认
    - 非 Linux 平台自动模拟模式
"""

import os
import sys
import math

# 确保 shortcut_core 可导入
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

from shortcut_core import (
    detect_desktop_environment,
    ShortcutStateManager,
    is_simulation_mode,
    DE_NAMES,
)

# PyQt5 导入
from PyQt5.QtCore import Qt, QPointF, QRectF, QSize, pyqtSignal
from PyQt5.QtGui import (
    QPainter, QPainterPath, QPixmap, QIcon,
    QColor, QFont, QBrush, QPen, QPalette,
)
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget,
    QVBoxLayout, QHBoxLayout, QScrollArea, QGroupBox,
    QCheckBox, QPushButton, QLabel, QFrame,
    QMessageBox, QStatusBar, QSizePolicy, QSpacerItem,
)

# ============================================================
# 颜色与样式常量
# ============================================================

COLOR_PRIMARY      = '#1565C0'
COLOR_ACCENT       = '#1E88E5'
COLOR_SUCCESS      = '#2E7D32'
COLOR_DANGER       = '#C62828'
COLOR_WARNING      = '#E65100'
COLOR_MUTED        = '#78909C'
COLOR_HINT         = '#90A4AE'
COLOR_TEXT         = '#263238'
COLOR_BG           = '#FAFAFA'
COLOR_CARD_BG      = '#FFFFFF'
COLOR_BORDER       = '#E0E0E0'
COLOR_BINDING_TAG  = '#E3F2FD'
COLOR_BINDING_TEXT = '#1565C0'
COLOR_GEAR         = '#546E7A'

# 平台字体适配
if sys.platform.startswith('win'):
    FONT_UI      = 'Microsoft YaHei UI'
    FONT_MONO    = 'Consolas'
    FONT_SIZE_NAME = 10
    FONT_SIZE_DESC = 8
    FONT_SIZE_TAG  = 9
    FONT_SIZE_STATUS = 8
else:
    FONT_UI      = 'Sans'
    FONT_MONO    = 'Monospace'
    FONT_SIZE_NAME = 10
    FONT_SIZE_DESC = 9
    FONT_SIZE_TAG  = 9
    FONT_SIZE_STATUS = 9

# ============================================================
# 齿轮图标生成（纯 QPainter 绘制，零外部依赖）
# ============================================================

def create_gear_icon(size=64, color=None):
    """
    使用 QPainter 程序化绘制齿轮图标。
    算法：
      1. 绘制齿轮主体圆
      2. 用 CompositionMode_Clear 在边缘「挖」出齿谷
      3. 绘制内圈增加立体感
      4. 中心挖孔
    参数 size=64 时自动生成 [16,24,32,48,64] 全套尺寸。
    """
    if color is None:
        color = QColor(COLOR_GEAR)

    sizes = [size] if size >= 32 else [16, 24, 32, 48, 64]
    icon = QIcon()

    for sz in sizes:
        pixmap = _draw_gear_pixmap(sz, color)
        icon.addPixmap(pixmap)

    return icon


def _draw_gear_pixmap(size, color):
    """绘制单个尺寸的齿轮 pixmap"""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)

    p = QPainter(pixmap)
    p.setRenderHint(QPainter.Antialiasing)

    cx, cy = size / 2.0, size / 2.0
    body_r      = size * 0.38
    valley_r    = size * 0.068
    valley_pos  = body_r
    inner_r     = size * 0.17
    hole_r      = size * 0.08
    n_teeth     = 10

    # 1. 齿轮主体（实心圆）
    p.setBrush(color)
    p.setPen(Qt.NoPen)
    p.drawEllipse(QPointF(cx, cy), body_r, body_r)

    # 2. 挖齿谷（Clear 模式 → 透明）
    p.setCompositionMode(QPainter.CompositionMode_Clear)
    for i in range(n_teeth):
        angle = 2.0 * math.pi * i / n_teeth
        vx = cx + valley_pos * math.cos(angle)
        vy = cy + valley_pos * math.sin(angle)
        p.drawEllipse(QPointF(vx, vy), valley_r, valley_r)

    # 3. 内圈（略深色，增加立体感）
    p.setCompositionMode(QPainter.CompositionMode_SourceOver)
    inner_color = color.darker(120)
    p.setBrush(inner_color)
    p.drawEllipse(QPointF(cx, cy), inner_r, inner_r)

    # 4. 中心孔（Clear → 透明，露出窗口背景）
    p.setCompositionMode(QPainter.CompositionMode_Clear)
    p.drawEllipse(QPointF(cx, cy), hole_r, hole_r)

    p.end()
    return pixmap


# ============================================================
# 工具函数
# ============================================================

def _format_keybinding(gsettings_value):
    """
    将 gsettings 值转为可读快捷键字符串。
    例: "['<Super>d']" -> "Super+D"
        "['<Control><Alt>t']" -> "Ctrl+Alt+T"
    """
    if not gsettings_value or gsettings_value in (
        '@as []', '[]', "['disabled']", "['']", '不可用',
    ):
        return ''
    try:
        inner = gsettings_value.strip()
        if inner.startswith('[') and inner.endswith(']'):
            inner = inner[1:-1]
        if (inner.startswith("'") and inner.endswith("'")) or \
           (inner.startswith('"') and inner.endswith('"')):
            inner = inner[1:-1]

        inner = inner.replace('<Super>',   'Super+')
        inner = inner.replace('<Control>', 'Ctrl+')
        inner = inner.replace('<Ctrl>',    'Ctrl+')
        inner = inner.replace('<Alt>',     'Alt+')
        inner = inner.replace('<Shift>',   'Shift+')
        inner = inner.replace('<Primary>', 'Ctrl+')
        inner = inner.replace('<Meta>',    'Meta+')
        inner = inner.replace('<Hyper>',   'Hyper+')

        while '++' in inner:
            inner = inner.replace('++', '+')
        inner = inner.strip('+')

        for i in range(1, 13):
            inner = inner.replace('<F{}>'.format(i), 'F{}'.format(i))
        return inner if inner else ''
    except Exception:
        return gsettings_value


# ============================================================
# 单行快捷键控件
# ============================================================

class ShortcutRow(QWidget):
    """单条快捷键行：勾选框 + 名称 + 默认键位标签 + 描述 + 状态"""

    check_changed = pyqtSignal(str, bool)  # shortcut_id, enabled

    def __init__(self, item, parent=None):
        super().__init__(parent)
        self.sc_id = item['id']
        self._available = item.get('available', True)
        self._build_ui(item)

    def _build_ui(self, item):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 2, 4, 2)
        layout.setSpacing(6)

        # ── 勾选框 ──
        self.checkbox = QCheckBox()
        self.checkbox.setChecked(item.get('enabled', True))
        self.checkbox.setEnabled(self._available)
        self.checkbox.stateChanged.connect(self._on_check_changed)
        self.checkbox.setFixedWidth(24)
        layout.addWidget(self.checkbox)

        # ── 名称 ──
        name_label = QLabel(item['name'])
        name_label.setFont(QFont(FONT_UI, FONT_SIZE_NAME))
        name_label.setStyleSheet('color: {};'.format(COLOR_TEXT))
        name_label.setFixedWidth(110)
        layout.addWidget(name_label)

        # ── 默认键位标签 ──
        binding = item.get('default_binding', '')
        if binding:
            tag = QLabel(binding)
            tag.setFont(QFont(FONT_MONO, FONT_SIZE_TAG))
            tag.setStyleSheet(
                'background-color: {};'
                'color: {};'
                'border-radius: 3px;'
                'padding: 1px 6px;'.format(COLOR_BINDING_TAG, COLOR_BINDING_TEXT)
            )
            tag.setFixedHeight(20)
            layout.addWidget(tag)

        # ── 描述（自动拉伸） ──
        desc_label = QLabel(item.get('description', ''))
        desc_label.setFont(QFont(FONT_UI, FONT_SIZE_DESC))
        desc_label.setStyleSheet('color: {};'.format(COLOR_HINT))
        desc_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        layout.addWidget(desc_label, 1)

        # ── 状态标签 ──
        if not self._available:
            status = '(不可用)'
            status_color = COLOR_HINT
        elif item.get('enabled', True):
            status = '已启用'
            status_color = COLOR_SUCCESS
        else:
            status = '已禁用'
            status_color = COLOR_DANGER

        self.status_label = QLabel(status)
        self.status_label.setFont(QFont(FONT_UI, FONT_SIZE_STATUS))
        self.status_label.setStyleSheet('color: {};'.format(status_color))
        self.status_label.setFixedWidth(50)
        self.status_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        layout.addWidget(self.status_label)

    def _on_check_changed(self, state):
        self.check_changed.emit(self.sc_id, state == Qt.Checked)

    def update_status(self, item):
        """更新勾选状态和状态文字"""
        self.checkbox.blockSignals(True)
        self.checkbox.setChecked(item.get('enabled', True))
        self.checkbox.blockSignals(False)

        if not item.get('available', True):
            status = '(不可用)'
            color = COLOR_HINT
        elif item.get('enabled', True):
            status = '已启用'
            color = COLOR_SUCCESS
        else:
            status = '已禁用'
            color = COLOR_DANGER
        self.status_label.setText(status)
        self.status_label.setStyleSheet('color: {};'.format(color))


# ============================================================
# 主窗口
# ============================================================

class MainWindow(QMainWindow):
    """快捷键管理器主窗口"""

    def __init__(self):
        super().__init__()

        # 平台信息
        self.de_type = detect_desktop_environment()
        self.simulation = is_simulation_mode()
        self.platform_name = self._get_platform_label()

        # 后端管理器
        self.manager = ShortcutStateManager(self.de_type)
        self.summary = self.manager.probe_shortcuts()

        # 快捷键行控件引用 {shortcut_id: ShortcutRow}
        self.rows = {}

        # 构建 UI
        self._init_ui()
        self._refresh_shortcut_list()
        self._set_initial_status()

    # ── UI 构建 ──────────────────────────────────────────

    def _init_ui(self):
        """初始化完整 UI 结构"""
        self.setWindowTitle('Linux 快捷键管理器')
        self.setMinimumSize(620, 500)
        self.resize(720, 640)

        # 齿轮图标
        self.setWindowIcon(create_gear_icon(64))

        # 中央控件
        central = QWidget()
        central.setStyleSheet('background-color: {};'.format(COLOR_BG))
        self.setCentralWidget(central)

        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # 各区域
        main_layout.addWidget(self._build_header())
        main_layout.addWidget(self._build_info_bar())
        main_layout.addWidget(self._build_shortcut_area(), 1)  # stretch=1
        main_layout.addWidget(self._build_separator())
        main_layout.addWidget(self._build_action_bar())

        # 状态栏
        self.status_bar = QStatusBar()
        self.status_bar.setStyleSheet(
            'QStatusBar {{ background: {}; border-top: 1px solid {}; }}'.format(
                COLOR_CARD_BG, COLOR_BORDER
            )
        )
        self.setStatusBar(self.status_bar)

        self.status_label = QLabel('就绪')
        self.status_label.setStyleSheet('color: {};'.format(COLOR_MUTED))
        self.status_bar.addWidget(self.status_label, 1)

        self.count_label = QLabel()
        self.count_label.setStyleSheet('color: {};'.format(COLOR_MUTED))
        self.status_bar.addPermanentWidget(self.count_label)

    def _build_header(self):
        """顶部标题栏"""
        frame = QWidget()
        frame.setStyleSheet('background-color: {};'.format(COLOR_CARD_BG))
        layout = QHBoxLayout(frame)
        layout.setContentsMargins(16, 10, 16, 10)

        # 左侧：齿轮小图标 + 标题
        icon_label = QLabel()
        icon_label.setPixmap(_draw_gear_pixmap(28, QColor(COLOR_GEAR)))
        layout.addWidget(icon_label)

        title = QLabel('Linux 快捷键管理器')
        title.setFont(QFont(FONT_UI, 12, QFont.Bold))
        title.setStyleSheet('color: {};'.format(COLOR_PRIMARY))
        layout.addWidget(title)

        layout.addStretch()

        # 模拟模式标记
        if self.simulation:
            sim_badge = QLabel('[{}]'.format(self.platform_name))
            sim_badge.setFont(QFont(FONT_UI, 9, QFont.Bold))
            sim_badge.setStyleSheet(
                'background-color: #FFF3E0;'
                'color: {};'
                'border-radius: 3px;'
                'padding: 2px 8px;'.format(COLOR_WARNING)
            )
            layout.addWidget(sim_badge)

            sim_hint = QLabel('模拟模式')
            sim_hint.setFont(QFont(FONT_UI, 8))
            sim_hint.setStyleSheet('color: {};'.format(COLOR_HINT))
            layout.addWidget(sim_hint)

        layout.addSpacing(12)

        # 刷新按钮
        refresh_btn = QPushButton('刷新检测')
        refresh_btn.setFixedWidth(80)
        refresh_btn.setFont(QFont(FONT_UI, 9))
        refresh_btn.clicked.connect(self._on_refresh)
        layout.addWidget(refresh_btn)

        return frame

    def _build_info_bar(self):
        """DE 信息栏"""
        frame = QWidget()
        frame.setStyleSheet('background-color: {};'.format(COLOR_BG))
        layout = QHBoxLayout(frame)
        layout.setContentsMargins(16, 4, 16, 4)

        de_name = DE_NAMES.get(self.de_type, self.de_type)
        info_text = '桌面环境: {}  |  Python {}  |  {}'.format(
            de_name,
            sys.version.split()[0],
            self.platform_name,
        )
        info = QLabel(info_text)
        info.setFont(QFont(FONT_UI, 8))
        info.setStyleSheet('color: {};'.format(COLOR_MUTED))
        layout.addWidget(info)

        layout.addStretch()

        return frame

    def _build_shortcut_area(self):
        """可滚动的快捷键列表区域"""
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet(
            'QScrollArea {{ background-color: {}; border: none; }}'.format(COLOR_BG)
        )

        self.scroll_content = QWidget()
        self.scroll_content.setStyleSheet('background-color: {};'.format(COLOR_BG))
        self.scroll_layout = QVBoxLayout(self.scroll_content)
        self.scroll_layout.setContentsMargins(12, 8, 12, 8)
        self.scroll_layout.setSpacing(6)
        self.scroll_layout.addStretch()  # 底部弹簧

        scroll.setWidget(self.scroll_content)
        return scroll

    def _build_separator(self):
        """水平分隔线"""
        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setStyleSheet('color: {};'.format(COLOR_BORDER))
        sep.setFixedHeight(1)
        return sep

    def _build_action_bar(self):
        """底部操作按钮栏"""
        frame = QWidget()
        frame.setStyleSheet('background-color: {};'.format(COLOR_CARD_BG))
        layout = QHBoxLayout(frame)
        layout.setContentsMargins(16, 8, 16, 8)
        layout.setSpacing(8)

        # 左侧按钮组
        self.btn_disable_all = QPushButton('全部禁用')
        self.btn_disable_all.setFixedWidth(80)
        self.btn_disable_all.setFont(QFont(FONT_UI, 9))
        self.btn_disable_all.clicked.connect(self._on_disable_all)
        layout.addWidget(self.btn_disable_all)

        self.btn_enable_all = QPushButton('全部启用')
        self.btn_enable_all.setFixedWidth(80)
        self.btn_enable_all.setFont(QFont(FONT_UI, 9))
        self.btn_enable_all.clicked.connect(self._on_enable_all)
        layout.addWidget(self.btn_enable_all)

        self.btn_restore = QPushButton('恢复默认')
        self.btn_restore.setFixedWidth(80)
        self.btn_restore.setFont(QFont(FONT_UI, 9))
        self.btn_restore.clicked.connect(self._on_restore_defaults)
        layout.addWidget(self.btn_restore)

        layout.addStretch()

        # 右侧：应用按钮（强调样式）
        self.btn_apply = QPushButton('应用更改')
        self.btn_apply.setFixedWidth(100)
        self.btn_apply.setFont(QFont(FONT_UI, 10, QFont.Bold))
        self.btn_apply.setStyleSheet(
            'QPushButton {{'
            '  background-color: {};'
            '  color: white;'
            '  border-radius: 4px;'
            '  padding: 6px 12px;'
            '  border: none;'
            '}}'
            'QPushButton:hover {{'
            '  background-color: {};'
            '}}'
            'QPushButton:pressed {{'
            '  background-color: {};'
            '}}'.format(
                COLOR_PRIMARY, COLOR_ACCENT, '#0D47A1'
            )
        )
        self.btn_apply.clicked.connect(self._on_apply)
        layout.addWidget(self.btn_apply)

        return frame

    # ── 快捷键列表刷新 ────────────────────────────────────

    def _refresh_shortcut_list(self):
        """重建快捷键行列表"""
        # 清除旧内容（保留 stretch 在末尾）
        while self.scroll_layout.count() > 1:
            item = self.scroll_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        self.rows.clear()

        # 按分类分组
        categories = {}
        cat_order = ['系统', '桌面与窗口', '工作区', '截图', '文件与启动器']
        for item in self.summary:
            cat = item['category']
            if cat not in categories:
                categories[cat] = []
            categories[cat].append(item)

        # 排序分类
        ordered_cats = [c for c in cat_order if c in categories]
        ordered_cats += [c for c in sorted(categories) if c not in ordered_cats]

        total_enabled = 0
        total_available = 0

        for cat in ordered_cats:
            items = categories[cat]

            # 分组框
            group = QGroupBox(cat)
            group.setFont(QFont(FONT_UI, 10, QFont.Bold))
            group.setStyleSheet(
                'QGroupBox {{'
                '  background-color: {};'
                '  border: 1px solid {};'
                '  border-radius: 6px;'
                '  margin-top: 8px;'
                '  padding-top: 12px;'
                '  font-weight: bold;'
                '  color: {};'
                '}}'
                'QGroupBox::title {{'
                '  subcontrol-origin: margin;'
                '  left: 12px;'
                '  padding: 0 6px;'
                '  color: {};'
                '}}'.format(
                    COLOR_CARD_BG, COLOR_BORDER, COLOR_PRIMARY, COLOR_PRIMARY
                )
            )

            group_layout = QVBoxLayout(group)
            group_layout.setContentsMargins(8, 14, 8, 8)
            group_layout.setSpacing(2)

            for item in items:
                total_available += 1
                if item.get('enabled', True):
                    total_enabled += 1

                row = ShortcutRow(item)
                self.rows[item['id']] = row
                group_layout.addWidget(row)

            self.scroll_layout.insertWidget(self.scroll_layout.count() - 1, group)

        self.count_label.setText(
            '已启用 {}/{} 项快捷键'.format(total_enabled, total_available)
        )

    # ── 事件处理 ──────────────────────────────────────────

    def _on_refresh(self):
        """刷新桌面环境和快捷键状态"""
        self._set_status('正在刷新...')

        self.de_type = detect_desktop_environment()
        self.simulation = is_simulation_mode()
        self.platform_name = self._get_platform_label()
        self.manager = ShortcutStateManager(self.de_type)
        self.summary = self.manager.probe_shortcuts()

        # 重建整个窗口（简化处理，确保 header 也更新）
        central = self.centralWidget()
        if central:
            central.deleteLater()
        self._init_ui()
        self._refresh_shortcut_list()
        self._set_status(
            '刷新完成 - 桌面环境: {}'.format(
                DE_NAMES.get(self.de_type, self.de_type)
            )
        )

    def _on_disable_all(self):
        """全部禁用"""
        if not self._confirm('全部禁用', '确定要禁用所有快捷键吗？'):
            return
        self.manager.disable_all()
        self.summary = self.manager.get_summary()
        self._refresh_shortcut_list()
        self._set_status('已禁用全部快捷键，点击「应用更改」使设置生效')

    def _on_enable_all(self):
        """全部启用"""
        if not self._confirm('全部启用', '确定要启用（恢复）所有快捷键吗？'):
            return
        self.manager.enable_all()
        self.summary = self.manager.get_summary()
        self._refresh_shortcut_list()
        self._set_status('已启用全部快捷键，点击「应用更改」使设置生效')

    def _on_restore_defaults(self):
        """恢复默认"""
        if not self._confirm(
            '恢复默认',
            '确定要将所有快捷键恢复为系统默认值吗？\n\n'
            '此操作会重置所有快捷键为系统原始设置。'
        ):
            return
        count = self.manager.restore_all_defaults()
        self.summary = self.manager.get_summary()
        self._refresh_shortcut_list()
        self._set_status(
            '已恢复 {} 项快捷键为默认值，点击「应用更改」使设置生效'.format(count)
        )

    def _on_apply(self):
        """应用更改"""
        # 收集用户勾选变更
        enabled_map = {}
        for sc_id, row in self.rows.items():
            wanted = row.checkbox.isChecked()
            # 找到原始状态
            for item in self.summary:
                if item['id'] == sc_id:
                    if wanted != item.get('enabled', True):
                        enabled_map[sc_id] = wanted
                    break

        if not enabled_map:
            self._set_status('没有检测到更改，无需应用')
            return

        # 构建变更列表
        changes = []
        for sc_id, enable in enabled_map.items():
            name = sc_id
            for item in self.summary:
                if item['id'] == sc_id:
                    name = item['name']
                    break
            changes.append('  {}: {}'.format('启用' if enable else '禁用', name))

        if not self._confirm(
            '应用更改',
            '将应用以下更改:\n\n{}\n\n确定要继续吗？'.format('\n'.join(changes))
        ):
            return

        self._set_status('正在应用更改...')
        QApplication.processEvents()

        success, fail = self.manager.apply_changes(enabled_map)
        self.summary = self.manager.get_summary()

        # 更新各行状态
        for item in self.summary:
            if item['id'] in self.rows:
                self.rows[item['id']].update_status(item)

        if fail == 0:
            self._set_status('应用成功 - {} 项更改已生效'.format(success))
        else:
            self._set_status(
                '应用完成 - 成功 {} 项, 失败 {} 项'.format(success, fail)
            )
            QMessageBox.warning(
                self, '部分失败',
                '{} 项更改应用成功，{} 项失败。\n\n'
                '请检查快捷键对应的 gsettings schema 是否存在。'.format(
                    success, fail
                )
            )

    # ── 辅助方法 ──────────────────────────────────────────

    def _set_status(self, message):
        """更新状态栏消息"""
        self.status_label.setText(message)

    def _confirm(self, title, message):
        """确认对话框"""
        result = QMessageBox.question(
            self, title, message,
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        return result == QMessageBox.Yes

    def _get_platform_label(self):
        """获取平台标签"""
        if sys.platform.startswith('linux'):
            if self.simulation:
                return 'Linux (无 gsettings)'
            return 'Linux'
        elif sys.platform.startswith('win'):
            return 'Windows'
        elif sys.platform.startswith('darwin'):
            return 'macOS'
        return sys.platform

    def _set_initial_status(self):
        """设置初始状态栏消息"""
        if self.simulation:
            self._set_status(
                '{} 模拟模式 - 在 Linux 系统上运行以实际管理系统快捷键'.format(
                    self.platform_name
                )
            )
        else:
            self._set_status(
                '就绪 - 已检测到 {} 桌面环境'.format(
                    DE_NAMES.get(self.de_type, self.de_type)
                )
            )


# ============================================================
# 应用启动
# ============================================================

def main():
    """主入口"""

    # PyQt5 可用性检查
    try:
        from PyQt5 import QtWidgets  # noqa: F401
    except ImportError:
        print('=' * 60)
        print('错误: 未找到 PyQt5 模块')
        print('')
        print('请安装 PyQt5:')
        print('  Ubuntu/Debian/UOS: sudo apt install python3-pyqt5')
        print('  Kylin:             sudo apt install python3-pyqt5')
        print('  Fedora/RHEL:       sudo dnf install python3-qt5')
        print('  或:                pip install PyQt5')
        print('=' * 60)
        sys.exit(1)

    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    app.setApplicationName('Linux 快捷键管理器')
    app.setWindowIcon(create_gear_icon(64))

    # 全局 Fusion 样式微调
    app.setStyleSheet(
        'QToolTip {{'
        '  background-color: white;'
        '  color: {};'
        '  border: 1px solid {};'
        '}}'.format(COLOR_TEXT, COLOR_BORDER)
    )

    window = MainWindow()
    window.show()

    sys.exit(app.exec_())


if __name__ == '__main__':
    main()
