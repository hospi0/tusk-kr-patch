# -*- coding: utf-8 -*-
r"""Tusk ALL/MAP.BIN 묶음 (2026-12-02, 지도 지명 그림 古代遺跡 = 0x1DDC8 덩어리로 확정)
  구조: [plz LZ 덩어리(머리 N·D) → 4바이트 맞춤 → 팔레트(16색 32 B 또는 256색 512 B)] 반복
  python tools/mapbin.py  → 덩어리 목록"""
import os, sys, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plz
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'work', 'disc1', 'TUSK', 'ALL', 'MAP.BIN')


def _ok(b, o):
    if o + 8 > len(b): return False
    n, d = struct.unpack_from('>II', b, o)
    if not (0 < d <= n <= 0x40000): return False
    try: plz.dec(b, o); return True
    except Exception: return False


def chunks(b):
    """[(시작, 압축 끝(맞춤 전), 풀린 자료, 팔레트 시작, 팔레트 크기)]"""
    o = 0; out = []
    while o < len(b) - 8:
        raw, c = plz.dec(b, o); e = o + c; e2 = (e + 3) & ~3
        for ps in (32, 512, 0):
            if e2 + ps >= len(b) or _ok(b, e2 + ps): break
        out.append((o, e, raw, e2, ps)); o = e2 + ps
        if ps == 0 and not _ok(b, o): break
    return out


if __name__ == '__main__':
    b = open(SRC, 'rb').read()
    cs = chunks(b)
    for k, (o, e, raw, p, ps) in enumerate(cs): print(k, hex(o), len(raw), 'pal', hex(p), ps)
    print('끝', hex(cs[-1][3] + cs[-1][4]), '파일', hex(len(b)))
