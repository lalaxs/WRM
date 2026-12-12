"""Reproduce the 30 native RGBA layers using Pillow and the saved uniform matrices."""
from pathlib import Path
from PIL import Image
import json, sys

BASE = Path(__file__).resolve().parent

def render(source, matrix):
    a, _, dx = matrix[0]
    _, b, dy = matrix[1]
    assert abs(a-b) < 1e-12 and a > 0
    assert matrix[0][1] == matrix[1][0] == 0
    return Image.open(source).convert('RGBA').transform(
        (360, 360), Image.Transform.AFFINE,
        (1/a, 0, -dx/a, 0, 1/a, -dy/a),
        resample=Image.Resampling.BICUBIC)

if __name__ == '__main__':
    destination = Path(sys.argv[1]) if len(sys.argv) > 1 else BASE/'reexported'
    index = json.loads((BASE/'asset-index.json').read_text(encoding='utf-8'))
    for design in index['sets']:
        for part, spec in design['parts'].items():
            output = destination/design['id']/'layers'/(part+'.png')
            output.parent.mkdir(parents=True, exist_ok=True)
            render(BASE/spec['source'], spec['sourceToNativeMatrix']).save(output)
    print('Exported 30 native layers to', destination)
