# usage: python chk.py <목록.tsv>   (한 줄: 이름<TAB>공고URL) → chk/<이름>.txt 에 본문, 화면에 핵심 줄
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import kit  # 한글·기호 출력이 터미널에서 멈추지 않게
import sys,re,html,urllib.request,io,time,os
os.makedirs('chk',exist_ok=True)
UA={'User-Agent':'Mozilla/5.0'}
def get(u):
    b=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=25).read()
    for e in ('utf-8','cp949'):
        try: return b.decode(e)
        except: pass
    return b.decode('utf-8','replace')
def txt(h):
    h=re.sub(r'<(script|style)[\s\S]*?</\1>','',h)
    return re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>',' ',h))).strip()
KEY=r'(계약직|정규직|파견|촉탁|인턴|수습|경력\s*\d+\s*년|\d+\s*년\s*(이상|↑)|영어|일본어|중국어|외국어|근무지|근무\s*장소|주소|연봉|자격요건|지원자격|우대)'
for line in io.open(sys.argv[1],encoding='utf-8'):
    name,u=line.strip().split('\t')
    m=re.search(r'rec_idx=(\d+)',u)
    url='https://www.saramin.co.kr/zf_user/jobs/relay/view-detail?rec_idx='+m.group(1) if m else (u.replace('GI_Read/','GI_Read_Comt_Ifrm?Gno=').replace('/Recruit/GI_Read_Comt_Ifrm','/Recruit/GI_Read_Comt_Ifrm') if 'jobkorea' in u else u)
    try: t=txt(get(url))
    except Exception as e: t='ERR '+str(e)
    if 'jobkorea' in u:
        try: t2=txt(get(u)); t=t2[:6000]+' || '+t
        except: pass
    io.open('chk/'+name+'.txt','w',encoding='utf-8').write(t)
    hits=[]
    for mm in re.finditer(KEY,t):
        hits.append(t[max(0,mm.start()-40):mm.end()+60])
    print('=====',name,len(t)); print(' ## '.join(hits[:14])[:2200]); time.sleep(1)
