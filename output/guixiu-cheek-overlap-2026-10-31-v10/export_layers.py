from pathlib import Path
from PIL import Image
import json,sys
BASE=Path(__file__).resolve().parent
def render(source,m):
    a=m[0][0];dx=m[0][2];dy=m[1][2]
    assert a>0 and a==m[1][1] and m[0][1]==m[1][0]==0
    return Image.open(source).convert('RGBA').transform((360,360),Image.Transform.AFFINE,(1/a,0,-dx/a,0,1/a,-dy/a),resample=Image.Resampling.BICUBIC)
if __name__=='__main__':
    target=Path(sys.argv[1]) if len(sys.argv)>1 else BASE/'reexported'
    index=json.loads((BASE/'asset-index.json').read_text(encoding='utf-8'))
    for spec in index['parts'].values():
        path=target/spec['runtime'];path.parent.mkdir(parents=True,exist_ok=True)
        render(BASE/spec['source'],spec['sourceToNativeMatrix']).save(path)
    print('Exported',len(index['parts']),'native RGBA layers.')
