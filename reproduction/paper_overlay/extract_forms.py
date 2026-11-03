"""Export unmodified vector forms from the paper for numerical calibration."""
from inspect_sources import *
from pypdf import PdfWriter
from pypdf.generic import DictionaryObject,NameObject,DecodedStreamObject
import fitz
OUT=ROOT/'reproduction_results/paper_reference/forms'
OUT.mkdir(parents=True,exist_ok=True)
def save_form(fm,path):
    obj=fm['stream'];box=list(map(float,obj['/BBox']))
    w=PdfWriter();p=w.add_blank_page(width=box[2],height=box[3])
    p[NameObject('/Resources')]=DictionaryObject({NameObject('/XObject'):DictionaryObject({NameObject('/Ref'):w._add_object(obj.clone(w))})})
    s=DecodedStreamObject();s.set_data(b'q /Ref Do Q')
    p[NameObject('/Contents')]=w._add_object(s)
    with path.open('wb') as fh:w.write(fh)
def main():
    verify_paper()
    r=PdfReader(PAPER)
    for f in forms(r):
        if 10<=f['page']<=14:
            path=OUT/(f['name'].strip('/').replace('/','_')+'.pdf');save_form(f,path)
            doc=fitz.open(path)
            print(f['page'],f['name'],doc[0].get_text().replace('\n',' | ')[:700])
if __name__=='__main__':main()
