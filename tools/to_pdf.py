# Usage: python to_pdf.py <resume.txt> <out.pdf>
# Builds a reviewer PDF from a guide-format resume text file.
# The "공고 메모" block (internal notes, not part of the resume) is dropped.
import sys, re, os, logging
from fpdf import FPDF
logging.getLogger('fontTools').setLevel(logging.ERROR)  # 글꼴 일부 표가 빠진다는 무해한 경고 숨김
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit
HEADER = kit.pdf_header()  # 내정보/설정.json 의 이름·연락처·이메일·사는곳

src, out = sys.argv[1], sys.argv[2]
lines = open(src, encoding='utf-8').read().split('\n')

def posting_url(lines):
    """공고 메모의 '공고:' 줄에서 공고 URL을 만든다 (PDF 맨 위에 공고 URL)."""
    memo = '\n'.join(l for l in lines if l.startswith('공고') or 'http' in l)
    m = re.search(r'https?://\S+', memo)
    if m: return m.group(0).rstrip(').,')
    for pat, fmt in [(r'rec_idx[ =]*(\d+)', 'https://www.saramin.co.kr/zf_user/jobs/view?rec_idx={}'),
                     (r'GI_Read[ /]*(\d+)', 'https://www.jobkorea.co.kr/Recruit/GI_Read/{}'),
                     (r'wd/(\d+)', 'https://www.wanted.co.kr/wd/{}'),
                     (r'jobpost[ =]*(\d+)', 'https://job.incruit.com/jobdb_info/jobpost.asp?job={}')]:
        m = re.search(pat, memo)
        if m: return fmt.format(m.group(1))
    return ''
URL = posting_url(lines)

kept, skip = [], False
for ln in lines:
    if ln.startswith('■ 공고 메모'):
        skip = True
        continue
    if skip and ln.startswith('='):
        skip = False
    if skip:
        continue
    if ln.startswith('■ 이력서 제목'):
        continue
    m = re.match(r'=+\s*■\s*(.+?)\s*=+$', ln)
    if m:
        kept.append(('H', re.sub(r'\s*\(.*?\)\s*$', '', m.group(1))))
        continue
    kept.append(('P', ln))

pdf = FPDF(format='A4')
pdf.set_margins(18, 16, 18)
pdf.set_auto_page_break(True, 16)
pdf.add_font('malgun', '', r'C:\Windows\Fonts\malgun.ttf')
pdf.add_font('malgun', 'B', r'C:\Windows\Fonts\malgunbd.ttf')
pdf.add_page()
if URL:
    pdf.set_font('malgun', '', 8.5)
    pdf.set_text_color(40, 70, 160)
    pdf.multi_cell(0, 5, '공고 URL: ' + URL, new_x='LMARGIN', new_y='NEXT', link=URL)
    pdf.set_text_color(0, 0, 0)
    pdf.ln(1)

first = True
for kind, text in kept:
    if kind == 'H':
        pdf.ln(3)
        pdf.set_font('malgun', 'B', 13)
        pdf.multi_cell(0, 8, text, new_x='LMARGIN', new_y='NEXT')
        pdf.ln(1)
        continue
    if first and text.strip():
        pdf.set_font('malgun', 'B', 15)
        pdf.multi_cell(0, 9, text.strip(), new_x='LMARGIN', new_y='NEXT')
        if HEADER:
            pdf.set_font('malgun', '', 9.5)
            pdf.multi_cell(0, 6, HEADER, new_x='LMARGIN', new_y='NEXT')
        pdf.ln(2)
        first = False
        continue
    if not text.strip():
        pdf.ln(2.2)
        continue
    bold = text.startswith('[') or text.startswith('- 성') or text.startswith('- 지원') or text.startswith('회사명:') or text.startswith('*')
    pdf.set_font('malgun', 'B' if bold else '', 10)
    pdf.multi_cell(0, 5.6, text, new_x='LMARGIN', new_y='NEXT')

pdf.output(out)
print('pages', pdf.page_no())
