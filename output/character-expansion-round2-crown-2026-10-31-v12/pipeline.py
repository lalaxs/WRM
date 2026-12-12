from pathlib import Path
from PIL import Image
import json,sys,shutil,numpy as np,cv2
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[1]
sys.path.insert(0,str(ROOT/'output/character-style-2026-10-31-v7'));from assemble import marker_fit
sys.path.insert(0,str(ROOT/'output/character-expansion-2026-10-30-redraw-v3'));from register_pilot import fit
sys.path.insert(0,str(ROOT/'output/character-expansion-2026-10-30-fit-v4'));from calibration import skin_metrics
PLAN=json.loads((OUT/'plan.json').read_text(encoding='utf-8'));SPECS={d['id']:d for d in PLAN['sets']}
def read(p):return Image.open(p).convert('RGBA')
def dump(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
def mat3(m):return np.vstack([m,[0,0,1]])
def large(a):return cv2.resize(a,(720,720),interpolation=cv2.INTER_CUBIC)
def render(p,m,size=360,pad=0):
    a=m[0][0];dx=m[0][2]+pad;dy=m[1][2]+pad
    return read(p).transform((size,size),Image.Transform.AFFINE,(1/a,0,-dx/a,0,1/a,-dy/a),resample=Image.Resampling.BICUBIC)
def ledger():
    rows={}
    for f in sorted(OUT.glob('generation-*.json')):
        for r in json.loads(f.read_text(encoding='utf-8')):
            if r.get('status')!='superseded':rows[r['key']]=r
    return rows
def source_file(key,rows):
    design_id,part=key.split('/');dest=OUT/design_id/'sources'/(part+'-board.png');shutil.copy2(rows[key]['path'],dest);return dest
def native_marker(raw):
    h,w=raw.shape[:2];corners=np.zeros_like(raw);ch=int(h*.18);cw=int(w*.18)
    for ys in [slice(0,ch),slice(h-ch,h)]:
        for xs in [slice(0,cw),slice(w-cw,w)]:corners[ys,xs]=raw[ys,xs]
    m,info=marker_fit(corners);m[:,2]-=120;return m,info
def register(design_id,rows):
    f=OUT/design_id;d=SPECS[design_id];source=source_file(design_id+'/master',rows);raw=np.array(read(source));m,markers=native_marker(raw)
    sample=np.array(render(source,m));Image.fromarray(sample).save(f/'master-marker-calibrated.png');target=np.array(read(f/'references/native-body-360.png'))
    mask=np.zeros((720,720),np.uint8);top,bottom=(142,267) if d['gender']=='girl' else (162,287);mask[top*2:bottom*2,204:516]=255
    cm,detail=fit(large(sample),large(target),mask,mask);cm[:,2]/=2;detail={k:v for k,v in detail.items() if k!='pairs720'}
    assert detail['inliers']>=8 and detail['medianResidual720']<4 and .75<cm[0,0]<1.3
    combined=(mat3(cm)@mat3(m))[:2]
    dump(f/'master-registration.json',{'markerToNativeMatrix':m.tolist(),'markers':markers,'faceCorrection':cm.tolist(),'faceFit':detail,'rawToNativeMatrix':combined.tolist()})
    render(source,combined,600,120).save(f/'master-face-calibrated.png')
    print('MASTER',design_id,detail,cm.tolist())

EXTRACT='''Use case: background-extraction. Image1 is the complete NEW character master. Extract only the requested ONE layer from this exact image, retaining all source scale, placement, muted2D rendering, colors, shapes and all four technical corner circles. Do not redesign/recenter/enlarge/flatten/stretch. Preserve full transparent source canvas. Real alpha0 unused space; no backing/checkerboard/shadows/haze, extra objects or text. '''
def extraction_jobs():
    jobs=[]
    for d in PLAN['sets']:
        folder=OUT/d['id']
        if not (folder/'master-registration.json').exists():continue
        for part in ['cloth','hair_qian','hair_hou']:
            if part=='cloth':
                desc='''CLOTHING AND COMPLETE NECK ONLY. Preserve the exact NEW garment, shoulders, low lapels, clasps and complete visible SKIN NECK down from the existing jaw base to the collar. Neck skin is essential; do not erase it or raise the collar. Remove ALL head/face/eyes/nose/mouth/ears and ALL hair/accessories. Complete cloth that was hidden by hair naturally, preserve garment silhouette and the original flat lower portrait cutoff. No floating face/eyes/head. '''+d['cloth']
            elif part=='hair_qian':
                desc='''FRONT HAIR ONLY: the full raised main front crown, soft root arches, original forehead opening/fringe, and separate COMPLETE narrow curved temple/ear-side wisps. Preserve crown thickness and height exactly. All long face-overlapping wisps must have coherent curved two-sided edges and tapered tips; no dark triangular posterior/upper-braid sheet crossing/slashing the cheek/jaw. Those broad sheets belong behind the skin in rear. Preserve attached ear-side roots, no face/ear/jaw-shaped notches cut from real locks. Remove ALL rear knots/buns/ponytails/braids/pins/clips/ribbons and long BACK curtain. NO BRAID in front. Remove all face/skin/ears/neck/body/clothes. '''+d['front']
            else:
                desc='''REAR HAIR ONLY: rear knots/buns/tails, pins/clips/ribbons/braids and closed full posterior head mass behind the face. Remove every foreground forehead fringe/part/forelock and face-side thin temple wisp; do not copy recognizable front bangs into the closed back cap. No face-shaped hole. The upper braid/root and broad posterior sheets are SOLID and stay BEHIND face/ears. All tails/braids stay behind the shoulder clothes. Preserve the exact source ornaments and visible posterior contour, and the original FLAT portrait-bottom cutoff: do not invent longer rounded hair tails below the complete master's lower garment line. Remove all skin/face/ears/neck/clothes. '''+d['rear']
            jobs.append({'key':d['id']+'/'+part,'id':d['id'],'part':part,'refs':[str(folder/'sources/master-board.png')],'prompt':EXTRACT+desc})
    dump(OUT/'extraction-jobs.json',jobs)

def compose(design_id,parts,size=360,pad=0):
    d=SPECS[design_id];body=ROOT/'NIE'/d['gender'];im=Image.new('RGBA',(size,size))
    for part in ['hair_hou','cloth']:
        if part=='cloth':im.alpha_composite(read(OUT/design_id/'layers/cloth.png'),(pad,pad))
        else:im.alpha_composite(render(OUT/parts[part]['source'],parts[part]['sourceToNativeMatrix'],size,pad))
    for p in [body/'girl_face.png',body/f"mouse ({d['mouth']}).png",body/'nose (1).png',body/f"eye ({d['eye']}).png"]:im.alpha_composite(read(p),(pad,pad))
    im.alpha_composite(render(OUT/parts['hair_qian']['source'],parts['hair_qian']['sourceToNativeMatrix'],size,pad));return im
def assemble(design_id,rows):
    f=OUT/design_id;d=SPECS[design_id];master=np.array(read(f/'master-marker-calibrated.png'));nativeface=np.array(read(ROOT/'NIE'/d['gender']/'girl_face.png'))
    face_cm=np.array(json.loads((f/'master-registration.json').read_text(encoding='utf-8'))['faceCorrection']);report={'parts':{}};fitted={}
    for part in ['cloth','hair_qian','hair_hou']:
        if part=='cloth':
            base=json.loads((OUT/'baseline-asset-index.json').read_text(encoding='utf-8'))
            spec=next(e for e in base['sets'] if e['id']==design_id)['parts']['cloth']
            report['parts']['cloth']={k:v for k,v in spec.items() if k not in ['runtime','sha256','sourceSha256']}
            inv=np.linalg.inv(mat3(face_cm))[:2]
            fitted['cloth']=np.array(render(f/'layers/cloth.png',inv))
            print('LAYER',design_id,'cloth: frozen V11 source, matrix and runtime pixels.')
            continue
        source=source_file(design_id+'/'+part,rows);raw=np.array(read(source));m,markers=native_marker(raw);sample=np.array(render(source,m))
        sm=(large(sample)[:,:,3]>180).astype('uint8')*255;dm=(large(master)[:,:,3]>180).astype('uint8')*255
        if part=='cloth':dm[:(250 if d['gender']=='girl' else 270)*2]=0
        elif part=='hair_qian':dm[(265 if d['gender']=='girl' else 285)*2:]=0
        else:
            covered=(fitted['cloth'][:,:,3]>96)|(fitted['hair_qian'][:,:,3]>96)|(nativeface[:,:,3]>96)
            dm=large(((master[:,:,3]>180)&(~covered)).astype('uint8')*255)
        candidate=None
        try:
            cm,detail=fit(large(sample),large(master),sm,dm);cm[:,2]/=2;detail={k:v for k,v in detail.items() if k!='pairs720'}
            candidate={'matrix':cm.tolist(),'features':detail}
            assert detail['inliers']>=8 and detail['medianResidual720']<5 and .25<cm[0,0]<1.8
            detail['method']='Uniform visible features against this NEW complete master, followed by original-face registration.'
        except Exception as e:
            cm=np.array([[1.,0,0],[0,1.,0]]);detail={'method':'Marker placement fallback; visual review required.','reason':str(e),'rejectedCandidate':candidate}
        overrides=json.loads((OUT/'pose-overrides.json').read_text(encoding='utf-8')) if (OUT/'pose-overrides.json').exists() else {}
        if design_id+'/'+part in overrides:
            entry=overrides[design_id+'/'+part];cm=np.array(entry['matrix']);detail={k:v for k,v in entry.items() if k!='matrix'}
        prepared=raw.copy();boxes=[]
        for cx,cy in markers['centers']:
            radius=28/m[0,0];l=max(0,int(cx-radius));t=max(0,int(cy-radius));r=min(raw.shape[1],int(cx+radius+1));b=min(raw.shape[0],int(cy+radius+1));prepared[t:b,l:r]=0;boxes.append([l,t,r,b])
        clean=f/'sources-clean'/(part+'.png');Image.fromarray(prepared).save(clean);combined=(mat3(face_cm)@mat3(cm)@mat3(m))[:2]
        image=render(clean,combined);image.save(f/'layers'/(part+'.png'));fitted[part]=np.array(render(source,(mat3(cm)@mat3(m))[:2]))
        pixels=np.array(image);rgb=pixels[:,:,:3].astype(int);skin=(pixels[:,:,3]>220)&(rgb[:,:,0]>210)&(rgb[:,:,1]>145)&(rgb[:,:,2]>115)&(rgb[:,:,0]-rgb[:,:,1]>10)&(rgb[:,:,1]-rgb[:,:,2]>5)
        report['parts'][part]={'source':clean.relative_to(OUT).as_posix(),'sourceToNativeMatrix':combined.tolist(),'rawSource':source.relative_to(OUT).as_posix(),'registration':detail,'technicalMarkerRemovalSourceBoxes':boxes,'skinLikeNativePixels':int(skin.sum())}
        print('LAYER',design_id,part,detail,'skin-like',int(skin.sum()))
    portrait=compose(design_id,report['parts']);portrait.save(f/'portrait.png');report['neck']=skin_metrics(portrait,d['gender'])
    full=compose(design_id,report['parts'],600,120);full.save(f/'overscan-inspection.png');full.crop((30,30,570,480)).save(f/'full-crown-preview.png')
    dump(f/'fit-report.json',report)
if __name__=='__main__':
    rows=ledger();mode=sys.argv[1]
    for design_id in sys.argv[2:]:
        if mode=='register':register(design_id,rows)
        elif mode=='assemble':assemble(design_id,rows)
    if mode=='register':extraction_jobs()
