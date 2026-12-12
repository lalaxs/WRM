from pathlib import Path
from PIL import Image
import json,sys,shutil,numpy as np,cv2
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[1];BASE=OUT.parent/'guixiu-raised-crown-2026-10-31-v9'
sys.path.insert(0,str(BASE));from pipeline import native_marker,fit,mat3,large
def read(p):return Image.open(p).convert('RGBA')
def dump(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
def render(p,m,size=360,pad=0):
    a=m[0][0];dx=m[0][2]+pad;dy=m[1][2]+pad
    return read(p).transform((size,size),Image.Transform.AFFINE,(1/a,0,-dx/a,0,1/a,-dy/a),resample=Image.Resampling.BICUBIC)
rows={}
for f in sorted(OUT.glob('generation-*.json')):
    for r in json.loads(f.read_text(encoding='utf-8')):
        if r.get('status')!='superseded':rows[r['part']]=r
old=json.loads((BASE/'fit-report.json').read_text(encoding='utf-8'))
report={'neck':old['neck'],'parts':{}}
for part in ['cloth','hair_hou']:
    spec=old['parts'][part].copy();shutil.copy2(BASE/'layers'/(part+'.png'),OUT/'layers'/(part+'.png'));shutil.copy2(BASE/spec['source'],OUT/'sources-clean'/(part+'.png'))
    spec['source']='sources-clean/'+part+'.png';spec['reusedFrom']='V9, byte-identical; posterior hair is already closed behind the native face.';report['parts'][part]=spec
row=rows['hair_qian'];raw_path=OUT/'sources/hair_qian-board.png';shutil.copy2(row['path'],raw_path);raw=np.array(read(raw_path));m,info=native_marker(raw)
sample=np.array(render(raw_path,m));reference=np.array(read(BASE/'layers/hair_qian.png'))
# Register using only the unchanged crown, forehead and opposite temple. The
# local left-cheek/upper-braid repair is deliberately outside these masks.
mask=np.zeros((720,720),np.uint8);mask[:300]=255;mask[:550,400:]=255
sm=mask.copy();dm=mask.copy();sm[large(sample)[:,:,3]<160]=0;dm[large(reference)[:,:,3]<160]=0
cm,detail=fit(large(sample),large(reference),sm,dm);cm[:,2]/=2;detail={k:v for k,v in detail.items() if k!='pairs720'}
assert detail['inliers']>=12 and detail['medianResidual720']<4
prepared=raw.copy();boxes=[]
for cx,cy in info['centers']:
    radius=28/m[0,0];l=max(0,int(cx-radius));t=max(0,int(cy-radius));r=min(raw.shape[1],int(cx+radius+1));b=min(raw.shape[0],int(cy+radius+1));prepared[t:b,l:r]=0;boxes.append([l,t,r,b])
clean=OUT/'sources-clean/hair_qian.png';Image.fromarray(prepared).save(clean);combined=(mat3(cm)@mat3(m))[:2]
render(clean,combined).save(OUT/'layers/hair_qian.png')
report['parts']['hair_qian']={'source':'sources-clean/hair_qian.png','rawSource':'sources/hair_qian-board.png','sourceToNativeMatrix':combined.tolist(),'registration':{'method':'Only unchanged approved V9 crown/forehead/opposite temple determine uniform pose; the repaired cheek region is excluded.',**detail},'technicalMarkerRemovalSourceBoxes':boxes}
dump(OUT/'fit-report.json',report)
for size,pad,name in [(360,0,'portrait.png'),(600,120,'full-preview.png')]:
    im=Image.new('RGBA',(size,size));im.alpha_composite(render(OUT/report['parts']['hair_hou']['source'],report['parts']['hair_hou']['sourceToNativeMatrix'],size,pad))
    im.alpha_composite(read(OUT/'references/native-body-360.png'),(pad,pad));im.alpha_composite(render(clean,combined,size,pad));im.save(OUT/name)
print('Front unchanged-region fit:',detail,cm.tolist())
