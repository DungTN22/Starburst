"""Overlay actual-paper vector curves with locally reproduced numerical curves.

No reference curve is fitted to local output. Axis calibration uses printed ticks
and vector grid lines. Geometric distances do not imply paired configurations.
"""
from inspect_sources import ROOT,PAPER,vectors,forms,verify_paper
from collections import Counter,defaultdict
import argparse,hashlib,json,re,sys,time
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path
import fitz
import numpy as np
import pandas as pd
from pypdf import PdfReader
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
sys.path.insert(0,str(ROOT))
from reproduction.figure_checks import require_matplotlib_panel_alignment

OUT=ROOT/'reproduction/report/overlays'
NUM=re.compile(r'^[\-−]?\d+(?:\.\d+)?$')
COLORS={'blue':(0.1215686275,0.4666666667,0.7058823529),'orange':(1.,0.4980392157,0.0549019608),'green':(0.1725490196,0.6274509804,0.1725490196),'red':(0.8392156863,0.1529411765,0.1568627451),'purple':(0.5803921569,0.4039215686,0.7411764706),'brown':(0.5490196078,0.337254902,0.2941176471),'black':(0.,0.,0.)}
LABELS={
 7:dict(blue='No-Wait',orange='Constant-Wait',green='Constant-Wait + No-SJ',red='Starburst',purple='Starburst (No-TE)'),
 8:dict(orange='Constant-Wait',green='Constant-Wait + No-SJ',red='Starburst',purple='Starburst (No-TE)'),
 9:dict(blue='No-Wait',orange='Constant-Wait',green='Runtime-Wait',brown='Resource-Wait',purple='Star-Wait',red='Compute-Wait'),
 10:dict(blue='Star-Wait',orange='Constant-Wait',green='Runtime-Wait',brown='Resource-Wait',purple='Star-Wait',red='Compute-Wait'),
 11:dict(blue='No-Wait',orange='Constant-Wait',purple='Star-Wait',red='Compute-Wait'),
 12:dict(blue='Constant-Wait',orange='Star-Wait',red='Compute-Wait'),
 13:dict(blue='Constant-Wait',green='Starburst (No-TE)',orange='Starburst'),
 14:dict(blue='No-Wait',orange='Constant-Wait',red='Starburst'),
 15:dict(blue='CV=1',orange='CV=2',green='CV=4',red='CV=8',purple='No-Wait',black='No-Wait'),
 16:dict(blue='FCFS / Best-fit',orange='SJF / First-fit',green='EDF')}

def color_name(rgb):
    names=list(COLORS);ds=[np.linalg.norm(np.asarray(rgb)-COLORS[k]) for k in names]
    i=int(np.argmin(ds));return names[i] if ds[i]<.02 else None

def calibrate(path,paths):
    doc=fitz.open(path);page=doc[0];height=page.rect.height
    words=[w for w in page.get_text('words') if NUM.match(w[4])]
    counts=Counter(p['rect'] for p in paths if p['rect'] and color_name(p['color']) and len(p['points'])>2)
    boxes=sorted([r for r,n in counts.items() if r[2]>100 and r[3]>70],key=lambda r:r[0])
    panels=[]
    for box in boxes:
        x0,y0,w,h=box;gx=[];gy=[]
        for p in paths:
            if p['rect']!=box or len(p['points'])!=2:continue
            c=p['color']
            if max(c)-min(c)>1e-5 or not .3<c[0]<.9:continue
            (a,b),(c,d)=p['points']
            if abs(a-c)<1e-6 and abs(abs(d-b)-h)<1e-3:gx.append(a)
            if abs(b-d)<1e-6 and abs(abs(c-a)-w)<1e-3:gy.append(b)
        gx=sorted(set(gx));gy=sorted(set(gy))
        xwords=sorted([z for z in words if x0-2<=(z[0]+z[2])/2<=x0+w+2 and y0-28<=height-(z[1]+z[3])/2<=y0-2],key=lambda z:z[0])
        ywords=sorted([z for z in words if x0-55<=z[2]<=x0-2 and y0-4<=height-(z[1]+z[3])/2<=y0+h+4],key=lambda z:-(z[1]+z[3])/2)
        xv=[float(z[4].replace('−','-')) for z in xwords];yv=[float(z[4].replace('−','-')) for z in ywords]
        if len(gx)!=len(xv) or len(gy)!=len(yv):raise ValueError(f'Tick/grid mismatch {path.name} {box}: x{gx}/{xv} y{gy}/{yv}')
        assert len(gx)>=2 and len(gy)>=2
        xc=np.polyfit(gx,xv,1);yc=np.polyfit(gy,yv,1)
        assert np.max(abs(np.polyval(xc,gx)-xv))<1e-6
        assert np.max(abs(np.polyval(yc,gy)-yv))<1e-6
        panels.append(dict(box=box,xc=xc,yc=yc,xlim=np.polyval(xc,[x0,x0+w]),ylim=np.polyval(yc,[y0,y0+h]),xticks=xv,yticks=yv))
    return panels

def extract(path):
    r=PdfReader(path)
    stream=r.pages[0]['/Resources']['/XObject']['/Ref'].get_object() if '/Ref' in r.pages[0]['/Resources'].get('/XObject',{}) else r.pages[0].get_contents()
    paths=vectors(stream,r);panels=calibrate(path,paths)
    for panel in panels:
        box=panel['box'];x0,y0,w,h=box;series=[];seen=defaultdict(int)
        for p in paths:
            if p['rect']!=box:continue
            color=color_name(p['color']);v=p['points']
            if color is None:continue
            inside=(v[:,0]>=x0-1e-5)&(v[:,0]<=x0+w+1e-5)&(v[:,1]>=y0-1e-5)&(v[:,1]<=y0+h+1e-5)
            if not inside.any() or len(v)<2:continue
            # Exclude marker symbols/legend samples; data curves span multiple x coordinates.
            if np.ptp(v[:,0])<w*.015:continue
            if len(v)<=3 and np.ptp(v[:,1])>1e-5:continue
            key=(color,bool(p['dash']));seen[key]+=1
            series.append(dict(key=(color,bool(p['dash']),seen[key]),color=color,dashed=bool(p['dash']),xy=np.column_stack([np.polyval(panel['xc'],v[:,0]),np.polyval(panel['yc'],v[:,1])]),pdf_points=v))
        panel['series']=series
    return panels

def local7(dataset):
    path=ROOT/('reproduction/report/evidence/figure7_helios_summary.csv' if dataset=='helios' else 'reproduction/report/fig07_philly_local/summary.csv')
    df=pd.read_csv(path);cols=['savings_usd_notebook','savings_pct_notebook','avg_jct','cluster_utilization'];out=[]
    denom=float(df.savings_usd_notebook.max())
    for i,col in enumerate(cols):
        ss=[]
        for name,g in df.groupby('policy',sort=False):
            if i<2 and name=='No-Wait':continue
            color=next(k for k,v in LABELS[7].items() if v==name);g=g.sort_values('system_load');y=g[col].to_numpy()
            if i==0:y=y/denom
            ss.append(dict(key=(color,False,1),color=color,dashed=False,xy=np.column_stack([g.system_load,y])))
        out.append(dict(series=ss))
    return out,path,denom

def local8(dataset):
    path=ROOT/'reproduction/report/fig08_fresh/figure8_summary.csv'
    df=pd.read_csv(path);assert len(df)==153;df=df[df.dataset==dataset];assert len(df)==(73 if dataset=='helios' else 80);series=[]
    for label,g in df.groupby('label',sort=False):
        color=next(k for k,v in LABELS[8].items() if v==label)
        g=g.sort_values('waiting_factor')
        series.append(dict(key=(color,False,1),color=color,dashed=False,xy=g[['avg_jct','normalized_cloud_cost']].to_numpy()))
    return [dict(series=series)],path

# Explicit paper form mapping is verified against captions on PDF pages 10–14.
SPECS=[
 (7,'helios','Im12',None),(7,'philly','Im13',None),
 (8,'helios_fresh','Im15',None),(8,'philly_fresh','Im14',None),
 (9,'waiting_policies','Im16','fig09_local/figures/evaluation/waiting_policies_ablation.pdf'),
 (10,'waiting_policies','Im17','fig10_local/figures/evaluation/waiting_policy_pareto.pdf'),
 (10,'oo','Im18','fig10_local/figures/evaluation/loop_pareto.pdf'),
 (11,'oo','Im19','fig11_local/figures/evaluation/ablate_loop.pdf'),
 (12,'wait_p90','Im20','fig12_local/figures/evaluation/helios_90.pdf'),
 (12,'wait_p99','Im21','fig12_local/figures/evaluation/helios_99.pdf'),
 (12,'jct_p90','Im22','fig12_local/figures/evaluation/helios_90_jct.pdf'),
 (12,'jct_p99','Im23','fig12_local/figures/evaluation/helios_99_jct.pdf'),
 (13,'helios','Im24','fig13_local/helios/figures/evaluation/helios_budget.pdf'),
 (13,'philly','Im25','fig13_local/philly/figures/evaluation/philly_budget.pdf'),
 (14,'data_gravity','Im26','fig14_local/figures/evaluation/data_gravity.pdf'),
 (15,'burstiness','Im27','fig15_local/figures/evaluation/burst.pdf'),
 (16,'scheduling','Im28','fig16_local/scheduling/figures/evaluation/sched_alg_pareto.pdf'),
 (16,'binpacking','Im29','fig16_local/binpacking/figures/evaluation/binpack_pareto.pdf')]

def distance_to_polyline(point,vertices,scale):
    a=vertices[:-1]/scale;b=vertices[1:]/scale;q=point/scale;ab=b-a;den=(ab*ab).sum(1)
    t=np.clip(np.divide(((q-a)*ab).sum(1),den,out=np.zeros_like(den),where=den>0),0,1)
    ds=np.linalg.norm(a+t[:,None]*ab-q,axis=1);return float(ds.min())

def clipped_for_display(xy,xlim,ylim):
    """Clip drawn segments explicitly; retain untouched vertices in source CSV."""
    output=[]
    for a,b in zip(xy[:-1],xy[1:]):
        delta=b-a;lo=0.;hi=1.;accept=True
        for p,q in [(-delta[0],a[0]-xlim[0]),(delta[0],xlim[1]-a[0]),(-delta[1],a[1]-ylim[0]),(delta[1],ylim[1]-a[1])]:
            if abs(p)<1e-15:
                if q<0:accept=False;break
            else:
                r=q/p
                if p<0:lo=max(lo,r)
                else:hi=min(hi,r)
                if lo>hi:accept=False;break
        if accept:
            start=a+lo*delta;end=a+hi*delta
            if output and np.allclose(output[-1],start,rtol=0,atol=1e-12):output.append(end)
            else:
                if output:output.append([np.nan,np.nan])
                output.extend([start,end])
    return np.asarray(output) if output else np.empty((0,2))

def run(spec):
    clock_start=time.perf_counter();started=datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
    number,name,form,localrel=spec;dest=OUT/f'fig{number:02}_{name}';dest.mkdir(parents=True,exist_ok=True)
    refpath=ROOT/f'reproduction_results/paper_reference/forms/{form}.pdf';paper=extract(refpath)
    if number==7:local,localpath,denom=local7(name)
    elif number==8:local,localpath=local8(name.split('_')[0]);denom=None
    else:localpath=ROOT/'reproduction/report'/localrel;local=extract(localpath);denom=None
    assert len(paper)==len(local),(name,len(paper),len(local))
    n=len(paper);fig,axs=plt.subplots(1,n,figsize=(7 if n==1 else 5*n,4.6 if n==1 else 4),squeeze=False);axs=axs[0]
    fig.subplots_adjust(left=.13 if n==1 else .055,right=.98,bottom=.23 if n==1 else .21,top=.67 if n==1 else .73,wspace=.28)
    rows=[];summaries=[];handles={};cal=[]
    for i,(ref,loc,ax) in enumerate(zip(paper,local,axs)):
        refmap={s['key']:s for s in ref['series']};locmap={s['key']:s for s in loc['series']}
        if set(refmap)!=set(locmap):raise ValueError(f'Series mismatch {number}/{name}/{i}: {list(refmap)} vs {list(locmap)}')
        for key,r in refmap.items():
            l=locmap[key];color=r['color'];label=LABELS[number].get(color,color)
            if number==10 and name=='waiting_policies' and color=='blue':label='Resource-Wait'
            if number==11 and color=='purple':label='Star-Wait'
            if number==16:label=({'blue':'FCFS','orange':'SJF','green':'EDF'} if name=='scheduling' else {'blue':'Best-fit','orange':'First-fit'}).get(color,color)
            variant=''
            if number in (10,11) and (name=='oo'):variant=' / No-OO' if key[1] else ' / OO'
            if number==11 and color=='blue':variant=''
            if number==12:variant=' / percentile' if key[1] else ' / mean'
            if number==14:variant=' / DG' if key[1] else ' / No-DG'
            label+=variant
            # Source is encoded by linestyle, with a secondary marker for experimental variants.
            lc=clipped_for_display(l['xy'],ref['xlim'],ref['ylim']);rc=clipped_for_display(r['xy'],ref['xlim'],ref['ylim'])
            ax.plot(lc[:,0],lc[:,1],color=COLORS[color],lw=1.6,ls='-',marker='o' if key[1] else None,ms=2,markevery=max(1,len(lc)//12),alpha=.8)
            ax.plot(rc[:,0],rc[:,1],color=COLORS[color],lw=1.4,ls='--',zorder=4,marker='x' if key[1] else None,ms=3,markevery=max(1,len(rc)//12))
            handles[label]=Line2D([],[],color=COLORS[color],marker='o' if key[1] else None,lw=1.5,label=label)
            scale=np.asarray([np.ptp(ref['xlim']),np.ptp(ref['ylim'])]);inside=((l['xy']>=np.array([ref['xlim'][0],ref['ylim'][0]])-1e-8)&(l['xy']<=np.array([ref['xlim'][1],ref['ylim'][1]])+1e-8)).all(1)
            ds=[distance_to_polyline(q,r['xy'],scale) for q in l['xy'][inside]]
            rinside=((r['xy']>=np.array([ref['xlim'][0],ref['ylim'][0]])-1e-8)&(r['xy']<=np.array([ref['xlim'][1],ref['ylim'][1]])+1e-8)).all(1)
            reverse=[distance_to_polyline(q,l['xy'],scale) for q in r['xy'][rinside]]
            summaries.append(dict(panel=i+1,series=label,local_vertices=len(l['xy']),paper_vertices=len(r['xy']),in_frame_local_vertices=int(inside.sum()),max_normalized_geometric_distance=max(ds,default=None),median_normalized_geometric_distance=float(np.median(ds)) if ds else None,max_paper_to_local_distance=max(reverse,default=None),symmetric_vertex_to_polyline_distance=max(ds+reverse,default=None)))
            for source,s in [('paper',r),('local',l)]:
                for j,(x,y) in enumerate(s['xy']):rows.append(dict(panel=i+1,series=label,source=source,vertex=j,x=x,y=y))
        ax.set_xlim(ref['xlim']);ax.set_ylim(ref['ylim']);ax.set_xticks(ref['xticks']);ax.set_yticks(ref['yticks']);ax.grid(alpha=.25)
        ax.set_xlabel('System load' if number in (7,9,11,12,14,15) else 'Average JCT (hours)')
        if number==7:yl=['Normalized savings','Savings (%)','Average JCT (hours)','GPU utilization'][i]
        elif number in (9,11,14,15):yl='Normalized savings' if i==0 else 'Average JCT (hours)'
        elif number==12:yl='Waiting time (hours)' if name.startswith('wait') else 'JCT (hours)'
        else:yl='Normalized cloud cost'
        ax.set_ylabel(yl);ax.set_title(f'({chr(97+i)})',loc='left',fontsize=10)
        cal.append(dict(panel=i+1,reference_form=form,xcoef=ref['xc'].tolist(),ycoef=ref['yc'].tolist(),xlimits=ref['xlim'].tolist(),ylimits=ref['ylim'].tolist()))
    fig.suptitle(f'Figure {number} / {name.replace("_"," ")} — paper vs local',fontsize=12,y=.98)
    hs=list(handles.values());fig.legend(handles=hs,loc='upper center',bbox_to_anchor=(.5,.90),ncol=min(2 if n==1 else 4,len(hs)),fontsize=8,frameon=False)
    footer='Solid: local simulation | Dashed: actual paper PDF\nCircles/crosses distinguish experimental variants' if n==1 else 'Solid: local simulation | Dashed: actual paper PDF | Circles/crosses distinguish experimental variants'
    fig.text(.5,.055 if n==1 else .045,footer,ha='center',fontsize=8)
    if number==8:fig.text(.5,.005,'Fresh simulation: Helios 73/73 and Philly 80/80 configurations; all checkpoints audited',ha='center',fontsize=7)
    require_matplotlib_panel_alignment(fig,dest/'alignment.json')
    fig.savefig(dest/'overlay.png',dpi=300)
    fig.savefig(dest/'overlay.pdf')
    fig.savefig(dest/'overlay.svg')
    plt.close(fig)
    pd.DataFrame(rows).to_csv(dest/'curve_vertices.csv',index=False);pd.DataFrame(summaries).to_csv(dest/'comparison.csv',index=False)
    metadata=dict(figure=number,panel_group=name,paper_sha256=hashlib.sha256(PAPER.read_bytes()).hexdigest(),paper_form=form,paper_page=10 if number==7 else 11 if number==8 else 12 if number<=12 else 13 if number<=15 else 14,local_source=str(localpath.relative_to(ROOT)),local_source_sha256=hashlib.sha256(localpath.read_bytes()).hexdigest(),local_savings_normalization_denominator=denom,calibration=cal,comparison_scope='Geometric curve comparison, not paired configuration errors. All original vertices retained in CSV.',series_summaries=summaries)
    if number==8:metadata['fresh_run']='2026-11-05: Helios73/73, Philly80/80; JCT audit passed for all153 checkpoints'
    metadata['plotting_script_sha256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    metadata['overlay_timing']=dict(started_at=started,finished_at=datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),seconds=time.perf_counter()-clock_start,scope='Read/calibrate vectors, compare, draw and export this overlay; excludes simulation, standalone reference extraction, QA and Docs upload')
    (dest/'checks.json').write_text(json.dumps(metadata,indent=2));print(json.dumps(dict(figure=number,group=name,panels=n,series=len(summaries),max_distance=max(s['max_normalized_geometric_distance'] or 0 for s in summaries))))

def main():
    verify_paper()
    p=argparse.ArgumentParser();p.add_argument('--figure',type=int,nargs='*');a=p.parse_args()
    plt.rcParams.update({'font.family':'Arial','font.size':9,'pdf.fonttype':42,'svg.fonttype':'none'})
    for s in SPECS:
        if not a.figure or s[0] in a.figure:run(s)
if __name__=='__main__':main()
