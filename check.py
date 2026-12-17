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

3. **따옴표 짝** — 데이터 줄의 작은따옴표가 홀수인 곳.
   항목을 지우면서 앞 줄 끝 쉼표를 안 지우면 `'...',']},` 가 되는데,
   **다른 세 검사가 전부 통과하고 build-offline.py 도 멀쩡히 돈다.**
   브라우저만 백지가 된다. 2026-12-10 에 실제로 당해서 넣었다.

4. **괄호 짝** — 데이터 배열이 닫힐 때 중괄호가 0 으로 안 돌아오는 곳.
   항목을 줄여 쓸 때 마지막 줄의 `'},` 를 `',` 로 적으면 객체가 안 닫힌다.
   **다른 검사가 전부 통과한다.** 2026-12-11 에 실제로 당해서 넣었다.

5. **중복 키** — 한 객체 안에 `ds:` 같은 키가 두 번 들어간 곳.
   JS 는 **뒤엣것이 앞엣것을 조용히 덮는다** — 에러도 안 나고 화면에도 안 뜨니
   적어 둔 내용이 통째로 사라진 줄 아무도 모른다.
   항목에 내용을 덧붙일 때 키를 새로 쓰면 생긴다.

다섯 다 통과하면 exit 0, 하나라도 걸리면 exit 1.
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
        # (1) 문자열 항목  '...'  뒤에 쉼표가 빠진 경우
        if (cur.lstrip().startswith("'") and cur.endswith("'")
                and not cur.endswith("',") and nxt.startswith("'")):
            bad.append((n, cur[-70:], nxt[:70]))
            continue
        # (2) 객체 항목  {...}  뒤에 쉼표가 빠진 경우
        #     }  바로 다음 줄이  {key:  로 시작하면 쉼표가 빠진 것이다.
        #     2026-12-17 대성당 항목을 끼우다 또 냈다. 세 번째다.
        if cur.endswith('}') and not cur.endswith('},') and re.match(r"\{[A-Za-z_]+:", nxt):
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


def check_dupkeys(text):
    """한 객체 리터럴 안에 같은 키가 두 번 — 뒤엣것이 앞엣것을 조용히 덮는다."""
    i, n = 0, len(text)
    seen, starts, bad = [], [], []
    while i < n:
        c = text[i]
        if c == "'":                      # 문자열은 통째로 건너뛴다
            j = i + 1
            while j < n:
                if text[j] == BS:
                    j += 2
                    continue
                if text[j] == "'" or text[j] == chr(10):
                    break
                j += 1
            i = j + 1
            continue
        if c == '{':
            seen.append({})
            starts.append(i)
            i += 1
            continue
        if c == '}':
            if seen:
                seen.pop()
                starts.pop()
            i += 1
            continue
        m = re.match(r'([A-Za-z_]\w*)\s*:', text[i:i + 16])
        if m and seen and (i == 0 or text[i - 1] in '{, ' + chr(10)):
            k = m.group(1)
            if k in seen[-1]:
                bad.append((text.count(chr(10), 0, i) + 1, k,
                            text[starts[-1]:starts[-1] + 70]))
            seen[-1][k] = 1
            i += m.end()
            continue
        i += 1
    return bad


def check_quotes(text):
    """데이터 줄에서 작은따옴표 개수가 홀수인 곳 — 문자열이 안 닫힌 것이다.

    항목을 지울 때 앞 줄의 끝 쉼표를 안 지우면 이렇게 된다.

        '항공권/숙소 예약 확인서']},        <- 맞다 (따옴표 2개)
        '항공권/숙소 예약 확인서',']},      <- 깨졌다 (따옴표 3개)

    뒤엣것은 `']},` 가 새 문자열을 열어 **JS 전체가 SyntaxError 로 죽는다.**
    그런데 쉼표 검사도, 마크업 검사도, 중복 키 검사도 전부 통과하고
    build-offline.py 도 멀쩡히 돈다. 2026-12-10 에 실제로 당했다.
    """
    bad = []
    for n, line in enumerate(text.split(chr(10)), start=1):
        st = line.strip()
        if not (st.startswith("'") or st.startswith('{')):
            continue
        # 줄을 훑으며 따옴표 안/밖을 추적한다. 큰따옴표 안의 아포스트로피
        # (예: "Pork's", "St. Stephen's")를 세지 않으려면 이게 필요하다.
        q, i = None, 0
        while i < len(line):
            c = line[i]
            if c == BS:
                i += 2
                continue
            if q is None:
                if c == "'" or c == '"':
                    q = c
            elif c == q:
                q = None
            i += 1
        if q is not None:
            bad.append((n, '%s 로 연 문자열이 줄 끝에서 안 닫혔다' % q, st[:90]))
    return bad


def check_braces(text):
    """데이터 배열이 닫힐 때 중괄호가 0 으로 안 돌아오는 곳 — 항목이 안 닫힌 것이다.

    항목을 줄여 쓸 때 마지막 줄의 `'},` 를 `',` 로 적으면 이렇게 된다.
    객체가 안 닫혀 **JS 전체가 SyntaxError 로 죽는데**, 쉼표·마크업·중복키·따옴표
    검사가 전부 통과한다. 2026-12-11 에 실제로 당했다.
    """
    bad = []
    for m in re.finditer(r'const ([A-Z_]+)\s*=\s*\[', text):
        name = m.group(1)
        i = m.end() - 1          # '[' 위치
        depth_sq = 0             # 대괄호
        depth_br = 0             # 중괄호
        q = None
        n = len(text)
        while i < n:
            c = text[i]
            if q:
                if c == BS:
                    i += 2
                    continue
                if c == q:
                    q = None
                i += 1
                continue
            if c in '\'"':
                q = c
                i += 1
                continue
            if c == '[':
                depth_sq += 1
            elif c == ']':
                depth_sq -= 1
                if depth_sq == 0:
                    if depth_br != 0:
                        bad.append((text.count(chr(10), 0, i) + 1, name, depth_br))
                    break
            elif c == '{':
                depth_br += 1
            elif c == '}':
                depth_br -= 1
            i += 1
    return bad


# em() 을 안 거치는 필드들 — esc() 로만 지나가서 ** 가 화면에 그대로 찍힌다.
# nm·en 은 2026-12-17 에, seat 는 같은 날 또 당했다. 세 번째를 막으려고 박아 둔다.
PLAIN_FIELDS = ('nm', 'en', 'seat', 'rt', 'pnr', 'tno', 'ct', 'city', 'mt', 'tag', 'pr')


def check_plain_markup(text):
    """평문으로 출력되는 필드에 ** 가 들어간 곳 — 별표가 그대로 화면에 찍힌다."""
    bad = []
    pat = re.compile(r"\b(%s):'((?:[^'\\]|\\.)*)'" % '|'.join(PLAIN_FIELDS))
    for m in pat.finditer(text):
        if '**' in m.group(2):
            n = text.count(chr(10), 0, m.start()) + 1
            bad.append((n, m.group(1), m.group(2)[:70]))
    return bad


commas = check_commas(src)
markup = check_markup(src)
dupes = check_dupkeys(src)
quotes = check_quotes(src)
braces = check_braces(src)
plain  = check_plain_markup(src)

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

if dupes:
    print('🟠 중복 키 %d 건 — 뒤엣것이 앞엣것을 덮어 내용이 사라진다' % len(dupes))
    for n, k, ctx in dupes:
        print('  line %d : %s 가 두 번' % (n, k))
        print('    %s...' % ctx.replace(chr(10), ' '))
    print()
else:
    print('✅ 중복 키 없음')

if quotes:
    print('🔴 따옴표 짝 안 맞음 %d 건 — 이대로면 앱이 백지가 된다' % len(quotes))
    for n, why, st in quotes:
        print('  line %d : %s' % (n, why))
        print('    %s' % st)
    print()
else:
    print('✅ 따옴표 짝 정상')

if braces:
    print('🔴 괄호 짝 안 맞음 %d 건 — 이대로면 앱이 백지가 된다' % len(braces))
    for n, name, d in braces:
        print('  %s 배열이 line %d 에서 닫히는데 중괄호가 %+d 남았다' % (name, n, d))
        print('    항목 끝의 }) 나 }, 를 빠뜨린 곳을 찾을 것')
    print()
else:
    print('✅ 괄호 짝 정상')

if plain:
    print('🟡 평문 필드에 ** %d 건 — 별표가 화면에 그대로 찍힌다' % len(plain))
    for n, key, val in plain:
        print('  line %d : %s 에 ** 가 있다' % (n, key))
        print('    %s' % val)
    print()
else:
    print('✅ 평문 필드 정상')

sys.exit(1 if (commas or markup or dupes or quotes or braces or plain) else 0)
