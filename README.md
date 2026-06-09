# Linux 快捷键管理器

图形化管理系统快捷键的小工具，通过勾选方式轻松开关 Linux 桌面环境的快捷键功能（如 Super+D 显示桌面）。

## 支持平台

| 平台            | CPU 架构 | Python 版本 | 桌面环境 |
|---------------|---------|------------|---------|
| UOS 统信        | x86_64 | 3.7+ | DDE (Deepin) |
| Kylin 麒麟      | ARM64 | 3.8+ | UKUI |
| Ubuntu/Debian | x86_64 | 3.7+ | GNOME |
| 其他 Linux      | - | 3.7+ | GNOME/KDE/XFCE |

## 功能特性

- ✅ **自动检测**桌面环境（DDE / UKUI / GNOME / KDE / XFCE）
- ✅ **分类显示**系统快捷键，勾选即可启用/禁用
- ✅ **批量操作**：全部禁用、全部启用、恢复默认
- ✅ **安全备份**：禁用前自动保存原始值，可随时恢复
- ✅ **模拟模式**：在 Windows 上也能打开 GUI 预览界面
- ✅ **命令行探测**：提供 `--probe` 参数诊断快捷键配置
- ✅ **齿轮窗口图标**：纯 Python 标准库生成，无外部图片依赖
- ✅ **零第三方依赖**：仅使用 Python 标准库 + tkinter（内置）

## 管理的快捷键

| 分类 | 包含快捷键 |
|------|-----------|
| 系统 | 锁屏、终端、注销/关机等 |



| 桌面与窗口 | 显示桌面、切换窗口、最大化/最小化、窗口平铺、关闭窗口等 |
| 工作区 | 切换工作区、移动窗口到其他工作区 |
| 截图 | 全屏截图、窗口截图、区域截图 |
| 文件与启动器 | 文件管理器、应用列表、活动概览、计算器、搜索等 |

## 快速开始

### 1. 环境要求

**无需安装任何第三方库**，仅需 Python 3.7+ 标准库。

```bash
# 确保 tkinter 可用（Python 内置，通常已随 Python 安装）
# 如果缺失，安装 python3-tk:
sudo apt install python3-tk

# 确保 gsettings 可用（Linux 系统通常自带）
sudo apt install libglib2.0-bin
```

### 2. 运行程序

```bash
# 克隆或下载项目后
cd linux-shortcut-manager

# 直接运行
python3 main.py

# 命令行探测快捷键配置
python3 shortcut_core.py --probe
```

### 3. 使用说明

1. 启动后自动检测桌面环境并加载对应快捷键
2. **勾选** = 启用快捷键，**取消勾选** = 禁用快捷键
3. 修改勾选后，点击 **「应用更改」** 按钮使设置生效
4. 如需恢复所有快捷键为系统默认值，点击 **「恢复默认」**

## 构建可执行文件 (PyInstaller)

### UOS x86 平台 (Python 3.7)

```bash
# 1. 安装 PyInstaller
pip3 install pyinstaller

# 2. 构建（单文件模式，便于分发）
bash build.sh --onefile

# 3. 构建并安装到系统
bash build.sh --onefile --install

# 4. 输出文件在 dist/ 目录下
```

### Kylin ARM 平台 (Python 3.8)

```bash
# 1. 安装 PyInstaller
pip3 install pyinstaller

# 2. 构建（单文件模式）
bash build.sh --onefile

# 3. 输出文件: dist/shortcut-manager-arm64-py38
```

### 构建选项说明

| 选项 | 说明 |
|------|------|
| `bash build.sh` | 默认以目录模式构建（启动更快） |
| `bash build.sh --onefile` | 构建为单个可执行文件（便于分发） |
| `bash build.sh --install` | 构建后安装到 /usr/local/bin |
| `bash build.sh --clean` | 清理所有构建产物 |
| `bash build.sh --spec` | 使用 .spec 配置文件构建 |

### 跨平台构建辅助（Python 脚本）

```bash
# 在任何平台上查看构建信息
python3 build.py

# 生成构建命令（不执行）
python3 build.py --dry-run

# 在当前平台执行构建
python3 build.py --run --onefile
```

## 项目结构

```
linux-shortcut-manager/
├── main.py                  # GUI 主程序 (tkinter, 零第三方依赖)
├── icon_gear.py             # 齿轮窗口图标生成 (纯 Python 标准库)
├── shortcut_core.py         # 核心后端模块
│   ├── 桌面环境检测
│   ├── gsettings 操作封装
│   ├── 快捷键定义 (DDE/UKUI/GNOME)
│   └── 状态管理 (备份/恢复)
├── main_qt.py               # (可选) PyQt5 版本 GUI
├── build.sh                 # Linux 构建脚本
├── build.py                 # 跨平台构建辅助
├── shortcut-manager.spec    # PyInstaller 配置文件
└── README.md                # 本文件
```

- **`main.py`** — 推荐使用，tkinter 版，零额外依赖
- **`icon_gear.py`** — 程序化绘制齿轮图标，手写 PNG/ICO 编码器
- **`main_qt.py`** — 备选版本，需 `python3-pyqt5`，视觉效果更好

## 工作原理

```
用户勾选/取消 → GUI 标记变更 → 点击"应用更改"
                                    ↓
    读取当前值 → 保存到 ~/.config/shortcut-manager/state.json
                                    ↓
    gsettings set <schema> <key> "@as []"  (禁用)
    gsettings set <schema> <key> "<原值>"  (启用)
```

- **禁用原理**：通过 `gsettings` 将快捷键值设为 `@as []`（空字符串数组），使按键组合不再触发对应操作
- **恢复原理**：从状态文件中读取备份的原始值，重新写入 `gsettings`
- **模拟模式**：非 Linux 系统使用内存字典模拟 gsettings 读写，GUI 可正常预览

## 常见问题

**Q: 点击应用后快捷键仍然生效？**
A: 部分桌面环境可能需要注销后重新登录才能生效。尝试：
```bash
# 重启桌面 Shell (GNOME)
Alt+F2 → 输入 r → 回车

# 或注销重新登录
gnome-session-quit --logout
```

**Q: 提示 "tkinter 未安装"？**
A: 安装 python3-tk 包：
```bash
# UOS / Kylin / Debian / Ubuntu
sudo apt install python3-tk
```

**Q: 快捷键列表为空或显示"不可用"？**
A: 运行探测命令诊断：
```bash
python3 shortcut_core.py --probe
```
这会列出所有可用的 gsettings schema 和快捷键匹配情况。

**Q: 构建的可执行文件很大？**
A: tkinter 版 PyInstaller 打包后约 8MB（含 Python 运行时），PyQt5 版约 30MB（含 Qt 库）。使用 UPX 压缩可进一步减小体积：
```bash
sudo apt install upx-ucl
bash build.sh --onefile
```

**Q: 需要安装第三方库吗？**
A: **不需要。** 项目设计为纯 Python 标准库 + tkinter（内置），零 `pip install`。Qt 版（`main_qt.py`）需要额外安装 `python3-pyqt5`，为可选备选。

## 许可证

MIT License
