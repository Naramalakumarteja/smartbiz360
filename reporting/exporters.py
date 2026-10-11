"""Portable server-side exporters; no desktop application or external API required."""
import csv,json,re
from io import BytesIO,StringIO
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
from reportlab.lib.enums import TA_LEFT
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,PageBreak,Table,TableStyle,KeepTogether
from reportlab.graphics.shapes import Drawing,String,Rect,Line,PolyLine
from openpyxl import Workbook
from openpyxl.styles import Font,PatternFill,Alignment
from openpyxl.utils import get_column_letter

MIMES={'pdf':'application/pdf','xlsx':'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet','csv':'text/csv'}

def scalar(v):
    if isinstance(v,(dict,list)):return json.dumps(v,ensure_ascii=False,sort_keys=True)
    return v

def safe(v):
    v=scalar(v)
    # Treat database text as text, including CSV/Excel formula-looking values.
    if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@','\t','\r')):return "'"+v
    return v

def records(snapshot):
    yield 'Summary','Report',[{'field':'title','value':snapshot['title']},{'field':'period_start','value':snapshot['period']['start']},{'field':'period_end','value':snapshot['period']['end']},{'field':'generated_utc','value':snapshot['created']}]
    yield 'Summary','Executive summary',[{'text':x} for x in snapshot['executive_summary']]
    yield 'Summary','KPIs',[{k:v for k,v in m.items() if k!='trend'} for m in snapshot['overview']['kpis']]
    yield 'Summary','Business health',[{k:v for k,v in h.items() if k!='trend'} for h in snapshot['overview']['health']['domains']]
    yield 'Summary','Risks',snapshot['overview']['alerts']
    yield 'Summary','Management recommendations',[{'text':x} for x in snapshot['recommendations']]
    yield 'Summary','Definitions and limitations',[{'text':x} for x in snapshot['limitations']+snapshot['overview']['notes']]
    for name,s in snapshot['sections'].items():
        yield name,'KPIs',s['kpis']
        for chart in s['charts']:yield name,chart['title'],chart['data']
        for table in s['tables']:yield name,table['title'],table['rows']
        yield name,'Notes',[{'text':x} for x in s['notes']]

def csv_export(snapshot):
    buf=StringIO(newline='');w=csv.writer(buf)
    w.writerow(['report_type','period_start','period_end','section','table','row','field','value'])
    for section,title,data in records(snapshot):
        for i,row in enumerate(data,1):
            for key,value in row.items():w.writerow([snapshot['type'],snapshot['period']['start'],snapshot['period']['end'],section,title,i,key,safe(value)])
    return buf.getvalue().encode('utf-8-sig')

def excel_export(snapshot):
    wb=Workbook();wb.remove(wb.active)
    for sheet,title,data in records(snapshot):
        ws=wb[sheet] if sheet in wb.sheetnames else wb.create_sheet(sheet)
        if ws.max_row==1 and ws['A1'].value is None:
            ws.append([]);ws.append([snapshot['title']+' | '+sheet]);ws['A2'].font=Font(name='Arial',size=15,bold=True,color='163E35')
            ws.append([snapshot['period']['start']+' to '+snapshot['period']['end']+' | Snapshot '+snapshot['created']]);ws.append(['Source: SMARTBIZ PostgreSQL analytics; INR; snapshot values, not editable calculations.'])
            ws.sheet_view.showGridLines=False;ws.freeze_panes='B6';ws.sheet_properties.pageSetUpPr.fitToPage=True
        ws.append([]);ws.append([safe(title)]);section_row=ws.max_row;ws.cell(section_row,1).font=Font(name='Arial',size=11,bold=True,color='0F766E')
        if not data:ws.append(['No observations available']);continue
        keys=list(dict.fromkeys(k for row in data for k in row));ws.append([k.replace('_',' ').title() for k in keys]);header=ws.max_row
        for c in (ws.cell(header,i) for i in range(1,len(keys)+1)):c.fill=PatternFill('solid',fgColor='163E35');c.font=Font(name='Arial',bold=True,color='FFFFFF',size=10);c.alignment=Alignment(wrap_text=True,vertical='center')
        row_number=header
        for row in data:
            row_number+=1
            ws.append([safe(row.get(k)) for k in keys])
            for c in (ws.cell(row_number,i) for i in range(1,len(keys)+1)):
                c.font=Font(name='Arial',size=10);c.alignment=Alignment(vertical='top',wrap_text=True)
                if isinstance(c.value,(int,float)):c.number_format='#,##0.00;[Red](#,##0.00);0'
            # Long model metadata remains intact; Excel can expand rows further.
            ws.row_dimensions[row_number].height=min(150,max(30,15*max((len(str(row.get(k) or ''))//35+1 for k in keys),default=1)))
        for i in range(1,len(keys)+1):ws.column_dimensions[get_column_letter(i)].width=40 if i==1 else 24
        ws.print_options.horizontalCentered=True;ws.sheet_properties.outlinePr.summaryRight=False
    buf=BytesIO();wb.save(buf);return buf.getvalue()

def display(v):
    if v is None:return 'Unavailable'
    if isinstance(v,(float,int)):return f'{v:,.2f}' if isinstance(v,float) else f'{v:,}'
    return str(scalar(v))

def pdf_export(snapshot):
    buf=BytesIO();styles=getSampleStyleSheet()
    styles['Heading2'].keepWithNext=True
    styles.add(ParagraphStyle(name='ReportBody',fontName='Helvetica',fontSize=9,leading=13,spaceAfter=8,textColor=colors.HexColor('#334155')))
    styles.add(ParagraphStyle(name='ReportSmall',fontName='Helvetica',fontSize=7,leading=10,spaceAfter=4))
    def p(text,style='ReportBody'):
        text=str(text).replace('₹','INR ').replace('−','-').replace('–','-').replace('—','-').replace('×','x').replace('→','to')
        return Paragraph(escape(text),styles[style])
    story=[]
    def heading(title):story.extend([Spacer(1,8),p(title,'Heading2')])
    def table(data,limit=10):
        if not data:story.append(p('No observations available for this period.'));return
        keys=list(dict.fromkeys(k for row in data for k in row))[:6]
        values=[[p(k.replace('_',' ').title(),'ReportSmall') for k in keys]]
        for row in data[:limit]:values.append([p(display(row.get(k))[:280],'ReportSmall') for k in keys])
        t=Table(values,colWidths=[(495/len(keys))]*len(keys),repeatRows=1,hAlign='LEFT')
        t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#E2EFEA')),('VALIGN',(0,0),(-1,-1),'TOP'),('BOTTOMPADDING',(0,0),(-1,-1),5),('TOPPADDING',(0,0),(-1,-1),5),('LINEBELOW',(0,0),(-1,0),.6,colors.HexColor('#0F766E')),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#F6F8F9')])]))
        story.append(t)
        if len(data)>limit or len(data[0])>6:story.append(p(f'Digest: first {min(limit,len(data))} of {len(data)} rows, up to 6 fields. Full analytical data in Excel / CSV.','ReportSmall'))
    def chart(c):
        data=c['data'][:24];x=c['x'];series=c.get('series',[])
        if not data:return
        keys=[s if isinstance(s,str) else s.get('key') for s in series]
        keys=[k for k in keys if k and any(isinstance(r.get(k),(float,int)) for r in data)][:3]
        if not keys:return
        d=Drawing(495,175);nums=[float(r[k]) for r in data for k in keys if isinstance(r.get(k),(float,int))];lo=min(0,min(nums));hi=max(nums);span=hi-lo or 1
        d.add(Line(55,35,480,35,strokeColor=colors.HexColor('#CBD5E1')))
        for i in range(4):
            v=lo+span*i/3;y=35+100*i/3;d.add(String(0,y,f'{v:,.0f}',fontSize=7));d.add(Line(55,y,480,y,strokeColor=colors.HexColor('#E2E8F0')))
        palette=['#0F766E','#6366F1','#D97706']
        for j,k in enumerate(keys):
            points=[]
            for i,r in enumerate(data):
                if isinstance(r.get(k),(float,int)):points.extend([55+i*425/max(1,len(data)-1),35+(r[k]-lo)/span*100])
            if len(points)>=4:d.add(PolyLine(points,strokeColor=colors.HexColor(palette[j]),strokeWidth=1.7))
            elif points:d.add(Rect(points[0],points[1],4,4,fillColor=colors.HexColor(palette[j]),strokeColor=None))
            d.add(String(55+j*140,157,k.replace('_',' ')[:24],fontSize=8,fillColor=colors.HexColor(palette[j])))
        for i,r in enumerate(data):
            if i%max(1,len(data)//5)==0:d.add(String(55+i*425/max(1,len(data)-1),18,str(r.get(x,''))[:12],fontSize=7,textAnchor='middle'))
        story.append(d)
    story.extend([Spacer(1,85),p('NEXORA / SMARTBIZ 360','Heading2'),Spacer(1,25),p(snapshot['title'],'Title'),Spacer(1,20),p('Nexora Retail & E-Commerce Pvt. Ltd.','Heading2'),p(f"Reporting period: {snapshot['period']['start']} to {snapshot['period']['end']}"),p('Generated UTC: '+snapshot['created']),Spacer(1,50),p('Management intelligence from a reproducible enterprise dataset.'),p('Confidential management report | Synthetic demonstration data'),PageBreak()])
    heading('Executive Summary')
    story.extend(p(x) for x in snapshot['executive_summary'])
    heading('Key Performance Indicators')
    kpis=snapshot['overview']['kpis'] if snapshot['type']=='executive' else snapshot['sections'][snapshot['selected_sections'][0]]['kpis']
    table([{'metric':m['label'],'value':m.get('current',m.get('value')),'unit':m.get('format'),'previous':m.get('previous')} for m in kpis])
    if snapshot['type']=='executive':
        heading('Business Health Score');story.append(p(f"Overall {snapshot['overview']['health']['score']}/100. Equal weight across available domains; rules are management heuristics."));table([{k:h[k] for k in ['label','current','previous','rule']} for h in snapshot['overview']['health']['domains']])
    for name in snapshot['selected_sections']:
        s=snapshot['sections'][name];story.append(PageBreak());heading('Operations / Inventory' if name=='Inventory' else name)
        table(s['kpis'])
        for c in s['charts'][:2]:heading(c['title']);chart(c)
        for t in (s['tables'] if snapshot['type']=='predictive' else s['tables'][:2]):heading(t['title']);table(t['rows'])
        story.extend(p(x,'ReportSmall') for x in s['notes'])
    story.append(PageBreak());heading('Risks');table(snapshot['overview']['alerts'])
    heading('Management Recommendations');story.extend(p(x) for x in snapshot['recommendations'])
    heading('Definitions and Limitations');story.extend(p(x,'ReportSmall') for x in snapshot['limitations']+snapshot['overview']['notes'])
    def footer(canvas,doc):
        canvas.saveState();canvas.setStrokeColor(colors.HexColor('#CBD5E1'));canvas.line(50,43,545,43);canvas.setFont('Helvetica',8);canvas.setFillColor(colors.HexColor('#64748B'));canvas.drawString(50,29,'NEXORA | Synthetic data | '+snapshot['period']['start']+' to '+snapshot['period']['end']);canvas.drawRightString(545,29,f'Page {doc.page}');canvas.restoreState()
    SimpleDocTemplate(buf,pagesize=(595,842),leftMargin=50,rightMargin=50,topMargin=45,bottomMargin=60,title=snapshot['title'],author='SMARTBIZ 360').build(story,onFirstPage=footer,onLaterPages=footer)
    return buf.getvalue()

def export_all(snapshot):return {'pdf':pdf_export(snapshot),'xlsx':excel_export(snapshot),'csv':csv_export(snapshot)}
