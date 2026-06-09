# CLAUDE.md — Linux 快捷键管理器

## 项目概述
图形化 Linux 系统快捷键管理工具。通过 tkinter GUI + gsettings 实现快捷键的探测、禁用/启用、备份恢复。零第三方依赖。

## 构建命令
```bash
# 直接运行
python main.py

# 命令行探测
python shortcut_core.py --probe

# PyInstaller 构建（Linux）
bash build.sh --onefile

# 跨平台构建辅助
python build.py --run --onefile
```

## 核心文件
- `main.py` — tkinter GUI 主程序（推荐入口）
- `main_qt.py` — PyQt5 备选 GUI
- `shortcut_core.py` — 核心后端模块
- `icon_gear.py` — 纯 Python 齿轮图标生成
- `build.sh` / `build.py` — 构建脚本

## 注意事项
- 注释和文档统一使用中文
- 代码兼容 Python 3.7+
- 非 Linux 平台自动进入模拟模式，不影响开发调试
- 禁用值统一使用 `@as []` (gsettings 空数组)
- 状态备份文件: `~/.config/shortcut-manager/state.json`
