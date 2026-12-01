# -*- coding: utf-8 -*-
r"""스토리 글(u16 BE 글자 번호) 해독·훑기 (2026-12-01, 스테이트 u1201b «ザドック「我がケンフォード城も…»로 확정)
  번호 → SJIS: ED.BIN 0x5387C u16 표 1,733개. 번호 < 0x180 = 표[번호], 번호 ≥ 0x200 = 표[번호-0x80](0x180~0x1FF 빈 구간).
  글꼴: 8×16 4bpp 64 B, STORY.BIN 0x12310 = 번호 0 (한자는 번호-0x80 칸) · PROFILE/SYOUKANN/DUEL_IMG 에도 사본(배치 다름).
  제어: FFFC xx = 얼굴/이름표 시작(다음 한 글자 = 얼굴 번호) · FFFE 줄 · FFFD 쪽 · FFFF 끝.
  python tools/story.py  → work/tr/story_runs.tsv"""
import struct, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
ED = open(os.path.join(ROOT, 'work/disc1/TUSK/ED.BIN'), 'rb').read()
T = struct.unpack_from('>1733H', ED, 0x5387C)


def ch(c):
    if c >= 0xFFF0: return '{%04x}' % c
    i = c if c < 0x180 else c - 0x80
    if 0x180 <= c < 0x200 or i >= len(T): return None
    return bytes([T[i] >> 8, T[i] & 255]).decode('cp932', 'replace')


def runs(d, minlen=6):
    a = struct.unpack_from('>%dH' % (len(d) // 2), d); out = []; st = None
    for k, x in enumerate(a + (0x8000,)):
        ok = ch(x) is not None and x != 0
        if ok and st is None: st = k
        if not ok and st is not None:
            seg = a[st:k]
            if len(seg) >= minlen and any(v in (0xFFFE, 0xFFFD, 0xFFFF) for v in seg):
                out.append((st * 2, seg))
            st = None
    return out


if __name__ == '__main__':
    files = []
    for r, _, fs in os.walk(os.path.join(ROOT, 'work/disc1')):
        for f in fs:
            if f.endswith(('.BIN', '.PAK')): files.append(os.path.join(r, f))
    tot = 0
    os.makedirs(os.path.join(ROOT, 'work/tr'), exist_ok=True)
    with open(os.path.join(ROOT, 'work/tr/story_runs.tsv'), 'w', encoding='utf-8') as o:
        for p in sorted(files):
            d = open(p, 'rb').read(); n = 0; c = 0
            for off, seg in runs(d):
                t = ''.join(ch(x) for x in seg); k = sum(1 for x in seg if x < 0xFFF0)
                o.write('%s\t%06X\t%d\t%s\n' % (os.path.relpath(p, os.path.join(ROOT, 'work/disc1')), off, k, t)); n += 1; c += k
            if n: print('%-28s %5d 구간 %7d 자' % (os.path.relpath(p, os.path.join(ROOT, 'work/disc1')), n, c)); tot += c
    print('합', tot)
