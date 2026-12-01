# -*- coding: utf-8 -*-
r"""Tusk 지도 지명 그림 글자 한글화 (2026-12-02, 하스피 지명.state «古代遺跡» — ALL/MAP.BIN 덩어리 17~27, tools/mapbin.py)
  원본: 4bpp ×16행(폭 = 풀린 바이트/8) · 색 0 투명 · 1~15 어두움→흰색(모두 같은 팔레트) · 잉크 = 흰색(15) 위주
        테두리 = 잉크 둘레 8방향 1px 색 3 + 그 바깥 1px 색 1(+오른쪽 아래로 민 그림자) · 잉크 행 2~12
  한글: Galmuri11-Bold(도트) 흰색 15 단색 · 같은 크기·색 전부 · 글자 사이 넓힘(원본 간격 비슷하게, 칸 넘으면 줄임) · 칸 밖 화소 0
  배치: 원래 덩어리 자리 그대로(압축 길이 = 원래 길이 — 플래그 구역 D 를 늘려 맞춤 → 팔레트 위치·순서 걷기 둘 다 그대로)
  python tools/mapnames.py           → work/gfx/mapnames_preview.png (글자판: 원본|한글, 4배)
  python tools/mapnames.py --pack    → 자체 검산(왕복·길이)"""
import os, sys, struct
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import plz, mapbin

PIXFONT = r'C:\claude\utils\font\Galmuri-v2.40.3\Galmuri11-Bold.ttf'
INK, IN_EDGE, OUT_EDGE = 15, 3, 1
# 덩어리 번호 → 한글(번역 TSV 표기: 고대 유적·용암 지대·유령선·사막 마을·마계·시간의 문·시공 요새·성하 마을)
NAMES = {17: '고대 유적', 18: '성하 마을', 19: '신전 옥상', 20: '사막 마을', 21: '마계로', 22: '지상으로',
         23: '용암 지대', 24: '유령선', 25: '시간의 문 앞', 26: '시공 요새로', 27: '시공 요새'}
GAP_MAX, SPACE = 4, 5          # 글자 사이 더 띄우기 최대 · 띄어쓰기 폭


def glyph(ch):
    f = ImageFont.truetype(PIXFONT, 12)
    im = Image.new('1', (20, 20)); d = ImageDraw.Draw(im); d.fontmode = '1'; d.text((2, 2), ch, font=f, fill=1)
    return np.asarray(im, bool)


def ink_rows():
    rows = [glyph(c).any(1) for c in '가힣뷁']
    r = np.nonzero(np.logical_or.reduce(rows))[0]; return r.min(), r.max()


def layout(text, w, gap):
    R0, R1 = ink_rows(); cols = []
    for ch in text:
        if ch == ' ': cols.append(np.zeros((R1 - R0 + 1, SPACE), bool)); continue
        g = glyph(ch)[R0:R1 + 1]; xs = np.nonzero(g.any(0))[0]
        cols.append(g[:, xs.min():xs.max() + 1]); cols.append(np.zeros((R1 - R0 + 1, 1 + gap), bool))
    if text[-1] != ' ': cols.pop()
    return np.concatenate(cols, 1)


def dil(m):
    p = np.pad(m, 1); r = p.copy()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1): r |= np.roll(np.roll(p, dy, 0), dx, 1)
    return r[1:-1, 1:-1]


def make(raw, text):
    w = len(raw) // 8
    o = np.frombuffer(raw, np.uint8); o = np.stack([o >> 4, o & 15], -1).reshape(16, w)
    x0 = int(np.nonzero(o.any(0))[0].min())          # 원본 테두리 왼쪽 끝
    for gap in range(GAP_MAX, -1, -1):
        a = layout(text, w, gap)
        if x0 + 2 + a.shape[1] + 3 <= w: break
    else: raise ValueError('칸 넘침 %s (%d > %d)' % (text, x0 + 2 + a.shape[1] + 3, w))
    ink = np.zeros((16, w), bool); h = a.shape[0]; top = 2 + max(0, (11 - h) // 2) if h <= 11 else 2
    top = min(top, 16 - 3 - h)
    ink[top:top + h, x0 + 2:x0 + 2 + a.shape[1]] = a
    e1 = dil(ink) & ~ink
    body = ink | e1
    sh = np.zeros_like(body); sh[1:, 1:] = body[:-1, :-1]
    e2 = (dil(body) | sh) & ~body
    q = np.zeros((16, w), np.uint8); q[e2] = OUT_EDGE; q[e1] = IN_EDGE; q[ink] = INK
    return o, q, gap


def build():
    b = open(mapbin.SRC, 'rb').read(); cs = mapbin.chunks(b); res = []
    pal = [struct.unpack_from('>H', b, cs[17][3] + 2 * i)[0] for i in range(16)]
    for k, text in NAMES.items():
        o, q, gap = make(cs[k][2], text); res.append((k, text, o, q, gap))
    return b, cs, pal, res


def pack(b, cs, res):
    """원래 덩어리 자리에 같은 길이로(플래그 구역 D 늘림). 넘치면 오류."""
    nb = bytearray(b)
    for k, text, o, q, gap in res:
        s, e = cs[k][0], cs[k][1]
        raw = bytes((q[:, 0::2] << 4 | q[:, 1::2]).ravel()); assert len(raw) == len(cs[k][2])
        c = plz.enc(raw); n, d = struct.unpack_from('>II', c, 0)
        extra = (e - s) - len(c)
        if extra < 0: raise ValueError('압축 넘침 %d %s %+d B' % (k, text, -extra))
        c = struct.pack('>II', n, d + extra) + c[8:8 + d] + bytes(extra) + c[8 + d:]
        assert len(c) == e - s
        nb[s:e] = c
        out, used = plz.dec(bytes(nb), s); assert out == raw and used == e - s
    assert len(nb) == len(b)
    # 다른 덩어리·팔레트 바이트 그대로
    for k, (s, e, raw, p, ps) in enumerate(cs):
        if k not in dict((r[0], 1) for r in res): assert nb[s:e] == b[s:e]
        assert nb[p:p + ps] == b[p:p + ps]
    return bytes(nb)


def preview(pal, res):
    rgb = [((c & 31) << 3, ((c >> 5) & 31) << 3, ((c >> 10) & 31) << 3) for c in pal]; rgb[0] = (48, 24, 48)
    W = max(r[2].shape[1] for r in res); H = 20 * len(res)
    im = Image.new('RGB', (W * 2 + 12, H), (0, 0, 0))
    for n, (k, text, o, q, gap) in enumerate(res):
        for X, m in ((0, o), (W + 12, q)):
            for y in range(16):
                for x in range(m.shape[1]): im.putpixel((X + x, n * 20 + 2 + y), rgb[m[y, x]])
    p = os.path.join(ROOT, 'work', 'gfx', 'mapnames_preview.png'); os.makedirs(os.path.dirname(p), exist_ok=True)
    im.resize((im.width * 4, im.height * 4), Image.NEAREST).save(p); return p


if __name__ == '__main__':
    b, cs, pal, res = build()
    for k, text, o, q, gap in res: print(k, text, '폭', o.shape[1], '간격+', gap)
    print(preview(pal, res))
    if '--pack' in sys.argv:
        nb = pack(b, cs, res); print('MAP.BIN 다시 쌈 OK', len(nb))
