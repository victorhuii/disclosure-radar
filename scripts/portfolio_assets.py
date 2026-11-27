"""Reproducible evidence figures from checked-in records; not UI screenshots."""
from datetime import date,datetime
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/assets';OUT.mkdir(parents=True,exist_ok=True)
refs=json.loads((ROOT/'data/reference-excerpts.json').read_text())
returns=json.loads((ROOT/'data/performance.json').read_text())
managers={r['id']:r for r in json.loads((ROOT/'data/managers.json').read_text())}
INK='#24323a';MUTED='#64747c';ACCENT='#245769';LINE='#dce4e6';BG='#fbfcfc'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':13,'text.color':INK,'axes.labelcolor':INK,'xtick.color':MUTED,'ytick.color':INK,'axes.edgecolor':LINE,'svg.fonttype':'none'})

def save(fig,name):
 for ext in ('png','svg'):
  target=OUT/f'{name}.{ext}';fig.savefig(target,facecolor=BG,dpi=160)
  if ext=='svg':target.write_text('\n'.join(line.rstrip() for line in target.read_text().splitlines())+'\n')
 plt.close(fig)

def base(title,subtitle):
 fig=plt.figure(figsize=(10,6.25),facecolor=BG)
 fig.text(.07,.90,'DISCLOSURE RADAR',size=11,color=ACCENT,weight='bold')
 fig.text(.07,.81,title,size=24,weight='medium')
 fig.text(.07,.75,subtitle,size=12,color=MUTED)
 return fig

fig=plt.figure(figsize=(8,4),facecolor=BG)
fig.text(.065,.86,'INVESTMENT RESEARCH / LOCAL APP',size=10,color=ACCENT,weight='bold')
fig.text(.065,.68,'Disclosure Radar',size=36,weight='medium')
fig.text(.065,.56,'Sourced holdings. Comparable reported returns.',size=15,color=MUTED)
for x,number,label in [(.065,str(len(managers)),'tracked filers'),(.37,str(sum(len(r['holdings']) for r in refs)),'excerpt positions'),(.68,str(len(returns)),'return records')]:
 fig.text(x,.34,number,size=30,color=ACCENT)
 fig.text(x,.25,label,size=12,color=MUTED)
fig.text(.065,.10,'Python / SQLite / JavaScript     ·     Delayed public disclosures',size=10,color=MUTED)
save(fig,'cover')

rows=sorted([r for r in returns if r['start_date']=='2025-01-01' and r['metric']=='fund_nav_return' and r['fee_basis']=='net' and r['currency']=='USD'],key=lambda r:r['return_pct'],reverse=True)
fig=base('Reported returns, same basis','2025 full year · fund NAV · USD · net of fees · 2 of 4 tracked filers')
ax=fig.add_axes([.34,.30,.53,.34],facecolor=BG)
labels=['Pershing Square\nHoldings NAV' if r['manager_id']=='pershing' else 'Greenlight Capital\nPartnerships' for r in rows]
ax.barh(labels,[r['return_pct'] for r in rows],height=.40,color=ACCENT)
ax.invert_yaxis();ax.set_xlim(0,25);ax.set_xticks([0,5,10,15,20,25],labels=['0%','5%','10%','15%','20%','25%'])
ax.tick_params(axis='y',length=0,pad=18);ax.tick_params(axis='x',length=0)
for i,r in enumerate(rows):ax.text(r['return_pct']+.5,i,f"{r['return_pct']:.1f}%",va='center',size=14)
for spine in ax.spines.values():spine.set_visible(False)
ax.set_axisbelow(True);ax.grid(axis='x',color=LINE,lw=.6)
fig.text(.07,.16,'Sources: cited annual report / manager letter in data/performance.json.',size=11,color=MUTED)
fig.text(.07,.10,'Vehicle returns do not measure personal profits or the complete 13F book.',size=11,color=MUTED)
save(fig,'reported-returns')

fig=base('A deliberately small holdings excerpt','September 30, 2026 · shown positions / provider-reported position count')
ordered=sorted(refs,key=lambda r:r['manager_id'])
ax=fig.add_axes([.25,.29,.57,.37],facecolor=BG)
names={'berkshire':'Berkshire','greenlight':'Greenlight','pershing':'Pershing','thirdpoint':'Third Point'}
counts=[r['reported_positions'] for r in ordered]
ax.barh([names[r['manager_id']] for r in ordered],counts,height=.48,color='#e6edef')
ax.barh(range(len(ordered)),[len(r['holdings']) for r in ordered],height=.48,color=ACCENT)
ax.invert_yaxis();ax.set_xlim(0,max(counts)+8);ax.set_xticks([]);ax.tick_params(axis='y',length=0,pad=15)
for i,r in enumerate(ordered):ax.text(counts[i]+1,i,f"{len(r['holdings'])} / {counts[i]}",va='center',size=13)
for spine in ax.spines.values():spine.set_visible(False)
fig.text(.07,.17,'DATAROMA reference excerpts · first 3 holdings + up to 2 activity rows.',size=11,color=MUTED)
fig.text(.07,.10,'Row counts only. This does not show portfolio weights or inferred trades.',size=11,color=MUTED)
save(fig,'excerpt-coverage')

period=refs[0]['period_end'];retrieved=refs[0]['retrieved_at'];capture=datetime.fromisoformat(retrieved).date()
days=(capture-date.fromisoformat(period)).days
fig=base('Three dates, different meanings','Retrieving a record does not change the date of its underlying holdings.')
ax=fig.add_axes([0,0,1,1]);ax.set_axis_off()
for x,title,value,note in [(.07,'Holdings date',period,'Quarter-end stock snapshot'),(.38,'Filing date','Unavailable','Not supplied by reference'),(.69,'Retrieved date',capture.isoformat(),'UTC capture; not a trade')]:
 ax.add_patch(FancyBboxPatch((x,.40),.25,.23,boxstyle='round,pad=0.012,rounding_size=0.008',edgecolor=LINE,facecolor='white'))
 ax.text(x+.015,.58,title,color=MUTED,size=12)
 ax.text(x+.015,.50,value,color=ACCENT,size=17)
 ax.text(x+.015,.43,note,color=MUTED,size=9.5)
fig.text(.07,.27,f'{days} calendar days between the holdings date and this saved retrieval.',size=15)
fig.text(.07,.17,'Execution date and purchase price cannot be recovered from this excerpt.',size=11,color=MUTED)
fig.text(.07,.10,'Figure generated from data/reference-excerpts.json; source links in each record.',size=11,color=MUTED)
save(fig,'disclosure-timing')
print('Generated 4 PNG and 4 SVG evidence figures in',OUT)
