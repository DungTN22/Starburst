import os
"""Recover curve geometry from tracked author PDFs, not from raster pixels.

The PDF does not contain waiting-factor labels or raw cloud costs. Never infer
configuration identity or absolute costs from these recovered coordinates.
"""
import hashlib, json, subprocess
from collections import Counter
from pathlib import Path
import numpy as np
import pandas as pd
from pypdf import PdfReader
from pypdf.generic import ContentStream

ROOT=Path(__file__).resolve().parent
REPO_ROOT=ROOT.parents[1]
RESULTS=Path(os.environ.get('STARBURST_FIG8_RESULTS',str(ROOT/'results'))).resolve()
COLORS={'Constant-Wait':(1.,.4980392157,.0549019608),
        'Constant-Wait + No-SJ':(.1725490196,.6274509804,.1725490196),
        'Starburst':(.8392156863,.1529411765,.1568627451),
        'Starburst (No-TE)':(.5803921569,.4039215686,.7411764706)}

def extract(dataset):
    relative=f'skyburst/notebooks/figures/evaluation/{dataset}_pareto.pdf'
    path=REPO_ROOT/relative
    raw=path.read_bytes()
    git='git'
    expected=subprocess.check_output([git,'-C',str(REPO_ROOT),'rev-parse',f'HEAD:{relative}'],text=True).strip()
    observed=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
    assert observed==expected, 'Reference PDF differs from the tracked upstream artifact'
    reader=PdfReader(path)
    states=[]; color=(0,0,0); rect=None; vertices=[]; matrix=np.eye(3)
    strokes=[]; rectangles=[]
    for args,op in ContentStream(reader.pages[0].get_contents(),reader).operations:
        if op==b'q': states.append((color,rect,matrix.copy()))
        elif op==b'Q': color,rect,matrix=states.pop()
        elif op==b'cm':
            a,b,c,d,e,f=map(float,args)
            matrix=matrix@np.array([[a,c,e],[b,d,f],[0,0,1]])
        elif op==b'RG': color=tuple(map(float,args))
        elif op==b'G': color=(float(args[0]),)*3
        elif op==b're':
            rect=tuple(map(float,args)); rectangles.append(rect)
        elif op in [b'm',b'l']:
            x,y=map(float,args); v=matrix@np.array([x,y,1.])
            vertices.append((float(v[0]),float(v[1])))
        elif op in [b'S',b's']:
            strokes.append((color,rect,vertices));vertices=[]
        elif op in [b'n',b'f',b'f*',b'B',b'B*']: vertices=[]
    box=Counter(r for r in rectangles if r[2]>200 and r[3]>100).most_common(1)[0][0]
    x0,y0,w,h=box
    horizontal=[]; vertical=[]
    for color,rect,v in strokes:
        if rect!=box or len(v)!=2 or not np.allclose(color,(.69019608,)*3): continue
        (a,b),(c,d)=v
        if abs(b-d)<1e-7 and abs(abs(c-a)-w)<1e-5: horizontal.append(b)
        if abs(a-c)<1e-7 and abs(abs(d-b)-h)<1e-5: vertical.append(a)
    horizontal=sorted(set(horizontal));vertical=sorted(set(vertical))
    xticks=[4.,4.5,5.,5.5,6.] if dataset=='philly' else [2.,3.,4.]
    yticks=[0.,.25,.5,.75,1.]
    assert len(vertical)==len(xticks) and len(horizontal)==len(yticks)
    xcoef=np.polyfit(vertical,xticks,1); ycoef=np.polyfit(horizontal,yticks,1)
    xres=float(max(abs(np.polyval(xcoef,vertical)-xticks)))
    yres=float(max(abs(np.polyval(ycoef,horizontal)-yticks)))
    assert xres<1e-7 and yres<1e-7
    rows=[]
    for label,rgb in COLORS.items():
        candidates=[v for c,r,v in strokes if r==box and len(v)>6 and np.allclose(c,rgb,atol=1e-9)]
        assert len(candidates)==1,(dataset,label,len(candidates))
        previous=None
        for index,(x,y) in enumerate(candidates[0]):
            # Drop only zero-length consecutive vector segments, not observations.
            if previous==(x,y):continue
            previous=(x,y)
            rows.append(dict(dataset=dataset,label=label,vertex_index=index,
                pdf_x_pt=x,pdf_y_pt=y,avg_jct=float(np.polyval(xcoef,x)),
                normalized_cloud_cost=float(np.polyval(ycoef,y)),
                within_displayed_axes=x0-1e-6<=x<=x0+w+1e-6 and y0-1e-6<=y<=y0+h+1e-6))
    metadata=dict(dataset=dataset,path=str(path),sha256=hashlib.sha256(raw).hexdigest(),
        git_blob=observed,verified_against_commit=subprocess.check_output([git,'-C',str(REPO_ROOT),'rev-parse','HEAD'],text=True).strip(),
        axes_pdf_points=box,xcoef=xcoef.tolist(),ycoef=ycoef.tolist(),
        x_tick_fit_residual=xres,y_tick_fit_residual=yres,
        xlimits=[4.,6.] if dataset=='philly' else [1.48,4.],
        reference_kind='Tracked figure PDF in author repository, not a verified page of the final paper',
        limitations=['No waiting-factor identities in vector geometry','No absolute cloud costs in PDF',
            'May differ from saved PNG output in notebook','Clipping can create synthetic boundary vertices'])
    return rows,metadata

if __name__=='__main__':
    RESULTS.mkdir(parents=True,exist_ok=True)
    rows=[]; meta=[]
    for dataset in ['philly','helios']:
        r,m=extract(dataset);rows.extend(r);meta.append(m)
    pd.DataFrame(rows).to_csv(RESULTS/'author_pdf_curve_vertices.csv',index=False)
    (RESULTS/'author_pdf_provenance.json').write_text(json.dumps(meta,indent=2))
    print(pd.DataFrame(rows).groupby(['dataset','label']).size().to_string())
    print('PASS: tracked PDF hashes and tick calibrations verified')
