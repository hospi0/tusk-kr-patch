# -*- coding: utf-8 -*-
r"""번역 TSV 내보내기 (2026-12-01) — my files/tsv/tusk_###.tsv (18 KB 단위, 하스피 기준)
  열: 번호 · 위치 · JP · KO
  · 스토리(work/tr/story.tsv): 번호 S#####, 위치 «파일:쪽 자리», 빈 쪽·중복 쪽 뺌(빌더가 같은 원문에 같은 번역)
  · 카드·시스템 SJIS(work/tr/sjis_all.tsv): 번호 J#####, 위치 «SL.BIN/ED.BIN:오프셋»
  토큰: {n} 줄바꿈 · {face:XXXX} 얼굴+이름표(그대로 둘 것) · {t} SJIS 앞 탭 표식 · {XXXX} 제어값 — 번역에서도 그대로.
  python tools/export_tsv.py"""
import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPLIT = 18 * 1024
HEAD = '번호\t위치\tJP\tKO\n'


def write_split(folder, stem, lines):
    os.makedirs(folder, exist_ok=True)
    chunks = []; cur = []; size = len(HEAD.encode('utf-8'))
    for ln in lines:
        n = len(ln.encode('utf-8'))
        if cur and size + n > SPLIT: chunks.append(cur); cur = []; size = len(HEAD.encode('utf-8'))
        cur.append(ln); size += n
    if cur: chunks.append(cur)
    for i, c in enumerate(chunks, 1):
        with open(os.path.join(folder, '%s_%03d.tsv' % (stem, i)), 'w', encoding='utf-8', newline='\n') as w:
            w.write(HEAD + ''.join(c))
    return len(chunks)


def main():
    lines = []
    for ln in list(open(os.path.join(ROOT, 'work/tr/story.tsv'), encoding='utf-8'))[1:]:
        i, fn, blk, pg, at, term, dup, t = ln.rstrip('\n').split('\t')
        if not t or dup: continue
        lines.append('%s\t%s:%s\t%s\t\n' % (i, fn.split('/')[-1], at, t))
    ns = len(lines)
    for ln in list(open(os.path.join(ROOT, 'work/tr/sjis_all.tsv'), encoding='utf-8'))[1:]:
        k, loc, ref, t, ko = ln.rstrip('\n').split('\t')
        lines.append('J%s\t%s\t%s\t\n' % (k, loc, t))
    n = write_split(os.path.join(ROOT, 'my files', 'tsv'), 'tusk', lines)
    print('스토리 %d행 + SJIS %d행 → my files/tsv/tusk_001~%03d.tsv' % (ns, len(lines) - ns, n))


if __name__ == '__main__':
    main()
