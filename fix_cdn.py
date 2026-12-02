#!/usr/bin/env python3
"""
修复 AKbackroom index.html 的后处理 CDN 问题。

问题：
1. jsdelivr CDN 在部分网络环境下被阻断，导致 EffectComposer 等后处理脚本加载失败
2. OutputPass.js 在 three@0.128.0 中不存在（返回 404）

修复：
1. cdn.jsdelivr.net/npm/three@0.128.0/examples/js/  →  unpkg.com/three@0.128.0/examples/js/
2. 移除 OutputPass.js 的 <script> 标签
3. 移除渲染代码中的 OutputPass 代码块

用法: python3 fix_cdn.py [index.html 路径]
"""
import re
import sys


def fix(path):
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        html = f.read()

    original_len = len(html)

    # 1. jsdelivr → unpkg（核心：修复被阻断的后处理 CDN）
    jsdelivr_prefix = "cdn.jsdelivr.net/npm/three@0.128.0/examples/js/"
    unpkg_prefix = "unpkg.com/three@0.128.0/examples/js/"
    n_cdn = html.count(jsdelivr_prefix)
    html = html.replace(jsdelivr_prefix, unpkg_prefix)

    # 2. 移除 OutputPass.js 的 <script> 标签（该文件在 three@0.128.0 中不存在）
    html, n_script = re.subn(
        r"[ \t]*<script[^>]*OutputPass\.js[^>]*></script>\n?",
        "",
        html,
    )

    # 3. 移除渲染代码中的 OutputPass 代码块
    html, n_block = re.subn(
        r"[ \t]*if\s*\(\s*THREE\.OutputPass\s*\)\s*\{[^}]*\}\n?",
        "",
        html,
    )

    with open(path, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"文件大小: {original_len} -> {len(html)} bytes（减少 {original_len - len(html)}）")
    print(f"  jsdelivr CDN 替换: {n_cdn} 处")
    print(f"  移除 OutputPass <script>: {n_script} 处")
    print(f"  移除 OutputPass 代码块: {n_block} 处")

    # 验证
    remaining = html.count("cdn.jsdelivr.net") + html.count("OutputPass")
    print(f"  残留检查: {'✅ 干净' if remaining == 0 else '⚠️ 仍有 ' + str(remaining) + ' 处残留'}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python3 fix_cdn.py <index.html 路径>")
        sys.exit(1)
    fix(sys.argv[1])
