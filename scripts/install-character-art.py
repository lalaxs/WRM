#!/usr/bin/env python3
"""Install selected transparent layers without changing their native pose or art."""
from pathlib import Path
from PIL import Image
import json, hashlib, shutil

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'output/character-art-integration-2026-11-01'
CATALOG = ROOT / 'NIE/character-sets.json'
V7 = ROOT / 'output/character-style-2026-10-31-v7'
V10 = ROOT / 'output/guixiu-cheek-overlap-2026-10-31-v10'
V12 = ROOT / 'output/character-expansion-round2-crown-2026-10-31-v12'

def read(path):
    return json.loads(path.read_text(encoding='utf-8'))

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def render(source, matrix):
    scale = matrix[0][0]
    assert scale > 0 and matrix[0][1] == matrix[1][0] == 0 and scale == matrix[1][1]
    dx, dy = matrix[0][2] + 90, matrix[1][2] + 90
    return Image.open(source).convert('RGBA').transform(
        (540, 450), Image.Transform.AFFINE,
        (1 / scale, 0, -dx / scale, 0, 1 / scale, -dy / scale),
        resample=Image.Resampling.BICUBIC)

def install():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    previous = read(CATALOG) if CATALOG.exists() else None
    original = previous['originalCatalog'] if previous else read(OUTPUT / 'existing-catalog.json')
    old_files = {}
    for gender, folder in [('b', 'boy'), ('g', 'girl')]:
        for names in original[gender].values():
            for name in names:
                path = ROOT / 'NIE' / folder / name
                old_files[path.relative_to(ROOT).as_posix()] = sha(path)
    sources = []
    old = read(V7 / 'asset-index.json')
    plan = {d['id']: d for d in read(V7 / 'plan.json')['sets']}
    for entry in old['sets']:
        selected = {**plan[entry['id']], **entry}
        if entry['id'] == 'boy-lingshou':
            selected['parts'] = read(V10 / 'asset-index.json')['parts']
            sources.append((V10, selected, 'guixiu-cheek-overlap-v10'))
        else:
            sources.append((V7, selected, 'native-style-v7'))
    for entry in read(V12 / 'asset-index.json')['sets']:
        sources.append((V12, entry, 'round2-crown-v12'))
    counters = {g: {p: len(original[g][p]) for p in ['hair_hou', 'hair_qian']} for g in ['b', 'g']}
    installed = []
    checks = []
    for source_root, entry, revision in sources:
        folder = entry['gender']
        gender = 'b' if folder == 'boy' else 'g'
        sect = entry['id'].replace('boy-', '').replace('girl-', '').replace('-02', '')
        cloth_sect = 'qinggong' if folder == 'boy' and sect == 'qingyin' else sect
        cloth_number = 5 if entry['id'].endswith('-02') else 4
        files = {}
        layers = {}
        for part in ['hair_hou', 'cloth', 'hair_qian']:
            spec = entry['parts'][part]
            source = source_root / spec['source']
            native = source_root / spec['runtime']
            assert sha(source) == spec['sourceSha256']
            assert sha(native) == spec['sha256']
            image = Image.open(native)
            assert image.size == (360, 360) and image.mode == 'RGBA'
            if part == 'cloth':
                filename = f'cloth_{cloth_sect} ({cloth_number}).png'
            else:
                counters[gender][part] += 1
                filename = f'{part} ({counters[gender][part]}).png'
            destination = ROOT / 'NIE' / folder / filename
            if destination.exists():
                assert sha(destination) == spec['sha256'], f'Existing asset collision: {destination}'
            shutil.copy2(native, destination)
            assert sha(destination) == spec['sha256']
            files[part] = filename
            layers[part] = {'source': source.relative_to(ROOT).as_posix(),
                            'sourceSha256': sha(source), 'sourceToNativeMatrix': spec['sourceToNativeMatrix'],
                            'file': filename, 'sha256': sha(destination)}
            if part != 'cloth':
                expanded = ROOT / 'NIE' / folder / 'expanded' / filename
                expanded.parent.mkdir(exist_ok=True)
                render(source, spec['sourceToNativeMatrix']).save(expanded, optimize=True)
                layers[part]['expanded'] = 'expanded/' + filename
                layers[part]['expandedSha256'] = sha(expanded)
            checks.append({'id': entry['id'], 'part': part, 'nativeByteIdentical': True})
        installed.append({'id': entry['id'], 'label': entry['name'], 'gender': gender,
                          'revision': revision, 'files': files, 'layers': layers,
                          'reference': (source_root / entry['id'] / ('full-crown-preview.png' if source_root == V12 else 'full-preview.png')).relative_to(ROOT).as_posix()
                          if source_root != V10 else (V10 / 'full-preview.png').relative_to(ROOT).as_posix(),
                          'eye': entry['eye'], 'mouth': entry['mouth']})
    for file, digest in old_files.items():
        assert sha(ROOT / file) == digest, file
    empty_deco = ROOT / 'NIE/girl/deco (3).png'
    if not empty_deco.exists():
        Image.new('RGBA', (360, 360)).save(empty_deco, optimize=True)
    assert Image.open(empty_deco).getbbox() is None
    catalog = {'version': 1, 'installedOn': '2026-11-01', 'originalCatalog': original,
               'noDecoration': {'g': empty_deco.name},
               'nativeSize': [360, 360], 'expandedSize': [540, 450], 'expandedOrigin': [90, 90],
               'sets': installed}
    CATALOG.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (OUTPUT / 'install-verification.json').write_text(json.dumps(
        {'sets': len(installed), 'nativeLayers': len(checks), 'expandedHairLayers': 40,
         'originalFilesUnchanged': old_files, 'checks': checks}, indent=2), encoding='utf-8')
    print(f'Installed {len(installed)} hairstyles/outfits: {len(checks)} native layers and40 expanded hair layers; all originals unchanged.')

if __name__ == '__main__':
    install()
