# -*- coding: utf-8 -*-
r"""스토리 글(u16 BE 글자 번호) 정식 추출기 (2026-12-01)
  블록 = 게임 코드가 가리키는 시작점부터 FFFF 까지(SYOUKANN 은 끝 표시 없이 구역 끝까지):
    TEXT.BIN       ALL.BIN 0x1D1D8 표(5개)
    SCENE*.BIN     ALL.BIN 장면 함수 상수(아래 SCENE 표, 장면마다 1~2개)
    PROFILE.BIN    PROFILE/PROFILE.BIN 0x2D864(모듈 PROFILE.BIN 0x6288 상수) ~ 0x39CA8 FFFF
    SYOUKANN.BIN   SYOUKANN/SYOUKANN.BIN 0x29E5C(모듈 SYOUKANN.BIN 0x2BF8 상수) ~ 마지막 FFFD 뒤
  행 = 쪽(FFFD) 하나. 토큰: {n}=FFFE 줄 · {face:XXXX}=FFFC+얼굴 번호 · 표에 없는 값 {XXXX}. 행 끝 FFFD/FFFF 는 열 «끝»에.
  왕복 검사: 행 → 바이트 다시 만들어 원본과 같아야 함.
  python tools/extract_story.py  → work/tr/story.tsv (id · 파일 · 블록 · 쪽 · 끝 · 중복 · 원문)"""
import os, sys, struct
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import story
D = os.path.join(ROOT, 'work', 'disc1', 'TUSK')

SCENE = {'SCENE00': [0x38E30], 'SCENE01': [0xE880], 'SCENE11': [0x10DC0, 0x11014], 'SCENE20': [0xE958], 'SCENE21': [0xE958],
         'SCENE30': [0xFC34], 'SCENE31': [0xFC34], 'SCENE40': [0x29F74, 0x2A014], 'SCENE60': [0xF2B8], 'SCENE61': [0xF2B8],
         'SCENE80': [0x1D29C, 0x1D5EC], 'SCENE90': [0xCB58], 'SCENE91': [0x11D54]}
REV = {}
for c in list(range(0, 0x180)) + list(range(0x200, 0x80 + len(story.T))):
    t = story.ch(c)
    if t is not None and len(t) == 1 and t not in REV: REV[t] = c


def blocks():
    A = open(os.path.join(D, 'ALL.BIN'), 'rb').read()
    tx = struct.unpack_from('>5I', A, 0x1D1D8)
    yield 'ALL/TEXT.BIN', list(tx), None
    for s, offs in SCENE.items(): yield 'ALL/%s.BIN' % s, offs, None
    yield 'PROFILE/PROFILE.BIN', [0x2D864], None
    yield 'SYOUKANN/SYOUKANN.BIN', [0x29E5C], 'eof'


def tok(x):
    if x == 0xFFFE: return '{n}'
    c = story.ch(x)
    if c is None or x >= 0xFFF0 or len(c) != 1 or REV.get(c) != x: return '{%04X}' % x
    return c


def parse(d, off, mode):
    """off 부터 FFFF(또는 mode='eof' 면 구역 끝) 까지 → [(쪽 시작, 낱말들, 끝 낱말)]"""
    pages = []; i = off; cur = []; st = off
    while i + 2 <= len(d):
        x = struct.unpack_from('>H', d, i)[0]; i += 2
        if x in (0xFFFD, 0xFFFF):
            pages.append((st, cur, x)); cur = []; st = i
            if x == 0xFFFF: break
            if mode == 'eof':
                nx = struct.unpack_from('>H', d, i)[0] if i + 2 <= len(d) else 0
                if story.ch(nx) is None and nx not in (0xFFFC, 0xFFFE): break
            continue
        cur.append(x)
    return pages, i


def text_of(ws):
    out = []; k = 0
    while k < len(ws):
        x = ws[k]
        if x == 0xFFFC: out.append('{face:%04X}' % ws[k + 1]); k += 2; continue
        out.append(tok(x)); k += 1
    return ''.join(out)


def words_of(t):
    ws = []; k = 0
    while k < len(t):
        if t[k] == '{':
            j = t.index('}', k); v = t[k + 1:j]; k = j + 1
            if v == 'n': ws.append(0xFFFE)
            elif v.startswith('face:'): ws += [0xFFFC, int(v[5:], 16)]
            else: ws.append(int(v, 16))
        else:
            ws.append(REV[t[k]]); k += 1
    return ws


def main():
    rows = []; seen = {}; tot = 0
    for fn, offs, mode in blocks():
        d = open(os.path.join(D, fn), 'rb').read()
        for b, off in enumerate(offs):
            pages, end = parse(d, off, mode)
            raw = d[off:end]; rebuilt = b''
            for p, (st, ws, term) in enumerate(pages):
                t = text_of(ws)
                assert words_of(t) == ws, (fn, hex(st))
                rebuilt += struct.pack('>%dH' % len(ws), *ws) + struct.pack('>H', term)
                key = t; dup = seen.get(key, '')
                if t and key not in seen: seen[key] = '%s:%X' % (fn.split('/')[-1], st)
                rows.append((fn, off, p, st, '%04X' % term, dup, t))
                if not dup: tot += sum(1 for w in ws if w < 0xFFF0)
            assert rebuilt == raw, (fn, hex(off), len(rebuilt), len(raw))
            print('%-24s 블록 %06X~%06X 쪽 %4d' % (fn, off, end, len(pages)))
    out = os.path.join(ROOT, 'work', 'tr', 'story.tsv')
    with open(out, 'w', encoding='utf-8') as f:
        f.write('id\t파일\t블록\t쪽\t자리\t끝\t중복\t원문\n')
        for n, (fn, off, p, st, term, dup, t) in enumerate(rows):
            f.write('S%05d\t%s\t%06X\t%d\t%06X\t%s\t%s\t%s\n' % (n, fn, off, p, st, term, dup, t))
    print(out, len(rows), '행 · 중복 뺀 글자', tot)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
