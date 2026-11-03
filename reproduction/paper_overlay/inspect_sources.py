"""Inspect vector forms in the actual paper and identify released plot artifacts."""
from pathlib import Path
import hashlib,json,sys
import numpy as np
from pypdf import PdfReader
from pypdf.generic import ContentStream
ROOT=Path(__file__).resolve().parents[2]
PAPER=ROOT/'reproduction_results/paper_reference/atc24-luo.pdf'
EXPECTED_PAPER_SHA256='12cfc750c192201ac604302e6c899b746e5f5957ba1b0933946ae634ae06dbc9'

def verify_paper():
    actual=hashlib.sha256(PAPER.read_bytes()).hexdigest()
    if actual!=EXPECTED_PAPER_SHA256:raise ValueError('Actual paper hash differs from the audited reference; inspect before extracting.')

def vectors(stream,reader):
    paths=[]; points=[]; color=(0.,0.,0.); stack=[]; rect=None; dash=[]
    for a,op in ContentStream(stream,reader).operations:
        if op==b'q': stack.append((color,rect,dash))
        elif op==b'Q': color,rect,dash=stack.pop()
        elif op==b'RG': color=tuple(map(float,a))
        elif op==b'G': color=(float(a[0]),)*3
        elif op==b'd': dash=[float(x) for x in a[0]]
        elif op==b're': rect=tuple(map(float,a))
        elif op in (b'm',b'l'): points.append(tuple(map(float,a)))
        elif op in (b'S',b's'):
            if len(points)>=2:
                p=np.asarray(points);p=p[np.r_[True,np.any(abs(np.diff(p,axis=0))>1e-9,axis=1)]]
                if len(p)>=2:paths.append(dict(color=color,rect=rect,dash=dash,points=p))
            points=[]
        elif op in (b'n',b'f',b'f*',b'B',b'B*'): points=[]
    return paths

def signature(p):
    return (tuple(round(x,6) for x in p['color']),tuple(map(tuple,np.round(p['points'],5))))

def colored(p):return max(p['color'])-min(p['color'])>.1 and len(p['points'])>=3

def forms(reader):
    out=[]
    def walk(resources,page,prefix=''):
        for key,obj in resources.get('/XObject',{}).items():
            obj=obj.get_object()
            if obj.get('/Subtype')=='/Form':
                paths=vectors(obj,reader)
                if any(colored(p) for p in paths):out.append(dict(page=page,name=prefix+key,paths=paths,stream=obj))
                if obj.get('/Resources'):walk(obj['/Resources'],page,prefix+key+'/')
    for i,p in enumerate(reader.pages):walk(p['/Resources'],i+1)
    return out

def main():
    verify_paper()
    reader=PdfReader(PAPER);fs=forms(reader);rows=[]
    for f in sorted((ROOT/'skyburst/notebooks/figures/evaluation').glob('*.pdf')):
        r=PdfReader(f);ps=vectors(r.pages[0].get_contents(),r);keys={signature(p) for p in ps if colored(p)}
        if not keys:continue
        scores=[(len(keys&{signature(p) for p in fm['paths'] if colored(p)}),fm) for fm in fs]
        score,fm=max(scores,key=lambda x:x[0]);rows.append(dict(file=f.name,colored=len(keys),matched=score,page=fm['page'],form=fm['name'],rects=sorted(set(p['rect'] for p in ps if colored(p) and p['rect']))))
    dest=ROOT/'reproduction_results/paper_reference/plot_form_matches.json';dest.write_text(json.dumps(rows,indent=2))
    print(json.dumps(rows,indent=2))
if __name__=='__main__':main()
