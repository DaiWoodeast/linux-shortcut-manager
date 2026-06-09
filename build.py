#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
跨平台构建辅助脚本 - Linux 快捷键管理器
支持在 Windows/Linux 上生成 PyInstaller 构建命令

用法:
    python build.py              # 生成构建命令
    python build.py --run        # 执行构建
    python build.py --dry-run    # 仅显示将执行的命令
    python build.py --spec       # 输出 spec 文件路径信息
"""

import sys
import os
import platform
import shutil
import subprocess

# ============================================================
# 平台信息获取
# ============================================================

def get_platform_info():
    """获取当前平台详细信息"""
    info = {
        'system': platform.system(),
        'machine': platform.machine(),
        'python_version': '{}.{}'.format(
            sys.version_info.major, sys.version_info.minor
        ),
        'python_full': sys.version.split()[0],
        'is_linux': sys.platform.startswith('linux'),
        'is_windows': sys.platform.startswith('win'),
    }

    # CPU 架构标签
    machine = platform.machine().lower()
    if machine in ('x86_64', 'amd64'):
        info['arch_tag'] = 'amd64'
    elif machine in ('aarch64', 'arm64', 'armv8l', 'armv8b'):
        info['arch_tag'] = 'arm64'
    elif 'armv7' in machine or 'arm' in machine:
        info['arch_tag'] = 'armhf'
    else:
        info['arch_tag'] = machine

    # Python 版本简写
    py_short = info['python_version'].replace('.', '')
    info['py_short'] = py_short

    # 输出名称
    info['output_name'] = 'shortcut-manager-{}-py{}'.format(
        info['arch_tag'], py_short
    )

    return info


def check_dependencies():
    """检查构建依赖"""
    issues = []

    # 检查 Python 版本
    if sys.version_info < (3, 7):
        issues.append(
            'Python 版本过低: {}，需要 Python 3.7+'.format(sys.version)
        )

    # 检查 tkinter
    try:
        import tkinter  # noqa: F401
    except ImportError:
        issues.append(
            'tkinter 未安装。请安装 python3-tk (Linux) 或确保 tkinter 可用'
        )

    # 检查 PyInstaller
    if shutil.which('pyinstaller') is None:
        try:
            import PyInstaller  # noqa: F401
        except ImportError:
            issues.append(
                'PyInstaller 未安装。运行: pip install pyinstaller'
            )

    # 检查 gsettings (仅 Linux)
    if sys.platform.startswith('linux') and shutil.which('gsettings') is None:
        issues.append(
            'gsettings 未安装。运行时功能可能受限。'
            '安装: sudo apt install libglib2.0-bin'
        )

    return issues


def generate_build_command(info, mode='onedir'):
    """生成 PyInstaller 构建命令"""
    cmd_parts = [
        sys.executable, '-m', 'PyInstaller',
        '--{}'.format(mode),
        '--windowed',
        '--name={}'.format(info['output_name']),
        '--add-data=shortcut_core.py{}{}'.format(
            ';' if info['is_windows'] else ':',
            '.'
        ),
        '--hidden-import=PyQt5',
        '--hidden-import=PyQt5.QtCore',
        '--hidden-import=PyQt5.QtGui',
        '--hidden-import=PyQt5.QtWidgets',
        '--hidden-import=shortcut_core',
        '--clean',
        '--noconfirm',
    ]

    # Linux 上排除 Windows 特定模块以减小体积
    if info['is_linux']:
        cmd_parts.extend([
            '--exclude-module=win32api',
            '--exclude-module=win32com',
            '--exclude-module=pywintypes',
            '--exclude-module=tkinter',
            '--exclude-module=_tkinter',
        ])
    # Windows 上排除 Linux 特定模块
    if info['is_windows']:
        cmd_parts.extend([
            '--exclude-module=gi',
            '--exclude-module=pynotify',
        ])

    cmd_parts.append('main_qt.py')
    return cmd_parts


def run_build(cmd):
    """执行构建命令"""
    print('执行构建命令:')
    print('  {}'.format(' '.join(cmd)))
    print('')

    # 切换到项目目录
    script_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(script_dir)

    try:
        proc = subprocess.run(cmd, cwd=script_dir)
        return proc.returncode == 0
    except Exception as e:
        print('构建失败: {}'.format(str(e)))
        return False


def main():
    """主入口"""
    print('=' * 60)
    print('Linux 快捷键管理器 - 构建辅助工具')
    print('=' * 60)

    info = get_platform_info()
    print('')
    print('平台信息:')
    print('  系统:        {}'.format(info['system']))
    print('  架构:        {} ({})'.format(info['machine'], info['arch_tag']))
    print('  Python:      {}'.format(info['python_full']))
    print('  输出名称:    {}'.format(info['output_name']))
    print('')

    # 依赖检查
    issues = check_dependencies()
    if issues:
        print('依赖问题:')
        for issue in issues:
            print('  [!] {}'.format(issue))
        print('')

    # 解析参数
    args = sys.argv[1:]
    mode = 'onedir'
    do_run = False
    dry_run = False

    for arg in args:
        if arg == '--onefile':
            mode = 'onefile'
        elif arg == '--onedir':
            mode = 'onedir'
        elif arg == '--run':
            do_run = True
        elif arg == '--dry-run':
            dry_run = True
        elif arg == '--spec':
            # 打印 spec 文件信息
            spec_path = os.path.join(
                os.path.dirname(os.path.abspath(__file__)),
                'shortcut-manager.spec'
            )
            print('Spec 文件路径: {}'.format(spec_path))
            if os.path.exists(spec_path):
                print('Spec 文件存在，内容:')
                with open(spec_path, 'r', encoding='utf-8') as f:
                    print(f.read())
            else:
                print('Spec 文件不存在')
            return
        elif arg in ('--help', '-h'):
            print('用法: python build.py [选项]')
            print('')
            print('选项:')
            print('  --onefile    单文件模式')
            print('  --onedir     目录模式（默认）')
            print('  --run        执行构建')
            print('  --dry-run    仅显示构建命令')
            print('  --spec       显示 spec 文件内容')
            print('  --help       显示帮助')
            return

    # 生成构建命令
    cmd = generate_build_command(info, mode)

    if dry_run:
        print('将执行的命令:')
        print('  {}'.format(' '.join(cmd)))
        print('')
        return

    print('构建配置:')
    print('  模式:        {}'.format(mode))
    print('  输出名称:    {}'.format(info['output_name']))
    print('')

    if do_run:
        if issues and not info['is_linux']:
            print('[注意] 当前为非 Linux 系统，构建的可执行文件仅能在当前平台运行')
            print('       要构建 Linux 版本，请在 UOS 或 Kylin 系统上运行此脚本')
            print('')
            resp = input('继续构建? [y/N]: ')
            if resp.lower() != 'y':
                print('已取消')
                return

        success = run_build(cmd)
        if success:
            print('')
            print('构建成功! ✓')
            print('输出位置: dist/{}'.format(info['output_name']))
        else:
            print('')
            print('构建失败，请检查错误信息')
    else:
        # 输出构建命令供用户手动执行
        print('构建命令（在目标 Linux 系统上执行）:')
        print('')
        print('  cd /path/to/project')
        print('  {}'.format(' '.join(cmd)))
        print('')
        print('或使用 Shell 脚本:')
        print('  bash build.sh --{}'.format(mode))
        print('')
        print('提示: 使用 --run 参数可直接执行构建')


if __name__ == '__main__':
    main()
