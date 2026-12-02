#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
修复 Monster._createModel 中「右侧镜像变量引用短名」的 bug（幂等脚本）。

背景：怪物模型生成器在 mimic 及之后的怪物分支里，右侧镜像变量
（如 glute1RRR）的引用被错误地写成了短名（glute1），导致运行时
ReferenceError（这些短名只在 crawler 分支里以 0-R 形式声明过，
在其它 else-if 分支的独立块作用域内不可见）。

本脚本把这类短名引用恢复为对应声明里的完整 R 后缀名。
"""
import re, sys, hashlib

PATH = 'index.html'
MARKER = '/* ==== MONSTER REF FIX v1 (idempotent) ==== */'

def read():
    with open(PATH, 'r', encoding='utf-8') as f:
        return f.read()

def write(s):
    with open(PATH, 'w', encoding='utf-8') as f:
        f.write(s)

# 匹配：const SHORT+R+ = _add(...);\n<缩进>SHORT.<引用...>
# 分组：1=声明行(含换行) 2=短名SHORT 3=R后缀 4=引用行缩进 5=引用行内容(SHORT.xxx)
PATTERN = re.compile(
    r'(const\s+([A-Za-z_$][A-Za-z0-9_$]*?)(R+)\s*=\s*_add\([^\n]*\)\s*;\s*\n)'
    r'(\s*)(\2\.[^\n]*)'
)

def repl(m):
    short = m.group(2)
    full = short + m.group(3)
    ref = m.group(5)
    # 把引用行里所有 SHORT. 替换为 full.
    ref = re.sub(r'\b' + re.escape(short) + r'(?=\.)', full, ref)
    return m.group(1) + m.group(4) + ref

def main():
    s = read()
    if MARKER in s:
        print('ALREADY APPLIED — skip')
        return

    orig = len(s)
    start = s.find('_createModel() {')
    end = s.find('_behaviorChase(delta, playerPos, dist, walls) {')
    if start == -1 or end == -1:
        print('FATAL: anchors not found'); sys.exit(1)

    seg = s[start:end]
    new_seg, n = PATTERN.subn(repl, seg)
    if n == 0:
        print('FATAL: no refs matched'); sys.exit(1)

    s = s[:start] + new_seg + s[end:]
    s = MARKER + '\n' + s
    write(s)
    print('size before/after: %d / %d bytes' % (orig, len(s)))
    print('fixed ref blocks: %d' % n)

if __name__ == '__main__':
    main()
