from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import json,hashlib,zipfile,numpy as np
from export_layers import render
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[1]
PLAN=json.loads((OUT/'plan.json').read_text(encoding='utf-8'));SPECS={d['id']:d for d in PLAN['sets']}
FONT=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',18);BG='#f0ece6'
def read(p):return Image.open(p).convert('RGBA')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
def backed(im,color=BG):
    bg=Image.new('RGBA',im.size,color);bg.alpha_composite(im);return bg.convert('RGB')
def grid(items,cols,size,path):
    w,h=size;im=Image.new('RGB',(cols*w,((len(items)+cols-1)//cols)*(h+40)),BG);dr=ImageDraw.Draw(im)
    for i,(item,label) in enumerate(items):
        x=i%cols*w;y=i//cols*(h+40);im.paste(backed(item),(x,y));dr.text((x+12,y+h+9),label,font=FONT,fill='#3b3334')
    im.save(path,quality=95)
def faces(d):
    body=ROOT/'NIE'/d['gender']
    return [read(body/'girl_face.png'),read(body/f"mouse ({d['mouth']}).png"),read(body/'nose (1).png'),read(body/f"eye ({d['eye']}).png")]
def full_render(source,m):
    a=m[0][0];dx=m[0][2]+120;dy=m[1][2]+120
    return read(source).transform((600,600),Image.Transform.AFFINE,(1/a,0,-dx/a,0,1/a,-dy/a),resample=Image.Resampling.BICUBIC)
def mix(hair_id,cloth_id):
    d=SPECS[hair_id];parts=json.loads((OUT/hair_id/'fit-report.json').read_text(encoding='utf-8'))['parts'];im=Image.new('RGBA',(600,600))
    im.alpha_composite(full_render(OUT/parts['hair_hou']['source'],parts['hair_hou']['sourceToNativeMatrix']))
    im.alpha_composite(read(OUT/cloth_id/'layers/cloth.png'),(120,120))
    for layer in faces(d):im.alpha_composite(layer,(120,120))
    im.alpha_composite(full_render(OUT/parts['hair_qian']['source'],parts['hair_qian']['sourceToNativeMatrix']))
    return im.crop((30,30,570,480))

index={'revision':'round2-crown-v12','count':10,'nativeCanvas':[360,360],'gameDisplay':[300,300],
       'scope':'Seven low main crowns corrected; three female hairstyles and all ten garments reused byte-identically from V11. No existing runtime assets replaced. Look names are labels, not new NPCs.',
       'layerOrder':['hair_hou','cloth','native face','native mouth/nose/eyes','hair_qian','deco'],
       'normalization':'Positive uniform scale plus translation, using original facial features and shared features against each NEW complete master. No per-axis stretch, hair-bounds recentering or face-shaped subtraction.',
       'sets':[]}
deliver=['plan.json','asset-index.json','export_layers.py','usage.txt','used-generation-prompts.json','selected-generations.json','verification.json','visual-review.json','crown-height-check.json','baseline-verification.json','before-after-seven.jpg','before-after-focus.jpg','before-after-boys.jpg','before-after-girls.jpg']
checks=[];gallery=[];native=[];necks=[];master_pairs=[];notes=[]
for gender in ['girl','boy']:
    for d in [d for d in PLAN['sets'] if d['gender']==gender]:
        folder=OUT/d['id'];report=json.loads((folder/'fit-report.json').read_text(encoding='utf-8'));parts=report['parts']
        label=d['sect']+' · '+d['name'];gallery.append((read(folder/'full-crown-preview.png'),label));native.append((read(folder/'portrait.png'),label))
        entry={k:d[k] for k in ['id','gender','name','sect','eye','mouth','front','rear','cloth']};entry['neck']=report['neck'];entry['parts']={};entry['originalFace']={'path':f"NIE/{gender}/girl_face.png",'sha256':sha(ROOT/'NIE'/gender/'girl_face.png'),'position':[0,0],'scale':1}
        for part,spec in parts.items():
            im=read(folder/'layers'/(part+'.png'));arr=np.array(im)
            assert im.size==(360,360) and (arr[:,:,3]==0).sum()>15000
            assert np.array_equal(arr,np.array(render(OUT/spec['source'],spec['sourceToNativeMatrix'])))
            runtime=f"{d['id']}/layers/{part}.png";entry['parts'][part]={**spec,'runtime':runtime,'sha256':sha(OUT/runtime),'sourceSha256':sha(OUT/spec['source'])}
            checks.append({'id':d['id'],'part':part,'nativeRGBA':True,'reexportPixelExact':True,'sha256':sha(OUT/runtime)})
            deliver.extend([runtime,spec['source'],spec['rawSource']])
            if 'fallback' in spec['registration']['method'].lower():notes.append({'id':d['id'],'part':part,'method':spec['registration']['method']})
        index['sets'].append(entry)
        grid([(read(folder/'layers/hair_hou.png'),'后发'),(read(folder/'layers/cloth.png'),'服装与颈部'),(read(folder/'layers/hair_qian.png'),'前发'),(read(folder/'portrait.png'),'原脸叠合')],4,(360,360),folder/'layer-strip.jpg')
        # Outfit and neck inspection keeps the original face above the new cloth.
        garment=read(folder/'layers/cloth.png')
        for layer in faces(d):garment.alpha_composite(layer)
        garment.save(folder/'garment-native-face.png')
        necks.append((garment.crop((90,240 if gender=='girl' else 260,270,360)).resize((360,240),Image.Resampling.LANCZOS),label))
        master=read(folder/'master-face-calibrated.png').crop((30,30,570,480))
        master_pairs.extend([(master,d['name']+' 完整母版'),(read(folder/'full-crown-preview.png'),d['name']+' 原脸拆层叠合')])
        for name in ['portrait.png','full-crown-preview.png','layer-strip.jpg','garment-native-face.png','fit-report.json','master-registration.json','sources/master-board.png']:deliver.append(f"{d['id']}/{name}")

dump(OUT/'asset-index.json',index)
dump(OUT/'verification.json',{'sets':10,'runtimeLayers':30,'allReexportsPixelExact':True,'allUniformTransforms':True,'allOriginalFacesAtOriginScale1':True,'checks':checks,'placementFallbacksRequiringVisualReview':notes,'note':'Technical checks and agent review are not user aesthetic acceptance.'})
grid(gallery,5,(540,450),OUT/'ten-new-sets-overview.jpg');grid(native,5,(360,360),OUT/'native-360-overview.jpg');grid(necks,5,(360,240),OUT/'neck-check.jpg');grid(master_pairs,4,(540,450),OUT/'master-vs-native-comparisons.jpg')
deliver+=['ten-new-sets-overview.jpg','native-360-overview.jpg','neck-check.jpg','master-vs-native-comparisons.jpg']
for gender in ['girl','boy']:
    group=[d for d in PLAN['sets'] if d['gender']==gender]
    items=[(read(OUT/d['id']/'full-crown-preview.png'),d['sect']+' · '+d['name']) for d in group]
    grid(items,3,(540,450),OUT/(gender+'-overview.jpg'))
    dark=Image.new('RGB',(2700,450),'#293440')
    for i,(im,_) in enumerate(items):dark.paste(backed(im,'#293440'),(i*540,0))
    dark.save(OUT/(gender+'-dark-audit.jpg'),quality=95)
    layers=[(read(OUT/d['id']/'layers'/(part+'.png')),d['name']+(' 后发' if part=='hair_hou' else ' 前发')) for part in ['hair_hou','hair_qian'] for d in group]
    grid(layers,5,(360,360),OUT/(gender+'-hair-layers.jpg'))
    grid([(read(OUT/d['id']/'garment-native-face.png'),d['name']) for d in group],5,(360,360),OUT/(gender+'-outfit-check.jpg'))
    deliver+=[gender+'-'+name+'.jpg' for name in ['overview','dark-audit','hair-layers','outfit-check']]

recipes=[('girl-taixuan-02','girl-qingyin-02'),('girl-baicao-02','girl-lingshou-02'),('girl-qingyin-02','girl-tiangong-02'),('boy-tiangong-02','boy-qingyin-02'),('boy-lingshou-02','boy-taixuan-02'),('boy-qingyin-02','boy-baicao-02')]
grid([(mix(h,c),SPECS[h]['name']+'发 × '+SPECS[c]['name']+'衣') for h,c in recipes],3,(540,450),OUT/'mix-and-match-preview.jpg');deliver.append('mix-and-match-preview.jpg')
records=[];selected={}
for path in sorted(OUT.glob('generation-*.json')):
    for row in json.loads(path.read_text(encoding='utf-8')):
        portable={**row,'ledger':path.name,'refs':[Path(p).relative_to(OUT).as_posix() for p in row['refs']]}
        design_id,part=row['key'].split('/')
        if row.get('sourcePackagePath'):packaged_source=row['sourcePackagePath']
        elif row.get('status')=='superseded':
            snapshot='master-before-front-edit.png' if design_id.startswith('boy-') else 'master-before-fringe-edit.png'
            packaged_source=f'{design_id}/references/{snapshot}'
        else:packaged_source=f'{design_id}/sources/{part}-board.png'
        assert (OUT/packaged_source).is_file()
        portable['originalGenerationPath']=row.get('originalGenerationPath',portable['path']);portable['path']=packaged_source
        records.append(portable);deliver.extend(portable['refs']);deliver.append(packaged_source)
        if row.get('status')!='superseded':selected[row['key']]=portable
dump(OUT/'used-generation-prompts.json',{'tool':'built-in image_gen','records':records,'selectedMap':'selected-generations.json','note':'Superseded design attempts retained only as prompt provenance; final source selection is explicit.'})
dump(OUT/'selected-generations.json',selected)
if (OUT/'pose-overrides.json').exists():deliver.append('pose-overrides.json')
(OUT/'usage.txt').write_text('''V12：第二轮七款发型头顶增厚修正
沿用V11的5女款、5男款。修正5男款以及山雀、听澜的主发体高度；女生前三款发型和全部10套服装图层逐字节沿用V11。每套为一个搭配标签，不是新增NPC。发型与同一性别服装可分别换搭，mix-and-match-preview为实际原脸叠合示例。
每套layers/含360×360 RGBA：hair_hou后发、cloth服装/完整颈部、hair_qian前发。
叠放：后发→服装/颈部→游戏原脸与原五官→前发→装饰。原脸和五官始终原坐标(0,0)、缩放1，不要烘焙生成脸替换游戏脸。
主发体有上抬发根和软弧厚度；完整鬓角可遮耳/脸缘，宽大辫根与后脑发片位于脸后，避免斜切脸颊。后发闭合，不重复前额刘海。服装保留低领与可见颈部。
所有创作、换装与拆层使用内置image_gen。技术导出仅移除四角定位圆点，并做整体等比缩放和位移；没有单轴拉伸，也没有沿脸/耳/下颌做裁切蒙版。
不要按每层不透明像素裁边、居中或分别拉伸；按整个360画布统一绘制。
full-crown-preview在原生比例下增加头顶/左右各90像素检查边距，底边仍为当前原生肩线裁切。native-360-overview显示当前运行时画布会裁掉的高发髻/发梢。
sources-clean是仅去掉定位圆点的高分辨率拆层图，asset-index记录唯一等比缩放/平移矩阵。仅需Pillow即可复现：python export_layers.py <输出目录>。
本轮是独立新增素材包，未覆盖NIE原图、未改游戏资源表。原脸视觉检查与技术核验不代表用户审美验收。
''',encoding='utf-8')
if (OUT/'visual-review.json').exists():
    path=OUT/'xianxia-round2-crown-v12.zip'
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
        for name in sorted(set(deliver)):z.write(OUT/name,name)
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None
        assert len([n for n in z.namelist() if '/layers/' in n and n.endswith('.png')])==30
    print('Release bytes',path.stat().st_size)
print('Verified30 native layers; exported ten-look and mix-and-match reviews.')
