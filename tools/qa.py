# -*- coding: utf-8 -*-
r"""터스크 번역 기본 전수 검사 (2026-12-01, 메모리 feedback_default_translation_qa) — 읽기만, 고치지 않음
  입력 my files/터스크/tusk_*.tsv · 출력 work/review/qa_<종류>.tsv + 요약
  폭(원문 분포 벼랑, 스샷 실측 전 임시): 대사 본문 25칸(「 포함) · 해설({face:000F}) 32칸 · 이름 줄 원문 폭 이상 경고 없음
    · PROFILE 쪽 = 원문 같은 줄 번째의 폭(설명 15/10·표는 원문 칸) · SYOUKANN 28칸 · 줄 수 = 원문 줄 수
  SJIS(J#####) 줄은 화면별 칸 미정 → 원문 줄 폭보다 길면 보고만."""
import os, re, sys, glob
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import qa_common as Q
import build as B

TOK = r'\{[^}]*\}'
w = lambda s: len(re.sub(TOK, '', s))


def load():
    R = {}; LOC = {}
    for fn in sorted(glob.glob(os.path.join(ROOT, 'my files', '터스크', 'tusk_*.tsv'))):
        for ln in list(open(fn, encoding='utf-8-sig'))[1:]:
            c = ln.rstrip('\n').split('\t')
            if len(c) >= 4 and c[0]: R[c[0]] = (c[2], c[3]); LOC[c[0]] = c[1]
    NT = Q.load_names(os.path.join(ROOT, 'data', 'names.tsv'))
    R = {i: (jp, Q.apply_names(jp, ko, NT)) for i, (jp, ko) in R.items()}
    return R, LOC


def speaker(t):
    m = re.match(r'\{face:([0-9A-F]{4})\}([^{]*)\{n\}', t)
    return m.group(2).strip('　 ') if m and m.group(1) != '000F' and m.group(2).strip('　 ') else None


def make_width(LOC):
    def width(i, jp, ko):
        k = B.norm(ko); loc = LOC[i]; out = []
        jl = jp.split('{n}'); kl = k.split('{n}')
        if i.startswith('J'):
            for n, x in enumerate(kl):
                lim = max(w(y) for y in jl)
                if w(x) > lim: out.append(('줄%d' % (n + 1), w(x), lim, x))
            return out
        if 'PROFILE' in loc:
            for n, x in enumerate(kl):
                lim = w(jl[n]) if n < len(jl) else 0
                lim = max(lim, 15 if n < 8 else 10) if n < len(jl) and w(jl[n]) else lim
                if w(x) > lim: out.append(('줄%d' % (n + 1), w(x), lim, x))
            if len([x for x in kl if x]) > len([x for x in jl if x]): out.append(('줄 수', len(kl), len(jl), ''))
            return out
        lim = 28 if 'SYOUKANN' in loc else None
        nar = k.startswith('{face:000F}')
        body = kl[1:] if speaker(ko) else kl
        for n, x in enumerate(body):
            L = lim or (32 if nar else 25)
            if w(x) > L: out.append(('줄%d' % (n + 1), w(x), L, x))
        jb = jl[1:] if speaker(jp) else jl
        if len([x for x in body if x]) > max(3, len([x for x in jb if x])): out.append(('줄 수', len(body), len(jb), ''))
        return out
    return width


def glyph_ok_factory():
    rev = {B.sj(s) for s in range(len(B.T))}
    return lambda c: c in ' 　' or '가' <= c <= '힣' or c in rev or B.SUBST.get(c, c) in rev or (('!' <= c <= '~') and chr(ord(c) + 0xFEE0) in rev)


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    R, LOC = load()
    q = Q.QA(R, TOK, speaker=speaker, width=make_width(LOC), glyph_ok=glyph_ok_factory())
    res = q.run()
    n = Q.write(os.path.join(ROOT, 'work', 'review'), res)
    print('터스크 번역 %d행 검사 →' % len(R), n)
    return res


if __name__ == '__main__':
    main()
