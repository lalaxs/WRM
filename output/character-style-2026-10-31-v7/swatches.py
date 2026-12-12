from pathlib import Path
from PIL import Image
import numpy as np,json
OUT=Path(__file__).resolve().parent
for folder in OUT.iterdir():
    if not folder.is_dir() or not (folder/'fit-report.json').exists():continue
    spec=json.loads((folder/'fit-report.json').read_text(encoding='utf-8'))['parts']['hair_qian'];m=spec['sourceToNativeMatrix'];a=m[0][0];dx=m[0][2]+120;dy=m[1][2]+120
    im=Image.open(OUT/spec['source']).convert('RGBA').transform((600,600),Image.Transform.AFFINE,(1/a,0,-dx/a,0,1/a,-dy/a),resample=Image.Resampling.BICUBIC)
    arr=np.array(im);best=None
    for y in range(90,280,10):
        for x in range(140,370,10):
            tile=arr[y:y+90,x:x+110];opaque=tile[:,:,3]>220
            score=opaque.mean()+.002*tile[:,:,:3][opaque].std() if opaque.any() else 0
            if best is None or score>best[0]:best=(score,x,y)
    _,x,y=best;im.crop((x,y,x+110,y+90)).save(folder/'references/repaint-style-detail.png')
print('Updated completed-front surface swatches.')
