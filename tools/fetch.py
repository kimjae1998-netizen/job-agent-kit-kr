# -*- coding: utf-8 -*-
"""그날 motives 폴더의 list.txt 에 적은 공고 본문을 받아 <키>/posting.txt 로 저장.
list.txt 한 줄: <키> <사이트> <공고번호>   예) 311_가비아 IC 2612110001776
사이트: SR=사람인, JK=잡코리아, IC=인크루트, WD=원티드
usage: python ../../../tools/fetch.py
이미지로만 된 공고는 본문이 거의 비어 나온다 → imgpost.py 로 OCR 하거나 Chrome으로 읽어 posting.txt 를 채운다."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import kit  # 한글·기호 출력이 터미널에서 멈추지 않게
import io, re, os, sys, time, html, json, urllib.request
UA={'User-Agent':'Mozilla/5.0 (personal job search script)'}
def get(u):
    for a in range(3):
        try:
            b=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=25).read()
            for e in ['utf-8','cp949']:
                try: return b.decode(e)
                except Exception: pass
            return b.decode('utf-8','replace')
        except Exception: time.sleep(2)
    return ''
def txt(h): return re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>',' ',re.sub(r'<(script|style)[\s\S]*?</\1>','',h or '')))).strip()
L=[l.rsplit(None,2) for l in io.open('list.txt',encoding='utf-8-sig').read().strip().split('\n') if l.strip() and not l.startswith('#')]  # 키에 띄어쓰기가 있어도 됨
for key,site,pid in L:
    os.makedirs(key,exist_ok=True)
    info=[]
    if site=='SR':
        url='https://www.saramin.co.kr/zf_user/jobs/view?rec_idx='+pid
        v=get(url); body=txt(get('https://www.saramin.co.kr/zf_user/jobs/relay/view-detail?rec_idx='+pid))
        title=html.unescape((re.search(r'<title>([^<]*)',v) or [0,''])[1])
        for k in ['업종','사원수','설립일','기업형태','매출액','사업내용','홈페이지','근무지역']:
            m=re.search(r'<dt[^>]*>\s*'+k+r'\s*</dt>\s*<dd[^>]*>([\s\S]*?)</dd>',v)
            if m: info.append(k+': '+txt(m.group(1))[:200])
        cl=re.search(r'href="(/zf_user/company-info/view[^"]+)"',v)
        if cl:
            cp=get('https://www.saramin.co.kr'+html.unescape(cl.group(1)))
            for k in ['업종','사업내용','매출액','사원수','설립일']:
                m=re.search(r'<dt[^>]*>\s*'+k+r'\s*</dt>\s*<dd[^>]*>([\s\S]*?)</dd>',cp)
                if m: info.append('(기업정보) '+k+': '+txt(m.group(1))[:300])
            intro=re.search(r'(company_introduce|introduce)[\s\S]{0,40}>([\s\S]{0,3000}?)</(div|section)>',cp)
            if intro: info.append('(기업소개) '+txt(intro.group(2))[:800])
    elif site=='JK':
        url='https://www.jobkorea.co.kr/Recruit/GI_Read/'+pid
        v=get(url); body=txt(get('https://www.jobkorea.co.kr/Recruit/GI_Read_Comt_Ifrm?Gno='+pid))
        title=html.unescape((re.search(r'<title>([^<]*)',v) or [0,''])[1])
        m=re.search(r'<script type="application/ld\+json"[^>]*>([\s\S]*?)</script>',v)
        if m:
            try:
                j=json.loads(m.group(1)); a=((j.get('jobLocation') or {}).get('address') or {})
                if a.get('streetAddress'): info.append('근무지: '+a['streetAddress'])
                if j.get('validThrough'): info.append('마감: '+str(j['validThrough'])[:10])
            except Exception: pass
    elif site=='IC':
        url='https://job.incruit.com/jobdb_info/jobpost.asp?job='+pid
        v=get(url); body=txt(v)
        title=html.unescape((re.search(r'<title>([^<]*)',v) or [0,''])[1])
    else:
        url='https://www.wanted.co.kr/wd/'+pid
        v=get(url)
        m=re.search(r'<script id="__NEXT_DATA__"[^>]*>([\s\S]*?)</script>',v)
        body=''; title=''
        if m:
            s=m.group(1)
            for k in ['position','intro','main_tasks','requirements','preferred_points','benefits']:
                mm=re.search(r'"'+k+r'":"((?:[^"\]|\.)*)"',s)
                if mm:
                    val=json.loads('"'+mm.group(1)+'"')
                    if k=='position': title=val
                    else: body+=f'[{k}] '+val+'\n'
            mm=re.search(r'"full_location":"((?:[^"\]|\.)*)"',s)
            if mm: info.append('근무지: '+json.loads('"'+mm.group(1)+'"'))
    io.open(key+'/posting.txt','w',encoding='utf-8').write(f'사이트: {site}\nURL: {url}\n제목: {title}\n'+'\n'.join(info)+'\n\n본문:\n'+body[:7000]+'\n')
    print(key, len(body), len(info), flush=True); time.sleep(1)
