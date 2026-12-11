"""Convert report.md to a formatted submission DOCX using python-docx."""
from pathlib import Path
import re
from docx import Document
from docx.shared import Inches,Pt,RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT=Path(__file__).resolve().parent
src=(ROOT/'report.md').read_text(encoding='utf-8').splitlines()
doc=Document(); sec=doc.sections[0]
sec.top_margin=Inches(.8); sec.bottom_margin=Inches(.8); sec.left_margin=Inches(.9); sec.right_margin=Inches(.9)
normal=doc.styles['Normal']; normal.font.name='Times New Roman'; normal.font.size=Pt(11.5)
normal.paragraph_format.line_spacing=1.1; normal.paragraph_format.space_after=Pt(5)
for style,size in [('Title',19),('Heading 1',15),('Heading 2',13),('Heading 3',12)]:
    s=doc.styles[style]; s.font.name='Times New Roman'; s.font.size=Pt(size); s.font.color.rgb=RGBColor(0,0,0)
    s.paragraph_format.keep_with_next=True
footer=sec.footer.paragraphs[0]; footer.alignment=WD_ALIGN_PARAGRAPH.CENTER
run=footer.add_run('Assignment 3 · Intelligent University Timetable Scheduling  |  Page ')
fld=OxmlElement('w:fldSimple'); fld.set(qn('w:instr'),'PAGE'); footer._p.append(fld)

def inline(p,text):
    # Minimal Markdown emphasis and code styling.
    for token in re.split(r'(\*\*.*?\*\*|`[^`]+`)',text):
        if not token: continue
        if token.startswith('**') and token.endswith('**'):
            r=p.add_run(token[2:-2]); r.bold=True
        elif token.startswith('`') and token.endswith('`'):
            r=p.add_run(token[1:-1]); r.font.name='Consolas'; r.font.size=Pt(9.5)
        else: p.add_run(token)

def set_cell_shading(cell,fill):
    tcPr=cell._tc.get_or_add_tcPr(); shd=OxmlElement('w:shd'); shd.set(qn('w:fill'),fill); tcPr.append(shd)

i=0
while i<len(src):
    line=src[i].strip()
    if not line or line.startswith('>'):
        if line.startswith('>'):
            p=doc.add_paragraph(); p.paragraph_format.left_indent=Inches(.25); r=p.add_run(line[1:].strip()); r.italic=True; r.font.size=Pt(10)
        i+=1; continue
    image_match=re.match(r'!\[(.*?)\]\((.*?)\)',line)
    if image_match:
        image_path=(ROOT/image_match.group(2)).resolve()
        if image_path.exists():
            p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER
            p.add_run().add_picture(str(image_path),width=Inches(6.3))
            cap=doc.add_paragraph(image_match.group(1)); cap.alignment=WD_ALIGN_PARAGRAPH.CENTER
            for run in cap.runs:run.italic=True; run.font.size=Pt(9)
        i+=1; continue
    if line.startswith('|'):
        rows=[]
        while i<len(src) and src[i].strip().startswith('|'):
            vals=[x.strip() for x in src[i].strip().strip('|').split('|')]
            if not all(set(x)<=set('-: ') for x in vals): rows.append(vals)
            i+=1
        if rows:
            n=max(map(len,rows)); table=doc.add_table(rows=0,cols=n); table.style='Table Grid'; table.alignment=WD_TABLE_ALIGNMENT.CENTER
            for ri,row in enumerate(rows):
                cells=table.add_row().cells
                for ci in range(n):
                    cell=cells[ci]; cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
                    p=cell.paragraphs[0]; p.paragraph_format.space_after=Pt(2); inline(p,row[ci] if ci<len(row) else '')
                    for r in p.runs: r.font.size=Pt(9.5)
                    if ri==0:
                        set_cell_shading(cell,'D9E2F3')
                        for r in p.runs:r.bold=True
            doc.add_paragraph()
        continue
    if line.startswith('# '):
        p=doc.add_paragraph(style='Title'); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; inline(p,line[2:]); i+=1; continue
    if line.startswith('## '):
        text=line[3:]
        if text=='Assignment 3: Complex Computing Problem':
            p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; r=p.add_run(text); r.bold=True; r.font.size=Pt(14)
        elif text in ('Abstract','1. Problem Analysis and Modeling'):
            doc.add_page_break(); doc.add_heading(text,level=1)
        else: doc.add_heading(text,level=1)
        i+=1; continue
    if line.startswith('### '): doc.add_heading(line[4:],level=2); i+=1; continue
    if line.startswith('- '):
        p=doc.add_paragraph(style='List Bullet'); inline(p,line[2:]); i+=1; continue
    m=re.match(r'^(\d+)\.\s+(.*)',line)
    if m:
        p=doc.add_paragraph(style='List Number'); inline(p,m.group(2)); i+=1; continue
    p=doc.add_paragraph(); inline(p,line); i+=1

out=ROOT/'report.docx'; doc.save(out); print(out)
