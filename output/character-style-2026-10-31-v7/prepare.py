from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import json, shutil

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[1]
BASE=OUT.parent/'character-expansion-2026-10-31-loft-v6'
OUT.mkdir(parents=True,exist_ok=True)
(OUT/'references').mkdir(exist_ok=True)
FONT=ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',20)
LABEL=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',17)
plan=json.loads((BASE/'plan.json').read_text(encoding='utf-8'))
plan['revision']='native-style-v7'
plan['scope']='Restyle V6 hair to the native NIE rendering language. V6 hair proportions broadly accepted by user; male #3 and #4 require limited shape cleanup. Preserve original face and V6 low-neck clothing.'
plan['userFeedback']='现在这个发型大致是对的，除了男性的3、4号还有点奇怪，但现在虽然比例对了，但是画风不对'
plan['approvedInvariants']=['V6 broad hair scale and root/ear attachment','Native face and feature positions','Low-neck garments','Complete temple roots, separate rear hair']
(OUT/'plan.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2),encoding='utf-8')

def read(p):return Image.open(p).convert('RGBA')
def render(p,m,size=600,pad=120):
    a=m[0][0];dx=m[0][2]+pad;dy=m[1][2]+pad
    return read(p).transform((size,size),Image.Transform.AFFINE,(1/a,0,-dx/a,0,1/a,-dy/a),resample=Image.Resampling.BICUBIC)
def plate(im):
    dr=ImageDraw.Draw(im)
    for n,(x,y,c) in enumerate([(30,30,'#da3745'),(570,30,'#0094c4'),(30,570,'#2d9c4f'),(570,570,'#e8a727')],1):
        dr.ellipse((x-19,y-19,x+19,y+19),fill=c,outline='#282828',width=2)
        dr.text((x-6,y-12),str(n),font=FONT,fill='#fff')
    return im

# Native raster references are only arranged for viewing; their art is not changed.
refs=[('boy','hair_qian (2).png'),('boy','hair_qian (3).png'),('girl','hair_qian (1).png'),('girl','hair_qian (4).png'),('boy','hair_hou (2).png'),('girl','hair_hou (5).png')]
sheet=Image.new('RGBA',(1080,780),'#eeeae5');dr=ImageDraw.Draw(sheet)
for i,(gender,name) in enumerate(refs):
    x=i%3*360;y=i//3*390
    sheet.alpha_composite(read(ROOT/'NIE'/gender/name),(x,y))
    dr.text((x+12,y+366),gender+' / '+name,font=LABEL,fill='#3a3434')
sheet.convert('RGB').save(OUT/'references/native-style-sheet.jpg',quality=96)

common='''Use case: style-transfer. Asset: an existing 2D game hair sprite, not a new haircut. Image 1 is the EDIT TARGET: exact V6 hair geometry on a transparent 600 square plate with four small numbered colored corner markers; native game canvas is 360 square offset (120,120). Image 2 is STYLE ONLY: actual original NIE game hair sprites. Match their economical, simple hand-drawn anime game rendering, NOT their shape, volume, face openings or haircuts. Keep Image 1 scale, placement, overall volume, hairline/fringe end positions, full connected temple/ear roots and silhouette. Only repaint the hair surface. Maintain loft and softness through a few broad curved overlapping clumps and restrained shadows, while removing most small parallel internal contour strokes and per-lock bevel planes. Native style: thin warm dark outer contour, very few interior separators, dark low-saturation charcoal-brown base close to Image 2, one quiet broad shadow tone, sparse muted broken zigzag highlight band; mostly flat diffuse local color, mild smooth transitions only where original references use them. Big coherent soft masses, quiet low contrast. Current V6 rose-brown light/dark stripes and many outlined leaf-like facets are specifically rejected. No individually bright rim on every strand, no carving, metallic folds, painterly strand texture, embossed ribbon, 3D sculpted bevel, grain, extra detail or glow. Preserve genuine transparent alpha in all unused space, all four markers at exactly (30,30),(570,30),(30,570),(570,570), and full canvas. No background, checkerboard, shadow, new face/body, text or decoration. Do not shrink hair toward the scalp, do not change the forehead opening or cut along ears/face/jaw. '''
jobs=[]
for d in plan['sets']:
    folder=OUT/d['id']
    for name in ['references','sources','sources-clean','layers']: (folder/name).mkdir(parents=True,exist_ok=True)
    old=json.loads((BASE/d['id']/'fit-report.json').read_text(encoding='utf-8'))
    shutil.copy2(BASE/d['id']/'layers/cloth.png',folder/'layers/cloth.png')
    shutil.copy2(BASE/old['parts']['cloth']['source'],folder/'sources-clean/cloth.png')
    cloth={**old['parts']['cloth'],'source':f"{d['id']}/sources-clean/cloth.png"}
    (folder/'cloth-report.json').write_text(json.dumps({'part':cloth,'neck':old['neck']},ensure_ascii=False,indent=2),encoding='utf-8')
    for part in ['hair_qian','hair_hou']:
        spec=old['parts'][part]
        render(BASE/spec['source'],spec['sourceToNativeMatrix']).save(folder/'references'/(part+'-geometry.png'))
        plate(render(BASE/spec['source'],spec['sourceToNativeMatrix'])).save(folder/'references'/(part+'-plate.png'))
        constraint='FRONT ONLY: preserve the requested main front crown, fringe and full temple/ear-side roots, with unchanged large-scale outline and loft. No rear bun, braid, ornament, face or skin. The forehead opening is already transparent; do not make it larger.' if part=='hair_qian' else 'REAR ONLY: retain the existing closed posterior hair mass, bun/braids and all existing ornaments at the same positions. Do not introduce any forehead fringe, parting, forward cowlick or face-side locks. No face hole, face, skin or garment. Ornaments stay muted and simply cel shaded.'
        if d['id']=='boy-tiangong':
            constraint+=' Limited male #3 correction: consolidate the too-many tiny pointed clumps into fewer broad soft locks, smooth the comb-like fringe rhythm, and make the existing little bun emerge naturally from the crown. Preserve the overall V6 head size and ear/fringe anchors; no extra crown height.'
        if d['id']=='boy-lingshou':
            constraint+=' Limited male #4 correction: keep the leftward side-swept fan and open opposite brow, but merge the repeated sharp leaf/spike tufts into a few thick gently falling rounded S-locks; avoid a hedgehog/radiating star outline. Keep volume in the main mass, the ear roots and all three existing rear braids; no global shrinking.'
        jobs.append({'key':d['id']+'/'+part,'id':d['id'],'part':part,'refs':[str(folder/'references'/(part+'-plate.png')),str(OUT/'references/native-style-sheet.jpg')],'prompt':common+constraint})
(OUT/'jobs.json').write_text(json.dumps(jobs,ensure_ascii=False,indent=2),encoding='utf-8')
print('Prepared',len(jobs),'native-style hair repaint jobs.')
