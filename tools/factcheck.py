# -*- coding: utf-8 -*-
"""사실검사 — 지원동기·자소서 텍스트를 PDF 만들기 전에 검사.

사용법:
  python factcheck.py <파일 또는 폴더> ...      폴더면 그 안의 */m_*.txt (지원동기) 를 모두 검사
  python factcheck.py --strict <...>            '오류'가 하나라도 있으면 종료코드 1 (build.py 가 씀)

검사 항목:
  1) 내정보/사실검사_규칙.txt 의 금지·주의 표현 (틀리기 쉬운 날짜·숫자·표기, 이력서에 없는 사실 등)
  3) 회사명만 바꿔도 되는 문장 (company_specific.py, '주의'만 — PDF는 막지 않음)
  2) 숫자 검사: 지원동기에 나온 금액(억·만원)·건수·% 가 내정보/기본이력서.txt 나 추가사실.txt 에 없으면 '확인 필요'
"""
import io, os, re, sys, glob

TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)
import kit
RULES = kit.me('사실검사_규칙.txt')
BASE = kit.me('기본이력서.txt')
EXTRA = kit.me('추가사실.txt')


def norm(s):
    return re.sub(r'[\s,]', '', s or '')


def load_rules():
    out = []
    for ln in io.open(RULES, encoding='utf-8-sig'):
        ln = ln.rstrip('\n')
        if not ln.strip() or ln.lstrip().startswith('#'):
            continue
        p = re.split(r'\t|\s{2,}', ln, maxsplit=2)
        if len(p) < 3:
            continue
        try:
            out.append((p[0].strip(), re.compile(p[1]), p[2].strip()))
        except re.error as e:
            print(f'[규칙 파일 오류] {p[1]} : {e}')
    return out


def known_text():
    s = io.open(BASE, encoding='utf-8').read() if os.path.exists(BASE) else ''
    if os.path.exists(EXTRA):
        s += '\n' + '\n'.join(l.split('  ')[0] for l in io.open(EXTRA, encoding='utf-8') if not l.startswith('#'))
    return norm(s)


NUM = re.compile(r'(?:\d[\d,]*억\s*)?\d[\d,.]*\s*(?:억|만\s*원|만원|만|건|%)(?:\s*\d[\d,]*\s*만\s*원?)?')
# 이력서와 상관없는 숫자(공고·회사 이야기)로 흔히 나오는 것은 앞뒤 말로 걸러냄
COMPANY_CTX = re.compile(r'(귀사|회사|공고|시장|매출|수출|직원|임직원|고객사가|누적|연간 거래|매출액?이|점유율|성장률|가맹점|거래액|회원)')


def check_text(text, rules, known):
    errs, warns = [], []
    lines = text.split('\n')
    for i, ln in enumerate(lines, 1):
        for lvl, rx, why in rules:
            for m in rx.finditer(ln):
                item = (i, m.group(0), why, ln.strip()[:80])
                (errs if lvl == '오류' else warns).append(item)
        for m in NUM.finditer(ln):
            tok = m.group(0).strip()
            n = norm(tok).replace('만원', '만').rstrip('원')
            if not re.search(r'\d', n) or re.fullmatch(r'[01]건', n):
                continue
            k = known.replace('만원', '만')
            if n in k or n.rstrip('만') + '만' in k:
                continue
            ctx = ln[max(0, m.start() - 20):m.start()]
            if COMPANY_CTX.search(ctx):
                continue
            warns.append((i, tok, '이력서·추가사실.txt에 없는 숫자 → 맞는 숫자인지 확인 (맞으면 추가사실.txt에 추가)', ln.strip()[:80]))
    return errs, warns


def targets(args):
    out = []
    for a in args:
        if os.path.isdir(a):
            out += sorted(glob.glob(os.path.join(a, '*', 'm_*.txt')))
        else:
            out += glob.glob(a) or [a]
    return out


def main(argv):
    strict = '--strict' in argv
    args = [a for a in argv if a != '--strict']
    if not args:
        print(__doc__); return 0
    rules, known = load_rules(), known_text()
    total_e = total_w = 0
    for fn in targets(args):
        text = io.open(fn, encoding='utf-8').read()
        e, w = check_text(text, rules, known)
        try:
            import company_specific
            w += [(i, '회사 고유 내용', why, ln) for i, ln, why in company_specific.check(fn)]
        except Exception as ex:
            print(f'[회사 고유 검사 건너뜀] {ex}')
        total_e += len(e); total_w += len(w)
        name = os.path.relpath(fn)
        if not e and not w:
            print(f'[통과] {name}')
            continue
        print(f'[{"오류" if e else "주의"}] {name}  (오류 {len(e)} / 주의 {len(w)})')
        for i, tok, why, ln in e:
            print(f'   ✗ {i}줄 "{tok}" — {why}\n       └ {ln}')
        for i, tok, why, ln in w:
            print(f'   △ {i}줄 "{tok}" — {why}' + ('\n       └ ' + ln if tok == '회사 고유 내용' else ''))
    print(f'\n합계: 오류 {total_e} / 주의 {total_w}')
    return 1 if (strict and total_e) else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
