#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
齿轮图标生成模块 — 纯 Python 标准库，零第三方依赖

为 tkinter 窗口生成齿轮形状的窗口图标。
  Windows  → 生成临时 .ico 文件 → root.iconbitmap()
  Linux    → 生成临时 .png 文件 → PhotoImage → root.iconphoto()

技术要点:
  - ICO 格式: ICO 头 + 目录项 + BMP DIB 位图（BGRA，底部优先）
  - PNG 格式: IHDR + IDAT(zlib) + IEND
  - 齿轮形状: 像素级数学计算（主体圆 + 齿谷圆裁剪 + 内圈 + 中心孔）
"""

import os
import sys
import math
import struct
import zlib
import tempfile
import atexit


# ── 齿轮像素生成 ──────────────────────────────────────────

def _create_gear_pixels(size=32):
    """
    逐像素计算齿轮形状，返回 RGBA 像素二维列表。
    算法:
      - 主体圆 (body_r):         填充齿轮色
      - 齿谷圆 (valley_r × 10):  Clear 模式挖透明孔
      - 内圈   (inner_r):        略深色，增加立体感
      - 中心孔 (hole_r):         透明
    """
    cx = cy = size / 2.0
    body_r      = size * 0.38
    valley_r    = size * 0.068
    valley_pos  = body_r
    inner_r     = size * 0.17
    hole_r      = size * 0.08
    n_teeth     = 10

    body_color  = (84, 110, 122, 255)   # #546E7A
    inner_color = (66, 88, 97, 255)     # darker

    # 预计算齿谷圆心坐标
    valley_centers = []
    for i in range(n_teeth):
        angle = 2.0 * math.pi * i / n_teeth
        vx = valley_pos * math.cos(angle)
        vy = valley_pos * math.sin(angle)
        valley_centers.append((vx, vy))

    pixels = []
    for y in range(size):
        row = []
        dy = (y + 0.5) - cy
        for x in range(size):
            dx = (x + 0.5) - cx
            d = math.sqrt(dx * dx + dy * dy)

            # 1. 中心孔 → 透明
            if d < hole_r:
                row.append((0, 0, 0, 0))
                continue

            # 2. 内圈 → 深色
            if d < inner_r:
                row.append(inner_color)
                continue

            # 3. 检查是否在齿谷内
            in_valley = False
            for vx, vy in valley_centers:
                vdx = dx - vx
                vdy = dy - vy
                vd = math.sqrt(vdx * vdx + vdy * vdy)
                if vd < valley_r:
                    in_valley = True
                    break

            if in_valley:
                row.append((0, 0, 0, 0))
            elif d < body_r:
                row.append(body_color)
            else:
                row.append((0, 0, 0, 0))

        pixels.append(row)

    return pixels


# ── ICO 格式写入（Windows） ───────────────────────────────

def _save_ico(pixels, filepath):
    """
    将 RGBA 像素数组写入 Windows .ico 文件。

    ICO 文件结构:
      [ICO 头 6 字节] [目录项 16 字节] [BMP DIB 数据]

    BMP DIB 数据（32-bit BGRA）:
      [BITMAPINFOHEADER 40 字节] [像素行（底部优先，BGRA）] [AND 掩码]
    """
    height = len(pixels)
    width = len(pixels[0])

    # ── BITMAPINFOHEADER (40 bytes) ──
    # 注意: biHeight = height * 2（ICO 规范: XOR 掩码 + AND 掩码）
    bih = struct.pack('<IiiHHIIiiII',
        40,                    # biSize
        width,                 # biWidth
        height * 2,            # biHeight (XOR + AND)
        1,                     # biPlanes
        32,                    # biBitCount
        0,                     # biCompression (BI_RGB)
        width * height * 4,    # biSizeImage (XOR only)
        0, 0, 0, 0,           # unused
    )

    # ── 像素数据（BMP 是底部优先 + BGRA 顺序） ──
    bmp_pixels = b''
    for row in reversed(pixels):
        for r, g, b, a in row:
            bmp_pixels += struct.pack('BBBB', b, g, r, a)  # BGRA

    # ── AND 掩码（每像素 1 bit，4 字节对齐行） ──
    and_row_bytes = ((width + 31) // 32) * 4
    and_mask = b'\x00' * (and_row_bytes * height)

    # ── 组装 BMP 数据 ──
    bmp_data = bih + bmp_pixels + and_mask

    # ── ICO 头 (6 bytes) ──
    ico_header = struct.pack('<HHH', 0, 1, 1)  # reserved, type=1(ICO), count=1

    # ── ICO 目录项 (16 bytes) ──
    w = width if width < 256 else 0
    h = height if height < 256 else 0
    dir_entry = struct.pack('<BBBBHHII',
        w, h,                   # width, height (0 = 256)
        0,                      # color palette size
        0,                      # reserved
        1,                      # color planes
        32,                     # bits per pixel
        len(bmp_data),          # image size
        22,                     # data offset (6 + 16)
    )

    with open(filepath, 'wb') as f:
        f.write(ico_header)
        f.write(dir_entry)
        f.write(bmp_data)


# ── PNG 格式写入（Linux / 跨平台） ────────────────────────

def _save_png(pixels, filepath):
    """
    将 RGBA 像素数组写入 PNG 文件（纯 Python，zlib 压缩）。

    PNG 文件结构:
      [8 字节签名] [IHDR] [IDAT] [IEND]
    """
    height = len(pixels)
    width = len(pixels[0])

    # ── 原始图像数据（每行前加 filter=0 字节） ──
    raw = b''
    for row in pixels:
        raw += b'\x00'  # filter: None
        for r, g, b, a in row:
            raw += struct.pack('BBBB', r, g, b, a)

    compressed = zlib.compress(raw)

    # ── PNG chunk 辅助函数 ──
    def _chunk(chunk_type, data):
        body = chunk_type + data
        crc = struct.pack('>I', zlib.crc32(body) & 0xffffffff)
        return struct.pack('>I', len(data)) + body + crc

    with open(filepath, 'wb') as f:
        # 8 字节 PNG 签名
        f.write(b'\x89PNG\r\n\x1a\n')
        # IHDR: 宽, 高, 位深=8, 颜色类型=6(RGBA), 压缩=0, 过滤=0, 隔行=0
        f.write(_chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 6, 0, 0, 0)))
        # IDAT
        f.write(_chunk(b'IDAT', compressed))
        # IEND
        f.write(_chunk(b'IEND', b''))


# ── 公开 API ──────────────────────────────────────────────

def set_app_icon(root, size=32):
    """
    为 tkinter 窗口设置齿轮图标。

    自动选择最佳格式:
      Windows → .ico → root.iconbitmap()
      Linux   → .png → PhotoImage → root.iconphoto()
      macOS   → .png → root.iconphoto()

    参数:
        root: tkinter Tk 实例
        size: 图标尺寸（默认 32×32）
    """
    pixels = _create_gear_pixels(size)

    # 创建临时文件
    suffix = '.ico' if sys.platform.startswith('win') else '.png'
    tmp = tempfile.NamedTemporaryFile(
        suffix=suffix, prefix='gear_icon_', delete=False
    )
    tmp_path = tmp.name
    tmp.close()

    # 程序退出时清理
    atexit.register(_cleanup_temp, tmp_path)

    try:
        if sys.platform.startswith('win'):
            _save_ico(pixels, tmp_path)
            root.iconbitmap(default=tmp_path)
        else:
            _save_png(pixels, tmp_path)
            img = root.tk.call('image', 'create', 'photo', '-file', tmp_path)
            root.iconphoto(True, img)
    except Exception:
        # 图标加载失败不阻塞程序启动，静默跳过
        pass


def _cleanup_temp(path):
    """atexit 回调：清理临时图标文件"""
    try:
        if os.path.exists(path):
            os.remove(path)
    except Exception:
        pass


# ── 命令行测试 ────────────────────────────────────────────

if __name__ == '__main__':
    import tkinter as tk

    root = tk.Tk()
    root.title('齿轮图标测试')
    root.geometry('300x200')
    root.configure(bg='#FAFAFA')

    set_app_icon(root)

    tk.Label(
        root, text='齿轮图标应已显示在标题栏',
        font=('Microsoft YaHei UI', 12), bg='#FAFAFA', fg='#263238'
    ).pack(expand=True)

    root.mainloop()
