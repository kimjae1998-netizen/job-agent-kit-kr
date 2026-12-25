# usage: python wd_size_lookup.py 회사1 회사2 ...  -> 잡코리아 기업정보로 기업형태·사원수·매출 조회
import io,sys
_cos=sys.argv[1:]
sys.argv=[sys.argv[0],'WD']+_cos
exec(io.open(__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)),'scan4.py'),encoding='utf-8').read().split('# ---------- 제외 목록')[0])
for co in _cos:
    i=jk_lookup(co)
    print(co,'|',(i or {}).get('type'),'|',(i or {}).get('emp'),'|',(i or {}).get('rev'),'|',{k:v[2] for k,v in ((i or {}).get('profit') or {}).items()},flush=True)
