# -*- coding: utf-8 -*-
"""1bpp SJIS 글꼴 후보 찾기: 「　」(빈칸) 「、」「。」(윗 절반 0, 아랫 절반 잉크) 이 이어지는 자리 — python tools/font_find.py 파일…"""
import sys, re
sys.stdout.reconfigure(encoding='utf-8')
for fn in sys.argv[1:]:
    d = open(fn, 'rb').read()
    for g in (18, 24, 28, 32, 50, 72):
        h = g // 2
        for m in re.finditer(b'\x00{%d}' % (g + h), d):
            p = m.start()
            for q in range(p, min(m.end() - g - h + 1, p + 4)):
                a, b = d[q + g + h:q + 2 * g], d[q + 2 * g + h:q + 3 * g]
                if any(a) and any(b) and not any(d[q + 2 * g:q + 2 * g + h]) and sum(x != 0 for x in a) <= h // 2:
                    print(fn, '글자 %dB' % g, hex(q)); break
