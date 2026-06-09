# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller 构建配置文件 - Linux 快捷键管理器
兼容 UOS x86 (Python 3.7) 和 Kylin ARM (Python 3.8)

使用方法:
    pyinstaller shortcut-manager.spec

或使用构建脚本:
    bash build.sh
"""

import sys
import os

# 确定当前平台的 Python 版本
PYTHON_VERSION = '{}.{}'.format(sys.version_info.major, sys.version_info.minor)

# 基础配置
app_name = 'shortcut-manager'

# 根据 CPU 架构确定输出名称后缀
import platform as _platform
_machine = _platform.machine()
if 'aarch64' in _machine or 'arm64' in _machine or 'armv8' in _machine:
    arch_suffix = 'arm64'
elif 'armv7' in _machine or 'arm' in _machine:
    arch_suffix = 'armhf'
else:
    arch_suffix = 'amd64'

output_name = '{}-{}-py{}'.format(app_name, arch_suffix, PYTHON_VERSION.replace('.', ''))

a = Analysis(
    ['main_qt.py'],
    pathex=[],
    binaries=[],
    datas=[
        # 将 shortcut_core.py 作为数据文件包含
        ('shortcut_core.py', '.'),
    ],
    hiddenimports=[
        # PyQt5 隐藏导入
        'PyQt5',
        'PyQt5.QtCore',
        'PyQt5.QtGui',
        'PyQt5.QtWidgets',
        # 核心模块
        'shortcut_core',
        # 系统相关
        'subprocess',
        'json',
        'os',
        'sys',
        'platform',
        'shutil',
        'collections',
        'math',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        # 排除不需要的大型库以减小体积
        'numpy',
        'pandas',
        'matplotlib',
        'PIL',
        'cv2',
        'tensorflow',
        'torch',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=None,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=None)

# 可执行文件配置
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name=output_name,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,       # 不显示控制台窗口
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,           # 如有需要可设置图标路径
)

# 清理旧构建文件
coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name=output_name,
)
