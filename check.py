# -*- coding: utf-8 -*-
"""index.html 무결성 검사 — index.html 을 고친 뒤 build-offline.py 전에 돌릴 것.

    python check.py

검사 둘:

1. **쉼표 누락** — 배열 안 문자열 항목의 끝 쉼표가 빠진 곳.
   항목을 통째로 갈아끼울 때 자주 생긴다. 생기면 JS 전체가 SyntaxError 로 죽어
   화면이 백지가 되는데, **offline.html 은 멀쩡히 생성되고 마크업 검사도 통과한다.**
   브라우저로 열어보기 전까지 아무도 모른다 — 그래서 이 검사가 먼저다.

2. **마크업 불균형** — `**강조**` 안에 `**` 가 또 들어간 곳.
   em() 의 정규식이 `/\\*\\*([^*]+)\\*\\*/g` 라, 중첩되면 **엉뚱한 구간이 굵게 나온다.**
   별표가 화면에 남지는 않아서 눈으로는 절대 못 잡는다.

둘 다 통과하면 exit 0, 하나라도 걸리면 exit 1.
"""
import io
import re
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

PATH = sys.argv[1] if len(sys.argv) > 1 else 'index.html'
src = open(PATH, encoding='utf-8').read()
BS = chr(92)


def check_commas(text):
    """배열 안에서 문자열 뒤 쉼표가 빠진 줄을 찾는다."""
    lines = text.split('\n')
    bad = []
    for n, line in enumerate(lines[:-1], start=1):
        cur = line.rstrip()
        nxt = lines[n].lstrip()
        if not (cur.lstrip().startswith("'") and cur.endswith("'") and not cur.endswith("',")):
            continue
        if nxt.startswith("'"):
            bad.append((n, cur[-70:], nxt[:70]))
    return bad


def js_strings(text):
    """작은따옴표 JS 문자열을 역슬래시 이스케이프를 지키며 훑는다."""
    out = []
    i, n = 0, len(text)
    while i < n:
        if text[i] != "'":
            i += 1
            continue
        j = i + 1
        buf = []
        while j < n:
            c = text[j]
            if c == BS and j + 1 < n:
                buf.append(text[j + 1])
                j += 2
                continue
            if c == "'":
                break
            if c == '\n':          # 줄을 넘는 건 문자열이 아니다
                j = -1
                break
            buf.append(c)
            j += 1
        if j == -1:
            i += 1
            continue
        out.append((i, ''.join(buf)))
        i = j + 1
    return out


def check_markup(text):
    """em() 과 같은 규칙으로 치환해 보고 별표가 남으면 불균형이다."""
    pat = re.compile(r'[*][*]([^*]+)[*][*]')
    bad = []
    for pos, val in js_strings(text):
        if '**' not in val:
            continue
        if '*' in pat.sub('<b>#</b>', val):
            bad.append((text.count('\n', 0, pos) + 1, val[:120]))
    return bad


commas = check_commas(src)
markup = check_markup(src)

print('검사 대상:', PATH)
print()

if commas:
    print('🔴 쉼표 누락 %d 건 — 이대로면 앱이 백지가 된다' % len(commas))
    for n, cur, nxt in commas:
        print('  line %d' % n)
        print('    %s' % cur)
        print('    %s' % nxt)
    print()
else:
    print('✅ 쉼표 누락 없음')

if markup:
    print('🟡 마크업 불균형 %d 건 — 엉뚱한 구간이 굵게 나온다' % len(markup))
    for n, val in markup:
        print('  line %d : %s' % (n, val))
    print()
else:
    print('✅ 마크업 균형 정상')

sys.exit(1 if (commas or markup) else 0)
