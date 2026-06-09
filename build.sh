#!/bin/bash
# ============================================================
# Linux 快捷键管理器 - 构建脚本
# 支持 UOS x86 (Python 3.7) 和 Kylin ARM (Python 3.8)
#
# 使用方法:
#   bash build.sh              # 自动检测平台并构建
#   bash build.sh --clean      # 清理构建产物
#   bash build.sh --install    # 构建并安装到 /usr/local/bin
#   bash build.sh --onefile    # 构建为单文件可执行程序
# ============================================================

set -e

# ── 颜色输出 ──────────────────────────────────────────
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

info()    { echo -e "${GREEN}[INFO]${NC}  $1"; }
warn()    { echo -e "${YELLOW}[WARN]${NC}  $1"; }
error()   { echo -e "${RED}[ERROR]${NC} $1"; exit 1; }
step()    { echo -e "${CYAN}[STEP]${NC}  $1"; }
header()  { echo -e "${BLUE}============================================================${NC}"; echo -e "${BLUE}  $1${NC}"; echo -e "${BLUE}============================================================${NC}"; }

# ── 平台检测 ──────────────────────────────────────────

detect_platform() {
    echo ""
    header "Linux 快捷键管理器 - 构建工具"

    # 检测 CPU 架构
    ARCH=$(uname -m)
    case "$ARCH" in
        x86_64|amd64)
            ARCH_NAME="x86_64 (amd64)"
            ARCH_TAG="amd64"
            ;;
        aarch64|arm64|armv8*)
            ARCH_NAME="ARM64 (aarch64)"
            ARCH_TAG="arm64"
            ;;
        armv7*|armhf)
            ARCH_NAME="ARM32 (armhf)"
            ARCH_TAG="armhf"
            ;;
        *)
            ARCH_NAME="$ARCH"
            ARCH_TAG="unknown"
            warn "未知 CPU 架构: $ARCH，将使用原始架构名"
            ;;
    esac
    info "CPU 架构: ${ARCH_NAME}"

    # 检测桌面环境
    if [ -n "$XDG_CURRENT_DESKTOP" ]; then
        DE="$XDG_CURRENT_DESKTOP"
    elif [ -n "$GDMSESSION" ]; then
        DE="$GDMSESSION"
    else
        DE="unknown"
    fi

    case "$(echo "$DE" | tr '[:upper:]' '[:lower:]')" in
        *deepin*|*dde*)
            DE_NAME="DDE (UOS / Deepin)"
            ;;
        *ukui*)
            DE_NAME="UKUI (Kylin / 麒麟)"
            ;;
        *gnome*)
            DE_NAME="GNOME"
            ;;
        *kde*|*plasma*)
            DE_NAME="KDE Plasma"
            ;;
        *xfce*)
            DE_NAME="XFCE"
            ;;
        *)
            DE_NAME="$DE"
            ;;
    esac
    info "桌面环境: ${DE_NAME}"

    # 检测 Python 版本
    PYTHON=""
    for py in python3 python3.8 python3.7 python3.9 python3.10; do
        if command -v "$py" &> /dev/null; then
            PY_VER=$("$py" --version 2>&1 | awk '{print $2}')
            PY_MAJOR=$("$py" -c 'import sys; print(sys.version_info.major)')
            PY_MINOR=$("$py" -c 'import sys; print(sys.version_info.minor)')
            # 需要 Python 3.7+
            if [ "$PY_MAJOR" -ge 3 ] && [ "$PY_MINOR" -ge 7 ]; then
                PYTHON="$py"
                PYTHON_VERSION="$PY_VER"
                break
            fi
        fi
    done

    if [ -z "$PYTHON" ]; then
        error "未找到 Python 3.7+，请先安装 Python 3.7 或更高版本"
    fi
    info "Python: ${PYTHON_VERSION} (${PYTHON})"

    # 检查 PyQt5
    step "检查 PyQt5 可用性..."
    if $PYTHON -c "from PyQt5 import QtWidgets" 2>/dev/null; then
        info "PyQt5: 已安装 ✓"
    else
        warn "PyQt5 未安装，请先安装:"
        echo "  sudo apt install python3-pyqt5"
        echo "  或: pip install PyQt5"
        echo ""
    fi

    # 检查 gsettings
    if command -v gsettings &> /dev/null; then
        info "gsettings: 已安装 ✓"
    else
        warn "gsettings 未安装，运行时功能可能受限"
        echo "  sudo apt install libglib2.0-bin"
    fi

    # 设置输出名称
    PY_SHORT=$(echo "$PYTHON_VERSION" | cut -d. -f1,2 | tr -d '.')
    OUTPUT_NAME="shortcut-manager-${ARCH_TAG}-py${PY_SHORT}"
    info "输出名称: ${OUTPUT_NAME}"
    echo ""
}

# ── 安装依赖 ──────────────────────────────────────────

install_deps() {
    step "安装构建依赖..."
    $PYTHON -m pip install --user --upgrade pip 2>/dev/null || true
    $PYTHON -m pip install --user pyinstaller 2>/dev/null || {
        warn "用户级安装失败，尝试系统级安装..."
        sudo $PYTHON -m pip install pyinstaller || error "无法安装 pyinstaller"
    }
    info "PyInstaller 安装完成 ✓"
}

# ── 清理构建产物 ──────────────────────────────────────

clean_build() {
    step "清理构建产物..."
    rm -rf build/ dist/ __pycache__/ .pyarmor/
    rm -f *.spec.bak
    find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
    find . -type f -name "*.pyc" -delete 2>/dev/null || true
    info "清理完成 ✓"
}

# ── 构建可执行文件 ────────────────────────────────────

build_app() {
    step "开始构建可执行文件..."

    # 确保在项目目录
    cd "$(dirname "$0")"

    BUILD_MODE="${1:-onedir}"

    if [ "$BUILD_MODE" == "onefile" ]; then
        step "构建模式: 单文件 (--onefile)"
        $PYTHON -m PyInstaller \
            --onefile \
            --windowed \
            --name="$OUTPUT_NAME" \
            --add-data="shortcut_core.py:." \
            --hidden-import="PyQt5" \
            --hidden-import="PyQt5.QtCore" \
            --hidden-import="PyQt5.QtGui" \
            --hidden-import="PyQt5.QtWidgets" \
            --hidden-import="shortcut_core" \
            --clean \
            --noconfirm \
            main_qt.py
    else
        step "构建模式: 目录 (--onedir, 默认)"
        $PYTHON -m PyInstaller \
            --onedir \
            --windowed \
            --name="$OUTPUT_NAME" \
            --add-data="shortcut_core.py:." \
            --hidden-import="PyQt5" \
            --hidden-import="PyQt5.QtCore" \
            --hidden-import="PyQt5.QtGui" \
            --hidden-import="PyQt5.QtWidgets" \
            --hidden-import="shortcut_core" \
            --clean \
            --noconfirm \
            main_qt.py
    fi

    # 检查构建结果
    if [ -f "dist/${OUTPUT_NAME}/${OUTPUT_NAME}" ]; then
        EXE_PATH="dist/${OUTPUT_NAME}/${OUTPUT_NAME}"
        EXE_SIZE=$(du -h "$EXE_PATH" | cut -f1)
        info "构建成功! ✓"
        info "可执行文件: ${EXE_PATH}"
        info "文件大小:   ${EXE_SIZE}"
    elif [ -f "dist/${OUTPUT_NAME}" ]; then
        EXE_PATH="dist/${OUTPUT_NAME}"
        EXE_SIZE=$(du -h "$EXE_PATH" | cut -f1)
        info "构建成功! ✓"
        info "可执行文件: ${EXE_PATH}"
        info "文件大小:   ${EXE_SIZE}"
    else
        warn "构建可能未成功，请检查输出信息"
        ls -la dist/ 2>/dev/null || echo "dist/ 目录不存在"
    fi
}

# ── 安装到系统 ────────────────────────────────────────

install_app() {
    INSTALL_DIR="${1:-/usr/local/bin}"
    EXE_SRC=""

    if [ -f "dist/${OUTPUT_NAME}/${OUTPUT_NAME}" ]; then
        EXE_SRC="dist/${OUTPUT_NAME}/${OUTPUT_NAME}"
    elif [ -f "dist/${OUTPUT_NAME}" ]; then
        EXE_SRC="dist/${OUTPUT_NAME}"
    else
        error "未找到可执行文件，请先运行构建"
    fi

    step "安装到 ${INSTALL_DIR} ..."
    sudo cp "$EXE_SRC" "${INSTALL_DIR}/shortcut-manager"
    sudo chmod +x "${INSTALL_DIR}/shortcut-manager"

    # 创建桌面快捷方式
    DESKTOP_FILE="/usr/share/applications/shortcut-manager.desktop"
    if [ -d "/usr/share/applications" ]; then
        step "创建桌面快捷方式..."
        sudo tee "$DESKTOP_FILE" > /dev/null << EOF
[Desktop Entry]
Type=Application
Name=Shortcut Manager
Name[zh_CN]=快捷键管理器
Comment=Manage Linux keyboard shortcuts
Comment[zh_CN]=管理 Linux 系统快捷键
Exec=${INSTALL_DIR}/shortcut-manager
Icon=preferences-desktop-keyboard
Categories=Settings;System;
Terminal=false
StartupNotify=true
EOF
        info "桌面快捷方式已创建 ✓"
    fi

    info "安装完成! 可通过命令行 'shortcut-manager' 或应用菜单启动"
}

# ── 显示帮助 ──────────────────────────────────────────

show_help() {
    echo "用法: bash build.sh [选项]"
    echo ""
    echo "选项:"
    echo "  --clean      清理所有构建产物"
    echo "  --onefile    构建为单文件可执行程序（便于分发）"
    echo "  --onedir     构建为目录格式（默认，启动更快）"
    echo "  --install    构建并安装到 /usr/local/bin"
    echo "  --spec       使用 .spec 文件构建"
    echo "  --help       显示此帮助信息"
    echo ""
    echo "示例:"
    echo "  bash build.sh                 # 默认以目录模式构建"
    echo "  bash build.sh --onefile       # 构建单文件版本"
    echo "  bash build.sh --install       # 构建并安装"
    echo "  bash build.sh --clean         # 清理构建产物"
}

# ── 主流程 ────────────────────────────────────────────

main() {
    # 解析命令行参数
    MODE="build"
    BUILD_TYPE="onedir"
    DO_INSTALL=false
    USE_SPEC=false

    while [ $# -gt 0 ]; do
        case "$1" in
            --clean)
                MODE="clean"
                shift
                ;;
            --onefile)
                BUILD_TYPE="onefile"
                shift
                ;;
            --onedir)
                BUILD_TYPE="onedir"
                shift
                ;;
            --install)
                DO_INSTALL=true
                shift
                ;;
            --spec)
                USE_SPEC=true
                shift
                ;;
            --help|-h)
                show_help
                exit 0
                ;;
            *)
                warn "未知参数: $1"
                show_help
                exit 1
                ;;
        esac
    done

    # 判断是否为 Linux 系统
    if [ "$(uname -s)" != "Linux" ]; then
        error "此构建脚本仅支持 Linux 系统。当前系统: $(uname -s)"
    fi

    case "$MODE" in
        clean)
            clean_build
            info "清理完成。"
            ;;
        build)
            detect_platform
            install_deps
            clean_build

            if [ "$USE_SPEC" = true ]; then
                step "使用 .spec 文件构建..."
                $PYTHON -m PyInstaller --clean --noconfirm shortcut-manager.spec
            else
                build_app "$BUILD_TYPE"
            fi

            echo ""
            header "构建完成!"
            echo ""
            info "输出位置: dist/"
            ls -lh dist/ 2>/dev/null || true
            echo ""

            if [ "$DO_INSTALL" = true ]; then
                install_app
            else
                info "运行方式:"
                if [ "$BUILD_TYPE" == "onefile" ]; then
                    echo "  ./dist/${OUTPUT_NAME}"
                else
                    echo "  ./dist/${OUTPUT_NAME}/${OUTPUT_NAME}"
                fi
                echo ""
                info "提示: 使用 --install 参数可直接安装到系统"
            fi
            ;;
    esac
}

# 执行主函数
main "$@"
