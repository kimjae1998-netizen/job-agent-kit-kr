# usage: python tri.py <scan 결과.txt> <요약 출력.txt>  — 스크리닝 결과는 이 요약부터 읽고, 애매한 공고만 본문을 연다
import io,re,sys,os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import jobplanet
JPD=jobplanet.load()
fn=sys.argv[1]; outfn=sys.argv[2]
s=io.open(fn,encoding='utf-8').read().split('=== ')[1:]
out=[]
for i,e in enumerate(s,1):
    t=e.split('\n')[0]
    link=re.search(r'링크: (\S+)',e).group(1)
    m=re.search(r'근무지: (.*?) / 기업형태: (.*?) / 규모판정: (.*?) / 경력: (.*?) / 학력: (.*?) / 마감: (.*)',e)
    body=e.split('본문 일부:',1)[1] if '본문 일부:' in e else ''
    yrs=sorted(set(x.group(0)[:25] for x in re.finditer(r'\d+\s*년\s*(이상|이하|~|차|↑)',body)))[:4]
    ct='계약?' if re.search(r'계약직|촉탁|파견',body) else ''
    lg='LANG' if '예' in (re.search(r'외국어필수: (\S+)',e) or [0,''])[1] else ''
    ocr='OCR' if 'OCR 필요' in body else ''
    co=(re.match(r'\[(.*?)\]',t) or [0,''])[1]
    _j=jobplanet.get(co,JPD)
    jp='잡플래닛:'+(_j['결과'] if _j else '확인필요')
    out.append(f"{i}. {t} | {jp}\n   {link}\n   주소:{m.group(1)[:35]} | 형태:{m.group(2)[:12]} | {m.group(3)[:70]} | 경력:{m.group(4)[:25]} | 마감:{m.group(6)} {lg} {ct} {ocr} | 본문연차:{yrs}")
io.open(outfn,'w',encoding='utf-8').write('\n'.join(out))
