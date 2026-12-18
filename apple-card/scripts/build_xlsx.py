import json, sys, os, shutil, subprocess, tempfile, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import runlog; log = runlog.install_excepthook('build_xlsx')
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.formatting.rule import CellIsRule, FormulaRule, DataBarRule
from openpyxl.worksheet.table import Table, TableStyleInfo
"""Apple Card review: build the local Excel workbook (same four tabs as the online sheet).

Usage: build_xlsx.py data.json OUT.xlsx [--no-recalc]

openpyxl writes formulas without their results, so many viewers show those cells blank. Unless
--no-recalc is given, the file is recalculated with LibreOffice (soffice) so every value is stored.
"""
SRC=sys.argv[1]; OUT=sys.argv[2]; RECALC="--no-recalc" not in sys.argv
import accounts as ACC
D=json.load(open(SRC)); CH=D["charges"]; PY=D["payments"]
import validate; validate.require(D)
_last=lambda L:(max(x["date"] for x in L) if L else D["as_of"][:10])
_day=lambda iso:str(int(iso[8:10]))
_AS=D["as_of"][:10]
def _paid_label(v):
    if not v: return None
    if v[:2]=="20": x=dt.date.fromisoformat(v); return f"{x.strftime('%b')} {x.day} · {x.strftime('%a')}"
    return v
NAVY="1F3A5F"; hdr_font=Font(bold=True,color="FFFFFF",name="Calibri",size=11); hdr_fill=PatternFill("solid",fgColor=NAVY)
ctr=Alignment(horizontal="center",vertical="center"); left=Alignment(horizontal="left",vertical="center",wrap_text=True)
thin=Side(style="thin",color="DDE3EA"); box=Border(top=thin,bottom=thin,left=thin,right=thin)
def fill(c): return PatternFill("solid",bgColor=c,fgColor=c)
GREEN,BLUE,PURPLE,YELLOW,GRAY,ORANGE,RED="C8E6C9","BBDEFB","E1BEE7","FFF59D","E0E0E0","FFE0B2","FFCDD2"
HUEFILL={"green":GREEN,"blue":BLUE,"purple":PURPLE,"yellow":YELLOW,"gray":GRAY}
SLOTS=ACC.slots(D); NS=len(SLOTS); T=3+NS
ENDQ='"'+",".join(ACC.endings(D))+'"'; BANKQ='"'+",".join(ACC.banks(D))+'"'
wb=Workbook(); ws=wb.active; ws.title="Summary"; wc=wb.create_sheet("Charges"); wp=wb.create_sheet("Payments"); wa=wb.create_sheet("Alerts"); wl=wb.create_sheet("Lists")
N=500
# ---- Lists (hidden): date-paid options
import period as PER
P=PER.period_for(D); days=P["days"]
for i,d in enumerate(days,1): wl.cell(i,1,f"{P['abbr']} {d.day} · {d.strftime('%a')}")
wl.sheet_state="hidden"
# ---- Charges
heads=["Date","Merchant","Category","Amount","Status","Paid?","Date paid","Paid from (bank)","Account (ending)","My call","My notes"]
for j,h in enumerate(heads,1):
    c=wc.cell(1,j,h); c.font=hdr_font; c.fill=hdr_fill; c.alignment=ctr; c.border=box
for i,x in enumerate(CH,2):
    row=[dt.date.fromisoformat(x["date"]),x["merchant"],x["category"],x["amount"],x["status"],"Paid" if x["paid"] else "Unpaid",_paid_label(x["date_paid"]),x["bank"],x["account"],x["call"],x["note"]]
    for j,v in enumerate(row,1):
        c=wc.cell(i,j,v); c.alignment=left if j==11 else ctr; c.border=box
    wc.cell(i,1).number_format="m/d/yyyy"; wc.cell(i,4).number_format="$#,##0.00"
for r in range(len(CH)+2,N+1):
    for j in range(1,12):
        c=wc.cell(r,j); c.alignment=left if j==11 else ctr
    wc.cell(r,1).number_format="m/d/yyyy"; wc.cell(r,4).number_format="$#,##0.00"
for col,w in zip("ABCDEFGHIJK",[12,34,26,11,10,10,15,17,17,11,45]): wc.column_dimensions[col].width=w
wc.freeze_panes="A2"; wc.auto_filter.ref=f"A1:K{N}"
def dv(sheet,formula,rng,prompt=None):
    v=DataValidation(type="list",formula1=formula,allow_blank=True); v.showErrorMessage=False; sheet.add_data_validation(v); v.add(rng)
dv(wc,'"Paid,Unpaid"',f"F2:F{N}"); dv(wc,"=Lists!$A$1:$A$31",f"G2:G{N}")
dv(wc,BANKQ,f"H2:H{N}"); dv(wc,ENDQ,f"I2:I{N}"); dv(wc,'"OK,Question,Dispute"',f"J2:J{N}")
rng=f"A2:K{N}"
wc.conditional_formatting.add(f"F2:F{N}",CellIsRule(operator="equal",formula=['"Paid"'],fill=fill(GREEN)))
wc.conditional_formatting.add(f"F2:F{N}",CellIsRule(operator="equal",formula=['"Unpaid"'],fill=fill(ORANGE)))
wc.conditional_formatting.add(f"E2:E{N}",CellIsRule(operator="equal",formula=['"Pending"'],fill=fill(GRAY)))
wc.conditional_formatting.add(f"J2:J{N}",CellIsRule(operator="equal",formula=['"OK"'],fill=fill(GREEN)))
wc.conditional_formatting.add(f"J2:J{N}",CellIsRule(operator="equal",formula=['"Question"'],fill=fill(YELLOW)))
wc.conditional_formatting.add(f"J2:J{N}",CellIsRule(operator="equal",formula=['"Dispute"'],fill=fill(RED)))
def acct_cf(sheet,bankcol,acctcol,r0,r1):
    sheet.conditional_formatting.add(f"{bankcol}{r0}:{bankcol}{r1}",CellIsRule(operator="equal",formula=['"SoFi"'],fill=fill(GREEN)))
    sheet.conditional_formatting.add(f"{bankcol}{r0}:{bankcol}{r1}",CellIsRule(operator="equal",formula=['"Capital One"'],fill=fill(BLUE)))
    sheet.conditional_formatting.add(f"{bankcol}{r0}:{bankcol}{r1}",CellIsRule(operator="equal",formula=['"Apple Cash"'],fill=fill(YELLOW)))
    for v,col in [(x["ending"],HUEFILL[x["hue"]]) for x in SLOTS if x["ending"]]+[("n/a",GRAY)]:
        sheet.conditional_formatting.add(f"{acctcol}{r0}:{acctcol}{r1}",CellIsRule(operator="equal",formula=[f'"{v}"'],fill=fill(col)))
acct_cf(wc,"H","I",2,N)
# ---- Payments
wp["A1"]="Payments by account"; wp["A1"].font=Font(bold=True,size=13,color=NAVY)
for j,h in enumerate(["Account","Total paid","Count","Share","Share bar"],1):
    c=wp.cell(2,j,h); c.font=hdr_font; c.fill=hdr_fill; c.alignment=ctr
PB=f"$B$11:$B${N}"; PC=f"$C$11:$C${N}"; PD=f"$D$11:$D${N}"
accts=[(x["label"],'"'+x["bank"]+'"',('"'+x["ending"]+'"') if x["ending"] else None) for x in SLOTS]
for i,(n,b,a) in enumerate(accts,3):
    wp.cell(i,1,n)
    if a: wp.cell(i,2,f"=SUMIFS({PB},{PC},{b},{PD},{a})"); wp.cell(i,3,f"=COUNTIFS({PC},{b},{PD},{a})")
    else: wp.cell(i,2,f"=SUMIFS({PB},{PC},{b})"); wp.cell(i,3,f"=COUNTIFS({PC},{b})")
    wp.cell(i,4,f"=B{i}/$B${T}"); wp.cell(i,2).number_format="$#,##0.00"; wp.cell(i,4).number_format="0.0%"
wp[f"A{T}"]="Total"; wp[f"B{T}"]=f"=SUM(B3:B{T-1})"; wp[f"C{T}"]=f"=SUM(C3:C{T-1})"; wp[f"D{T}"]=f"=SUM(D3:D{T-1})"; wp[f"B{T}"].number_format="$#,##0.00"; wp[f"D{T}"].number_format="0.0%"
for r in range(3,T+1):
    for j in range(1,6): wp.cell(r,j).alignment=ctr; wp.cell(r,j).border=box
for r in range(3,T): wp.cell(r,5).value=None
wp.conditional_formatting.add(f"E3:E{T-1}",DataBarRule(start_type="num",start_value=0,end_type="num",end_value=1,color="2E7D32"))
for r in range(3,T): wp.cell(r,5).value=f"=D{r}"; wp.cell(r,5).number_format=';;;'
for r,x in zip(range(3,T),SLOTS): wp.cell(r,1).fill=fill(HUEFILL[x["hue"]])
wp[f"A{T}"].font=Font(bold=True); wp[f"B{T}"].font=Font(bold=True)
wp["A9"]="All payments"; wp["A9"].font=Font(bold=True,size=13,color=NAVY)
for j,h in enumerate(["Date","Amount","Bank","Account (ending)","Likely settles","In Monarch?","My call","My notes"],1):
    c=wp.cell(10,j,h); c.font=hdr_font; c.fill=hdr_fill; c.alignment=ctr; c.border=box
for i,x in enumerate(PY,11):
    row=[dt.date.fromisoformat(x["date"]),x["amount"],x["bank"],x["account"],x["settles"],x["in_monarch"],x["call"],x["note"]]
    for j,v in enumerate(row,1):
        c=wp.cell(i,j,v); c.alignment=left if j==8 else ctr; c.border=box
for r in range(11,N+1):
    wp.cell(r,1).number_format="m/d/yyyy"; wp.cell(r,2).number_format="$#,##0.00"
    for j in range(1,9): wp.cell(r,j).alignment=left if j==8 else ctr
for col,w in zip("ABCDEFGH",[14,13,14,17,40,14,12,40]): wp.column_dimensions[col].width=w
wp.column_dimensions["A"].width=20
dv(wp,BANKQ,f"C11:C{N}"); dv(wp,ENDQ,f"D11:D{N}"); dv(wp,'"Yes,Not yet"',f"F11:F{N}"); dv(wp,'"Confirmed,Question,Problem"',f"G11:G{N}")
acct_cf(wp,"C","D",11,N)
wp.conditional_formatting.add(f"F11:F{N}",CellIsRule(operator="equal",formula=['"Not yet"'],fill=fill(ORANGE)))
wp.conditional_formatting.add(f"G11:G{N}",CellIsRule(operator="equal",formula=['"Confirmed"'],fill=fill(GREEN)))
wp.conditional_formatting.add(f"G11:G{N}",CellIsRule(operator="equal",formula=['"Question"'],fill=fill(YELLOW)))
wp.conditional_formatting.add(f"G11:G{N}",CellIsRule(operator="equal",formula=['"Problem"'],fill=fill(RED)))
wp.freeze_panes="A11"
# ---- Alerts
CD=f"Charges!$D$2:$D${N}"; CF=f"Charges!$F$2:$F${N}"; CE=f"Charges!$E$2:$E${N}"; CJ=f"Charges!$J$2:$J${N}"; CA=f"Charges!$A$2:$A${N}"
PF=f"Payments!$F$11:$F${N}"; PG=f"Payments!$G$11:$G${N}"; PBq=f"Payments!$B$11:$B${N}"
wa["A1"]='="Alerts · "&COUNTIFS(A3:A6,"Critical",D3:D6,">0")&" critical, "&COUNTIFS(A3:A6,"Warning",D3:D6,">0")&" warning, "&COUNTIFS(A3:A6,"Info",D3:D6,">0")&" info"'
wa["A1"].font=Font(bold=True,size=14,color=NAVY)
for j,h in enumerate(["Level","Item","What it means","Amount","What to do"],1):
    c=wa.cell(2,j,h); c.font=hdr_font; c.fill=hdr_fill; c.alignment=ctr
rows=[
("Critical","Charges with no payment marked",f'=COUNTIF({CF},"Unpaid")&" of "&COUNTA({CA})&" {P["month"]} charges are marked Unpaid."',f'=SUMIFS({CD},{CF},"Unpaid")',"Set Paid? and Date paid on Charges as you confirm each one."),
("Warning","Pending charges",f'=COUNTIF({CE},"Pending")&IF(COUNTIF({CE},"Pending")=1," charge is pending and can change when it posts."," charges are pending and can change when they post.")',f'=SUMIFS({CD},{CE},"Pending")',"Review them once they post."),
("Warning","Rows you flagged",f'=COUNTIF({CJ},"Dispute")+COUNTIF({CJ},"Question")+COUNTIF({PG},"Question")+COUNTIF({PG},"Problem")&" rows are marked Question, Dispute or Problem."',f'=SUMIFS({CD},{CJ},"Dispute")+SUMIFS({CD},{CJ},"Question")+SUMIFS({PBq},{PG},"Question")+SUMIFS({PBq},{PG},"Problem")',"Follow up on each flagged row."),
("Info","Payments waiting to sync to Monarch",f'=COUNTIF({PF},"Not yet")&" recorded payments have not reached Monarch yet. Its balance drops by this amount once they sync."',f'=SUMIFS({PBq},{PF},"Not yet")',"No action needed. Set In Monarch? to Yes once they appear."),
]
LV={"Critical":("C62828","FDECEA"),"Warning":("E65100","FFF3E0"),"Info":("1565C0","E3F2FD")}
for i,r in enumerate(rows,3):
    for j,v in enumerate(r,1):
        c=wa.cell(i,j,v); c.alignment=left if j in (3,5) else ctr; c.border=box
    wa.cell(i,4).number_format="$#,##0.00"
    wa.cell(i,1).font=Font(bold=True,color="FFFFFF"); wa.cell(i,1).fill=PatternFill("solid",fgColor=LV[r[0]][0]); wa.cell(i,2).alignment=left
    for j in (2,3,4,5): wa.cell(i,j).fill=PatternFill("solid",fgColor=LV[r[0]][1])
for col,w in zip("ABCDE",[12,36,60,14,52]): wa.column_dimensions[col].width=w
for r in range(3,7): wa.row_dimensions[r].height=34
wa.sheet_view.showGridLines=False
# ---- Summary
ws.sheet_view.showGridLines=False
ws["B2"]=f"Apple Card · {P['month']} 1–{_day(_AS)}, {_AS[:4]}"; ws["B2"].font=Font(bold=True,size=16,color=NAVY)
ws["B3"]=f"Pulled from Monarch and your Apple payment emails on {P['abbr']} {_day(_AS)}. Charges are shown as positive amounts. Use the 'My call' dropdown and notes on the Charges and Payments tabs."
ws["B3"].alignment=Alignment(wrap_text=True,vertical="top"); ws.merge_cells("B3:F3"); ws.row_dimensions[3].height=36
for j,h in enumerate(["Charges","Payments made","Net added to balance","Owed now","Unpaid charges"],2):
    c=ws.cell(5,j,h); c.font=hdr_font; c.fill=hdr_fill; c.alignment=ctr
ws["B6"]=f"=SUM(Charges!D2:D{N})"; ws["C6"]=f"=SUM(Payments!B11:B{N})"; ws["D6"]="=B6-C6"; ws["E6"]=D["owed_now"]; ws["F6"]=f'=SUMIFS({CD},{CF},"Unpaid")'
for c in "BCDEF": ws[f"{c}6"].number_format="$#,##0.00"; ws[f"{c}6"].alignment=ctr; ws[f"{c}6"].font=Font(bold=True,size=13); ws[f"{c}6"].border=box
ws["E6"].fill=PatternFill("solid",fgColor="FFF9C4")
ws["G6"]="← type the Monarch balance here"; ws["G6"].font=Font(italic=True,color="888888")
ws["B8"]="Where the charges went"; ws["B8"].font=Font(bold=True,size=13,color=NAVY)
for j,h in enumerate(["Category","Charges","Count","Share","Bar"],2):
    c=ws.cell(9,j,h); c.font=hdr_font; c.fill=hdr_fill; c.alignment=ctr
cats=sorted({x["category"] for x in CH},key=lambda k:-sum(x["amount"] for x in CH if x["category"]==k))
r0=10
for i,k in enumerate(cats):
    r=r0+i; ws.cell(r,2,k)
    ws.cell(r,3,f"=SUMIFS({CD},Charges!$C$2:$C${N},B{r})"); ws.cell(r,4,f"=COUNTIFS(Charges!$C$2:$C${N},B{r})"); ws.cell(r,5,f"=C{r}/$C${r0+len(cats)}"); ws.cell(r,6,f"=E{r}")
    ws.cell(r,3).number_format="$#,##0.00"; ws.cell(r,5).number_format="0.0%"; ws.cell(r,6).number_format=';;;'
    for j in range(2,7): ws.cell(r,j).alignment=ctr; ws.cell(r,j).border=box
rt=r0+len(cats); ws.cell(rt,2,"Total"); ws.cell(rt,3,f"=SUM(C{r0}:C{rt-1})"); ws.cell(rt,4,f"=SUM(D{r0}:D{rt-1})"); ws.cell(rt,5,f"=SUM(E{r0}:E{rt-1})")
ws.cell(rt,3).number_format="$#,##0.00"; ws.cell(rt,5).number_format="0.0%"
for j in range(2,7): ws.cell(rt,j).font=Font(bold=True); ws.cell(rt,j).alignment=ctr; ws.cell(rt,j).border=box
ws.conditional_formatting.add(f"F{r0}:F{rt-1}",DataBarRule(start_type="num",start_value=0,end_type="num",end_value=1,color="3B6EA5"))
rp=rt+2; ws.cell(rp,2,"Where the payments came from").font=Font(bold=True,size=13,color=NAVY)
for j,h in enumerate(["Paid from","Amount","Count","Share","Bar"],2):
    c=ws.cell(rp+1,j,h); c.font=hdr_font; c.fill=hdr_fill; c.alignment=ctr
sa=[(x["label"].replace(" · "," · ending ") if x["ending"] else x["label"],'"'+x["bank"]+'"',('"'+x["ending"]+'"') if x["ending"] else None,HUEFILL[x["hue"]]) for x in SLOTS]
ra=rp+2
for i,(n,b,a,col) in enumerate(sa):
    r=ra+i; ws.cell(r,2,n).fill=fill(col)
    if a: ws.cell(r,3,f"=SUMIFS({PBq.replace('Payments!','Payments!')},Payments!$C$11:$C${N},{b},Payments!$D$11:$D${N},{a})"); ws.cell(r,4,f"=COUNTIFS(Payments!$C$11:$C${N},{b},Payments!$D$11:$D${N},{a})")
    else: ws.cell(r,3,f"=SUMIFS({PBq},Payments!$C$11:$C${N},{b})"); ws.cell(r,4,f"=COUNTIFS(Payments!$C$11:$C${N},{b})")
    ws.cell(r,5,f"=C{r}/$C${ra+NS}"); ws.cell(r,6,f"=E{r}"); ws.cell(r,3).number_format="$#,##0.00"; ws.cell(r,5).number_format="0.0%"; ws.cell(r,6).number_format=';;;'
    for j in range(2,7): ws.cell(r,j).alignment=ctr; ws.cell(r,j).border=box
rt2=ra+NS; ws.cell(rt2,2,"Total"); ws.cell(rt2,3,f"=SUM(C{ra}:C{rt2-1})"); ws.cell(rt2,4,f"=SUM(D{ra}:D{rt2-1})"); ws.cell(rt2,5,f"=SUM(E{ra}:E{rt2-1})")
ws.cell(rt2,3).number_format="$#,##0.00"; ws.cell(rt2,5).number_format="0.0%"
for j in range(2,7): ws.cell(rt2,j).font=Font(bold=True); ws.cell(rt2,j).alignment=ctr; ws.cell(rt2,j).border=box
ws.conditional_formatting.add(f"F{ra}:F{rt2-1}",DataBarRule(start_type="num",start_value=0,end_type="num",end_value=1,color="2E7D32"))
rr=rt2+2; ws.cell(rr,2,"Your review so far").font=Font(bold=True,size=13,color=NAVY)
for j,h in enumerate(["List","OK","Question","Dispute","Not reviewed"],2):
    c=ws.cell(rr+1,j,h); c.font=hdr_font; c.fill=hdr_fill; c.alignment=ctr
ws.cell(rr+2,2,"Charges"); ws.cell(rr+2,3,f'=COUNTIF({CJ},"OK")'); ws.cell(rr+2,4,f'=COUNTIF({CJ},"Question")'); ws.cell(rr+2,5,f'=COUNTIF({CJ},"Dispute")'); ws.cell(rr+2,6,f"=COUNTA({CA})-SUM(C{rr+2}:E{rr+2})")
ws.cell(rr+3,2,"Payments"); ws.cell(rr+3,3,f'=COUNTIF({PG},"Confirmed")'); ws.cell(rr+3,4,f'=COUNTIF({PG},"Question")'); ws.cell(rr+3,5,f'=COUNTIF({PG},"Problem")'); ws.cell(rr+3,6,f"=COUNTA(Payments!$A$11:$A${N})-SUM(C{rr+3}:E{rr+3})")
for r in (rr+2,rr+3):
    for j in range(2,7): ws.cell(r,j).alignment=ctr; ws.cell(r,j).border=box
rm=rr+5; ws.cell(rm,2,"Check the math").font=Font(bold=True,size=13,color=NAVY)
items=[("Owed now (Monarch balance)","=E6"),(f"Charges, {P['abbr']} 1–{_day(_last(CH))}","=B6"),(f"Payments, {P['abbr']} 1–{_day(_last(PY))}","=C6"),("Less: payments Monarch hasn't posted yet",f'=SUMIFS({PBq},{PF},"Not yet")')]
for i,(a,f) in enumerate(items,1):
    ws.cell(rm+i,2,a); ws.cell(rm+i,3,f); ws.cell(rm+i,3).number_format="$#,##0.00"; ws.cell(rm+i,3).alignment=ctr
ws.cell(rm+5,2,f"Implied owed on {P['abbr']} 1").font=Font(bold=True); ws.cell(rm+5,3,f"=C{rm+1}-C{rm+2}+C{rm+3}-C{rm+4}"); ws.cell(rm+5,3).number_format="$#,##0.00"; ws.cell(rm+5,3).font=Font(bold=True); ws.cell(rm+5,3).alignment=ctr
for col,w in zip("ABCDEFG",[3,40,18,22,22,16,34]): ws.column_dimensions[col].width=w
from openpyxl.worksheet.properties import PageSetupProperties
for w in (ws,wc,wp,wa):
    w.sheet_properties.pageSetUpPr=PageSetupProperties(fitToPage=True); w.page_setup.fitToWidth=1; w.page_setup.fitToHeight=0; w.page_setup.orientation="landscape"
wc.print_area=f"A1:K{len(CH)+1}"; wp.print_area=f"A1:H{len(PY)+10}"
os.makedirs(os.path.dirname(os.path.abspath(OUT)),exist_ok=True)
if not RECALC:
    wb.save(OUT); print("saved (formulas not recalculated):",OUT)
else:
    soffice=shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice: sys.exit("LibreOffice (soffice) not found. Install it or pass --no-recalc.")
    with tempfile.TemporaryDirectory() as t:
        raw=os.path.join(t,"raw.xlsx"); wb.save(raw)
        subprocess.run([soffice,"--headless","--calc","--convert-to","xlsx:Calc MS Excel 2007 XML","--outdir",os.path.join(t,"o"),raw],check=True,capture_output=True,timeout=180)
        shutil.copyfile(os.path.join(t,"o","raw.xlsx"),OUT)
    print("saved and recalculated:",OUT)

log.info("built workbook %s", OUT); runlog.event("build_xlsx", out=OUT)
