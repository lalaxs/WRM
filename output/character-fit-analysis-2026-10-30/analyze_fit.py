from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np, json

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[1]
GENERATED=ROOT/'output/character-expansion-2026-10-30-redraw-v3'
INDEX=json.loads((GENERATED/'asset-index.json').read_text(encoding='utf-8'))
FONT=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',23)
SMALL=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',18)
TINY=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',16)
BG='#f0ece5';INK='#302f2c';FIX='#bf543e';FREE='#426d8c';NECK='#2e8073'

def original_body(gender,cloth):
    folder=ROOT/'NIE'/gender
    im=Image.new('RGBA',(360,360))
    for path in [folder/cloth,folder/'girl_face.png',folder/'mouse (1).png',folder/'nose (1).png',folder/'eye (1).png']:
        im.alpha_composite(Image.open(path).convert('RGBA'))
    return im

def composed(gender,cloth_file):
    folder=ROOT/'NIE'/gender;im=Image.new('RGBA',(360,360))
    for path in [cloth_file,folder/'girl_face.png',folder/'mouse (1).png',folder/'nose (1).png',folder/'eye (1).png']:
        im.alpha_composite(Image.open(path).convert('RGBA'))
    return im

def skin_mask(image):
    a=np.array(image.convert('RGBA'));r=a[:,:,:3].astype(int)
    return (a[:,:,3]>128)&(r[:,:,0]>=235)&(r[:,:,1]>=165)&(r[:,:,0]-r[:,:,1]>=14)&(r[:,:,1]-r[:,:,2]>=9)

anatomy={
    'boy':{'chinReferenceX':176,'chinY':296,'temples':[[93,170],[264,170]],'templeZones':[[83,147,113,190],[247,147,277,190]],'earEnvelopeApprox':[[78,173,106,227],[251,174,275,225]],'skinGuardRows':[270,322]},
    'girl':{'chinReferenceX':182,'chinY':274,'temples':[[93,150],[267,150]],'templeZones':[[83,124,113,169],[249,124,279,169]],'earEnvelopeApprox':[[83,152,109,210],[255,153,280,205]],'skinGuardRows':[250,296]}
}

# Raw source measurements, without fitting/recentering hair to bounding boxes.
hair=[]
for gender,info in anatomy.items():
    face=Image.open(ROOT/'NIE'/gender/'girl_face.png').convert('RGBA');mask=np.array(face.getchannel('A'))>=128
    ys,xs=np.where(mask);info['faceAlphaBoundsExclusive']=[int(xs.min()),int(ys.min()),int(xs.max()+1),int(ys.max()+1)]
    info['chinBottomXs']=[int(x) for x in np.where(mask[info['chinY']])[0]]
    for file in sorted((ROOT/'NIE'/gender).glob('hair_qian*.png')):
        im=Image.open(file).convert('RGBA');alpha=im.getchannel('A').point(lambda v:255 if v>=128 else 0)
        hair.append({'gender':gender,'file':file.name,'alphaBoundsExclusive':list(alpha.getbbox())})
(OUT/'anatomical-landmarks.json').write_text(json.dumps({'canvas':[360,360],'runtimeCanvas':[300,300],'runtimeScale':5/6,'coordinateOrigin':'top-left','anatomy':anatomy,'nativeFrontHairBounds':hair,'notes':['Temples and ear envelopes are approximate anatomical attachment guides, not clipping masks.','Hair alpha bounds include free tufts, long locks and accessories; they do not define skull anchors.','Skin color measurements are approximate; a run ending at y359 is censored by the canvas boundary.']},ensure_ascii=False,indent=2),encoding='utf-8')

# Coordinate plates: no new hairstyle is drawn, so the frame cannot become a
# style silhouette reference by mistake.
plate=Image.new('RGB',(1240,920),BG);draw=ImageDraw.Draw(plate)
draw.text((30,18),'固定人体坐标；头发外框不锁定',font=FONT,fill=INK)
for i,gender in enumerate(['boy','girl']):
    info=anatomy[gender];ox=55+i*610;oy=105;scale=1.45
    base=Image.new('RGBA',(360,360),'#e1dbd2');base.alpha_composite(original_body(gender,'cloth (1).png'))
    coat=Image.open(ROOT/'NIE'/gender/'cloth (1).png').convert('RGBA');face=Image.open(ROOT/'NIE'/gender/'girl_face.png').convert('RGBA')
    guard=skin_mask(coat)&(np.array(face.getchannel('A'))<128)
    lo,hi=info['skinGuardRows'];guard[:lo]=False;guard[hi:]=False;guard[:,:135]=False;guard[:,225:]=False
    overlay=np.zeros((360,360,4),dtype=np.uint8);overlay[guard]=[46,128,115,115];base.alpha_composite(Image.fromarray(overlay))
    base=base.resize((522,522),Image.Resampling.LANCZOS);plate.paste(base.convert('RGB'),(ox,oy))
    def pt(x,y):return (ox+x*scale,oy+y*scale)
    for y in range(0,361,40):
        yy=oy+y*scale;draw.line((ox,yy,ox+522,yy),fill='#c1b9ac',width=1);draw.text((ox-32,yy-8),str(y),font=TINY,fill=INK)
    for x in range(0,361,60):draw.text((ox+x*scale-8,oy+528),str(x),font=TINY,fill=INK)
    cx=info['chinReferenceX'];draw.line((*pt(cx,0),*pt(cx,360)),fill=FIX,width=2)
    # Anatomical scalp is the skin dome in the existing face file, not hair crown.
    a=np.array(face.getchannel('A'))>=128;limit=info['temples'][0][1]
    for y in range(info['faceAlphaBoundsExclusive'][1],limit):
        xx=np.where(a[y])[0]
        if len(xx) and y%4<2:
            for x in [xx.min(),xx.max()]:draw.ellipse((*pt(x-1,y-1),*pt(x+1,y+1)),fill=FREE)
    for zone in info['templeZones']:
        draw.rectangle((*pt(zone[0],zone[1]),*pt(zone[2],zone[3])),outline=FIX,width=3)
    for x,y in info['temples']:draw.ellipse((*pt(x-3,y-3),*pt(x+3,y+3)),fill=FIX)
    cy=info['chinY'];draw.line((*pt(100,cy),*pt(260,cy)),fill=NECK,width=2)
    draw.text((ox,70),'男' if gender=='boy' else '女',font=FONT,fill=INK)
    notes=[f"下巴中心参考：x≈{cx}（不替代头骨多点定位）",f"下巴底：y={cy}",f"颞部参考：{info['temples'][0]} / {info['temples'][1]}", '红框：发根接入区域，不是按框裁切', '蓝虚线：现有头皮轮廓，不是头发外轮廓', '绿色：原版可见颈侧参考，不给头发挖洞']
    for j,line in enumerate(notes):draw.text((ox,oy+564+j*31),line,font=SMALL,fill=INK)
draw.text((35,884),'统一使用 360×360 整张画布；刘海与鬓发可以自然遮住脸、耳和外眼角。',font=SMALL,fill=INK)
plate.save(OUT/'anatomical-anchors.png')

# Isolate clothing, with the exact SAME bare head/features and no hair.
specs=[('boy-taixuan','cloth_taixuan (1).png'),('boy-baicao','cloth_baicao (1).png'),('boy-tiangong','cloth_tiangong (1).png'),('boy-lingshou','cloth_lingshou (1).png'),('boy-qingyin','cloth_qinggong (1).png')]
sheet=Image.new('RGB',(1800,820),BG);draw=ImageDraw.Draw(sheet)
for c,(design_id,native) in enumerate(specs):
    d=INDEX['sets'][design_id]
    for row,(label,file) in enumerate([('原版衣服',ROOT/'NIE/boy'/native),('生成衣服',GENERATED/d['assets']['cloth']['layer'])]):
        tile=Image.new('RGBA',(360,360),'#ded7cc');tile.alpha_composite(composed('boy',file));sheet.paste(tile.convert('RGB'),(c*360,row*410+42))
        draw.text((c*360+10,row*410+9),d['sect']+' / '+label,font=SMALL,fill=INK)
        y=row*410+42+296;draw.line((c*360+120,y,c*360+240,y),fill=FIX,width=2)
sheet.save(OUT/'male-clothing-only-comparison.jpg',quality=98)

# Close-up used in the explanation: the fixed head is identical in both columns.
close=Image.new('RGB',(1100,600),BG);draw=ImageDraw.Draw(close)
for i,(label,path) in enumerate([('原版天工阁',ROOT/'NIE/boy/cloth_tiangong (1).png'),('生成天工阁',GENERATED/'boy-tiangong/layers/cloth.png')]):
    tile=Image.new('RGBA',(360,360),'#ded7cc');tile.alpha_composite(composed('boy',path))
    crop=tile.crop((95,230,265,360)).resize((510,390),Image.Resampling.NEAREST);x=30+i*550;close.paste(crop.convert('RGB'),(x,65))
    draw.text((x,18),label,font=FONT,fill=INK)
    y=65+(296-230)*3;draw.line((x,y,x+510,y),fill=FIX,width=2);draw.text((x+8,y+6),'下巴 y=296',font=SMALL,fill=FIX)
    y310=65+(310-230)*3;draw.line((x,y310,x+510,y310),fill=FREE,width=2)
    draw.text((x,475),'中央可见肤色：≥63 px' if i==0 else '中央可见肤色：约17 px',font=FONT,fill=INK)
    draw.text((x,515),'y=310 处肤色宽度：约85 px' if i==0 else 'y=310 处肤色宽度：约8 px',font=SMALL,fill=INK)
draw.text((30,566),'同一原版脸部；不加头发。肤色区域按颜色连通估算，含领口内上胸，不能当作解剖颈长。',font=TINY,fill=INK)
close.save(OUT/'male-neck-detail.png')

# Front silhouette references: bounds visibly vary across valid native hair.
examples=[2,3,5]
sheet=Image.new('RGB',(1080,455),BG);draw=ImageDraw.Draw(sheet)
for i,n in enumerate(examples):
    file=ROOT/'NIE/boy'/f'hair_qian ({n}).png';im=Image.open(file).convert('RGBA');bound=im.getchannel('A').point(lambda v:255 if v>=128 else 0).getbbox()
    tile=Image.new('RGBA',(360,360),'#ded7cc');tile.alpha_composite(original_body('boy','cloth (1).png'));tile.alpha_composite(im);sheet.paste(tile.convert('RGB'),(i*360,45))
    draw.text((i*360+10,10),f'原版前发 {n}：最高点 y={bound[1]}',font=SMALL,fill=INK)
    draw.text((i*360+10,417),'最高点含发丝，不等于头骨顶点',font=TINY,fill=INK)
sheet.save(OUT/'native-hair-top-variation.jpg',quality=98)
print(json.dumps({'faceLandmarks':anatomy,'figures':['anatomical-anchors.png','male-neck-detail.png','male-clothing-only-comparison.jpg','native-hair-top-variation.jpg']},ensure_ascii=False))
