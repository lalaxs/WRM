from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import json,hashlib,zipfile,numpy as np
from export_layers import render
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[1];BASE=OUT.parent/'guixiu-raised-crown-2026-10-31-v9'
def read(p):return Image.open(p).convert('RGBA')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
def backed(im,color='#f0ece6'):
    bg=Image.new('RGBA',im.size,color);bg.alpha_composite(im);return bg.convert('RGB')
font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',20)
plan=json.loads((OUT/'plan.json').read_text(encoding='utf-8'));report=json.loads((OUT/'fit-report.json').read_text(encoding='utf-8'))
index={'revision':'guixiu-cheek-overlap-v10','id':'boy-lingshou','name':plan['name'],'canvas':[360,360],
       'nativeFace':{'path':'NIE/boy/girl_face.png','sha256':sha(ROOT/'NIE/boy/girl_face.png'),'position':[0,0],'scale':1},
       'layerOrder':['hair_hou','cloth','native face','native mouth/nose/eyes','hair_qian','deco'],
       'division':'The closed rear already supplies the hair behind the cheek. Front excludes the erroneous inner upper-braid sheet and retains the separate temple wisp and shoulder-front braid.',
       'parts':{}}
deliver=['plan.json','asset-index.json','fit-report.json','export_layers.py','usage.txt','verification.json','visual-review.json','used-generation-prompts.json','portrait.png','full-preview.png','review-preview.jpg','before-after.jpg','left-cheek-comparison.jpg','layer-strip.jpg','dark-audit.jpg','native-360-preview.jpg','crown-preservation.json','sources/hair_qian-board.png']
checks=[]
for part,spec in report['parts'].items():
    im=read(OUT/'layers'/(part+'.png'));arr=np.array(im)
    assert im.size==(360,360) and (arr[:,:,3]==0).sum()>15000
    assert np.array_equal(arr,np.array(render(OUT/spec['source'],spec['sourceToNativeMatrix'])))
    path=f'layers/{part}.png';index['parts'][part]={**spec,'runtime':path,'sha256':sha(OUT/path),'sourceSha256':sha(OUT/spec['source'])}
    checks.append({'part':part,'nativeRGBA':True,'reexportPixelExact':True,'sha256':sha(OUT/path)})
    deliver.extend([path,spec['source']])
for part in ['cloth','hair_hou']:assert sha(OUT/'layers'/(part+'.png'))==sha(BASE/'layers'/(part+'.png'))
dump(OUT/'asset-index.json',index)

def solid_crown_top(folder):
    spec=json.loads((folder/'fit-report.json').read_text(encoding='utf-8'))['parts']['hair_qian'];m=spec['sourceToNativeMatrix'];a=m[0][0];dx=m[0][2]+120;dy=m[1][2]+120
    im=read(folder/spec['source']).transform((600,600),Image.Transform.AFFINE,(1/a,0,-dx/a,0,1/a,-dy/a),resample=Image.Resampling.BICUBIC)
    counts=(np.array(im)[:,:,3][:,240:360]>220).sum(axis=1)
    return int(np.flatnonzero(counts>50)[0]-120)
old_top=solid_crown_top(BASE);new_top=solid_crown_top(OUT)
assert abs(new_top-old_top)<=2
old_alpha=np.array(read(BASE/'layers/hair_qian.png'))[:,:,3];new_alpha=np.array(read(OUT/'layers/hair_qian.png'))[:,:,3]
face=np.array(read(ROOT/'NIE/boy/girl_face.png'))[:,:,3]
roi=np.zeros((360,360),bool);roi[190:270,95:145]=True
recovered=int(((old_alpha>160)&(new_alpha<50)&(face>240)&roi).sum())
assert recovered>35
metrics={'v9SolidCrownTopNativeY':old_top,'v10SolidCrownTopNativeY':new_top,'method':'First dense crown row in native x120:240 with >50 pixels alpha>220; full source render, not clipped runtime.','rearByteIdenticalToV9':True,'clothByteIdenticalToV9':True,'nativeFacePixelsRevealedInCheekROI':recovered,'note':'Only occlusion changes; original native skin is never repainted.'}
dump(OUT/'crown-preservation.json',metrics)
dump(OUT/'verification.json',{'layers':3,'allReexportsPixelExact':True,'allUniformTransforms':True,'rearAndClothByteIdenticalToV9':True,'crownCheck':metrics,'checks':checks,'note':'Technical checks do not imply user aesthetic acceptance.'})
new=read(OUT/'full-preview.png');old=read(BASE/'full-preview.png')
backed(new).save(OUT/'review-preview.jpg',quality=96);backed(new,'#293440').save(OUT/'dark-audit.jpg',quality=96);backed(read(OUT/'portrait.png')).save(OUT/'native-360-preview.jpg',quality=96)
comparison=Image.new('RGB',(1200,640),'#f0ece6');draw=ImageDraw.Draw(comparison)
for i,(im,label) in enumerate([(old,'上一版 V9'),(new,'归岫 · 修顺左脸遮挡')]):
    comparison.paste(backed(im),(i*600,0));draw.text((i*600+18,610),label,font=font,fill='#3b3334')
comparison.save(OUT/'before-after.jpg',quality=96)
detail=Image.new('RGB',(800,600),'#f0ece6');draw=ImageDraw.Draw(detail)
for i,(path,label) in enumerate([(BASE/'portrait.png','修复前'),(OUT/'portrait.png','修复后')]):
    crop=backed(read(path)).crop((65,150,165,290)).resize((400,560),Image.Resampling.LANCZOS)
    detail.paste(crop,(i*400,0));draw.text((i*400+15,570),label,font=font,fill='#3b3334')
detail.save(OUT/'left-cheek-comparison.jpg',quality=96)
strip=Image.new('RGB',(1080,400),'#f0ece6');draw=ImageDraw.Draw(strip)
for i,(part,label) in enumerate([('hair_hou','后发（沿用 V9）'),('hair_qian','前发（局部修复）'),('cloth','服装与颈部（沿用 V9）')]):
    strip.paste(backed(read(OUT/'layers'/(part+'.png'))),(i*360,0));draw.text((i*360+10,370),label,font=font,fill='#3b3334')
strip.save(OUT/'layer-strip.jpg',quality=96)
records=[]
for path in sorted(OUT.glob('generation-*.json')):
    for row in json.loads(path.read_text(encoding='utf-8')):
        portable={**row,'ledger':path.name,'refs':[Path(p).relative_to(OUT).as_posix() for p in row['refs']]};records.append(portable);deliver.extend(portable['refs'])
dump(OUT/'used-generation-prompts.json',{'tool':'built-in image_gen','records':records,'selected':'generation-02.json: front only. Rear/cloth reused byte-identically from V9.','scope':'Local viewer-left cheek/upper-braid occlusion correction, preserving approved crown height.'})
(OUT/'usage.txt').write_text('''归岫 V10：左脸发片遮挡修复
V9头顶高度已被用户认可。本次只修前发层里压到左脸颊的辫根斜片；原有闭合后发承担脸后遮挡，细鬓发和肩前粗辫保留在前层。
后发和服装均与V9逐字节相同。游戏原脸、五官、耳朵、颈部保持原坐标(0,0)、缩放1，没有重画皮肤或沿脸裁切蒙版。
layers/三张360×360 RGBA：hair_hou后发、cloth服装、hair_qian前发。
叠放：后发→服装/颈部→游戏原脸与五官→前发。不要按不透明边界分别裁边居中或拉伸。
full-preview仅增加120像素边距。native-360-preview显示现有游戏画布的实际裁切。left-cheek-comparison为相同原生区域的放大对比。
前发创作修改由内置image_gen完成；导出只做四个技术定位点移除及整体等比缩放/位移。按未修改的头顶、额前和右鬓发配准，修复区不参与定位。复现只需Pillow：python export_layers.py <输出目录>。
独立替换素材包，未覆盖NIE原图或游戏资源表。技术与代理视觉检查不代表用户审美验收。
''',encoding='utf-8')
if (OUT/'visual-review.json').exists():
    dest=OUT/'guixiu-cheek-overlap-v10.zip'
    with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED) as z:
        for name in sorted(set(deliver)):z.write(OUT/name,name)
    with zipfile.ZipFile(dest) as z:assert z.testzip() is None
    print('Release bytes',dest.stat().st_size)
print('Verification:',metrics)
