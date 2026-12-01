# -*- coding: utf-8 -*-
r"""Tusk ALL.BIN 0x060216D0 LZ 해제·압축 (2026-12-01, 프롤로그 글 그림 PROLOG.BIN+0xFD0C 로 확정)
  머리: u32 N(바이트 자료 개수 = 소비할 바이트 수) · u32 D(바이트 자료 위치, 머리+8 기준) · +8 부터 플래그 u32 BE(MSB 먼저, 32비트마다 다음 워드)
  플래그 0 = 글자 1바이트 · 1 = 참조 2바이트 b1 b2: 거리 = (b1<<8|b2)>>5 (1~2047, 출력 기준 뒤로) · 길이 = (b2&31)+3 (3~34)
  python tools/plz.py  → 자체 시험(PROLOG 두 덩어리 왕복)"""
import struct


def dec(d, o=0):
    n, doff = struct.unpack_from('>II', d, o)
    fp = o + 8; bp = o + 8 + doff; out = bytearray(); bits = 0; nb = 0
    while n > 0:
        if nb == 0:
            bits = struct.unpack_from('>I', d, fp)[0]; fp += 4; nb = 32
        f = bits >> 31; bits = (bits << 1) & 0xFFFFFFFF; nb -= 1
        if not f:
            out.append(d[bp]); bp += 1; n -= 1
        else:
            b1, b2 = d[bp], d[bp + 1]; bp += 2; n -= 2
            dist = ((b1 << 8) | b2) >> 5; ln = (b2 & 31) + 3
            s = len(out) - dist
            for k in range(ln): out.append(out[s + k])
    return bytes(out), bp - o


def enc(data):
    """욕심 + 해시 사슬 LZ(거리 ≤2047, 길이 3~34). 출력 = 머리 + 플래그 + 바이트."""
    flags = []; by = bytearray(); i = 0; n = len(data)
    head = {}; prev = [-1] * n
    def ins(p):
        if p + 3 <= n:
            k = data[p:p + 3]; prev[p] = head.get(k, -1); head[k] = p
    while i < n:
        best = 0; bd = 0
        if i + 3 <= n:
            p = head.get(data[i:i + 3], -1); tries = 0
            while p >= 0 and i - p <= 2047 and tries < 256:
                l = 0
                while l < 34 and i + l < n and data[p + l] == data[i + l]: l += 1
                if l > best: best, bd = l, i - p
                if best == 34: break
                p = prev[p]; tries += 1
        if best >= 3:
            flags.append(1); v = (bd << 5) | (best - 3); by += bytes([v >> 8, v & 255])
            for k in range(best): ins(i + k)
            i += best
        else:
            flags.append(0); by.append(data[i]); ins(i); i += 1
    while len(flags) % 32: flags.append(0)
    fw = bytearray()
    for k in range(0, len(flags), 32):
        w = 0
        for b in flags[k:k + 32]: w = (w << 1) | b
        fw += struct.pack('>I', w)
    return struct.pack('>II', len(by), len(fw)) + bytes(fw) + bytes(by)


if __name__ == '__main__':
    import os
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    P = open(os.path.join(ROOT, 'work/disc1/TUSK/ALL/PROLOG.BIN'), 'rb').read()
    for o, size in ((0x200, 320 * 240), (0xFD0C, 0x17700)):
        out, used = dec(P, o)
        print('PROLOG+0x%X → %d B (기대 %d) · 압축 %d B' % (o, len(out), size, used))
        e = enc(out); assert dec(e)[0] == out
        print('  다시 압축 %d B · 왕복 OK' % len(e))
