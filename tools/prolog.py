# -*- coding: utf-8 -*-
r"""Tusk 오프닝 스크롤 글 그림 한글화 (2026-12-01, 하스피 «직접 다 해줘» · «글자 고해상도로 그려줘»)
  원본 = ALL/PROLOG.BIN +0xFD0C 덩어리(tools/plz.py LZ, ALL.BIN 0x060216D0 이 풂) → 320×600 4bpp(색 0 투명, 1~15 밝기)
  번역 = data/prolog_ko.txt(원문과 같은 단락·줄 구조 27줄) · 줄 위치 = 원본 각 줄의 위 y 그대로 · 가운데 정렬(원본 중심 x≈155)
  글자 = 나눔고딕 8배로 그린 뒤 줄여 16단계(고해상도 음영) · 한글 높이 12화소 · 글자 간격 14 · 띄어쓰기 6
  python tools/prolog.py            → work/movie/prolog_preview.png(원본|한글, 4배) · work/movie/prolog_text_ko.bin
  python tools/prolog.py --pack     → work/build/PROLOG.BIN(글 덩어리만 갈아 끼움, 앞 배경 덩어리 바이트 그대로)"""
import os, sys, struct
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import plz

FONT = r'C:\claude\utils\font\nanum-gothic\NanumGothicBold.ttf'
S = 8                       # 고해상도 배율
W, H = 320, 600
TEXT_OFF = 0xFD0C
GH, ADV, SP, CX = 12, 14, 6, 155.5
NARROW = {',': (6, 3), '.': (6, 3), '「': (7, 5), '」': (7, 5), '…': (8, 7)}   # 부호: (글자 간격, 잉크 칸 폭)


def orig():
    P = open(os.path.join(ROOT, 'work/disc1/TUSK/ALL/PROLOG.BIN'), 'rb').read()
    t, used = plz.dec(P, TEXT_OFF)
    b = np.frombuffer(t, np.uint8)
    return P, used, np.stack([b >> 4, b & 15], -1).reshape(H, W)


def line_tops(px):
    rows = (px > 0).any(1); segs = []; s = None
    for y, v in enumerate(list(rows) + [False]):
        if v and s is None: s = y
        if not v and s is not None: segs.append((s, y)); s = None
    return [a for a, b in segs if b - a >= 8]            # 맨 끝 1줄 찌꺼기(링 감김) 뺌


def render_line(txt, font):
    """한 줄을 S배로 그려 (높이 GH+4, 폭) 음영 배열(0~1)로."""
    chars = list(txt); xs = []; x = 0
    adv = lambda c: SP if c == ' ' else NARROW.get(c, (ADV, 0))[0]
    for c in chars:
        xs.append(x); x += adv(c)
    width = x - (adv(chars[-1]) - (NARROW.get(chars[-1], (0, GH))[1] if chars[-1] in NARROW else GH)) if chars else 0
    big = Image.new('L', (int((width + 4) * S), (GH + 6) * S), 0); d = ImageDraw.Draw(big)
    ref = font.getbbox('가')                                   # 한글 잉크 위·아래로 세로 맞춤
    for c, x0 in zip(chars, xs):
        if c == ' ': continue
        bb = font.getbbox(c); cw = bb[2] - bb[0]
        if c in NARROW:                                          # 부호: 좁은 칸, 잉크 폭 기준 왼쪽/오른쪽 붙임
            a_, ink = NARROW[c]
            ox = (x0 + 2) * S - bb[0] + ((ink * S - cw) if c in '「『' else 0)
        else:
            ox = (x0 + 2) * S + (GH * S - cw) / 2 - bb[0]       # 칸(GH) 가운데
        oy = 3 * S - ref[1]
        d.text((ox, oy), c, font=font, fill=255)
    a = np.asarray(big, np.float32) / 255
    h, w = a.shape[0] // S, a.shape[1] // S
    return a[:h * S, :w * S].reshape(h, S, w, S).mean((1, 3)), width


def build():
    P, used, px = orig()
    tops = line_tops(px)
    lines = [l for l in open(os.path.join(ROOT, 'data/prolog_ko.txt'), encoding='utf-8').read().split('\n') if l.strip()]
    import build as _B                                            # 전프로젝트 규칙: 부호 뒤 공백 지움(build.py 와 같은 _PR)
    lines = [_B._PR.sub(r'\1', l) for l in lines]
    assert len(lines) == len(tops) == 27, (len(lines), len(tops))
    font = ImageFont.truetype(FONT, 100)
    # 한글 «가» 잉크 높이가 GH*S 가 되도록 크기
    bb = font.getbbox('가'); size = int(100 * GH * S / (bb[3] - bb[1])); font = ImageFont.truetype(FONT, size)
    out = np.zeros((H, W), np.float32)
    for txt, y in zip(lines, tops):
        a, width = render_line(txt, font)
        x0 = int(round(CX - width / 2)) - 2; y0 = y - 3
        assert x0 >= 0 and x0 + a.shape[1] <= W, ('폭 넘침', txt, width)
        if y0 < 0:
            assert not a[:-y0].any() > 0.03, ('첫 줄 위 잘림', txt); a = a[-y0:]; y0 = 0
        out[y0:y0 + a.shape[0], x0:x0 + a.shape[1]] = np.maximum(out[y0:y0 + a.shape[0], x0:x0 + a.shape[1]], a)
    q = np.clip(np.round(out * 15), 0, 15).astype(np.uint8)
    return P, used, px, q


def preview(px, q):
    cr = open(os.path.join(ROOT, 'work/mem/uop/CRAM.bin'), 'rb').read()
    pal = struct.unpack_from('<16H', cr, 0x400)                 # 글 층 팔레트(craof 2)
    rgb = lambda e: ((e & 31) << 3, ((e >> 5) & 31) << 3, ((e >> 10) & 31) << 3)
    P = np.array([(0, 0, 0)] + [rgb(e) for e in pal[1:]], np.uint8)
    im = np.concatenate([P[px], np.full((H, 8, 3), 80, np.uint8), P[q]], 1)
    Image.fromarray(im).resize((im.shape[1] * 3, H * 3), Image.NEAREST).save(os.path.join(ROOT, 'work/movie/prolog_preview.png'))


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    P, used, px, q = build()
    preview(px, q)
    raw = bytes((q[:, 0::2] << 4 | q[:, 1::2]).ravel())
    comp = plz.enc(raw); assert plz.dec(comp)[0] == raw
    open(os.path.join(ROOT, 'work/movie/prolog_text_ko.bin'), 'wb').write(raw)
    print('글 그림 압축 %d B (원본 %d B) · 미리보기 work/movie/prolog_preview.png' % (len(comp), used))
    if '--pack' in sys.argv:
        new = P[:TEXT_OFF] + comp
        assert plz.dec(new, 0x200)[0] == plz.dec(P, 0x200)[0] and plz.dec(new, TEXT_OFF)[0] == raw
        os.makedirs(os.path.join(ROOT, 'work/build'), exist_ok=True)
        open(os.path.join(ROOT, 'work/build/PROLOG.BIN'), 'wb').write(new)
        print('PROLOG.BIN %d → %d B' % (len(P), len(new)))


if __name__ == '__main__':
    main()
