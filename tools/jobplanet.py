# -*- coding: utf-8 -*-
"""잡플래닛 확인 기록 — 한 번 확인한 회사는 다시 찾지 않는다 (잡플래닛.tsv).

  python jobplanet.py check 회사1 회사2 ...        기록 있으면 출력, 없으면 '확인 필요'
  python jobplanet.py set 회사 결과 [URL] [메모]    결과 예: "3.2(리뷰 45)" / "없음" / "확인불가"
  python jobplanet.py seed                          예전 날짜 폴더(jp.py·v1.py, 최종추천)에서 채우기
  python jobplanet.py list                          전체 보기
규칙: '없음'이면 스크리닝 제외. 리뷰 수가 설정의 잡플래닛_최소_리뷰(기본 5) 미만이면 제외. 결과에 리뷰 수를 꼭 적는다 예: "2.3(리뷰 51)".
'확인불가'(이름 같은 회사 섞임)는 리뷰 5개 이상을 확인 못 했으므로 제외. 기록이 90일 넘으면 다시 확인.
리뷰 수는 Chrome에서 /companies/<id>/reviews 페이지 제목의 '기업리뷰 N건'으로 확인.
"""
import io, os, re, sys, glob, datetime
TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)
import kit
ROOT = kit.WORK
DB = kit.data('잡플래닛.tsv')
HEAD = ['회사', '결과', 'URL', '확인일', '메모']
TODAY = datetime.date.today()


def norm(n):
    n = re.sub(r'\(주\)|㈜|주식회사|\(유\)|유한회사|\s', '', n or '')
    return n.lower()


def load():
    d = {}
    if os.path.exists(DB):
        for ln in io.open(DB, encoding='utf-8-sig').read().split('\n')[1:]:
            if ln.strip():
                p = (ln.split('\t') + [''] * 5)[:5]
                d[norm(p[0])] = dict(zip(HEAD, p))
    return d


def save(d):
    with io.open(DB, 'w', encoding='utf-8') as f:
        f.write('\t'.join(HEAD) + '\n')
        for k in sorted(d):
            f.write('\t'.join((d[k].get(h) or '').replace('\t', ' ') for h in HEAD) + '\n')


def put(d, co, res, url='', memo='', date=None):
    d[norm(co)] = {'회사': co, '결과': res, 'URL': url, '확인일': date or TODAY.isoformat(), '메모': memo}


def get(co, d=None):
    """기록 dict 또는 None. 90일 지난 기록은 None (다시 확인)."""
    r = (d if d is not None else load()).get(norm(co))
    if r and r['확인일']:
        try:
            if (TODAY - datetime.date.fromisoformat(r['확인일'])).days > 90:
                return None
        except ValueError:
            pass
    return r


def seed():
    d = load(); n0 = len(d)
    for jp in glob.glob(os.path.join(ROOT, '_스크리닝_*', 'motives', 'jp.py')):
        day = re.search(r'_스크리닝_(\d{4}-\d{2}-\d{2})', jp).group(1)
        ns = {}
        try:
            exec(io.open(jp, encoding='utf-8').read(), ns)
            v1 = os.path.join(os.path.dirname(jp), 'v1.py')
            src = io.open(v1, encoding='utf-8').read()
            keys = re.findall(r"'(\d+)_([^']+)':\s*\('", src)
        except Exception as e:
            print('건너뜀', jp, e); continue
        for num, co in keys:
            v = ns.get('JP', {}).get(num)
            if v and norm(co) not in d:
                put(d, co, v.replace('잡플래닛', '').strip(), memo='예전 PDF 기록', date=day)
    for p in glob.glob(os.path.join(ROOT, '_스크리닝_*', '최종추천_*.txt')):
        day = re.search(r'(\d{4}-\d{2}-\d{2})', p).group(1)
        for ln in io.open(p, encoding='utf-8', errors='replace'):
            m = re.match(r'\s*\d+\.\s*(\S+)\s.*?\|\s*잡플래닛\s*([^|]+?)\s*\|', ln)
            if m and norm(m.group(1)) not in d:
                put(d, m.group(1), m.group(2).strip(), memo='최종추천 기록', date=day)
    save(d); print(f'잡플래닛 기록 {n0} → {len(d)}개 ({DB})')


def main(a):
    if not a or a[0] in ('-h', '--help'):
        print(__doc__); return
    if a[0] == 'check':
        d = load()
        for co in a[1:]:
            r = get(co, d)
            print(f"{co}\t{(r['결과'] + '  (' + r['확인일'] + ' 확인' + (', ' + r['URL'] if r['URL'] else '') + ')') if r else '확인 필요'}")
    elif a[0] == 'set' and len(a) >= 3:
        d = load(); put(d, a[1], a[2], a[3] if len(a) > 3 else '', a[4] if len(a) > 4 else ''); save(d); print(a[1], '→', a[2])
    elif a[0] == 'seed':
        seed()
    elif a[0] == 'list':
        for r in load().values():
            print('\t'.join(r[h] for h in HEAD))
    else:
        print(__doc__)


if __name__ == '__main__':
    main(sys.argv[1:])
