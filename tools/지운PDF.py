# -*- coding: utf-8 -*-
"""PDF를 만들었는데 사용자가 지운 공고 목록 (지원완료·현재 폴더에 남은 것은 제외) → 지운PDF.tsv"""
import io,os,re,glob,sys
T=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,T)
import kit
W=kit.OUT
cur=set()
for d in [W]+glob.glob(os.path.join(W,'0지원완료*')):
    for f in os.listdir(d):
        m=re.match(r'(\d+) ',f)
        if m: cur.add(m.group(1))
out={}
for p in sorted(glob.glob(os.path.join(W,'_원본텍스트_*','*.txt'))):
    n=os.path.basename(p)[:-4]; s=io.open(p,encoding='utf-8',errors='replace').read()
    m=re.search(r'■ 이력서 제목\s*\n([^\n]+)',s)
    if m and n.isdigit() and n not in cur: out[n]=m.group(1).strip()
io.open(kit.data('지운PDF.tsv'),'w',encoding='utf-8').write('\n'.join(f'{k}\t{v}' for k,v in sorted(out.items(),key=lambda x:int(x[0]))))
print(len(out))
