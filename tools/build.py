# -*- coding: utf-8 -*-
r"""Shadows of the Tusk 한글 빌더 (2026-12-01)
  번역 = my files/터스크/tusk_*.tsv(12-01 하스피 번역) 의 KO 열(같은 원문은 같은 번역). 빈 KO 는 오류(--jp 면 원문 유지·그 글자 칸 보존).
  ── 코덱(확정, docs §9) ─────────────────────────────────────────────
  글꼴 칸 s = 번호표(ED 0x5387C) 색인. 스토리 번호 = s(<0x180) / s+0x80(≥0x180). SJIS 문자열 = 표[s] 2바이트
  (ED 0x0602B1F4 가 표를 앞에서부터 선형 검색 → 색인 = 칸). 한글 칸 = 가나·한자 칸 전부(전프로젝트 규칙),
  단 표에 같은 SJIS 가 둘 있는 칸(앞 칸만 검색됨)·칸 1728 이상은 뺌. 번역에 남은 비한글 글자는 원래 칸 그대로.
  반각 ASCII 는 전각 글자로(공백 → 0 번 전각 공백). 부호 뒤 공백 1칸은 지움(punct 규칙, 2칸 이상 채움은 둠).
  ── 글꼴 사본 4곳(같은 칸 그림) ───────────────────────────────────────
  ALL/STORY.BIN 0x12310+s*64 · SYOUKANN/SYOUKANN.BIN 0xEE5C+s*64 · PROFILE/PROFILE.BIN 0x7D24+s*64(s<0x180)/0x7D44+s*64
  · DUEL_IMG.PAK 항목 1~4(76 B 레코드 = 머리 12 + 글자 64, 384/512/512/325 칸)
  글자 = Galmuri11-Condensed 7×11, 잉크 1 + (+1,+1) 그림자 3 (PoC 실기 확정).
  ── 글 자리 ───────────────────────────────────────────────────────
  TEXT.BIN 5블록(ALL.BIN 0x1D1D8 표 고침) · SCENE*.BIN 블록(파일 끝까지, 둘째 블록 시작 = ALL.BIN 상수 고침)
  · PROFILE 블록(가운데, 원래 길이 안 + 줄을 원래 폭까지 전각 공백 채움) · SYOUKANN 블록(파일 끝)
  · SJIS(SL/ED) 제자리(원래 문자열 길이 안).
  파일이 커지면 «디스크 섹터 여유» 와 «RAM» 둘 다 따로 확인 필요 → 지금은 넘치는 곳을 보고만.
  python tools/build.py [--jp] [--fake 1.25] [--write]
     --fake R = 번역 대신 원문 길이×R 의 가짜 한글(용량 시험) · --write = work/build 에 트랙1(⛔하스피 허락 후)"""
import os, re, sys, struct, glob, collections, hashlib, shutil
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import bdf, story, extract_story as ES
DISC = os.path.join(ROOT, 'work', 'disc1')
NSLOT = 1728
T = story.T                                     # 1,733 SJIS 코드(색인 = 칸)
PUNCT = ',.!?:;)]}\'"~、。，．！？：；）］｝」』】〉》”’…‥・～♪'
_PR = re.compile('([' + re.escape(PUNCT) + '])[ 　](?![ 　])')
BASE_SL = 0x06020000                            # SL/ED 적재 주소(문자열 포인터 기준)
TOK = re.compile(r'(\{[^}]*\})')
HANJA_GLOSS = re.compile(r'[（(][一-鿿々〆]+[）)]')   # 전프로젝트 규칙(하스피 12-01): 한자 병기 «한글（漢字）» 지움
SUBST = {'─': '―', '·': '・', '傳': '伝'}          # 번역에 쓰인 글꼴 밖 글자(S00252·S00255 ──, S00311 ·, S00408 傳火術 → 원문 伝)
JUNK = {'SL.BIN:51ABC'}                         # 추출 잡음(코드 바이트, J00372) — 번역 안 씀


def rd(p): return bytearray(open(os.path.join(DISC, p), 'rb').read())


# ───────────────────────── 번역 읽기 ─────────────────────────
def load_tr():
    tr = {}
    for fn in sorted(glob.glob(os.path.join(ROOT, 'my files', '터스크', 'tusk_*.tsv'))):
        for ln in list(open(fn, encoding='utf-8-sig'))[1:]:
            c = ln.rstrip('\n').split('\t')
            if len(c) >= 4: tr[c[2]] = c[3]
    import qa_common
    NT = qa_common.load_names(os.path.join(ROOT, 'data', 'names.tsv'))      # 이름 기준표(12-01 하스피 «다수와 원문 참고»)
    out = {jp: qa_common.apply_names(jp, ko, NT) for jp, ko in tr.items()}
    fx = os.path.join(ROOT, 'data', 'ko_fix.tsv')                          # 내 고침(창 줄 수 넘침 등) — 번역 파일은 안 건드림
    if os.path.exists(fx):
        for ln in open(fx, encoding='utf-8'):
            if ln.startswith('#') or not ln.strip(): continue
            jid, new = ln.rstrip(chr(10)).split(chr(9))
            jp = next(j for j in out if j == SJIS_JP.get(jid)) if jid in SJIS_JP else None
            assert jp, ('ko_fix 번호 없음', jid)
            out[jp] = new
    return out


SJIS_JP = {('J' + l.split(chr(9))[0]): l.rstrip(chr(10)).split(chr(9))[3] for l in list(open(os.path.join(ROOT, 'work/tr/sjis_all.tsv'), encoding='utf-8'))[1:]}


def fake(jp, R, k=[0]):
    """용량 시험용: 토큰·줄 구조는 그대로, 각 조각 글자 수 × R 의 한글(자주 쓰는 음절 1,100개 돌림)."""
    out = []
    for p in TOK.split(jp):
        if TOK.fullmatch(p) or not p: out.append(p); continue
        n = max(1, round(len(p) * R)); s = []
        for i in range(n):
            k[0] += 1; s.append(' ' if k[0] % 5 == 0 else chr(0xAC00 + (k[0] * 7919) % 1100 * 10))
        out.append(''.join(s).strip() or '가')
    return ''.join(out)


def norm(t):
    """반각 → 전각, 부호 뒤 공백 지움(토큰 밖 조각마다)."""
    out = []
    for p in TOK.split(t):
        if TOK.fullmatch(p): out.append(p); continue
        p = HANJA_GLOSS.sub('', p)
        p = ''.join(SUBST.get(c, c) for c in p)                # 글꼴에 없는 글자 → 같은 모양(12-01 번역 검사)
        p = ''.join('　' if c == ' ' else chr(ord(c) + 0xFEE0) if '!' <= c <= '~' else c for c in p)
        out.append(_PR.sub(r'\1', p))
    return ''.join(out)


HELP_COLS = 15                                  # 도움말 창 중 가장 좁은 것 15칸(12-01 실기: 대전 모드 도움말 «…모드입니다.스⏎토리를») — 19칸 창(저장·배치)에선 줄만 짧아짐


def wrap_help(t):
    """SJIS 문자열의 {n} 조각이 19칸 넘으면 띄어쓰기(전각 공백) 자리에서 줄바꿈 — 엔진 자동 줄바꿈이 낱말을 자르지 않게."""
    w = lambda x: len(TOK.sub('', x))
    out = []
    for seg in t.split('{n}'):
        if w(seg) <= HELP_COLS: out.append(seg); continue
        lines = []; cur = None
        for wd in seg.split('　'):
            if cur is None: cur = wd
            elif w(cur) + 1 + w(wd) <= HELP_COLS: cur += '　' + wd
            else: lines.append(cur); cur = wd
        lines.append(cur); out.append('{n}'.join(lines))
    return '{n}'.join(out)


# ───────────────────────── 코덱 ─────────────────────────
def sj(s): return bytes([T[s] >> 8, T[s] & 255]).decode('cp932')


def kana_kanji(s):
    c = T[s]; return 0x829F <= c <= 0x82F1 or 0x8340 <= c <= 0x8396 or c >= 0x889F


class Codec:
    def __init__(self, texts, keep_texts):
        self.rev = {}
        for s in range(len(T)):
            ch = sj(s)
            if ch not in self.rev: self.rev[ch] = s
        need = set(); hangul = collections.Counter()
        for t in texts:
            for p in TOK.split(t):
                if TOK.fullmatch(p): continue
                for c in p:
                    if '가' <= c <= '힣': hangul[c] += 1
                    else: need.add(c)
        for t in keep_texts:
            for p in TOK.split(t):
                if not TOK.fullmatch(p): need.update(p)
        miss = sorted(c for c in need if c not in self.rev)
        if miss: raise SystemExit('글꼴에 없는 글자: ' + ' '.join('%s(U+%04X)' % (c, ord(c)) for c in miss))
        keep = {self.rev[c] for c in need}
        free = [s for s in range(NSLOT) if kana_kanji(s) and s not in keep and self.rev[sj(s)] == s]
        order = [c for c, _ in hangul.most_common()]
        if len(order) > len(free): raise SystemExit('한글 %d자 > 빈 칸 %d' % (len(order), len(free)))
        self.ko = dict(zip(order, free))                     # 한글 → 칸
        self.nfree = len(free); self.keep = keep
        print('코덱: 한글 %d자 / 빈 칸 %d · 보존 비한글 %d자' % (len(order), len(free), len(keep)))

    def slot(self, c):
        return self.ko[c] if c in self.ko else self.rev[c]

    def story_words(self, t):
        ws = []; k = 0
        while k < len(t):
            if t[k] == '{':
                j = t.index('}', k); v = t[k + 1:j]; k = j + 1
                if v == 'n': ws.append(0xFFFE)
                elif v.startswith('face:'): ws += [0xFFFC, int(v[5:], 16)]
                else: ws.append(int(v, 16))
                continue
            s = self.slot(t[k]); ws.append(s if s < 0x180 else s + 0x80); k += 1
        return ws

    def sjis(self, t):
        b = bytearray()
        for p in TOK.split(t):
            if p == '{t}': b += b'\t'
            elif p == '{n}': b += b'\n'
            elif TOK.fullmatch(p): raise ValueError(p)
            else:
                for k, c in enumerate(p):
                    # 12-01: 낱말 사이 «한 칸» 공백은 반각 0x20(1바이트, 반각 표 폭 6px) — 줄머리·2칸 이상(열 맞춤)은 전각 그대로
                    if c == '　' and 0 < k < len(p) - 1 and p[k - 1] != '　' and p[k + 1] != '　':
                        b += b' '; continue
                    s = self.slot(c); b += bytes([T[s] >> 8, T[s] & 255])
        return bytes(b)


# ───────────────────────── 글꼴 ─────────────────────────
def glyph(ch):
    b = bdf.bitmap('Galmuri11-Condensed', ch, 8, 16, top=1)
    ink = np.array([[(r >> (7 - x)) & 1 for x in range(8)] for r in b], np.uint8)
    px = np.zeros((16, 8), np.uint8); sh = np.zeros_like(ink); sh[1:, 1:] = ink[:-1, :-1]
    px[sh == 1] = 3; px[ink == 1] = 1
    return bytes(((px[y, 2 * i] << 4) | px[y, 2 * i + 1]) for y in range(16) for i in range(4))


def font_sites(F):
    """칸 s → [(파일, 오프셋)] 4곳. 원본 STORY 글자와 같은지 검사."""
    D = F['TUSK/DUEL_IMG.PAK']; n = struct.unpack_from('>I', D, 0)[0]; sz = struct.unpack_from('>%dI' % n, D, 4)
    eo = [4 + 4 * n]; [eo.append(eo[-1] + s) for s in sz]
    duel = []
    for e, cnt in zip(eo[1:5], (384, 512, 512, 325)):
        assert struct.unpack_from('>I', D, e)[0] == cnt
        offs = struct.unpack_from('>%dI' % cnt, D, e + 4); duel += [e + o + 12 for o in offs]
    S0 = F['TUSK/ALL/STORY.BIN']
    def sites(s):
        return [('TUSK/ALL/STORY.BIN', 0x12310 + s * 64), ('TUSK/SYOUKANN/SYOUKANN.BIN', 0xEE5C + s * 64),
                ('TUSK/PROFILE/PROFILE.BIN', (0x7D24 if s < 0x180 else 0x7D44) + s * 64), ('TUSK/DUEL_IMG.PAK', duel[s])]
    bad = collections.Counter()
    for s in range(NSLOT):
        g = S0[0x12310 + s * 64:0x12310 + s * 64 + 64]
        for fn, o in sites(s)[1:]:
            if F[fn][o:o + 64] != g: bad[fn] += 1
    return sites, bad


# ───────────────────────── 글 블록 ─────────────────────────
def story_rows():
    rows = collections.defaultdict(list)
    for ln in list(open(os.path.join(ROOT, 'work', 'tr', 'story.tsv'), encoding='utf-8'))[1:]:
        i, fn, blk, pg, at, term, dup, t = ln.rstrip('\n').split('\t')
        rows[(fn, int(blk, 16))].append((int(at, 16), int(term, 16), t))
    return rows


def pad_lines(ko, jp):
    """PROFILE 줄 고정 배치: 원문 줄 폭(글자 수)까지 전각 공백으로 채움(앞 페이지 글자 지우기)."""
    kl = ko.split('{n}'); jl = jp.split('{n}')
    w = lambda s: len(TOK.sub('X', s))
    return '{n}'.join(k + '　' * max(0, w(j) - w(k)) if i < len(jl) else k for i, (k, j) in enumerate(zip(kl + [''] * (len(jl) - len(kl)), jl + [''] * (len(kl) - len(jl)))))


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    JP = '--jp' in sys.argv
    R = float(sys.argv[sys.argv.index('--fake') + 1]) if '--fake' in sys.argv else None
    tr = load_tr()
    rows = story_rows()
    sj_rows = [ln.rstrip('\n').split('\t') for ln in list(open(os.path.join(ROOT, 'work/tr/sjis_all.tsv'), encoding='utf-8'))[1:]]
    first = {r[1]: r[3] for r in sj_rows if r[1] not in JUNK}
    locs = [ln.rstrip('\n').split('\t') for ln in open(os.path.join(ROOT, 'work/tr/sjis_locs.tsv'), encoding='utf-8')]
    # 12-01 실기: 코드 상수 바로 뒤(앞 바이트 0 아님)라 추출기가 놓친 문자열 6개 — 번역은 data/sjis_extra.tsv(내 번역)
    for ln in list(open(os.path.join(ROOT, 'data', 'sjis_extra.tsv'), encoding='utf-8'))[1:]:
        L, jp, ko = ln.rstrip(chr(10)).split(chr(9))
        for loc in L.split(): locs.append([loc, L.split()[0]])
        first[L.split()[0]] = jp; tr[jp] = ko
    jps = {t for L in rows.values() for _, _, t in L if t} | set(first.values())

    def ko_of(jp):
        if R: return norm(fake(jp, R))
        k = tr.get(jp, '')
        if k: return norm(k)
        if JP: return None
        raise KeyError(jp)
    KO = {}; empty = []
    for jp in sorted(jps):
        try: KO[jp] = ko_of(jp)
        except KeyError: empty.append(jp)
    if empty: print('번역 빈칸 %d행 (예: %s) → --jp 로 원문 유지 시험 가능' % (len(empty), empty[0][:40])); sys.exit(1)
    keep_texts = [jp for jp, k in KO.items() if k is None]
    C = Codec([k for k in KO.values() if k], keep_texts)
    tx = lambda jp: KO[jp] if KO.get(jp) else jp

    F = {}
    for p in ('TUSK/ALL/STORY.BIN', 'TUSK/SYOUKANN/SYOUKANN.BIN', 'TUSK/PROFILE/PROFILE.BIN', 'TUSK/DUEL_IMG.PAK',
              'TUSK/ALL.BIN', 'TUSK/PROFILE.BIN', 'TUSK/ALL/PROLOG.BIN', 'TUSK/ALL/MAP.BIN', 'TUSK/SL.BIN', 'TUSK/ED.BIN', 'TUSK/ALL/TEXT.BIN') + tuple('TUSK/ALL/%s.BIN' % s for s in ES.SCENE):
        F[p] = rd(p)
    ORIG = {p: bytes(b) for p, b in F.items()}
    sites, bad = font_sites(F)
    if bad: print('⚠ 글꼴 사본 다른 칸:', dict(bad))
    for ch, s in C.ko.items():
        g = glyph(ch)
        for fn, o in sites(s): F[fn][o:o + 64] = g
    problems = []

    # PROFILE 쪽 다시 짜기(12-01 실기 스샷·코드 확인): 그리기 함수(PROFILE.BIN 0x6140)가 쪽마다 버퍼 9,600 B 를 0 으로
    #   지우고 시작 → 줄 끝 채움 공백 불필요. 한 줄 15칸(행 60 B)·10줄(0x3C0×10). 설명 9·10째 줄은 장미 문장 자리라 10칸.
    #   설명 쪽(인물마다 칸 2~5)은 이어 붙여 띄어쓰기 자리에서 다시 접고 빈 칸까지 씀 → 쪽 수 표(PROFILE.BIN 0x167E4, u16 = 쪽−1) 고침.
    PW = [15] * 8 + [10] * 2
    WORDS = collections.Counter(wd for v in KO.values() if v for wd in re.findall(r'[가-힣]+', v.replace('{n}', '　')))
    def shrink(x, lim):
        """열 맞춤 공백 덩어리(2칸 이상, 줄머리 제외)를 줄여 lim 안으로 — 1칸까지만."""
        while len(x) > lim:
            runs = [m for m in re.finditer('　{2,}', x) if m.start() > 0]
            if not runs: break
            m = max(runs, key=lambda m: len(m.group())); x = x[:m.start()] + x[m.start() + 1:]
        return x
    def table_page(t, c, squeeze=False):
        ls = [x.rstrip('　') for x in tx(t).split('{n}')]
        while ls and not ls[-1]: ls.pop()
        if squeeze: ls = [x for x in ls if x]                       # 10줄 넘을 때만: 능력 사이 빈 줄 뺌
        out = []; k = 0
        while k < len(ls):
            x = ls[k]
            if x.startswith('　　') and x.strip('　'):                   # 능력 설명 덩어리 → 이어 붙여 13칸(9·10째 줄 8칸)으로 다시 접기
                seg = []
                while k < len(ls) and ls[k].startswith('　　') and ls[k].strip('　'):
                    y = ls[k].strip('　')
                    if seg:
                        m1 = re.search(r'([가-힣]+)$', seg[-1]); m2 = re.match(r'([가-힣]+)', y)
                        if m1 and m2 and (m1.group(1) + m2.group(1)) in WORDS: seg[-1] += y; k += 1; continue
                    seg.append(y); k += 1
                cur = None
                for wd in '　'.join(seg).split('　'):
                    lim = PW[min(len(out), 9)] - 2
                    if cur is None: cur = wd
                    elif len(cur) + 1 + len(wd) <= lim: cur += '　' + wd
                    else: out.append('　　' + cur); cur = wd
                    while len(cur) > PW[min(len(out), 9)] - 2:
                        n = PW[min(len(out), 9)] - 2; out.append('　　' + cur[:n]); cur = cur[n:]
                if cur: out.append('　　' + cur)
                continue
            lim = PW[min(len(out), 9)]; y = shrink(x, lim)
            if len(y) == lim + 1 and y.startswith('　') and not y.startswith('　　'): y = y[1:]   # 줄머리 1칸만 빼면 들어감
            if len(y) > lim and '（' in y and y.index('（') > 0:            # 그래도 넘치면 이름（비용） → 비용을 다음 줄로
                a = y.index('（'); out.append(y[:a].rstrip('　')); y = '　　' + y[a:]
            out.append(y); k += 1
        if len(out) > 10 and not squeeze: return table_page(t, c, True)
        for i, x in enumerate(out):
            if i >= 10 or len(x) > PW[i]: problems.append('PROFILE 인물%d 표 쪽 줄%d 폭 %d «%s»' % (c, i + 1, len(x), x))
        return '{n}'.join(out)
    _pp = {}
    def prof_pages():
        if _pp: return _pp['v']
        L = rows[('PROFILE/PROFILE.BIN', 0x2D864)]; assert len(L) == 240
        out = []; npages = []
        for c in range(40):
            E = [t for _, _, t in L[c * 6:c * 6 + 6]]
            isT = lambda t: t.startswith(('特殊能力', '名前')) or any(x.startswith('　') for x in t.split('{n}'))
            T = [t for t in E if t and isT(t)]; D = [t for t in E if t and not isT(t)]
            assert E[:len(T)] == T, ('표 쪽이 앞에 모여 있지 않음', c)
            for t in T: out.append(table_page(t, c))              # 통계·능력: 번역 배치 유지 + 폭 맞춤
            flat = ''                                              # 설명: 줄 이음매가 낱말 한복판이면(말뭉치에 붙인 낱말) 공백 없이
            for t in D:
                for y in tx(t).split('{n}'):
                    y = y.strip('　')
                    if not y: continue
                    m1 = re.search(r'([가-힣]+)$', flat); m2 = re.match(r'([가-힣]+)', y)
                    flat += y if not flat or flat[-1] in PUNCT or (m1 and m2 and (m1.group(1) + m2.group(1)) in WORDS) else '　' + y
            lines = []; cur = None
            for wd in flat.split('　'):
                lim = PW[len(lines) % 10]
                if cur is None: cur = wd
                elif len(cur) + 1 + len(wd) <= lim: cur += '　' + wd
                else: lines.append(cur); cur = wd
                while len(cur) > PW[len(lines) % 10]:              # 줄보다 긴 낱말만 쪼갬
                    n = PW[len(lines) % 10]; lines.append(cur[:n]); cur = cur[n:]
            if cur: lines.append(cur)
            pages = ['{n}'.join(lines[k:k + 10]) for k in range(0, len(lines), 10)]
            room = 6 - len(T)
            if len(pages) > room: problems.append('PROFILE 인물%d 설명 %d쪽 > 빈 칸 %d' % (c, len(pages), room)); pages = pages[:room]
            out += pages + [''] * (room - len(pages)); npages.append(len(T) + len(pages))
        _pp['v'] = (out, npages)
        return out, npages

    # 스토리 쪽 맞추기(12-01 실기 스샷 «넘침»): 대사 상자 = 이름 줄 + 본문 25칸×2줄(26째 글자는 화면 왼쪽 밖으로 튀고,
    #   남는 줄은 아래에 «가가가가가» 찌꺼기) · 화자 없는 이어지는 쪽 25칸×3줄 · 해설({face:000F}) 들여쓰기 3 포함 32칸×2줄 · 소환 28칸×3줄.
    #   번역 줄이 다 들어가면 그대로, 넘치면 그 쪽 본문을 띄어쓰기 자리에서 다시 접고, 그래도 줄이 남으면 «화자 없는 쪽»을 덧붙여 나눔.
    split_log = []
    def fit_story(k, syo):
        m = re.match(r'\{face:([0-9A-F]{4})\}([^{]*)\{n\}', k)
        if syo: kind, lim, maxl, ind = 'syo', 28, 3, ''
        elif not m: kind, lim, maxl, ind = 'none', 25, 3, ''
        elif m.group(1) == '000F': kind, lim, maxl, ind = 'nar', 32, 2, '　　　'
        else: kind, lim, maxl, ind = 'dlg', 25, 2, ''
        head = '' if kind in ('syo', 'none') else (k[:11] if kind == 'nar' else k[:m.end()])
        body = k[len(head):]; tail = '{n}' if body.endswith('{n}') else ''
        lines = [x for x in body.split('{n}') if x]
        w = lambda x: len(TOK.sub('', x))
        if all(w(x) <= lim for x in lines) and len(lines) <= maxl: return [k]
        words = [x for x in '　'.join(x[len(ind):] if ind and x.startswith(ind) else x for x in lines).split('　') if x]
        out = []; cur = None
        for wd in words:
            if cur is None: cur = wd
            elif w(cur) + 1 + w(wd) <= lim - len(ind): cur += '　' + wd
            else: out.append(cur); cur = wd
        out.append(cur); out = [ind + x for x in out]
        pages = [head + '{n}'.join(out[:maxl]) + tail]; rest = out[maxl:]
        while rest:                                                     # 이어지는 쪽: 대사는 이름 없이 3줄, 해설은 해설 머리 그대로
            n = 3 if kind == 'dlg' else maxl
            pages.append(('{face:000F}' if kind == 'nar' else '') + '{n}'.join(rest[:n]) + tail); rest = rest[n:]
        if len(pages) > 1: split_log.append(pages)
        return pages

    # 스토리 블록
    def enc_block(key, prof=False):
        out = bytearray()
        PP = prof_pages()[0] if prof else None
        for n, (at, term, t) in enumerate(rows[key]):
            k = tx(t) if t else t
            if prof:
                k = PP[n]; ws = C.story_words(k) if k else []
                out += struct.pack('>%dH' % len(ws), *ws) + struct.pack('>H', term); continue
            if t and KO.get(t):
                P = fit_story(k, 'SYOUKANN' in key[0])
                for pk in P[:-1]:
                    ws = C.story_words(pk); out += struct.pack('>%dH' % len(ws), *ws) + struct.pack('>H', 0xFFFD)
                k = P[-1]
            ws = C.story_words(k) if KO.get(t) else ES.words_of(t)
            out += struct.pack('>%dH' % len(ws), *ws) + struct.pack('>H', term)
        return bytes(out)

    A = F['TUSK/ALL.BIN']
    # TEXT.BIN: 5블록 + 블록 사이·꼬리 바이트 그대로
    TX = F['TUSK/ALL/TEXT.BIN']; offs = list(struct.unpack_from('>5I', A, 0x1D1D8)); new = bytearray(); newoffs = []
    ends = [ES.parse(TX, o, None)[1] for o in offs]
    for i, (o, e) in enumerate(zip(offs, ends)):
        newoffs.append(len(new)); new += enc_block(('ALL/TEXT.BIN', o))
        nxt = offs[i + 1] if i + 1 < 5 else len(TX); new += TX[e:nxt]
    struct.pack_into('>5I', A, 0x1D1D8, *newoffs); F['TUSK/ALL/TEXT.BIN'] = new
    # SCENE: 블록 1~2개, 파일 끝까지
    CONST = {0x11014: 0x69A0, 0x2A014: 0x7EF0, 0x1D5EC: 0x8FD4}           # 둘째 블록 시작 상수(ALL.BIN)
    for s, offs in ES.SCENE.items():
        fn = 'TUSK/ALL/%s.BIN' % s; d = F[fn]; body = bytearray(d[:offs[0]])
        for i, o in enumerate(offs):
            if i: struct.pack_into('>I', A, CONST[o], len(body)) if o in CONST else None; assert o in CONST or i == 0
            e = ES.parse(d, o, None)[1]; body += enc_block(('ALL/%s.BIN' % s, o))
            nxt = offs[i + 1] if i + 1 < len(offs) else len(d); body += d[e:nxt]
        F[fn] = body
    # PROFILE: 가운데 블록 — 원래 길이 안 (--no-profile = 원문 그대로, 12-01 하스피 «일단 프로필 빼고 빌드»)
    if '--no-profile' not in sys.argv:
        P = F['TUSK/PROFILE/PROFILE.BIN']; o = 0x2D864; e = ES.parse(P, o, None)[1]; b = enc_block(('PROFILE/PROFILE.BIN', o), prof=True)
        if len(b) > e - o: problems.append('PROFILE 블록 %d B > %d B' % (len(b), e - o))
        else: P[o:e] = b + bytes(e - o - len(b))
        M = F['TUSK/PROFILE.BIN']; npages = prof_pages()[1]
        assert list(struct.unpack_from('>40H', ORIG['TUSK/PROFILE.BIN'], 0x167E4)) == [sum(1 for _, _, t in rows[('PROFILE/PROFILE.BIN', o)][c * 6:c * 6 + 6] if t) - 1 for c in range(40)], '쪽 수 표 자리'
        struct.pack_into('>40H', M, 0x167E4, *[p - 1 for p in npages])
        print('PROFILE 블록 %d B / %d B · 쪽 수 %s' % (len(b), e - o, dict(collections.Counter(npages))))
    # SYOUKANN: 파일 끝 블록
    Y = F['TUSK/SYOUKANN/SYOUKANN.BIN']; o = 0x29E5C; F['TUSK/SYOUKANN/SYOUKANN.BIN'] = Y[:o] + enc_block(('SYOUKANN/SYOUKANN.BIN', o))
    # SJIS: 제자리 → 넘치면 «빈 칸 풀»(짧아진 문자열이 남긴 자리 + 옮긴 문자열의 원래 자리)로 옮기고 포인터 고침
    #   (12-01 하스피 «용량 넘치는거 빈 칸으로 옮겨서 처리해») 정렬 패딩은 안 씀 · 포인터 = 4 정렬 u32 == 0x06020000+오프셋(탭 표식은 +1 도)
    over = []; moved = collections.Counter()
    for f in ('SL.BIN', 'ED.BIN'):
        b = F['TUSK/' + f]; W = collections.defaultdict(list)
        for o in range(0, len(ORIG['TUSK/' + f]) - 3, 4): W[struct.unpack_from('>I', ORIG['TUSK/' + f], o)[0]].append(o)
        items = []
        for loc, fl in locs:
            if fl in JUNK or not loc.startswith(f + ':'): continue
            off = int(loc.split(':')[1], 16); jp = first[fl]
            if not KO.get(jp): continue
            orig = jp.replace('{t}', chr(9)).replace('{n}', chr(10)).encode('cp932')
            assert b[off:off + len(orig)] == orig, loc
            longjp = max(len(TOK.sub('', x)) for x in jp.split('{n}')) > 16      # 원문이 한 줄(16칸 이하) 안내·메뉴면 접지 않음(12-01 실기 «취소 버튼을 누르면⏎돌아갑니다» 잘림)
            nb = C.sjis(wrap_help(KO[jp]) if longjp else KO[jp])
            if jp.startswith('{t}') and not KO[jp].startswith('{t}'): nb = bytes([9]) + nb
            items.append((off, len(orig), nb, loc))
        # 포인터 확인된 문자열 = 옮길 수 있음 → 그 원래 자리(NUL 포함)를 합친 덩어리에 큰 것부터 다시 깖(최적 맞춤).
        # 포인터 못 찾은 문자열은 제자리(넘치면 실패). 같은 자리에 다시 놓이면 포인터 안 건드림.
        ptrs = {off: W.get(BASE_SL + off, []) + [('+1', o) for o in W.get(BASE_SL + off + 1, [])] for off, ln, nb, loc in items}
        fixed = [it for it in items if not ptrs[it[0]]]; movable = [it for it in items if ptrs[it[0]]]
        for off, ln, nb, loc in fixed:
            if len(nb) > ln: over.append((loc, len(nb), ln, '포인터 없음')); continue
            b[off:off + ln] = nb + bytes(ln - len(nb))
        spans = sorted((off, ln + 1) for off, ln, nb, loc in movable)
        free = []
        for a, l in spans:
            b[a:a + l] = bytes(l)
            if free:
                pa, pl = free[-1]; gap = a - (pa + pl)
                if 0 <= gap <= 3 and not any(ORIG['TUSK/' + f][pa + pl:a]):   # 두 문자열 사이 정렬 패딩(0, 3 B 이하)은 합침
                    free[-1] = (pa, pl + gap + l); continue
            free.append((a, l))
        # 덩어리마다 원래 순서대로 틈 없이 당겨 깖 → 안 들어가는 꼬리는 «넘김» → 다른 덩어리 끝 빈 칸에 큰 것부터
        def place(off, pick, nb):
            b[pick:pick + len(nb)] = nb; b[pick + len(nb)] = 0
            if pick != off:
                for pp in ptrs[off]:
                    if isinstance(pp, tuple): struct.pack_into('>I', b, pp[1], BASE_SL + pick + 1)
                    else: struct.pack_into('>I', b, pp, BASE_SL + pick)
                moved[f] += 1
        blocks = []; spill = []
        for a, l in free:
            inside = sorted((it for it in movable if a <= it[0] < a + l), key=lambda x: x[0])
            if all(len(nb) <= ln for off, ln, nb, loc in inside):         # 넘치는 것 없는 덩어리 = 전부 제자리(포인터 안 고침)
                for off, ln, nb, loc in inside: place(off, off, nb)
                continue
            cur = a; end = a + l; k = 0
            while k < len(inside) and cur + len(inside[k][2]) + 1 <= end:
                off, ln, nb, loc = inside[k]; place(off, cur, nb); cur += len(nb) + 1; k += 1
            spill += inside[k:]
            blocks.append([cur, end - cur])
        for off, ln, nb, loc in sorted(spill, key=lambda x: -len(x[2])):
            need = len(nb) + 1
            k = min((i for i, (a, l) in enumerate(blocks) if l >= need), key=lambda i: blocks[i][1], default=None)
            if k is None: over.append((loc, len(nb), ln, '자리 없음')); continue
            a, l = blocks[k]; place(off, a, nb); blocks[k] = [a + need, l - need]
        free = [(a, l) for a, l in blocks]
        # 검산: 모든 포인터가 가리키는 곳 = 그 번역 + NUL, 서로 겹침 없음
        used = []
        for off, ln, nb, loc in movable:
            if any(x[0] == loc for x in over): continue
            for pp in ptrs[off]:
                po = pp[1] if isinstance(pp, tuple) else pp
                a = struct.unpack_from('>I', b, po)[0] - BASE_SL - (1 if isinstance(pp, tuple) else 0)
                assert bytes(b[a:a + len(nb) + 1]) == nb + b'\0', ('SJIS 검산 실패', loc)
            used.append((a, a + len(nb) + 1, loc))
        used.sort()
        for (a1, e1, l1), (a2, e2, l2) in zip(used, used[1:]):
            assert e1 <= a2 or (a1, e1) == (a2, e2), ('SJIS 자리 겹침', l1, l2)
        print('SJIS %s: 문자열 %d(포인터 없음 %d) · 옮김 %d · 남은 빈 칸 %d B' % (f, len(items), len(fixed), moved[f], sum(l for a, l in free)))
    if over: problems.append('SJIS 못 넣음 %d곳 (예 %s)' % (len(over), over[:3]))
    # 검토용: PROFILE 쪽·나눈 대사 쪽(화면 모양 그대로)
    with open(os.path.join(ROOT, 'work', 'review', 'layout_pages.txt'), 'w', encoding='utf-8') as fo:
        if _pp:
            for n, pg in enumerate(_pp['v'][0]):
                if pg: fo.write('== PROFILE 인물%d 쪽%d\n%s\n' % (n // 6, n % 6 + 1, pg.replace('{n}', '\n')))
        for P in split_log:
            fo.write('== 대사 나눔\n' + '\n---\n'.join(p.replace('{n}', '\n') for p in P) + '\n')

    # 오프닝 스크롤 글 그림(12-01, tools/prolog.py · data/prolog_ko.txt): PROLOG.BIN +0xFD0C 글 덩어리만 갈아 끼움
    if '--no-prolog' not in sys.argv:
        import prolog, plz
        _, _, _, q = prolog.build()
        raw = bytes((q[:, 0::2] << 4 | q[:, 1::2]).ravel()); comp = plz.enc(raw)
        P0 = ORIG['TUSK/ALL/PROLOG.BIN']; NP = P0[:prolog.TEXT_OFF] + comp
        assert plz.dec(NP, 0x200)[0] == plz.dec(P0, 0x200)[0] and plz.dec(NP, prolog.TEXT_OFF)[0] == raw
        if len(NP) > len(P0): problems.append('PROLOG.BIN 커짐 %d B' % (len(NP) - len(P0)))
        F['TUSK/ALL/PROLOG.BIN'] = bytearray(NP)
        print('PROLOG 글 그림 압축 %d B (원래 %d B)' % (len(comp), len(P0) - prolog.TEXT_OFF))
    # 지도 지명 그림 글자(12-02, tools/mapnames.py · 하스피 지명.state «古代遺跡»): MAP.BIN 덩어리 17~27 같은 길이로 제자리
    if '--no-mapnames' not in sys.argv:
        import mapnames
        mb, mcs, _, mres = mapnames.build()
        assert mb == ORIG['TUSK/ALL/MAP.BIN']
        F['TUSK/ALL/MAP.BIN'] = bytearray(mapnames.pack(mb, mcs, mres))
        print('지도 지명 그림 %d장' % len(mres))
    # 짧아진 파일은 0 으로 원래 크기까지(디렉터리 레코드·적재 주소 그대로)
    for p in F:
        if len(F[p]) < len(ORIG[p]): F[p] = bytes(F[p]) + bytes(len(ORIG[p]) - len(F[p]))
    # 크기 보고
    import iso
    Dk = iso.Disc(1); fs = sorted(Dk.files, key=lambda x: x[1])
    cap = {p.lstrip('/'): (fs[k + 1][1] - l) * 2048 for k, (p, l, s) in enumerate(fs[:-1])}
    print('\n파일                          원래      새것     섹터 자리  상태')
    for p in F:
        if F[p] == ORIG[p]: continue
        n, o = len(F[p]), len(ORIG[p]); st = '같은 크기' if n == o else ('섹터 안' if n <= cap[p] else '⛔섹터 넘침 %+d' % (n - cap[p]))
        if n > cap[p]: problems.append('%s 섹터 넘침 %d B' % (p, n - cap[p]))
        print('%-28s %8X %8X %8X  %s' % (p, o, n, cap[p], st))
    if over:
        print('\nSJIS 넘침 %d곳:' % len(over))
        for x in over[:15]: print('  ', x)
    print('\n문제 %d: %s' % (len(problems), problems))
    if '--dump' in sys.argv:                                      # 디스크 안 쓰고 바뀐 파일만 내보내기(검산용)
        d0 = os.path.join(ROOT, 'work', 'build', 'tusk_files')
        for p in F:
            if F[p] != ORIG[p]:
                q = os.path.join(d0, p); os.makedirs(os.path.dirname(q), exist_ok=True); open(q, 'wb').write(F[p])
        print('→', d0)
    if '--write' in sys.argv:
        if problems: sys.exit('문제가 있어 쓰지 않음')
        write(F, ORIG, Dk)


def write(F, ORIG, Dk):
    """work/build/tusk_track1.bin — 바뀐 파일 섹터만 제자리(크기 같음), ECC 다시 · 되읽기·바뀐 섹터 밖 변경 0 검산"""
    import iso, cdrom_ecc
    out = os.path.join(ROOT, 'work', 'build', 'tusk_track1.bin'); os.makedirs(os.path.dirname(out), exist_ok=True)
    shutil.copyfile(iso.ROMS[1], out); dirty = set()
    with open(out, 'r+b') as f:
        for p, data in F.items():
            if data == ORIG[p]: continue
            lba, size = next((l, s) for q, l, s in Dk.files if q.lstrip('/') == p)
            assert len(data) == size, ('크기 다름', p)
            for k in range(0, size, 2048):
                chunk = data[k:k + 2048]
                if chunk == ORIG[p][k:k + 2048]: continue
                f.seek((lba + k // 2048) * 2352); sec = bytearray(f.read(2352)); assert sec[15] == 1
                sec[16:16 + len(chunk)] = chunk
                f.seek((lba + k // 2048) * 2352); f.write(cdrom_ecc.recalc_sector(bytes(sec))); dirty.add(lba + k // 2048)
    a = open(iso.ROMS[1], 'rb'); b = open(out, 'rb'); n = os.path.getsize(out) // 2352
    bad = [s for s in range(n) if a.read(2352) != b.read(2352) and s not in dirty]
    assert not bad and os.path.getsize(out) == os.path.getsize(iso.ROMS[1]), bad[:5]
    D2 = iso.Disc.__new__(iso.Disc); D2.n = 1; D2.f = open(out, 'rb'); D2.files = Dk.files
    for p, data in F.items():
        lba, size = next((l, s) for q, l, s in Dk.files if q.lstrip('/') == p)
        assert D2.sec(lba, (size + 2047) // 2048)[:size] == bytes(data), ('되읽기 다름', p)
    print('검산 통과 · 바뀐 섹터 %d' % len(dirty))
    h = hashlib.md5(open(out, 'rb').read()).hexdigest(); print(out, h)
    if '--install' in sys.argv:
        dst = os.path.join('F:' + os.sep, 'hospi', 'roms', 'ss roms', 'Shadows of the Tusk (Japan)', 'Shadows of the Tusk (Japan) (Track 1).bin')
        assert os.path.exists(dst), dst
        shutil.copyfile(out, dst); assert hashlib.md5(open(dst, 'rb').read()).hexdigest() == h
        print('F: 설치(원래 폴더 트랙 1 덮어씀)', dst)


if __name__ == '__main__':
    main()
