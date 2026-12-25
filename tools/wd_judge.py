import io, re, sys
sys.argv=[sys.argv[0],'WD']
src = io.open(__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)),'scan4.py'), encoding='utf-8').read().split('# ---------- 제외 목록')[0]
exec(src)
s = io.open('wd_found.txt', encoding='utf-8').read()
out = io.open('wd_judge.txt', 'w', encoding='utf-8')
for blk in s.split('=== ')[1:]:
    co = re.match(r'\[(.*?)\]', blk).group(1)
    if co_excluded(co):
        continue
    info = jk_lookup(co)
    ok, why = size_ok(info['type'], info['emp'], info['rev']) if info else (None, '규모 확인불가')
    if not ok:
        ok, why, info = size_full(co, '', info)
    if not ok:
        ok2, why2 = extra_ok(blk, info)
        if ok2: ok, why = True, why2 + ' / 원판정: ' + str(why)
    out.write(f"{'통과' if ok else '탈락'}\t{co}\t{why}\t{(info or {}).get('emp')}\t{(info or {}).get('rev')}\t{(info or {}).get('profit')}\n"); out.flush()
