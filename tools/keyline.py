# -*- coding: utf-8 -*-
"""공고 본문에서 근무지·경력·외국어·고용형태 줄만 짧게 (토큰 절약). usage: keyline.py <번호목록 tri파일> n1 n2 ...  또는 keyline.py --url URL"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import kit  # 한글·기호 출력이 터미널에서 멈추지 않게
import sys, re, io, html, urllib.request, time
UA = {'User-Agent': 'Mozilla/5.0'}
def get(u):
    b = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=25).read()
    for e in ('utf-8', 'cp949'):
        try: return b.decode(e)
        except: pass
    return b.decode('utf-8', 'replace')
def txt(h):
    h = re.sub(r'<(script|style)[\s\S]*?</\1>', '', h)
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', h))).strip()
PAT = [('근무지', r'(근무\s*(지|장소|위치|지역)|근무처)\s*[:：]?\s*(.{0,45})'),
       ('경력', r'(경력\s*\d+\s*년\s*(이상|↑|~\s*\d+\s*년)?|\d+\s*년\s*(이상|↑)의?\s*(경력|경험)?)'),
       ('외국어', r'.{0,20}(영어|일본어|중국어|외국어|English|비즈니스\s*회화).{0,25}'),
       ('형태', r'(계약직|촉탁|파견|정규직\s*전환|인턴)'),
       ('차량', r'.{0,10}(자차|자가\s*차량|차량\s*소지|운전\s*가능).{0,10}')]
def one(u):
    m = re.search(r'rec_idx=(\d+)', u)
    if m: u2 = 'https://www.saramin.co.kr/zf_user/jobs/relay/view-detail?rec_idx=' + m.group(1)
    elif 'jobkorea' in u: u2 = u.replace('GI_Read/', 'GI_Read_Comt_Ifrm?Gno=')
    else: u2 = u
    try: t = txt(get(u2))
    except Exception as e: return 'ERR ' + str(e)
    out = []
    for name, p in PAT:
        hits = []
        for mm in re.finditer(p, t):
            s = mm.group(0).strip()[:70]
            if s not in hits: hits.append(s)
        if hits: out.append(name + ': ' + ' / '.join(hits[:3]))
    return f'(본문 {len(t)}자) ' + ' ‖ '.join(out) if len(t) > 300 else f'(본문 {len(t)}자, 이미지 공고일 수 있음) ' + ' ‖ '.join(out)
if __name__ == '__main__':
    if sys.argv[1] == '--url':
        for u in sys.argv[2:]: print(u, '\n  ', one(u))
    else:
        s = io.open(sys.argv[1], encoding='utf-8').read()
        blocks = re.split(r'\n(?=\d+\. \[)', s)
        want = set(sys.argv[2:])
        for b in blocks:
            n = b.split('.')[0].strip()
            if n in want:
                u = re.search(r'https?://\S+', b).group(0)
                print(n, b.split('\n')[0][len(n)+2:][:50], '\n  ', one(u)); time.sleep(0.7)
