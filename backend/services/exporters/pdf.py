from io import BytesIO
from xml.sax.saxutils import escape
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate,Paragraph,Table
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from threading import Lock

lock=Lock()
from ...config import hosted
for name,file,weight in [('Body','arial','Regular'),('Bold','arialbd','Bold')]:
    path='C:/Windows/Fonts/'+file+'.ttf'
    if hosted:
        from importlib.resources import files
        path=str(files('font_roboto')/'files'/f'Roboto-{weight}.ttf')
    pdfmetrics.registerFont(TTFont(name,path))

def page(c,doc):
    c.setFont('Body',10)
    c.setFillColor(colors.HexColor('#4652bb'))
    c.drawString(48,30,'MeetBrief')
    c.drawRightString(545,30,str(doc.page))

def p(text,size=11):
    style=ParagraphStyle('p',fontName='Bold' if size>11 else 'Body',fontSize=size,leading=size*1.42,textColor='#242951',spaceBefore=10 if size>11 else 2,keepWithNext=size==14)
    return Paragraph(escape(text).replace('\n','<br/>'),style)

def build(title,meta,sections):
    stream=BytesIO()
    doc=SimpleDocTemplate(stream,pagesize=A4,leftMargin=48,rightMargin=48,topMargin=42,bottomMargin=55)
    story=[p(title,21),p(meta,10)]
    for heading,value in sections:
        story.append(p(heading,14))
        if isinstance(value,str): story.append(p(value))
        elif isinstance(value[0],list):
            story.append(Table([[p(x,10) for x in row] for row in value],[237,135,110],repeatRows=1,splitInRow=1,style=[('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e8ecff')),('GRID',(0,0),(-1,-1),.4,colors.lightgrey),('VALIGN',(0,0),(-1,-1),'TOP')]))
        else: story.extend(p('• '+x) for x in value)
    with lock: doc.build(story,onFirstPage=page,onLaterPages=page)
    return stream.getvalue()
