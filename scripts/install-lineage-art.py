#!/usr/bin/env python3
"""Register generated transparent sprite parts; no painted masks or deformation."""
from pathlib import Path
from PIL import Image
import cv2
import numpy as np
import json, hashlib

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / 'output/character-lineages-2026-11-02'

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def marker_fit(image):
    rgb = np.asarray(image)[:, :, :3]
    mask = ((rgb[:, :, 0] > 190) & (rgb[:, :, 1] < 70) & (rgb[:, :, 2] > 130)).astype('uint8')
    count, labels, stats, centers = cv2.connectedComponentsWithStats(mask)
    points = [centers[i] for i in range(1, count) if stats[i, 4] > 150 and
              (centers[i][0] < image.width * .12 or centers[i][0] > image.width * .88) and
              (centers[i][1] < image.height * .12 or centers[i][1] > image.height * .88)]
    assert len(points) == 4, points
    points.sort(key=lambda p: (p[1] > image.height / 2, p[0]))
    target = np.array([[30, 30], [570, 30], [30, 570], [570, 570]], dtype=float)
    return uniform(np.asarray(points), target)

def uniform(source, target):
    a = np.zeros((len(source) * 2, 3)); b = target.reshape(-1)
    a[::2, 0] = source[:, 0]; a[1::2, 0] = source[:, 1]
    a[::2, 1] = 1; a[1::2, 2] = 1
    scale, dx, dy = np.linalg.lstsq(a, b, rcond=None)[0]
    residual = np.linalg.norm(source * scale + [dx, dy] - target, axis=1)
    assert scale > 0
    return float(scale), float(dx), float(dy), float(np.median(residual))

def register_component(source, target, source_box, target_box):
    def features(image, box):
        rgba = np.array(image); mask = np.zeros(rgba.shape[:2], dtype='uint8')
        x0,y0,x1,y1 = box; mask[y0:y1,x0:x1] = (rgba[y0:y1,x0:x1,3] > 100) * 255
        return cv2.SIFT_create().detectAndCompute(cv2.cvtColor(rgba[:,:,:3], cv2.COLOR_RGB2GRAY), mask)
    ks, ds = features(source, source_box); kt, dt = features(target, target_box)
    matches = [m for m,n in cv2.BFMatcher().knnMatch(ds, dt, k=2) if m.distance < .80 * n.distance]
    assert len(matches) >= 5, ('insufficient common details', len(matches))
    ps = np.float32([ks[m.queryIdx].pt for m in matches]); pt = np.float32([kt[m.trainIdx].pt for m in matches])
    matrix, inliers = cv2.estimateAffinePartial2D(ps, pt, method=cv2.RANSAC, ransacReprojThreshold=4)
    assert matrix is not None and inliers.sum() >= 5
    keep = inliers.ravel().astype(bool)
    scale, dx, dy, error = uniform(ps[keep], pt[keep])
    assert error < 3 and .2 < scale < 3, (scale, error)
    return scale, dx, dy, error, int(keep.sum())

def register_botanical_detail(source, target, source_box, target_box):
    # The small flat olive marks have too few SIFT features. Measure their
    # shared pigment geometry only for registration; never use this detection
    # mask as the delivered sprite alpha or to repaint any pixels.
    def geometry(image, box):
        rgb=np.asarray(image)[:,:,:3].astype(float)
        r,g,b=rgb[:,:,0],rgb[:,:,1],rgb[:,:,2]
        selected=(g>=r*.9)&(b<g*.86)&(r<190)&(g>35)
        window=np.zeros(selected.shape,dtype=bool)
        x0,y0,x1,y1=box;window[y0:y1,x0:x1]=True
        y,x=np.where(selected & window);assert len(x)>8
        points=np.stack([x,y],axis=1);center=points.mean(axis=0)
        radius=np.sqrt(np.mean(np.sum((points-center)**2,axis=1)))
        return center,radius,len(x)
    cs,rs,ns=geometry(source,source_box);ct,rt,nt=geometry(target,target_box)
    scale=float(rt/rs);dx,dy=ct-cs*scale
    assert .2<scale<3
    return scale,float(dx),float(dy),0,min(ns,nt)

def transformed(source, scale, dx, dy):
    return source.transform((360,360), Image.Transform.AFFINE,
        (1/scale,0,-dx/scale,0,1/scale,-dy/scale), resample=Image.Resampling.BICUBIC)

def install():
    entries = []
    for kind in ['fox','merfolk','dragon','flora','demonic']:
        source_path=(ROOT/'output/character-fox-ears-2026-11-06/sources/fox-overlay-compact.png'
                     if kind=='fox' else ART/'sources'/f'{kind}-overlay.png')
        source=Image.open(source_path).convert('RGBA')
        full=Image.open(ART/'sources'/f'{kind}-full.png').convert('RGBA')
        scale,dx,dy,error=marker_fit(source)
        assert error < 2
        pieces=[('all', source, scale, dx-120, dy-120, {'markerResidual':error})]
        if kind=='flora':
            # The extractor enlarged separate botanical components. Register
            # each independent part against shared details in the full design.
            boxes=[('flower',(120,250,530,690),(280,320,515,600)),
                   ('mark',(570,440,700,600),(575,430,690,550)),
                   ('leaf',(815,490,975,650),(775,475,885,605)),
                   ('vein',(700,645,930,930),(700,585,835,750))]
            ms, mx, my, _=marker_fit(full); pieces=[]
            for part, sb, tb in boxes:
                if part=='flower':s,x,y,err,n=register_component(source,full,sb,tb)
                else:s,x,y,err,n=register_botanical_detail(source,full,sb,tb)
                layer=Image.new('RGBA',source.size);layer.paste(source.crop(sb),sb[:2])
                pieces.append((part,layer,ms*s,ms*x+mx-120,ms*y+my-120,
                    {'method':'SIFT shared details' if part=='flower' else 'shared olive-pigment centroid and second moment',
                     'samples':n,'residualSourcePixels':err}))
        for gender in ['g','b']:
            grouped={stage:Image.new('RGBA',(360,360)) for stage in ['head','face','back','face-demonic']}
            reports=[]
            for name,layer,s,x,y,fit in pieces:
                gender_scale=1 if gender=='g' else .94
                gx=0 if gender=='g' else 10.8; gy=0 if gender=='g' else 24
                s1=s*gender_scale; x1=x*gender_scale+gx; y1=y*gender_scale+gy
                native=transformed(layer,s1,x1,y1)
                if kind=='demonic':
                    # Split already-transparent foreground marks and posterior
                    # shoulder smoke using the empty band between these parts.
                    front=Image.new('RGBA',(360,360));back=Image.new('RGBA',(360,360))
                    split=205 if gender=='g' else 217
                    front.paste(native.crop((0,0,360,split)),(0,0))
                    back.paste(native.crop((0,split,360,360)),(0,split))
                    grouped['face'].alpha_composite(front);grouped['back'].alpha_composite(back)
                elif kind=='dragon':
                    split=110 if gender=='g' else 128
                    head=Image.new('RGBA',(360,360));face=Image.new('RGBA',(360,360))
                    head.paste(native.crop((0,0,360,split)),(0,0))
                    face.paste(native.crop((0,split,360,360)),(0,split))
                    grouped['head'].alpha_composite(head);grouped['face'].alpha_composite(face)
                elif kind=='flora':
                    stage='head' if name in ['flower','leaf'] else 'face'
                    grouped[stage].alpha_composite(native)
                    if name=='vein':grouped['face-demonic'].alpha_composite(native)
                else:grouped['face'].alpha_composite(native)
                reports.append({'part':name,'matrix':[[s1,0,x1],[0,s1,y1]],'fit':fit})
            dest=ROOT/'NIE/lineages'/gender;dest.mkdir(parents=True,exist_ok=True)
            for stage,canvas in grouped.items():
                if not canvas.getbbox():continue
                if kind in ['fox','merfolk']:name=f'{kind}.png'
                elif kind=='demonic':name=f'demonic-{"front" if stage=="face" else "back"}.png'
                else:name=f'{kind}-{stage}.png'
                path=dest/name;canvas.save(path,optimize=True)
                assert canvas.getextrema()[3][0]==0 and canvas.getbbox()
                entries.append({'speciesOrState':kind,'gender':gender,'stage':stage,
                    'file':path.relative_to(ROOT).as_posix(),'sha256':digest(path),
                    'source':source_path.relative_to(ROOT).as_posix(),'sourceSha256':digest(source_path),
                    'parts':reports})
    (ART/'asset-index.json').write_text(json.dumps({'nativeSize':[360,360],
        'genderFit':'Male attachment anchors use uniform 0.94 scale and (10.8,24) translation from female native coordinates.',
        'assets':entries},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Installed',len(entries),'RGBA lineage/state layers; original face and wardrobe assets untouched.')

if __name__=='__main__':install()
