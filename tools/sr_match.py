# -*- coding: utf-8 -*-
"""잡코리아·인크루트·원티드에서 통과한 공고가 사람인에도 있는지 자동으로 찾는다.

  python sr_match.py "회사명" "공고 제목"             한 건
  python sr_match.py --file 목록.tsv                  여러 건 (한 줄: 회사<TAB>제목[<TAB>원래링크])
결과: 같은 회사의 사람인 공고를 제목이 비슷한 순으로 보여 줌.
  [같음] 제목 유사도 0.6 이상 → 사람인 링크를 쓰면 됨
  [후보] 같은 회사 다른 공고 → 제목만 보고 판단 (애매하면 Claude가 확인)
  [없음] 사람인에 그 회사 공고 없음 → 원래 링크 사용
"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import kit  # 한글·기호 출력이 터미널에서 멈추지 않게
import io, os, re, sys, time, html, urllib.request, urllib.parse
from difflib import SequenceMatcher

UA = {'User-Agent': 'Mozilla/5.0 (personal job search script)'}


def get(url):
    for a in range(3):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20).read().decode('utf-8', 'replace')
        except Exception:
            time.sleep(2 * (a + 1))
    return ''


def txt(h):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', h or ''))).strip()


def norm_co(n):
    return re.sub(r'\(주\)|㈜|주식회사|\(유\)|유한회사|[\s()\[\]]', '', n or '').lower()


def norm_title(t):
    t = re.sub(r'\[[^\]]*\]|\([^)]*\)|D-\d+|채용|모집|경력|신입|정규직|담당자?|\s', '', t or '')
    return t.lower()


def search(company):
    s = get('https://www.saramin.co.kr/zf_user/search/recruit?' + urllib.parse.urlencode(
        {'searchword': company, 'recruitPageCount': '40'}))
    out = []
    for chunk in s.split('class="item_recruit"')[1:]:
        m = re.match(r'\s*value="(\d+)"', chunk)
        t = re.search(r'class="job_tit"[\s\S]*?<a[^>]*\btitle="([^"]*)"', chunk)
        c = re.search(r'class="corp_name"[^>]*>([\s\S]*?)</strong>', chunk)
        if m:
            out.append({'id': m.group(1), 'title': html.unescape(t.group(1)) if t else '', 'company': txt(c.group(1)) if c else ''})
    return out


def match(company, title):
    cands = [c for c in search(company) if norm_co(c['company']) == norm_co(company)
             or (len(norm_co(company)) >= 3 and norm_co(company) in norm_co(c['company']))]
    for c in cands:
        c['sim'] = SequenceMatcher(None, norm_title(title), norm_title(c['title'])).ratio()
    return sorted(cands, key=lambda c: -c['sim'])


def report(company, title, orig=''):
    res = match(company, title)
    print(f'■ {company} | {title}' + (f' | 원래: {orig}' if orig else ''))
    if not res:
        print('   [없음] 사람인에 이 회사 공고 없음 → 원래 링크 사용')
    for c in res[:4]:
        tag = '같음' if c['sim'] >= 0.6 else '후보'
        print(f"   [{tag}] {c['sim']:.2f}  {c['title']}  https://www.saramin.co.kr/zf_user/jobs/view?rec_idx={c['id']}")
    time.sleep(1)


def main(a):
    if not a or a[0] in ('-h', '--help'):
        print(__doc__); return
    if a[0] == '--file':
        for ln in io.open(a[1], encoding='utf-8-sig'):
            p = ln.rstrip('\n').split('\t')
            if len(p) >= 2 and p[0].strip():
                report(p[0].strip(), p[1].strip(), p[2].strip() if len(p) > 2 else '')
    else:
        report(a[0], a[1] if len(a) > 1 else '')


if __name__ == '__main__':
    main(sys.argv[1:])
