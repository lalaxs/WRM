from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import json,hashlib,zipfile,shutil
import numpy as np
from export_final_layers import render

OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[1]
BASE=OUT.parent/'character-expansion-2026-10-31-loft-v6'
PLAN=json.loads((OUT/'plan.json').read_text(encoding='utf-8'))
BG='#f0ece6';FONT=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',18)
def read(p):return Image.open(p).convert('RGBA')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
def backed(im,color=BG):
    bg=Image.new('RGBA',im.size,color);bg.alpha_composite(im);return bg.convert('RGB')
def grid(items,cols,size,path):
    w,h=size;result=Image.new('RGB',(cols*w,((len(items)+cols-1)//cols)*(h+40)),BG);dr=ImageDraw.Draw(result)
    for i,(im,label) in enumerate(items):
        x=i%cols*w;y=i//cols*(h+40);result.paste(backed(im),(x,y));dr.text((x+12,y+h+9),label,font=FONT,fill='#393335')
    result.save(path,quality=95)
def native_original(d):
    body=ROOT/'NIE'/d['gender'];im=Image.new('RGBA',(540,540))
    hair_index=2 if d['gender']=='boy' else 1
    rear_index=2 if d['gender']=='boy' else 5
    files=[body/f'hair_hou ({rear_index}).png',OUT/d['id']/'layers/cloth.png',body/'girl_face.png',body/f"mouse ({d['mouth']}).png",body/'nose (1).png',body/f"eye ({d['eye']}).png",body/f'hair_qian ({hair_index}).png']
    for path in files:im.alpha_composite(read(path),(90,90))
    return im.crop((0,0,540,450))

index={'revision':'native-style-v7','canvas':[360,360],'gameDisplay':[300,300],
       'layerOrder':['hair_hou','cloth','native face','native mouth','native nose','native eyes','hair_qian','deco'],
       'normalization':'Positive uniform scale and translation to the broadly accepted V6 whole-layer alpha template. No anisotropic stretch, face/ear clipping or creative pixel filtering.',
       'sets':[]}
checks=[];items=[];native_items=[];deliver=['asset-index.json','plan.json','export_final_layers.py','style-notes.txt','used-generation-prompts.json','verification.json','visual-review.json','references/native-style-sheet.jpg']
for gender in ['girl','boy']:
    for d in [d for d in PLAN['sets'] if d['gender']==gender]:
        folder=OUT/d['id'];report=json.loads((folder/'fit-report.json').read_text(encoding='utf-8'))
        state=json.loads((folder/'preview-state.json').read_text(encoding='utf-8'));assert not state['pendingRestyleParts']
        assert sha(folder/'layers/cloth.png')==sha(BASE/d['id']/'layers/cloth.png')
        record={'id':d['id'],'name':d['name'],'sect':d['sect'],'gender':gender,'eye':d['eye'],'mouth':d['mouth'],'neck':report['neck'],'parts':{},'originalFace':{'path':f'NIE/{gender}/girl_face.png','sha256':sha(ROOT/'NIE'/gender/'girl_face.png'),'position':[0,0],'scale':1}}
        for part in ['hair_hou','cloth','hair_qian']:
            spec=report['parts'][part];image=read(folder/'layers'/(part+'.png'));arr=np.array(image)
            assert image.size==(360,360) and (arr[:,:,3]==0).sum()>15000
            assert np.array_equal(arr,np.array(render(OUT/spec['source'],spec['sourceToNativeMatrix'])))
            path=f"{d['id']}/layers/{part}.png"
            record['parts'][part]={**spec,'runtime':path,'sha256':sha(OUT/path),'sourceSha256':sha(OUT/spec['source'])}
            deliver.extend([path,spec['source']]);checks.append({'id':d['id'],'part':part,'reexportPixelExact':True,'nativeRGBA':True,'sha256':sha(OUT/path)})
            if part!='cloth':deliver.append(f"{d['id']}/references/{part}-plate.png")
        index['sets'].append(record)
        label=d['sect']+' · '+d['name']
        items.append((read(folder/'full-preview.png').crop((30,30,570,480)),label));native_items.append((read(folder/'portrait.png'),label))
        deliver.extend([f"{d['id']}/{n}" for n in ['portrait.png','full-preview.png','fit-report.json','preview-state.json']])
        if (folder/'references/repaint-style-detail.png').exists():deliver.append(f"{d['id']}/references/repaint-style-detail.png")
        grid([(read(folder/'layers/hair_hou.png'),'后发'),(read(folder/'layers/hair_qian.png'),'前发'),(read(folder/'portrait.png'),'原脸叠合')],3,(360,360),folder/'layer-strip.jpg')
        deliver.append(f"{d['id']}/layer-strip.jpg")

dump(OUT/'asset-index.json',index)
dump(OUT/'verification.json',{'layers':len(checks),'sets':10,'allOriginalClothesByteIdenticalToV6':True,'allReexportsPixelExact':True,'allNativeFacesUnscaledAtOrigin':True,'checks':checks,'note':'Technical verification and agent review are not user aesthetic approval.'})
grid(items,5,(540,450),OUT/'ten-sets-overview.jpg')
grid(native_items,5,(360,360),OUT/'native-360-overview.jpg')
deliver+=['ten-sets-overview.jpg','native-360-overview.jpg']
for gender in ['girl','boy']:
    group=[d for d in PLAN['sets'] if d['gender']==gender]
    panels=[(read(OUT/d['id']/'full-preview.png').crop((30,30,570,480)),d['name']) for d in group]
    grid(panels,3,(540,450),OUT/f'{gender}-overview.jpg')
    dark=Image.new('RGB',(2700,450),'#293440')
    for i,(im,_) in enumerate(panels):dark.paste(backed(im,'#293440'),(i*540,0))
    dark.save(OUT/f'{gender}-dark-audit.jpg',quality=95)
    layers=[(read(OUT/d['id']/'layers'/(part+'.png')),d['name']+(' 后发' if part=='hair_hou' else ' 前发')) for part in ['hair_hou','hair_qian'] for d in group]
    grid(layers,5,(360,360),OUT/f'{gender}-hair-layers.jpg')
    deliver += [f'{gender}-{n}.jpg' for n in ['overview','dark-audit','hair-layers']]

# Each row compares actual native style, V6, and the restyled V7 at equal face scale.
focus=[];all_comparisons=[]
for design_id in ['girl-taixuan','boy-tiangong','boy-lingshou']:
    d=next(d for d in PLAN['sets'] if d['id']==design_id)
    focus.extend([(native_original(d),'原素材画风参考（发型不同）'),(read(BASE/design_id/'full-crown-preview.png').crop((0,0,540,450)),d['name']+' V6'),(read(OUT/design_id/'full-preview.png').crop((30,30,570,480)),d['name']+' V7')])
grid(focus,3,(540,450),OUT/'style-focus-comparison.jpg')
for d in [d for g in ['girl','boy'] for d in PLAN['sets'] if d['gender']==g]:
    all_comparisons.extend([(read(BASE/d['id']/'full-crown-preview.png').crop((0,0,540,450)),d['name']+' V6'),(read(OUT/d['id']/'full-preview.png').crop((30,30,570,480)),d['name']+' V7')])
grid(all_comparisons,4,(540,450),OUT/'v6-v7-comparisons.jpg')
deliver+=['style-focus-comparison.jpg','v6-v7-comparisons.jpg']
prompts=[]
for f in sorted(OUT.glob('generation-*.json')):
    for row in json.loads(f.read_text(encoding='utf-8')):
        portable={**row,'ledger':f.name}
        portable['refs']=[Path(p).relative_to(OUT).as_posix() for p in row['refs']]
        prompts.append(portable)
dump(OUT/'used-generation-prompts.json',{'tool':'built-in image_gen','records':prompts,'geometrySource':'V6 hair broadly accepted by the user, with limited male #3/#4 cleanup.','referencesArePackaged':True})
(OUT/'style-notes.txt').write_text('''V7 画风校正版
基于 V6 已大致认可的发量、比例和位置，重绘十套前后发。男性3号（天工）和4号（灵兽）合并过碎尖束，保留主体发量和原有发饰。
画风参考为 NIE 原发型：深灰棕底色、细轮廓、较少内部刻线、克制的阴影和集中破折高光。全部创作修改由内置 image_gen 完成；没有用滤镜或代码重画头发。
每套 layers/：hair_hou.png 后发、cloth.png 衣服与颈部、hair_qian.png 前发；均为360×360 RGBA。
叠放：后发→衣服/颈部→原脸→原嘴鼻眼→前发→装饰。原脸五官均保持原坐标、原缩放。服装与V6逐字节相同。
不要按非透明边界分别裁边、居中或拉伸。使用整个360画布按原比例统一绘制。
full-preview.png仅增加120像素边距，不缩放脸。十套总览在原服装底边统一截断；native-360-overview.jpg显示现有运行时画布的实际裁切。
sources-clean/只去除四个技术定位圆点，保留透明度和所有创作像素。asset-index.json记录统一等比缩放/平移；导出仅需Pillow：python export_final_layers.py <输出目录>。
包内为独立素材与预览，未覆盖NIE原图或游戏资源表。此版已做技术检查与代理视觉检查，尚未得到用户画风验收。
''',encoding='utf-8')
if (OUT/'visual-review.json').exists():
    path=OUT/'xianxia-ten-character-sets-native-style-v7.zip'
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
        for name in sorted(set(deliver)):z.write(OUT/name,name)
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None
        assert len([n for n in z.namelist() if '/layers/' in n and n.endswith('.png')])==30
    print('Release bytes',path.stat().st_size)
print('Verified',len(checks),'native layers; rendered review sheets.')
