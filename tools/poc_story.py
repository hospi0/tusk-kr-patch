# -*- coding: utf-8 -*-
r"""PoC — 스토리 대사 한 줄 한글화 (2026-12-01, 하스피 스테이트 u1201b 화면)
  «ザドック「我がケンフォード城も、完全にタスカー軍の手に落／ちましたな」» → 한글.
  한글 글꼴 = Galmuri11-Condensed(7×11) 8×16 칸, 잉크 1(밝은 색) + 오른쪽 아래 그림자 3(원본 글꼴 방식).
  글자 칸 = 안 쓰일 한자 번호(표 끝쪽)에 덮어씀(PoC 전용, 정식 코덱 아님).
  출력: work/poc/STORY.BIN · SCENE00.BIN(같은 크기) · work/check/poc_glyphs.png(글자판 원본|한글)
  python tools/poc_story.py [--build]   (--build = work/build/tusk_poc.bin 트랙1 만들기, 같은 크기 제자리)"""
import os, sys, struct, shutil
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import bdf, story

NAME_JP = 'ザドック'
LINE1 = '「우리　켄포드　성도　완전히　타스카　군의'
LINE2 = '손에　떨어졌군요」'
NAME = '자독'
FONT_BASE = 0x12310            # STORY.BIN 안 번호 0 칸
SENT_OFF = 0x38E30             # SCENE00.BIN 안 이 대사 시작(FFFC)


def glyph(ch):
    b = bdf.bitmap('Galmuri11-Condensed', ch, 8, 16, top=1)
    ink = np.array([[(r >> (7 - x)) & 1 for x in range(8)] for r in b], np.uint8)
    px = np.zeros((16, 8), np.uint8)
    sh = np.zeros_like(ink); sh[1:, 1:] = ink[:-1, :-1]
    px[sh == 1] = 3; px[ink == 1] = 1
    return px


def pack(px):
    return bytes(((px[y, 2 * i] << 4) | px[y, 2 * i + 1]) for y in range(16) for i in range(4))


def unpack(b):
    a = np.frombuffer(b, np.uint8); return np.stack([a >> 4, a & 15], 1).ravel().reshape(16, 8)


def main(build):
    S = bytearray(open(os.path.join(ROOT, 'work/disc1/TUSK/ALL/STORY.BIN'), 'rb').read())
    D = bytearray(open(os.path.join(ROOT, 'work/disc1/TUSK/ALL/SCENE00.BIN'), 'rb').read())
    sp = [c for c in range(0x0, 0x180) if story.ch(c) == '　'][0]
    sp = 0                                                    # 표[0] = 전각 공백
    syl = []
    for ch in NAME + LINE1 + LINE2:
        if '가' <= ch <= '힣' and ch not in syl: syl.append(ch)
    nglyph = (len(S) - FONT_BASE) // 64                       # 이 파일 글꼴 칸 수
    codes = {}
    for k, ch in enumerate(syl):                              # 한자 칸 끝에서부터(번호 = 칸 + 0x80)
        slot = nglyph - 1 - k; codes[ch] = slot + 0x80
    old = {}
    for ch, c in codes.items():
        o = FONT_BASE + (c - 0x80) * 64; old[ch] = bytes(S[o:o + 64]); S[o:o + 64] = pack(glyph(ch))

    def enc(s):
        out = []
        for ch in s:
            if ch in codes: out.append(codes[ch])
            elif ch == '　': out.append(sp)
            elif ch == '「': out.append(0x35)
            elif ch == '」': out.append(0x36)
            else: raise ValueError(ch)
        return out

    a = list(struct.unpack_from('>40H', D, SENT_OFF))
    assert a[0] == 0xFFFC, hex(a[0])
    # 원본: FFFC 얼굴 ザドック FFFE 「…落 FFFE ちましたな」 FFFE FFFD
    i = 2; name_n = len(NAME_JP)
    j = a.index(0xFFFE, i); assert j - i == name_n
    k = a.index(0xFFFE, j + 1); m = a.index(0xFFFE, k + 1)
    budget = m - (j + 1)                                       # 대사 두 줄 + 가운데 FFFE
    nm = enc(NAME) + [sp] * (name_n - len(NAME))
    body = enc(LINE1) + [0xFFFE] + enc(LINE2)
    assert len(body) <= budget, (len(body), budget)
    body += [sp] * (budget - len(body))
    new = a[:2] + nm + [0xFFFE] + body + a[m:]
    assert len(new) == len(a)
    struct.pack_into('>40H', D, SENT_OFF, *new)
    print('글자', len(syl), '대사 칸', len(body), '/', budget)
    print(''.join(story.ch(x) if x not in codes.values() else [c for c, v in codes.items() if v == x][0] for x in new[:m + 2 - 0]))
    os.makedirs(os.path.join(ROOT, 'work/poc'), exist_ok=True)
    open(os.path.join(ROOT, 'work/poc/STORY.BIN'), 'wb').write(S)
    open(os.path.join(ROOT, 'work/poc/SCENE00.BIN'), 'wb').write(D)
    # 글자판: 원본 칸 | 한글 (실제 색)
    pal = [(0, 0, 0), (248, 240, 216), (176, 168, 168), (112, 104, 104)]
    Z = 4; im = Image.new('RGB', (len(syl) * 20 * Z, 40 * Z), (40, 0, 40))
    for n, ch in enumerate(syl):
        for row, b in ((0, old[ch]), (1, pack(glyph(ch)))):
            px = unpack(b); rgb = np.array([[pal[v] if v < 4 else (255, 0, 0) for v in r] for r in px], np.uint8)
            im.paste(Image.fromarray(rgb).resize((8 * Z, 16 * Z), Image.NEAREST), ((n * 20 + 6) * Z, (row * 20 + 2) * Z))
    os.makedirs(os.path.join(ROOT, 'work/check'), exist_ok=True)
    im.save(os.path.join(ROOT, 'work/check/poc_glyphs.png'))
    if build:
        import iso, cdrom_ecc
        src = iso.ROMS[1]; out = os.path.join(ROOT, 'work/build/tusk_poc_track1.bin')
        os.makedirs(os.path.dirname(out), exist_ok=True); shutil.copyfile(src, out)
        disc = iso.Disc(1)
        with open(out, 'r+b') as f:
            for name, data in (('TUSK/ALL/STORY.BIN', S), ('TUSK/ALL/SCENE00.BIN', D)):
                lba, size = [(l, s) for p, l, s in disc.files if p.lstrip('/').upper() == name][0]
                assert size == len(data), name
                for k2 in range(0, size, 2048):
                    f.seek((lba + k2 // 2048) * 2352); sec = bytearray(f.read(2352))
                    chunk = data[k2:k2 + 2048]; sec[16:16 + len(chunk)] = chunk
                    f.seek((lba + k2 // 2048) * 2352); f.write(cdrom_ecc.recalc_sector(bytes(sec)))
        print(out)


if __name__ == '__main__':
    main('--build' in sys.argv)
