# -*- coding: utf-8 -*-
"""글꼴 표 후보: 칸 크기(바이트)마다 «첫 줄·끝 줄 비고 잉크 있음» 칸이 길게 이어지는 구간 — python tools/glyphrun.py 파일…"""
import sys, os
sys.stdout.reconfigure(encoding='utf-8')
CELLS = {18: (2, 2), 24: (2, 2), 32: (2, 2), 36: (3, 3), 48: (4, 4), 64: (4, 4), 72: (6, 6), 96: (8, 8), 128: (8, 8)}   # 바이트: (윗 여백 바이트, 아랫 여백 바이트) 12x12·12x16·16x16 1bpp·24x24·16x16 4bpp
for fn in sys.argv[1:]:
    d = open(fn, 'rb').read()
    for sz, (top, bot) in CELLS.items():
        for ph in range(0, sz, 2 if sz % 2 == 0 else 1):
            run = 0; best = (0, 0); start = ph
            for o in range(ph, len(d) - sz, sz):
                c = d[o:o + sz]
                ok = not any(c[:top]) and not any(c[-bot:]) and any(c[top:-bot]) and sum(1 for x in c if x) < sz * 0.8
                if ok:
                    if run == 0: start = o
                    run += 1
                    if run > best[0]: best = (run, start)
                else: run = 0
            if best[0] >= 150: print(f'{os.path.basename(fn):16s} 칸 {sz:3d}B 위상 {ph:3d} 연속 {best[0]:5d} 시작 0x{best[1]:X}')
