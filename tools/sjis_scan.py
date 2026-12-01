# -*- coding: utf-8 -*-
"""파일별 Shift-JIS 문자열 밀도 훑기 — python tools/sjis_scan.py work/disc1 [최소글자=4]
연속 SJIS 2바이트 글자(히라가나·가타카나·한자·전각 부호) 4자 이상 조각 수·글자 수와 표본"""
import os, sys, re
sys.stdout.reconfigure(encoding='utf-8')
root = sys.argv[1]; MIN = int(sys.argv[2]) if len(sys.argv) > 2 else 4
pat = re.compile(rb'(?:[\x81-\x84\x88-\x9f\xe0-\xea][\x40-\x7e\x80-\xfc]){%d,}' % MIN)
rows = []
for dp, _, fs in os.walk(root):
    for fn in fs:
        p = os.path.join(dp, fn); d = open(p, 'rb').read()
        ms = []
        for m in pat.finditer(d):
            try: t = m.group().decode('cp932')
            except UnicodeDecodeError: continue
            if sum('぀' <= c <= 'ヿ' for c in t) * 3 < len(t): continue   # 가나가 1/3 이상
            ms.append((m.start(), t))
        if ms: rows.append((sum(len(t) for _, t in ms), len(ms), os.path.relpath(p, root), ms[:3]))
rows.sort(reverse=True)
for c, n, p, s in rows: print('%7d자 %5d조각  %-16s %s' % (c, n, p, ' | '.join('%X:%s' % (o, t[:20]) for o, t in s)))
print('합계', sum(r[0] for r in rows), '자', len(rows), '파일')
