# -*- coding: utf-8 -*-
"""예전에 '규모 확인불가' 등으로 탈락한 공고를 교차조회로 다시 판정. 그날 폴더에서 실행 → rejudge_result.txt
규모가 통과된 공고만 공고 페이지를 열어 마감·근무지·계약직을 확인한다."""
import io, os, re, sys, glob
sys.argv = [sys.argv[0], 'RJ']
TOOLS = os.path.dirname(os.path.abspath(__file__))
exec(io.open(os.path.join(TOOLS, 'scan4.py'), encoding='utf-8').read().split('# ---------- 제외 목록')[0])
import ledger, kit
ROOT = kit.WORK
L = ledger.load(); REP = ledger.repost_index()
items = {}
for p in sorted(glob.glob(os.path.join(ROOT, '_스크리닝_*', '*rejected_size*.txt')), reverse=True):
    for ln in io.open(p, encoding='utf-8', errors='replace'):
        m = re.match(r'\[(.*?)\] (.*)\| (http\S+)\s*$', ln)
        if not m or not re.search(r'확인불가|사원수 (-|\?)|매출 (-|\?)', ln): continue
        k = ledger.key_of(m.group(3))
        if k and k not in items and (L.get(k) or {}).get('상태', '본것') == '본것': items[k] = (m.group(1), m.group(2), m.group(3))
print('대상', len(items), flush=True)
out = io.open('rejudge_result.txt', 'w', encoding='utf-8'); n = ng = 0
for i, (k, (co, rest, url)) in enumerate(items.items()):
    if i % 50 == 0: print('진행', i, '통과', n, flush=True)
    title = rest.split(' | ')[0]
    if co_excluded(co): continue
    if FIELD.search(title) or not (ROLE.search(title) or BODYROLE.search(title)) or ledger.is_repost(co, title, REP): continue
    ok, why, info = size_full(co, '', {})
    if not ok: ng += 1; continue
    s = get(url); time.sleep(1); body = txt(re.sub(r'<(script|style)[\s\S]*?</\1>', '', s))
    if not s or re.search(r'마감된 (공고|채용)|채용이? ?마감|접수가? ?마감되|접수마감|모집이? ?마감', body[:6000] + ' ' + title): 
        out.write(f'[마감?] [{co}] {title} | {url}\n'); out.flush(); continue
    n += 1
    out.write(f"=== [{co}] {rest.strip()}\n  {url}\n  {why} / 사원수 {info.get('emp')} / 매출 {info.get('rev')}{' / 계약직?' if '계약직' in body[:3000] else ''}\n"); out.flush()
print('완료 통과', n, '탈락', ng, flush=True)
