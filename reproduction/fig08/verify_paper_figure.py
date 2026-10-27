import os
"""Extract Figure 8 and audit differences against standalone figure PDFs."""
import hashlib,json,sys,argparse
from pathlib import Path
from pypdf import PdfReader
from pypdf.generic import ContentStream
import numpy as np
import pandas as pd
from extract_reference_curves import COLORS
sys.stdout.reconfigure(encoding='utf8')
ROOT=Path(__file__).resolve().parent
REPO_ROOT=ROOT.parents[1]
RESULTS=Path(os.environ.get('STARBURST_FIG8_RESULTS',str(ROOT/'results'))).resolve()
parser=argparse.ArgumentParser()
parser.add_argument('--paper',type=Path)
args=parser.parse_args()
existing=RESULTS/'paper_figure_verification.json'
if args.paper:
    paper=args.paper
elif existing.exists():
    paper=Path(json.loads(existing.read_text(encoding='utf8'))['paper_path'])
else:
    candidates=list(Path.cwd().glob('atc24-luo*.pdf'))
    if not candidates:parser.error('Supply the paper PDF with --paper PATH')
    paper=candidates[0]
RESULTS.mkdir(parents=True,exist_ok=True)
reader=PdfReader(paper)
pageindex=next(i for i,p in enumerate(reader.pages) if 'Figure 8:' in p.extract_text())
page=reader.pages[pageindex]

def curves(stream,pdf):
    color=(0,0,0);stack=[];vertices=[];found=[]
    for args,op in ContentStream(stream,pdf).operations:
        if op==b'q':stack.append(color)
        elif op==b'Q':color=stack.pop()
        elif op==b'RG':color=tuple(map(float,args))
        elif op==b'G':color=(float(args[0]),)*3
        elif op in [b'm',b'l']:vertices.append(tuple(map(float,args)))
        elif op in [b'S',b's']:
            if len(vertices)>6:
                for label,c in COLORS.items():
                    if np.allclose(color,c,atol=1e-9):found.append((label,np.array(vertices)))
            vertices=[]
        elif op in [b'n',b'f',b'f*',b'B',b'B*']:vertices=[]
    normalized=[]
    for label,v in found:
        keep=np.ones(len(v),dtype=bool)
        keep[1:]=np.any(abs(v[1:]-v[:-1])>1e-9,axis=1)
        normalized.append((label,v[keep]))
    return normalized

objects=[]
form_streams={}
def walk(resources,prefix=''):
    for name,obj in resources.get('/XObject',{}).items():
        obj=obj.get_object()
        if obj.get('/Subtype')=='/Form':
            matches=curves(obj,reader)
            print('FORM',prefix+name,'BBox',obj.get('/BBox'),'colored curves',[(x,len(v)) for x,v in matches])
            objects.append((prefix+name,matches))
            form_streams[prefix+name]=obj
            if obj.get('/Resources'):walk(obj['/Resources'],prefix+name+'/')
walk(page['/Resources'])
checks=[];paper_rows=[]
provenance=json.loads((RESULTS/'author_pdf_provenance.json').read_text())
def grid_coordinates(stream,pdf):
    vertices=[];found=[]
    for args,op in ContentStream(stream,pdf).operations:
        if op in [b'm',b'l']:vertices.append(tuple(map(float,args)))
        elif op in [b'S',b's']:
            if len(vertices)==2:
                (a,b),(c,d)=vertices
                if (abs(a-c)<1e-8 and abs(d-b)>170) or (abs(b-d)<1e-8 and abs(c-a)>260):
                    found.append(vertices)
            vertices=[]
        elif op in [b'n',b'f',b'f*',b'B',b'B*']:vertices=[]
    return sorted(set(tuple(tuple(v) for v in line) for line in found))
for dataset in ['philly','helios']:
    path=REPO_ROOT/f'skyburst/notebooks/figures/evaluation/{dataset}_pareto.pdf'
    ref=PdfReader(path)
    expected=curves(ref.pages[0].get_contents(),ref)
    scores=[]
    for name,collection in objects:
        score=sum(any(lab==label and a.shape==v.shape and np.max(abs(a-v))<1e-6 for lab,a in collection) for label,v in expected)
        scores.append((score,name))
    score,chosen=max(scores)
    assert score>=3,(dataset,'Cannot identify corresponding paper panel')
    assert grid_coordinates(form_streams[chosen],reader)==grid_coordinates(ref.pages[0].get_contents(),ref), 'Axes calibration differs'
    actual=dict(next(collection for name,collection in objects if name==chosen))
    meta=next(m for m in provenance if m['dataset']==dataset)
    for label,vertices in expected:
        a=actual[label]
        error=float(np.max(abs(a-vertices))) if a.shape==vertices.shape else None
        checks.append(dict(dataset=dataset,label=label,paper_form=chosen,
            matches_standalone_figure=error is not None and error<1e-6,
            max_coordinate_error_pdf_points=error))
        print('CHECK',dataset,label,'standalone vs paper error (pt):',error)
        for i,(x,y) in enumerate(a):
            x0,y0,w,h=meta['axes_pdf_points']
            paper_rows.append(dict(dataset=dataset,label=label,vertex_index=i,pdf_x_pt=x,pdf_y_pt=y,
                avg_jct=float(np.polyval(meta['xcoef'],x)),normalized_cloud_cost=float(np.polyval(meta['ycoef'],y)),
                within_displayed_axes=x0-1e-6<=x<=x0+w+1e-6 and y0-1e-6<=y<=y0+h+1e-6))
result=dict(paper_path=str(paper),paper_sha256=hashlib.sha256(paper.read_bytes()).hexdigest(),
    pdf_page_one_based=pageindex+1,printed_page=46,extracted_curves=len(checks),
    standalone_curves_matching_paper=sum(c['matches_standalone_figure'] for c in checks),
    axes_calibration_verified=True,checks=checks)
(RESULTS/'paper_figure8_curve_vertices.csv').write_text(pd.DataFrame(paper_rows).to_csv(index=False))
(RESULTS/'paper_figure_verification.json').write_text(json.dumps(result,indent=2),encoding='utf8')
print('PASS',json.dumps(result,ensure_ascii=False))
