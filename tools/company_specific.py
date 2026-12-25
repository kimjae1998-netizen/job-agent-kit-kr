# -*- coding: utf-8 -*-
"""회사명만 바꿔도 되는 문장 찾기. factcheck.py 가 불러 씀. 혼자 실행해도 됨.

  python company_specific.py <motives 폴더 또는 m_*.txt> ...

방법 (토큰 0, AI 호출 없음):
  - '왜 이 회사인지' 문단 = 회사 이름·귀사·약칭이 나오는 문단.
  - 그 문단에서 회사 이름·귀사가 들어간 문장마다 '이 회사만의 말'이 있는지 본다:
      ① 이 공고 본문(posting.txt)에 있고, 같은 날 다른 공고 본문에는 거의 없는 말 (예: MO팀, 온보딩, 헤이홈)
      ② 회사 이야기의 숫자 (연매출 1조원, 업계 1위, 30년 등)
  - 하나도 없으면 '주의: 다른 회사 이름을 넣어도 말이 되는 문장'.
  - 마무리 문장('~귀사에 입사 지원드립니다')은 앞 문장에서 이유를 말했으면 넘어감.
"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import kit  # 한글·기호 출력이 터미널에서 멈추지 않게
import io, os, re, sys, glob

STOP = set('''귀사 회사 기업 지원 입사 직무 업무 경험 고객 영업 관리 담당 사업 성장 역량 제가 저는 저의 함께 통해 위해 대한 있는
있습니다 하는 하고 하여 되는 이런 그런 이번 가장 더욱 많은 모든 그대로 바로 이곳 곳입니다 분야 업계 시장 국내 서비스 제품 기술
솔루션 팀입니다 회사입니다 기업입니다 곳이기에 직무이기에 생각합니다 하였습니다 되겠습니다 싶습니다 맡겠습니다'''.split())
PARTICLE = re.compile(r'(입니다|이라는|이라고|에서는|에서|으로|로서|로써|에게|까지|부터|처럼|이며|이고|라는|하는|하고|한|은|는|이|가|을|를|의|에|와|과|도|만|로)$')
GENERIC = re.compile(r'비전|성장\s*가능성|선도|혁신|글로벌|최고의|발전|가치를|인재|기업\s*문화|도약|함께\s*성장|미래를|꿈|열정|신뢰받는|일류')
COMPANY_NUM = re.compile(r'\d[\d,.]*\s*(조|억|년|위|%|개국|개사|만\s*명|명|곳|호점|개\s*지점)|업계\s*(1위|선두)|국내\s*(1위|최초|최대)')
CLOSING = re.compile(r'지원드립니다|지원합니다|지원하게 되었습니다')
NORM = lambda s: re.sub(r'\s+', '', s or '')


def aliases(key):
    """폴더 이름(234_KG이니시스)에서 회사 이름과 흔한 약칭."""
    co = key.split('_', 1)[-1]
    al = {co, '귀사'}
    for a, b in [('씨제이', 'CJ'), ('엘지', 'LG'), ('에스케이', 'SK'), ('케이티', 'KT'), ('케이지', 'KG')]:
        if co.startswith(a):
            al |= {b + co[len(a):], co[len(a):]}
    if len(co) > 4 and re.search(r'(코퍼레이션|테크놀로지|시스템즈?|정보통신|코리아)$', co):
        al.add(re.sub(r'(코퍼레이션|테크놀로지|시스템즈?|정보통신|코리아)$', '', co))
    return {a for a in al if len(a) >= 2}


def tokens(sent):
    out = []
    for t in re.findall(r'[가-힣A-Za-z0-9]+', sent):
        t = PARTICLE.sub('', t)
        if len(t) >= 2 and t not in STOP and not t.isdigit():
            out.append(t)
    return out


def split_sents(par):
    return [s.strip() for s in re.split(r'(?<=[.!?다])\s+(?=\S)', par) if s.strip()]


def check(motive_path):
    """[(줄번호, 문장, 이유)] 를 돌려준다. posting.txt 가 없으면 회사 숫자·약칭만 본다."""
    d = os.path.dirname(os.path.abspath(motive_path))
    key = os.path.basename(d)
    post_p = os.path.join(d, 'posting.txt')
    post = NORM(io.open(post_p, encoding='utf-8', errors='replace').read()) if os.path.exists(post_p) else ''
    others = []
    for p in glob.glob(os.path.join(os.path.dirname(d), '*', 'posting.txt')):
        if os.path.dirname(p) != d:
            others.append(NORM(io.open(p, encoding='utf-8', errors='replace').read()))
    lim = max(1, int(len(others) * 0.15))  # 다른 공고 15% 이하에만 나오는 말 = 이 회사만의 말
    names = aliases(key)

    def specific(sent):
        hits = []
        if COMPANY_NUM.search(sent):
            hits.append(COMPANY_NUM.search(sent).group(0))
        for t in tokens(sent):
            if any(t in a or a in t for a in names):
                continue
            if post and t in post and sum(t in o for o in others) <= lim:
                hits.append(t)
        return hits

    text = io.open(motive_path, encoding='utf-8').read()
    lines = text.split('\n')
    out, why_found = [], False
    for i, ln in enumerate(lines, 1):
        if not any(a in ln for a in names) or ln.startswith('['):
            continue
        why_found = True
        prev_ok = False
        for s in split_sents(ln):
            hits = specific(s)
            if hits:
                prev_ok = True
                continue
            if not any(a in s for a in names):
                continue  # 회사 이름이 없는 문장(내 경험·포부)은 검사 안 함
            if CLOSING.search(s) and prev_ok:
                continue
            reason = '다른 회사 이름을 넣어도 말이 되는 문장 → 이 회사·이 공고만의 말(팀·제품·고객·숫자)을 넣기'
            if GENERIC.search(s):
                reason += f' / 흔한 말: "{GENERIC.search(s).group(0)}"'
            out.append((i, s[:90], reason))
    if not why_found:
        out.append((0, '', '왜 이 회사인지 문단이 없음 (회사 이름이나 "귀사"가 나오는 문단이 없음)'))
    return out


if __name__ == '__main__':
    fs = []
    for a in sys.argv[1:]:
        fs += sorted(glob.glob(os.path.join(a, '*', 'm_*.txt'))) if os.path.isdir(a) else [a]
    bad = 0
    for f in fs:
        r = check(f)
        bad += bool(r)
        print(f'[{"주의" if r else "통과"}] {os.path.relpath(f)}')
        for i, s, why in r:
            print(f'   △ {i}줄 {why}\n       └ {s}')
    print(f'\n회사 고유 내용 부족: {bad} / {len(fs)}')
