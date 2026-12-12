"""Normalize generated plates without repainting or trimming creative pixels."""
from pathlib import Path
from PIL import Image
import json, shutil, sys
import numpy as np
import cv2

OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[1]
BASE=OUT.parent/'character-expansion-2026-10-31-loft-v6'
PLAN=json.loads((OUT/'plan.json').read_text(encoding='utf-8'))
SPECS={d['id']:d for d in PLAN['sets']}
def read(p):return Image.open(p).convert('RGBA')
def dump(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
def render(p,m,size=360,pad=0):
    a=m[0][0];dx=m[0][2]+pad;dy=m[1][2]+pad
    return read(p).transform((size,size),Image.Transform.AFFINE,(1/a,0,-dx/a,0,1/a,-dy/a),resample=Image.Resampling.BICUBIC)
def ledger():
    result={}
    for f in sorted(OUT.glob('generation-*.json')):
        for row in json.loads(f.read_text(encoding='utf-8')):
            if row.get('status')!='superseded':result[row['key']]=row
    return result
def marker_fit(raw):
    rgb=raw[:,:,:3].astype(float);r,g,b=rgb[:,:,0],rgb[:,:,1],rgb[:,:,2]
    masks=[(r>140)&(r>g*1.5)&(r>b*1.3),(b>110)&(g>60)&(b>r*1.5)&(g>r*1.2),(g>85)&(g>r*1.5)&(g>b*1.1),(r>150)&(g>90)&(r>g*1.05)&(g>b*1.7)]
    centers=[]
    for mask in masks:
        count,labels,stats,cents=cv2.connectedComponentsWithStats(mask.astype('uint8'))
        idx=1+np.argmax(stats[1:,cv2.CC_STAT_AREA]);assert stats[idx,cv2.CC_STAT_AREA]>80
        centers.append(cents[idx])
    p=np.array(centers);q=np.array([[30,30],[570,30],[30,570],[570,570]],float)
    A=np.zeros((8,3));A[::2,0]=p[:,0];A[1::2,0]=p[:,1];A[::2,1]=1;A[1::2,2]=1
    a,dx,dy=np.linalg.lstsq(A,q.ravel(),rcond=None)[0];assert a>0
    residual=np.linalg.norm(p*a+[dx,dy]-q,axis=1)
    return np.array([[a,0,dx],[0,a,dy]]),{'centers':p.tolist(),'residual600':residual.tolist(),'uniformOnly':True}
def matrix3(m):return np.vstack([m,[0,0,1]])
def align_template(sample,reference):
    n=240;k=n/600
    src=cv2.resize((sample[:,:,3]>150).astype('uint8'),(n,n),interpolation=cv2.INTER_NEAREST)
    dst=cv2.resize((reference[:,:,3]>150).astype('uint8'),(n,n),interpolation=cv2.INTER_NEAREST).astype(bool)
    def objective(x):
        s,tx,ty=x
        warped=cv2.warpAffine(src,np.array([[s,0,tx*k],[0,s,ty*k]],np.float32),(n,n),flags=cv2.INTER_NEAREST).astype(bool)
        return 1-np.logical_and(warped,dst).sum()/max(1,np.logical_or(warped,dst).sum())
    initial=1-objective([1,0,0])
    margin=60
    padded=cv2.copyMakeBorder(dst.astype('float32'),margin,margin,margin,margin,cv2.BORDER_CONSTANT,value=0)
    best=(1-initial,1.,0.,0.)
    for scale in np.arange(.55,1.3501,.005):
        scaled=cv2.warpAffine(src,np.array([[scale,0,0],[0,scale,0]],np.float32),(n,n),flags=cv2.INTER_NEAREST).astype('float32')
        corr=cv2.matchTemplate(padded,scaled,cv2.TM_CCORR)
        _,intersection,_,loc=cv2.minMaxLoc(corr)
        iou=intersection/max(1,float(dst.sum()+scaled.sum()-intersection))
        candidate=(1-iou,float(scale),(loc[0]-margin)/k,(loc[1]-margin)/k)
        if candidate[0]<best[0]:best=candidate
    _,s,tx,ty=best
    # Refine the three uniform pose parameters together, never per-axis scales.
    for ds,dt in [(.0025,1.25),(.001,.5),(.0004,.2)]:
        for _ in range(8):
            candidate=min((objective([s+i*ds,tx+j*dt,ty+h*dt]),s+i*ds,tx+j*dt,ty+h*dt) for i in [-1,0,1] for j in [-1,0,1] for h in [-1,0,1])
            if candidate[0]>=objective([s,tx,ty])-1e-7:break
            _,s,tx,ty=candidate
    # Prefer unchanged placement when fitted improvement is negligible.
    if (1-objective([s,tx,ty]))-initial<.003:s,tx,ty=1,0,0
    return np.array([[s,0,tx],[0,s,ty]]),{'method':'Uniform alignment to user-accepted V6 whole-layer alpha template; no rejected V4/V5 silhouette fitting.','initialIoU':float(initial),'alignedIoU':float(1-objective([s,tx,ty])),'scale':float(s),'offset600':[float(tx),float(ty)]}
def process(key,row):
    design_id,part=key.split('/');folder=OUT/design_id
    raw_path=folder/'sources'/(part+'-generated.png');shutil.copy2(row['path'],raw_path)
    raw=np.array(read(raw_path));m,markers=marker_fit(raw)
    prepared=raw.copy();boxes=[]
    for cx,cy in markers['centers']:
        radius=28/m[0,0];l=max(0,int(cx-radius));t=max(0,int(cy-radius));r=min(raw.shape[1],int(cx+radius+1));b=min(raw.shape[0],int(cy+radius+1))
        prepared[t:b,l:r]=0;boxes.append([l,t,r,b])
    source=folder/'sources-clean'/(part+'.png');Image.fromarray(prepared).save(source)
    sample=np.array(render(source,m,600))
    ref=np.array(read(folder/'references'/(part+'-geometry.png')))
    correction,fit=align_template(sample,ref)
    native=np.array([[1,0,-120],[0,1,-120],[0,0,1]],float)
    combined=(native@matrix3(correction)@matrix3(m))[:2]
    render(source,combined).save(folder/'layers'/(part+'.png'))
    report_path=folder/'fit-report.json'
    if report_path.exists():report=json.loads(report_path.read_text(encoding='utf-8'))
    else:
        cloth=json.loads((folder/'cloth-report.json').read_text(encoding='utf-8'));report={'parts':{'cloth':cloth['part']},'neck':cloth['neck']}
    report['parts'][part]={'source':source.relative_to(OUT).as_posix(),'sourceToNativeMatrix':combined.tolist(),'registration':fit,'markers':markers,'technicalMarkerRemovalSourceBoxes':boxes,'rawSource':raw_path.relative_to(OUT).as_posix()}
    dump(report_path,report);print(key,fit)
def compose(design_id):
    folder=OUT/design_id;d=SPECS[design_id];body=ROOT/'NIE'/d['gender']
    report=json.loads((folder/'fit-report.json').read_text(encoding='utf-8'))
    for size,pad,name in [(360,0,'portrait.png'),(600,120,'full-preview.png')]:
        im=Image.new('RGBA',(size,size));pending=[]
        for part in ['hair_hou','cloth','face','mouth','nose','eyes','hair_qian']:
            if part in ['hair_hou','cloth','hair_qian']:
                if part in report['parts']:
                    spec=report['parts'][part];layer=render(OUT/spec['source'],spec['sourceToNativeMatrix'],size,pad);im.alpha_composite(layer)
                else:
                    old=json.loads((BASE/design_id/'fit-report.json').read_text(encoding='utf-8'))['parts'][part]
                    im.alpha_composite(render(BASE/old['source'],old['sourceToNativeMatrix'],size,pad));pending.append(part)
            else:
                filename={'face':'girl_face.png','mouth':f"mouse ({d['mouth']}).png",'nose':'nose (1).png','eyes':f"eye ({d['eye']}).png"}[part]
                im.alpha_composite(read(body/filename),(pad,pad))
        im.save(folder/name)
    dump(folder/'preview-state.json',{'pendingRestyleParts':pending,'nativeFacePosition':[0,0],'nativeFaceScale':1})
if __name__=='__main__':
    rows=ledger();keys=sys.argv[1:] or list(rows)
    for key in keys:process(key,rows[key])
    for design_id in sorted(set(key.split('/')[0] for key in keys)):compose(design_id)
