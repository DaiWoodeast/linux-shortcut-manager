#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Linux 快捷键管理器 - 核心后端模块
兼容 Python 3.7+, 支持 UOS (DDE) 和 Kylin (UKUI) 桌面环境

功能:
    - 桌面环境自动检测 (DDE / UKUI / GNOME / KDE / XFCE)
    - 通过 gsettings 读写系统快捷键配置
    - 快捷键状态备份与恢复
    - 非 Linux 平台自动进入模拟模式
"""

import os
import sys
import json
import shutil
import subprocess
import platform
from collections import OrderedDict

# ============================================================
# 常量定义
# ============================================================

# 状态文件目录
CONFIG_DIR = os.path.join(
    os.environ.get('XDG_CONFIG_HOME', os.path.expanduser('~/.config')),
    'shortcut-manager'
)
STATE_FILE = os.path.join(CONFIG_DIR, 'state.json')

# 禁用值（gsettings 空字符串数组）
DISABLED_VALUE = "@as []"

# 桌面环境名称映射
DE_NAMES = {
    'dde': 'DDE (UOS / Deepin)',
    'ukui': 'UKUI (Kylin / 麒麟)',
    'gnome': 'GNOME',
    'kde': 'KDE Plasma',
    'xfce': 'XFCE',
    'unknown': '未知桌面环境',
}

# ============================================================
# 平台检测
# ============================================================

def is_linux():
    """判断当前是否为 Linux 系统"""
    return sys.platform.startswith('linux')


def is_simulation_mode():
    """判断是否运行在模拟模式（非 Linux 或 gsettings 不可用）"""
    if not is_linux():
        return True
    if shutil.which('gsettings') is None:
        return True
    return False


# ============================================================
# 桌面环境检测
# ============================================================

def detect_desktop_environment():
    """
    检测当前桌面环境。
    按优先级尝试多种检测方式:
        1. $XDG_CURRENT_DESKTOP 环境变量（最可靠）
        2. $GDMSESSION 环境变量
        3. $DESKTOP_SESSION 环境变量
        4. 进程列表检测
    返回: 'dde' | 'ukui' | 'gnome' | 'kde' | 'xfce' | 'unknown'
    """
    if is_simulation_mode():
        return _detect_de_from_env()

    # 方法1: XDG_CURRENT_DESKTOP (最标准的方式)
    result = _detect_de_from_env()
    if result != 'unknown':
        return result

    # 方法2: 进程列表检测
    try:
        proc = subprocess.run(
            ['ps', '-e'], capture_output=True, text=True, timeout=5
        )
        stdout = proc.stdout.lower()
        if 'dde-dock' in stdout or 'dde-desktop' in stdout or 'dde-session' in stdout:
            return 'dde'
        if 'ukui-' in stdout or 'ukui-session' in stdout:
            return 'ukui'
        if 'gnome-shell' in stdout:
            return 'gnome'
        if 'plasmashell' in stdout:
            return 'kde'
        if 'xfce4-session' in stdout or 'xfdesktop' in stdout:
            return 'xfce'
    except Exception:
        pass

    return 'unknown'


def _detect_de_from_env():
    """从环境变量检测桌面环境"""
    # XDG_CURRENT_DESKTOP 是最可靠的标准环境变量
    xdg = os.environ.get('XDG_CURRENT_DESKTOP', '').lower()
    gdm = os.environ.get('GDMSESSION', '').lower()
    desktop = os.environ.get('DESKTOP_SESSION', '').lower()

    # 组合所有来源进行关键词匹配
    combined = '{} {} {}'.format(xdg, gdm, desktop)

    if 'deepin' in combined:
        return 'dde'
    if 'ukui' in combined:
        return 'ukui'
    if 'gnome' in combined and 'ukui' not in combined:
        return 'gnome'
    if 'kde' in combined or 'plasma' in combined:
        return 'kde'
    if 'xfce' in combined:
        return 'xfce'

    # 单独检查 XDG
    if 'unity' in xdg:
        return 'gnome'  # Unity 使用 GNOME 快捷键系统
    if 'budgie' in xdg:
        return 'gnome'  # Budgie 也使用 GNOME 快捷键
    if 'cinnamon' in xdg:
        return 'gnome'  # Cinnamon 基于 GNOME

    return 'unknown'


# ============================================================
# gsettings 命令封装
# ============================================================

class GSettingsError(Exception):
    """gsettings 操作异常"""
    pass


def gsettings_get(schema, key):
    """
    获取 gsettings 键值。
    返回: 字符串值（如 "['<Super>d']"），失败返回 None
    """
    if is_simulation_mode():
        return _simulation_store_get(schema, key)

    try:
        proc = subprocess.run(
            ['gsettings', 'get', schema, key],
            capture_output=True, text=True, timeout=10
        )
        if proc.returncode == 0:
            return proc.stdout.strip()
        return None
    except FileNotFoundError:
        return None
    except Exception as e:
        raise GSettingsError('gsettings get 失败: {} {} - {}'.format(schema, key, str(e)))


def gsettings_set(schema, key, value):
    """
    设置 gsettings 键值。
    返回: True 表示成功，False 表示失败
    """
    if is_simulation_mode():
        return _simulation_store_set(schema, key, value)

    try:
        proc = subprocess.run(
            ['gsettings', 'set', schema, key, value],
            capture_output=True, text=True, timeout=10
        )
        return proc.returncode == 0
    except FileNotFoundError:
        return False
    except Exception as e:
        raise GSettingsError('gsettings set 失败: {} {} = {} - {}'.format(
            schema, key, value, str(e)))


def gsettings_list_schemas():
    """
    列出系统中所有可用的 gsettings schema。
    返回: schema 名称列表
    """
    if is_simulation_mode():
        return list(_SIMULATION_STORE.keys())

    try:
        proc = subprocess.run(
            ['gsettings', 'list-schemas'],
            capture_output=True, text=True, timeout=15
        )
        if proc.returncode == 0:
            return [line.strip() for line in proc.stdout.splitlines() if line.strip()]
        return []
    except Exception:
        return []


def gsettings_schema_exists(schema):
    """
    检查指定的 schema 是否存在。
    """
    schemas = gsettings_list_schemas()
    return schema in schemas


def gsettings_list_keys(schema):
    """
    列出指定 schema 下的所有 key。
    返回: key 名称列表
    """
    if is_simulation_mode():
        store = _SIMULATION_STORE.get(schema, {})
        return list(store.keys())

    try:
        proc = subprocess.run(
            ['gsettings', 'list-keys', schema],
            capture_output=True, text=True, timeout=10
        )
        if proc.returncode == 0:
            return [line.strip() for line in proc.stdout.splitlines() if line.strip()]
        return []
    except Exception:
        return []


# ============================================================
# 模拟模式存储（用于 Windows 开发测试）
# ============================================================

# 模拟 gsettings 数据的内存存储
_SIMULATION_STORE = {}

# 默认模拟值
_SIMULATION_DEFAULTS = {
    'org.gnome.desktop.wm.keybindings': {
        'show-desktop': "['<Super>d']",
        'switch-applications': "['<Super>Tab']",
        'switch-windows': "['<Alt>Tab']",
        'switch-to-workspace-left': "['<Control><Alt>Left']",
        'switch-to-workspace-right': "['<Control><Alt>Right']",
        'maximize': "['<Super>Up']",
        'unmaximize': "['<Super>Down']",
        'minimize': "['<Super>h']",
        'close': "['<Alt>F4']",
        'begin-move': "['<Alt>F7']",
        'begin-resize': "['<Alt>F8']",
        'toggle-maximized': "['<Alt>F10']",
        'toggle-fullscreen': "['<Super>F11']",
        'move-to-side-w': "['<Super>Left']",
        'move-to-side-e': "['<Super>Right']",
        'move-to-side-n': "['<Super>Up']",
        'move-to-side-s': "['<Super>Down']",
    },
    'org.gnome.settings-daemon.plugins.media-keys': {
        'screensaver': "['<Super>l']",
        'terminal': "['<Control><Alt>t']",
        'home': "['<Super>e']",
        'screenshot': "['Print']",
        'window-screenshot': "['<Alt>Print']",
        'area-screenshot': "['<Shift>Print']",
        'logout': "['<Control><Alt>Delete']",
        'calculator': "['<Super>c']",
        'email': "['<Super>m']",
        'www': "['<Super>w']",
        'search': "['<Super>f']",
    },
    'org.gnome.shell.keybindings': {
        'toggle-overview': "['<Super>s']",
        'toggle-application-view': "['<Super>a']",
        'focus-active-notification': "['<Super>n']",
        'toggle-message-tray': "['<Super>m']",
    },
    'org.gnome.mutter.keybindings': {
        'switch-monitor': "['<Super>p']",
    },
}


def _init_simulation_store():
    """初始化模拟存储（使用预定义的默认值）"""
    global _SIMULATION_STORE
    if not _SIMULATION_STORE:
        import copy
        _SIMULATION_STORE = copy.deepcopy(_SIMULATION_DEFAULTS)


def _simulation_store_get(schema, key):
    """模拟 gsettings get 操作"""
    _init_simulation_store()
    schema_data = _SIMULATION_STORE.get(schema, {})
    return schema_data.get(key, None)


def _simulation_store_set(schema, key, value):
    """模拟 gsettings set 操作"""
    _init_simulation_store()
    if schema not in _SIMULATION_STORE:
        _SIMULATION_STORE[schema] = {}
    _SIMULATION_STORE[schema][key] = value
    return True


# ============================================================
# 快捷键定义
# ============================================================

def get_shortcut_definitions(de_type):
    """
    获取指定桌面环境的快捷键定义列表。
    每个快捷键定义包含:
        - id: 唯一标识符
        - name: 中文名称
        - description: 中文描述
        - category: 分类标签
        - schemas: [(schema, key), ...] 候选 gsettings 路径列表
    """
    # 所有桌面环境共享的基础快捷键定义
    # 每个快捷键可配置多条 (schema, key) 候选，运行时按顺序探测
    common_shortcuts = [
        # ── 系统 ──
        {
            'id': 'lock-screen',
            'name': '锁屏',
            'description': '锁定屏幕，需要密码重新登录',
            'category': '系统',
            'default_binding': 'Super+L',
            'schemas': [
                ('org.gnome.settings-daemon.plugins.media-keys', 'screensaver'),
                ('org.ukui.settings-daemon.plugins.media-keys', 'screensaver'),
                ('com.deepin.dde.keybinding.system', 'lock-screen'),
            ],
        },
        {
            'id': 'terminal',
            'name': '打开终端',
            'description': '快速启动终端模拟器',
            'category': '系统',
            'default_binding': 'Ctrl+Alt+T',
            'schemas': [
                ('org.gnome.settings-daemon.plugins.media-keys', 'terminal'),
                ('org.ukui.settings-daemon.plugins.media-keys', 'terminal'),
                ('com.deepin.dde.keybinding.system', 'terminal'),
            ],
        },
        {
            'id': 'logout',
            'name': '注销/关机',
            'description': '显示注销或关机对话框',
            'category': '系统',
            'default_binding': 'Ctrl+Alt+Del',
            'schemas': [
                ('org.gnome.settings-daemon.plugins.media-keys', 'logout'),
                ('org.ukui.settings-daemon.plugins.media-keys', 'logout'),
                ('com.deepin.dde.keybinding.system', 'logout'),
            ],
        },
        {
            'id': 'lock-screen-alt',
            'name': '锁屏（备用组合键）',
            'description': '锁屏的替代快捷键组合',
            'category': '系统',
            'default_binding': 'Super+L',
            'schemas': [
                ('org.gnome.settings-daemon.plugins.media-keys', 'screensaver'),
            ],
        },

        # ── 桌面与窗口 ──
        {
            'id': 'show-desktop',
            'name': '显示桌面',
            'description': '最小化所有窗口，显示桌面',
            'category': '桌面与窗口',
            'default_binding': 'Super+D',
            'schemas': [
                ('org.gnome.desktop.wm.keybindings', 'show-desktop'),
                ('org.ukui.wm.keybindings', 'show-desktop'),
                ('com.deepin.dde.keybinding.system', 'show-desktop'),
                ('com.deepin.dde.wm', 'show-desktop'),
            ],
        },
        {
            'id': 'switch-windows',
            'name': '切换窗口',
            'description': '在当前工作区的窗口之间切换',
            'category': '桌面与窗口',
            'default_binding': 'Alt+Tab',
            'schemas': [
                ('org.gnome.desktop.wm.keybindings', 'switch-windows'),
                ('org.ukui.wm.keybindings', 'switch-windows'),
            ],
        },
        {
            'id': 'switch-applications',
            'name': '切换应用',
            'description': '在所有应用程序之间切换',
            'category': '桌面与窗口',
            'default_binding': 'Super+Tab',
            'schemas': [
                ('org.gnome.desktop.wm.keybindings', 'switch-applications'),
                ('org.ukui.wm.keybindings', 'switch-applications'),
            ],
        },
        {
            'id': 'close-window',
            'name': '关闭窗口',
            'description': '关闭当前活动窗口',
            'category': '桌面与窗口',
            'default_binding': 'Alt+F4',
            'schemas': [
                ('org.gnome.desktop.wm.keybindings', 'close'),
                ('org.ukui.wm.keybindings', 'close'),
            ],
        },
        {
            'id': 'maximize',
            'name': '最大化窗口',
            'description': '将当前窗口最大化',
            'category': '桌面与窗口',
            'default_binding': 'Super+Up',
            'schemas': [
                ('org.gnome.desktop.wm.keybindings', 'maximize'),
                ('org.ukui.wm.keybindings', 'maximize'),
            ],
        },
        {
            'id': 'unmaximize',
            'name': '取消最大化',
            'description': '将最大化窗口还原为原始大小',
            'category': '桌面与窗口',
            'default_binding': 'Super+Down',
            'schemas': [
                ('org.gnome.desktop.wm.keybindings', 'unmaximize'),
                ('org.ukui.wm.keybindings', 'unmaximize'),
            ],
        },
        {
            'id': 'minimize',
            'name': '最小化窗口',
            'description': '将当前窗口最小化到任务栏',
            'category': '桌面与窗口',
            'default_binding': 'Super+H',
            'schemas': [
                ('org.gnome.desktop.wm.keybindings', 'minimize'),
                ('org.ukui.wm.keybindings', 'minimize'),
            ],
        },
        {
            'id': 'toggle-fullscreen',
            'name': '全屏切换',
            'description': '切换窗口的全屏状态',
            'category': '桌面与窗口',
            'default_binding': 'F11',
            'schemas': [
                ('org.gnome.desktop.wm.keybindings', 'toggle-fullscreen'),
                ('org.ukui.wm.keybindings', 'toggle-fullscreen'),
            ],
        },
        {
            'id': 'tile-left',
            'name': '窗口平铺到左侧',
            'description': '将窗口平铺到屏幕左半部分',
            'category': '桌面与窗口',
            'default_binding': 'Super+Left',
            'schemas': [
                ('org.gnome.desktop.wm.keybindings', 'move-to-side-w'),
                ('org.ukui.wm.keybindings', 'move-to-side-w'),
            ],
        },
        {
            'id': 'tile-right',
            'name': '窗口平铺到右侧',
            'description': '将窗口平铺到屏幕右半部分',
            'category': '桌面与窗口',
            'default_binding': 'Super+Right',
            'schemas': [
                ('org.gnome.desktop.wm.keybindings', 'move-to-side-e'),
                ('org.ukui.wm.keybindings', 'move-to-side-e'),
            ],
        },
        {
            'id': 'begin-move',
            'name': '移动窗口',
            'description': '使用键盘移动当前窗口位置',
            'category': '桌面与窗口',
            'default_binding': 'Alt+F7',
            'schemas': [
                ('org.gnome.desktop.wm.keybindings', 'begin-move'),
                ('org.ukui.wm.keybindings', 'begin-move'),
            ],
        },

        # ── 工作区 ──
        {
            'id': 'switch-workspace-right',
            'name': '切换到右侧工作区',
            'description': '切换到右边的工作区',
            'category': '工作区',
            'default_binding': 'Ctrl+Alt+->',
            'schemas': [
                ('org.gnome.desktop.wm.keybindings', 'switch-to-workspace-right'),
                ('org.ukui.wm.keybindings', 'switch-to-workspace-right'),
            ],
        },
        {
            'id': 'switch-workspace-left',
            'name': '切换到左侧工作区',
            'description': '切换到左边的工作区',
            'category': '工作区',
            'default_binding': 'Ctrl+Alt+<-',
            'schemas': [
                ('org.gnome.desktop.wm.keybindings', 'switch-to-workspace-left'),
                ('org.ukui.wm.keybindings', 'switch-to-workspace-left'),
            ],
        },
        {
            'id': 'move-to-workspace-right',
            'name': '窗口移至右侧工作区',
            'description': '将当前窗口移到右边的工作区',
            'category': '工作区',
            'default_binding': 'Ctrl+Alt+Shift+->',
            'schemas': [
                ('org.gnome.desktop.wm.keybindings', 'move-to-workspace-right'),
                ('org.ukui.wm.keybindings', 'move-to-workspace-right'),
            ],
        },
        {
            'id': 'move-to-workspace-left',
            'name': '窗口移至左侧工作区',
            'description': '将当前窗口移到左边的工作区',
            'category': '工作区',
            'default_binding': 'Ctrl+Alt+Shift+<-',
            'schemas': [
                ('org.gnome.desktop.wm.keybindings', 'move-to-workspace-left'),
                ('org.ukui.wm.keybindings', 'move-to-workspace-left'),
            ],
        },

        # ── 截图 ──
        {
            'id': 'screenshot',
            'name': '全屏截图',
            'description': '截取整个屏幕',
            'category': '截图',
            'default_binding': 'Print',
            'schemas': [
                ('org.gnome.settings-daemon.plugins.media-keys', 'screenshot'),
                ('org.ukui.settings-daemon.plugins.media-keys', 'screenshot'),
                ('com.deepin.dde.keybinding.system', 'screenshot'),
            ],
        },
        {
            'id': 'window-screenshot',
            'name': '窗口截图',
            'description': '截取当前活动窗口',
            'category': '截图',
            'default_binding': 'Alt+Print',
            'schemas': [
                ('org.gnome.settings-daemon.plugins.media-keys', 'window-screenshot'),
                ('org.ukui.settings-daemon.plugins.media-keys', 'window-screenshot'),
                ('com.deepin.dde.keybinding.system', 'window-screenshot'),
            ],
        },
        {
            'id': 'area-screenshot',
            'name': '区域截图',
            'description': '截取选定区域',
            'category': '截图',
            'default_binding': 'Shift+Print',
            'schemas': [
                ('org.gnome.settings-daemon.plugins.media-keys', 'area-screenshot'),
                ('org.ukui.settings-daemon.plugins.media-keys', 'area-screenshot'),
                ('com.deepin.dde.keybinding.system', 'area-screenshot'),
            ],
        },

        # ── 文件与启动器 ──
        {
            'id': 'file-manager',
            'name': '文件管理器',
            'description': '打开文件管理器',
            'category': '文件与启动器',
            'default_binding': 'Super+E',
            'schemas': [
                ('org.gnome.settings-daemon.plugins.media-keys', 'home'),
                ('org.ukui.settings-daemon.plugins.media-keys', 'home'),
                ('com.deepin.dde.keybinding.system', 'file-manager'),
            ],
        },
        {
            'id': 'app-overview',
            'name': '应用列表',
            'description': '显示所有已安装的应用程序',
            'category': '文件与启动器',
            'default_binding': 'Super+A',
            'schemas': [
                ('org.gnome.shell.keybindings', 'toggle-application-view'),
                ('org.ukui.control-center.keybindings', 'application-view'),
            ],
        },
        {
            'id': 'toggle-overview',
            'name': '活动概览',
            'description': '显示工作区和窗口概览',
            'category': '文件与启动器',
            'default_binding': 'Super+S',
            'schemas': [
                ('org.gnome.shell.keybindings', 'toggle-overview'),
                ('org.ukui.control-center.keybindings', 'overview'),
            ],
        },
        {
            'id': 'calculator',
            'name': '计算器',
            'description': '打开计算器应用',
            'category': '文件与启动器',
            'default_binding': 'Super+C',
            'schemas': [
                ('org.gnome.settings-daemon.plugins.media-keys', 'calculator'),
                ('org.ukui.settings-daemon.plugins.media-keys', 'calculator'),
            ],
        },
        {
            'id': 'search',
            'name': '搜索',
            'description': '打开搜索功能',
            'category': '文件与启动器',
            'default_binding': 'Super+F',
            'schemas': [
                ('org.gnome.settings-daemon.plugins.media-keys', 'search'),
                ('org.ukui.settings-daemon.plugins.media-keys', 'search'),
            ],
        },
    ]

    # 根据桌面环境类型添加特定的快捷键
    if de_type == 'dde':
        dde_specific = [
            {
                'id': 'dde-control-center',
                'name': '控制中心',
                'description': '打开 DDE 控制中心',
                'category': '系统',
                'default_binding': 'Super+I',
                'schemas': [
                    ('com.deepin.dde.keybinding.system', 'control-center'),
                ],
            },
            {
                'id': 'dde-launcher',
                'name': '启动器',
                'description': '打开 DDE 应用程序启动器',
                'category': '文件与启动器',
                'default_binding': 'Super+Space',
                'schemas': [
                    ('com.deepin.dde.keybinding.system', 'launcher'),
                ],
            },
            {
                'id': 'dde-notification',
                'name': '通知中心',
                'description': '打开通知中心',
                'category': '系统',
                'default_binding': 'Super+N',
                'schemas': [
                    ('com.deepin.dde.keybinding.system', 'notification-center'),
                ],
            },
            {
                'id': 'dde-clipboard',
                'name': '剪贴板',
                'description': '打开剪贴板历史',
                'category': '系统',
                'default_binding': 'Ctrl+Alt+V',
                'schemas': [
                    ('com.deepin.dde.keybinding.system', 'clipboard'),
                ],
            },
        ]
        common_shortcuts.extend(dde_specific)

    elif de_type == 'ukui':
        ukui_specific = [
            {
                'id': 'ukui-control-center',
                'name': '控制面板',
                'description': '打开 UKUI 控制面板',
                'category': '系统',
                'default_binding': 'Super+I',
                'schemas': [
                    ('org.ukui.control-center.keybindings', 'control-center'),
                ],
            },
            {
                'id': 'ukui-menu',
                'name': '开始菜单',
                'description': '打开 UKUI 开始菜单',
                'category': '文件与启动器',
                'default_binding': 'Super+Space',
                'schemas': [
                    ('org.ukui.menu.keybindings', 'start-menu'),
                ],
            },
            {
                'id': 'ukui-notification',
                'name': '通知中心',
                'description': '打开通知中心',
                'category': '系统',
                'default_binding': 'Super+N',
                'schemas': [
                    ('org.ukui.notification.keybindings', 'notification-center'),
                ],
            },
            {
                'id': 'ukui-peking',
                'name': 'Peking 搜索',
                'description': '打开 Peking 全局搜索',
                'category': '文件与启动器',
                'default_binding': 'Ctrl+Space',
                'schemas': [
                    ('org.ukui.peking.keybindings', 'search'),
                ],
            },
        ]
        common_shortcuts.extend(ukui_specific)

    return common_shortcuts


# ============================================================
# 快捷键状态管理
# ============================================================

class ShortcutStateManager:
    """
    快捷键状态管理器。
    负责:
        - 探测每个快捷键实际使用的 schema/key
        - 读取/保存快捷键当前值
        - 禁用/启用快捷键
        - 状态持久化到 JSON 文件
    """

    def __init__(self, de_type):
        """
        初始化状态管理器。
        参数:
            de_type: 桌面环境类型 ('dde', 'ukui', 'gnome', 等)
        """
        self.de_type = de_type
        self.definitions = get_shortcut_definitions(de_type)
        self.state = {}  # shortcut_id -> {...} 的状态映射
        self._load_state()

    def _load_state(self):
        """从磁盘加载持久化状态"""
        if os.path.exists(STATE_FILE):
            try:
                with open(STATE_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                self.state = data.get('shortcuts', {})
                # 如果 DE 类型发生变化，标记需要重新探测
                saved_de = data.get('desktop_environment', '')
                if saved_de != self.de_type:
                    self.state = {}
            except (json.JSONDecodeError, IOError):
                self.state = {}
        else:
            self.state = {}

    def _save_state(self):
        """将当前状态持久化到磁盘"""
        os.makedirs(CONFIG_DIR, exist_ok=True)
        data = {
            'desktop_environment': self.de_type,
            'shortcuts': self.state,
            'updated_at': _timestamp(),
        }
        try:
            with open(STATE_FILE, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except IOError as e:
            raise GSettingsError('无法保存状态文件: {}'.format(str(e)))

    def probe_shortcuts(self):
        """
        探测所有快捷键定义，找到实际可用的 schema/key。
        对每个快捷键定义，按顺序尝试其候选 schemas，
        使用第一个存在的 schema 并读取当前值。
        返回: 探测结果列表
        """
        available_schemas = None  # 延迟加载

        for sc_def in self.definitions:
            sc_id = sc_def['id']

            # 如果已在状态中有记录且 schema 仍存在，跳过探测
            if sc_id in self.state:
                saved = self.state[sc_id]
                active_schema = saved.get('active_schema', '')
                active_key = saved.get('active_key', '')
                # 验证之前使用的 schema 是否仍然存在
                if gsettings_schema_exists(active_schema):
                    # 刷新当前值
                    current_val = gsettings_get(active_schema, active_key)
                    if current_val is not None:
                        saved['current_value'] = current_val
                        saved['is_disabled'] = (current_val == DISABLED_VALUE or
                                                 current_val == "[]" or
                                                 current_val == "['disabled']" or
                                                 current_val == "['']")
                        continue

            # 需要重新探测
            if available_schemas is None:
                available_schemas = set(gsettings_list_schemas())

            found = False
            for schema, key in sc_def['schemas']:
                if schema in available_schemas:
                    current_val = gsettings_get(schema, key)
                    if current_val is not None:
                        self.state[sc_id] = {
                            'active_schema': schema,
                            'active_key': key,
                            'original_value': current_val,
                            'current_value': current_val,
                            'is_disabled': (current_val == DISABLED_VALUE or
                                            current_val == "[]" or
                                            current_val == "['disabled']" or
                                            current_val == "['']"),
                        }
                        found = True
                        break

            # 所有候选 schema 都不可用
            if not found:
                self.state[sc_id] = {
                    'active_schema': sc_def['schemas'][0][0] if sc_def['schemas'] else '',
                    'active_key': sc_def['schemas'][0][1] if sc_def['schemas'] else '',
                    'original_value': '不可用',
                    'current_value': '不可用',
                    'is_disabled': False,
                    'unavailable': True,
                }

        self._save_state()
        return self.get_summary()

    def get_summary(self):
        """
        获取所有快捷键的状态摘要列表。
        返回: [{id, name, description, category, enabled, value, available}, ...]
        """
        summary = []
        for sc_def in self.definitions:
            sc_id = sc_def['id']
            st = self.state.get(sc_id, {})
            summary.append({
                'id': sc_id,
                'name': sc_def['name'],
                'description': sc_def['description'],
                'category': sc_def['category'],
                'default_binding': sc_def.get('default_binding', ''),
                'enabled': not st.get('is_disabled', False),
                'current_value': st.get('current_value', ''),
                'original_value': st.get('original_value', ''),
                'available': not st.get('unavailable', False),
                'schema': st.get('active_schema', ''),
                'key': st.get('active_key', ''),
            })
        return summary

    def disable_shortcut(self, shortcut_id):
        """
        禁用指定快捷键。
        保存原始值后将快捷键设置为空（禁用）。
        返回: True 成功, False 失败
        """
        if shortcut_id not in self.state:
            return False
        st = self.state[shortcut_id]
        if st.get('unavailable', False):
            return False

        schema = st['active_schema']
        key = st['active_key']
        current = gsettings_get(schema, key)
        if current is not None and current != DISABLED_VALUE:
            # 保存当前值（如果尚未保存原值，或当前值与已保存的原值不同）
            if (not st.get('original_value') or
                    st['original_value'] == DISABLED_VALUE or
                    st['original_value'] == '不可用'):
                st['original_value'] = current

        success = gsettings_set(schema, key, DISABLED_VALUE)
        if success:
            st['is_disabled'] = True
            st['current_value'] = DISABLED_VALUE
            self._save_state()
        return success

    def enable_shortcut(self, shortcut_id):
        """
        启用指定快捷键。
        从备份中恢复原始值。
        返回: True 成功, False 失败
        """
        if shortcut_id not in self.state:
            return False
        st = self.state[shortcut_id]
        if st.get('unavailable', False):
            return False

        schema = st['active_schema']
        key = st['active_key']
        original = st.get('original_value', '')

        # 如果原值不可用（本身就是禁用状态），无法恢复
        if not original or original in (DISABLED_VALUE, '不可用', "['disabled']", "['']", '[]'):
            # 尝试用空数组表示"重置为默认"
            original = '[]'

        success = gsettings_set(schema, key, original)
        if success:
            st['is_disabled'] = False
            st['current_value'] = gsettings_get(schema, key) or original
            self._save_state()
        return success

    def disable_all(self):
        """禁用所有快捷键。返回成功数量"""
        count = 0
        for sc_def in self.definitions:
            if self.disable_shortcut(sc_def['id']):
                count += 1
        return count

    def enable_all(self):
        """启用所有快捷键。返回成功数量"""
        count = 0
        for sc_def in self.definitions:
            if self.enable_shortcut(sc_def['id']):
                count += 1
        return count

    def restore_all_defaults(self):
        """
        将所有快捷键恢复为系统默认值。
        通过设置空数组 '[]' 来触发 gsettings 重置为默认。
        """
        count = 0
        for sc_def in self.definitions:
            sc_id = sc_def['id']
            if sc_id not in self.state:
                continue
            st = self.state[sc_id]
            if st.get('unavailable', False):
                continue
            schema = st['active_schema']
            key = st['active_key']
            # 设置空数组通常会重置为 schema 定义的默认值
            if gsettings_set(schema, key, '[]'):
                st['is_disabled'] = False
                st['current_value'] = gsettings_get(schema, key) or '[]'
                st['original_value'] = st['current_value']
                count += 1
        if count > 0:
            self._save_state()
        return count

    def apply_changes(self, enabled_map):
        """
        根据提供的启用/禁用映射批量应用更改。
        参数:
            enabled_map: {shortcut_id: True/False, ...}
        返回: (success_count, fail_count)
        """
        success = 0
        fail = 0
        for sc_id, should_enable in enabled_map.items():
            if should_enable:
                if self.enable_shortcut(sc_id):
                    success += 1
                else:
                    fail += 1
            else:
                if self.disable_shortcut(sc_id):
                    success += 1
                else:
                    fail += 1
        return success, fail


def _timestamp():
    """获取当前时间戳字符串"""
    import time
    return time.strftime('%Y-%m-%d %H:%M:%S')


# ============================================================
# 命令行探测工具
# ============================================================

def _safe_print(text):
    """安全打印，处理 Windows 控制台编码问题"""
    try:
        print(text)
    except UnicodeEncodeError:
        # 回退到 ASCII 安全版本
        safe = text.encode('ascii', errors='replace').decode('ascii')
        print(safe)


def probe_and_report():
    """
    探测当前系统并输出报告。
    用于命令行调试: python shortcut_core.py --probe
    """
    de_type = detect_desktop_environment()
    print('=' * 60)
    print('Linux 快捷键管理器 - 系统探测报告')
    print('=' * 60)
    print('系统平台:      {}'.format(platform.platform()))
    print('Python 版本:   {}'.format(sys.version.split()[0]))
    print('桌面环境:      {} ({})'.format(DE_NAMES.get(de_type, de_type), de_type))
    print('模拟模式:      {}'.format('是' if is_simulation_mode() else '否'))
    print('gsettings:     {}'.format(
        shutil.which('gsettings') or '未安装'))
    print('')

    if is_simulation_mode() and is_linux():
        print('[警告] 在 Linux 上但未检测到 gsettings，请安装 libglib2.0-bin')
        print('       sudo apt install libglib2.0-bin')
        print('')

    print('可用的 gsettings schemas:')
    schemas = gsettings_list_schemas()
    if schemas:
        for s in sorted(schemas):
            print('  - {}'.format(s))
    else:
        print('  (无)')
    print('')

    print('快捷键定义探测:')
    print('-' * 60)
    definitions = get_shortcut_definitions(de_type)
    available_schemas = set(schemas)

    # 按分类分组显示
    categories = OrderedDict()
    for d in definitions:
        cat = d['category']
        if cat not in categories:
            categories[cat] = []
        categories[cat].append(d)

    # 使用 ASCII 安全的状态标记
    MARK_OK = '[OK]'
    MARK_NO_KEY = '[NO_KEY]'
    MARK_UNAVAIL = '[UNAVAIL]'

    for cat, items in categories.items():
        _safe_print('[{}]'.format(cat))
        for item in items:
            found = False
            for schema, key in item['schemas']:
                if schema in available_schemas:
                    val = gsettings_get(schema, key)
                    status = '{} 可用'.format(MARK_OK) if val is not None else '{} key不存在'.format(MARK_NO_KEY)
                    _safe_print('  {} {} -> {}.{} = {}'.format(
                        status, item['name'], schema, key, val or '(空)'))
                    found = True
                    break
            if not found:
                _safe_print('  {} 不可用 {} -> 无匹配的 schema'.format(MARK_UNAVAIL, item['name']))
        print('')

    return de_type


# ============================================================
# 主程序入口（用于命令行探测）
# ============================================================

if __name__ == '__main__':
    if '--probe' in sys.argv or '-p' in sys.argv:
        probe_and_report()
    elif '--list-de' in sys.argv:
        de_type = detect_desktop_environment()
        print(de_type)
    elif '--schemas' in sys.argv:
        for s in sorted(gsettings_list_schemas()):
            print(s)
    else:
        print('快捷键管理器核心模块')
        print('用法:')
        print('  python shortcut_core.py --probe    探测系统并输出报告')
        print('  python shortcut_core.py --list-de  仅输出桌面环境类型')
        print('  python shortcut_core.py --schemas  列出所有 schemas')
