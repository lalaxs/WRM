from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import json,hashlib,numpy as np
OUT=Path(__file__).resolve().parent
BASE=OUT.parent/'character-expansion-round2-2026-10-31'
PLAN=json.loads((OUT/'plan.json').read_text(encoding='utf-8'))
SPECS={d['id']:d for d in PLAN['sets']}
OLD=json.loads((BASE/'asset-index.json').read_text(encoding='utf-8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(name,obj):(OUT/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8')
def full(folder,part):
    spec=json.loads((folder/'fit-report.json').read_text(encoding='utf-8'))['parts'][part]
    root=folder.parent;m=spec['sourceToNativeMatrix'];a=m[0][0];dx=m[0][2]+120;dy=m[1][2]+120
    return Image.open(root/spec['source']).convert('RGBA').transform((600,600),Image.Transform.AFFINE,(1/a,0,-dx/a,0,1/a,-dy/a),resample=Image.Resampling.BICUBIC)
def metric(folder):
    a=np.array(full(folder,'hair_qian'))[:,:,3]
    rows=np.flatnonzero((a[:,240:360]>220).sum(1)>50)
    openings=[]
    for x in range(292,309):
        line=a[:,x]
        for y in range(180,290):
            if (line[y:y+12]<32).all():openings.append(y-120);break
    return {'denseMainCrownTopNativeY':int(rows[0])-120,'foregroundApexNativeY':int(np.where(a>220)[0].min())-120,'centralOpeningProbeNativeY':float(np.median(openings)) if openings else None}
checks=[];clothes=[];untouched=[]
for d in PLAN['sets']:
    design_id=d['id'];old=next(s for s in OLD['sets'] if s['id']==design_id)
    for part in ['cloth']:
        assert sha(OUT/design_id/'layers'/f'{part}.png')==old['parts'][part]['sha256']
        spec=json.loads((OUT/design_id/'fit-report.json').read_text(encoding='utf-8'))['parts'][part]
        assert spec['sourceToNativeMatrix']==old['parts'][part]['sourceToNativeMatrix']
        assert sha(OUT/spec['source'])==old['parts'][part]['sourceSha256']
        clothes.append({'id':design_id,'runtimeByteIdentical':True,'sourceByteIdentical':True,'matrixIdentical':True})
    if design_id in PLAN['revisionScope']['unchangedHair']:
        for part in ['hair_qian','hair_hou']:assert sha(OUT/design_id/'layers'/f'{part}.png')==old['parts'][part]['sha256']
        assert sha(OUT/design_id/'portrait.png')==sha(BASE/design_id/'portrait.png')
        untouched.append(design_id)
    else:
        before=metric(BASE/design_id);after=metric(OUT/design_id);lift=before['denseMainCrownTopNativeY']-after['denseMainCrownTopNativeY']
        assert lift>=12,(design_id,lift)
        checks.append({'id':design_id,'before':before,'after':after,'actualDenseMainCrownLiftNativePixels':lift})
dump('crown-height-check.json',{'method':'First dense foreground row within native x120:240 having more than50 pixels with alpha>220, rendered from complete high-resolution source plus whole-layer transform. Rear buns/ornaments are excluded. Central opening probe is a median over17 center columns, requiring12 transparent pixels below the crown; it is a diagnostic, not anatomical approval.','measurements':checks,'noAnisotropicStretch':True,'note':'Main-crown heights differ by haircut. User aesthetic approval is not inferred from measurements.'})
dump('baseline-verification.json',{'allTenClothingLayersByteIdentical':True,'clothing':clothes,'threeFemaleHairstylesAndCompositesByteIdentical':untouched,'originalFacesAndFeatures':'Original NIE files composited at (0,0), scale1; no game-original file edited.'})
FONT=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',18)
def grid(ids,name,cols=2):
    im=Image.new('RGB',(cols*540,((len(ids)*2+cols-1)//cols)*490),'#f0ece6');dr=ImageDraw.Draw(im)
    for i,design_id in enumerate(ids):
        for side,root in enumerate([BASE,OUT]):
            k=i*2+side;x=k%cols*540;y=k//cols*490;pic=Image.open(root/design_id/'full-crown-preview.png').convert('RGBA');bg=Image.new('RGBA',pic.size,'#f0ece6');bg.alpha_composite(pic);im.paste(bg.convert('RGB'),(x,y));dr.text((x+12,y+459),SPECS[design_id]['name']+(' 修改前' if side==0 else ' 头顶修正'),font=FONT,fill='#3b3334')
    im.save(OUT/name,quality=96)
ids=PLAN['revisionScope']['changedHair']
grid(ids,'before-after-seven.jpg',4)
grid(['boy-taixuan-02','girl-qingyin-02'],'before-after-focus.jpg')
grid([i for i in ids if i.startswith('boy-')],'before-after-boys.jpg',4)
grid([i for i in ids if i.startswith('girl-')],'before-after-girls.jpg')
for row in checks:print(row['id'],row['before']['denseMainCrownTopNativeY'],'->',row['after']['denseMainCrownTopNativeY'],'lift',row['actualDenseMainCrownLiftNativePixels'],'opening',row['before']['centralOpeningProbeNativeY'],'->',row['after']['centralOpeningProbeNativeY'])
