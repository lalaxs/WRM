from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import json,shutil
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[1];BASE=OUT.parent/'guixiu-raised-crown-2026-10-31-v9'
for sub in ['references','sources','sources-clean','layers']:(OUT/sub).mkdir(parents=True,exist_ok=True)
for name in ['native-body-360.png','native-body-plate.png']:shutil.copy2(BASE/'references'/name,OUT/'references'/name)
for name in ['export_layers.py','cloth-report.json']:shutil.copy2(BASE/name,OUT/name)
shutil.copy2(BASE/'layers/cloth.png',OUT/'layers/cloth.png');shutil.copy2(BASE/'sources-clean/cloth.png',OUT/'sources-clean/cloth.png')
shutil.copy2(BASE/'full-preview.png',OUT/'references/v9-assembly.png')
shutil.copy2(BASE/'sources/master-board.png',OUT/'references/v9-complete-master.png')
plan=json.loads((BASE/'plan.json').read_text(encoding='utf-8'))
plan.update({'revision':'guixiu-cheek-overlap-v10','userFeedback':'头顶对了但是左侧脸部头发和脸部重叠有点穿帮了','scope':'Keep user-approved V9 crown height. Repair viewer-left cheek occlusion by placing the upper braid/root behind the native face, while foreground temple wisp and lower shoulder braid stay in front.','status':'Local layer-occlusion correction awaiting user feedback.'})
(OUT/'plan.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2),encoding='utf-8')
report=json.loads((BASE/'fit-report.json').read_text(encoding='utf-8'))
font=ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',20)
for part in ['hair_qian','hair_hou']:
    s=report['parts'][part];m=s['sourceToNativeMatrix'];a=m[0][0];dx=m[0][2]+120;dy=m[1][2]+120
    im=Image.open(BASE/s['source']).convert('RGBA').transform((600,600),Image.Transform.AFFINE,(1/a,0,-dx/a,0,1/a,-dy/a),resample=Image.Resampling.BICUBIC)
    im.save(OUT/'references'/(part+'-geometry.png'))
    dr=ImageDraw.Draw(im)
    for n,(x,y,c) in enumerate([(30,30,'#da3745'),(570,30,'#0094c4'),(30,570,'#2d9c4f'),(570,570,'#e8a727')],1):
        dr.ellipse((x-19,y-19,x+19,y+19),fill=c,outline='#282828',width=2);dr.text((x-6,y-12),str(n),font=font,fill='#fff')
    im.save(OUT/'references'/(part+'-plate.png'))

common='''Use case: precise-object-edit. Asset: existing transparent game hair sprite; repair a LOCAL OCCLUSION ERROR at the VIEWER-LEFT cheek only. Logical plate is600 square, native360 body offset(120,120). Keep full canvas, all four numbered corner circles at(30,30),(570,30),(30,570),(570,570), exact scale and placement. The new tall crown height in V9 has been APPROVED by the user: do not change or lower/raise/enlarge the crown, forehead opening, topknot, wood pin, cord, opposite side, colors, thin lines, simple muted NIE shading or overall silhouette. Image3 is the current actual-native-face assembly showing the problem: a broad dark inner upper-braid sheet/triangle lies over the left cheek and creates a straight hard artificial face edge. Anatomically the upper braid root belongs BEHIND the face and ear. Only one thin freely falling temple wisp belongs in front of that ear/outer cheek. Keep full connected hair roots; do not erase/cut a face-, ear- or jaw-shaped silhouette into hair. Repair the LAYER ASSIGNMENT, not the original skin, face, features or cloth. Main correction region is native x65..145,y175..285 (plate x185..265,y295..405). All other art stays fixed. Preserve real transparent alpha=0 unused space. No new face/skin/eyes/ears/neck/garment, no background/checkerboard/haze/shadow/glow/extra objects. '''
front='''Image1 is the FRONT HAIR EDIT TARGET. Image2 is the existing rear only as overlap reference. Keep the entire user-approved high front crown and original forehead wisps, existing fine long viewer-left temple wisp crossing in front of the ear, right temple lock and all lower hair ends intact. REMOVE the broad inner UPPER BRAID ROOT / dark diagonal hair sheet that currently intrudes across the left cheek/jaw: that upper root, down to about native y280, is now assigned to the rear layer behind skin. Leave that hidden upper-root portion transparent in this front layer, without carving the thin temple wisp or its root. Keep the outer continuous braid body and its WHOLE LOWER SHOULDER-FRONT section from about native y275 downward, including the existing moss ties and tapered end; it must still lie OVER the shoulder clothes. No abrupt free-floating braid stump: the preserved lower section will overlap the separately supplied rear root slightly below chin level. No broad dark triangle or fake diagonal cheek contour remains in front. Do not add a new thick sideburn or trace a jaw-shaped cutout. Output the edited FRONT sprite plus four circles only.'''
rear='''Image1 is the REAR HAIR EDIT TARGET. Image2 is the exact front sprite as COPY SOURCE for the existing upper viewer-left braid/root only. Transfer that upper braid/root from behind the viewer-left ear down to about native y290 into this rear layer, at EXACTLY its Image2 scale, location and colors, filling naturally into the existing closed posterior mass; skin and ear will be composited above it. Retain a small overlap below native y275 with the lower braid kept in the front layer, so no horizontal seam/gap. Do not copy the foreground high crown, center part, forehead wisps or face-side thin temple wisp into rear. Do not duplicate the lower shoulder braid/ties/tapered end; the transferred rear root stops just below chin level before the foreground lower braid. Preserve the existing high rear crown, knot/pin/cord, back curtain, fixed flat lower cutoff and all other rear art unchanged. No face hole; the root behind the cheek is solid and continuous. Output the edited REAR sprite plus four circles only.'''
jobs=[]
for part,desc,other in [('hair_qian',front,'hair_hou'),('hair_hou',rear,'hair_qian')]:
    jobs.append({'key':'boy-lingshou/'+part,'part':part,'refs':[str(OUT/'references'/(part+'-plate.png')),str(OUT/'references'/(other+'-plate.png')),str(OUT/'references/v9-assembly.png')],'prompt':common+desc})
(OUT/'jobs.json').write_text(json.dumps(jobs,ensure_ascii=False,indent=2),encoding='utf-8')
print('Prepared two local layer-occlusion edits, with approved V9 crown geometry.')
