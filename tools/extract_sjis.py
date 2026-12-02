# -*- coding: utf-8 -*-
r"""Tusk SJIS 문자열 추출 (2026-11-30) — TUSK/SL.BIN·ED.BIN(적재 0x06020000, 문자열 시작 포인터 최다 일치로 확정)
문자열 = 0 끝 SJIS/ASCII 구간 · 채택 = 32비트 포인터(빅엔디언 워드, 4 정렬)가 시작을 가리키고 일본어(가나·한자·전각) 포함
출력 work/tr/sjis_all.tsv (번호·위치 «파일:오프셋»·참조 수·원문) — 같은 원문은 첫 위치만(다른 위치는 locs)
  python tools/extract_sjis.py"""
import os, re, struct, sys, collections
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
BASE = 0x06020000
FILES = ['TUSK/SL.BIN', 'TUSK/ED.BIN']
JP = re.compile(r'[ぁ-ヾ一-鿿]')


def strings(b):
    """0 사이 SJIS 구간 · 앞 0x09(탭) 표식 허용(카드 능력 «이름+줄바꿈+설명» 묶음 — 포인터는 탭 자리나 그 다음) · 포인터 있는 것만"""
    W = collections.Counter(struct.unpack_from('>I', b, o)[0] for o in range(0, len(b) - 3, 4))
    out = []
    for m in re.finditer(rb'(?<=\x00)[^\x00]+(?=\x00)', b):
        try: t = m.group().decode('cp932')
        except UnicodeDecodeError: continue
        if not JP.search(t) or not all(c.isprintable() or c in '\n\t　' for c in t): continue   # 12-02: 전각 공백 U+3000 은 isprintable()=False → 　 든 문자열 43개가 통째로 빠졌음(유닛 정보 40·ノーマル　２ 등, data/sjis_extra.tsv 로 보충)
        o = m.start(); n = W.get(BASE + o, 0) + (W.get(BASE + o + 1, 0) if t.startswith('\t') else 0)
        if n: out.append((o, n, t))
    return out


def tok(t):
    """TSV 안전 토큰(2026-12-01): 탭 -> {t} · 줄바꿈 -> {n}"""
    return t.replace(chr(9), "{t}").replace(chr(10), "{n}")


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    rows = []; seen = {}; locs = []
    for fn in FILES:
        b = open(os.path.join(ROOT, 'work', 'disc1', fn), 'rb').read()
        for o, n, t in strings(b):
            loc = f'{fn.split("/")[-1]}:{o:X}'; locs.append((loc, t))
            if t not in seen: seen[t] = loc; rows.append((loc, n, t))
    with open(os.path.join(ROOT, 'work', 'tr', 'sjis_all.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('번호\t위치\t참조\tJP\tKO\n')
        for k, (loc, n, t) in enumerate(rows): f.write(f'{k + 1:05d}\t{loc}\t{n}\t{tok(t)}\t\n')
    with open(os.path.join(ROOT, 'work', 'tr', 'sjis_locs.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        for loc, t in locs: f.write(f'{loc}\t{seen[t]}\n')
    c = collections.Counter(l.split(':')[0] for l, t in locs)
    print(f'위치 {len(locs)} {dict(c)} · 서로 다른 원문 {len(rows)} · 글자 {sum(len(t) for _, _, t in rows)}')
    for r in rows[::max(1, len(rows) // 25)][:25]: print('  ', r)
