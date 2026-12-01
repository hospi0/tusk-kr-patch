# -*- coding: utf-8 -*-
r"""스테이트의 VDP1 스프라이트 텍스처를 전부 그려 한 장으로 (2026-11-28, 그림 글자 찾기)
  python tools/vdp1sheet.py <work/mem 이름> [최소폭]  → work/check/v1_<이름>.png (칸마다 «번호 srca 폭x높이 모드»)
  색 모드: pmod>>3&7 — 0 4bpp 은행(colr 기준 CRAM) · 1 4bpp LUT(colr = VRAM 주소/8) · 4 8bpp 은행 · 5 RGB."""
import os, struct, sys
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import vdp1cmd as V


def rgb15(c):
    return ((c & 31) << 3, ((c >> 5) & 31) << 3, ((c >> 10) & 31) << 3)


def tex(v, cram, cmd):
    i, c, pm, col, sa, w, h, x, y = cmd
    mode = (pm >> 3) & 7; px = []
    if mode == 5:
        for k in range(w * h):
            p = struct.unpack_from('>H', v, sa + 2 * k)[0] if sa + 2 * k + 2 <= len(v) else 0
            px.append(rgb15(p) if p & 0x8000 else (40, 0, 40))
    elif mode in (0, 1):
        for k in range(w * h):
            b = v[sa + k // 2] if sa + k // 2 < len(v) else 0
            n = (b >> 4) if k % 2 == 0 else (b & 15)
            if n == 0: px.append((40, 0, 40)); continue
            if mode == 1:
                e = struct.unpack_from('>H', v, col * 8 + 2 * n)[0]
                px.append(rgb15(e) if e & 0x8000 else (255, 255, 255))
            else:
                ci = (col & 0xFFF0) | n
                e = struct.unpack_from('>H', cram, (ci * 2) % len(cram))[0]
                px.append(rgb15(e))
    else:
        for k in range(w * h):
            n = v[sa + k] if sa + k < len(v) else 0
            if n == 0: px.append((40, 0, 40)); continue
            ci = (col & 0xFF00) | n
            e = struct.unpack_from('>H', cram, (ci * 2) % len(cram))[0]
            px.append(rgb15(e))
    im = Image.new('RGB', (w, h)); im.putdata(px[:w * h])
    return im


if __name__ == '__main__':
    name = sys.argv[1]; mw = int(sys.argv[2]) if len(sys.argv) > 2 else 8
    d = os.path.join(ROOT, 'work', 'mem', name)
    v = V.load(d); cram = open(os.path.join(d, 'CRAM.bin'), 'rb').read()
    cs = [c for c in V.cmds(v) if c[1] in (0, 1, 2) and c[5] >= mw and c[5] * c[6] < 352 * 240]
    seen = set(); items = []
    for c in cs:
        key = (c[4], c[5], c[6])
        if key in seen: continue
        seen.add(key); items.append(c)
    S = 2; cw = 200; rows = []
    x = y = 0; rowh = 0; W = 1400; place = []
    for c in items:
        w, h = c[5] * S, c[6] * S + 14
        if x + max(w, 120) > W: x = 0; y += rowh + 6; rowh = 0
        place.append((x, y, c)); x += max(w, 120) + 6; rowh = max(rowh, h)
    sheet = Image.new('RGB', (W, y + rowh + 6), (0, 0, 0)); dr = ImageDraw.Draw(sheet)
    for x, y, c in place:
        im = tex(v, cram, c).resize((c[5] * S, c[6] * S), Image.NEAREST)
        sheet.paste(im, (x, y + 14)); dr.text((x, y), '%d %05X %dx%d m%d' % (c[0], c[4], c[5], c[6], (c[2] >> 3) & 7), fill=(255, 255, 0))
    out = os.path.join(ROOT, 'work', 'check', 'v1_%s.png' % name); sheet.save(out); print(out, len(items))
