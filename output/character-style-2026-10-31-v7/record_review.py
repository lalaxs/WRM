from pathlib import Path
import json
OUT=Path(__file__).resolve().parent
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def dump(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
fits=[]
for d in read(OUT/'plan.json')['sets']:
    report=read(OUT/d['id']/'fit-report.json')
    for p in ['hair_qian','hair_hou']:
        fits.append({'id':d['id'],'part':p,**report['parts'][p]['registration']})
dump(OUT/'visual-review.json',{
    'date':'2026-10-31',
    'status':'Agent-reviewed native-style revision; not user aesthetic acceptance.',
    'userFeedback':'现在这个发型大致是对的，除了男性的3、4号还有点奇怪，但现在虽然比例对了，但是画风不对',
    'geometryBasis':'V6 broad hair proportions and volume, now acknowledged by user; male #3/#4 flagged for limited cleanup.',
    'styleBasis':'Actual original NIE hair references, packaged in references/native-style-sheet.jpg. V6 rendering is not a style target.',
    'diagnosis':[
        'V6 used many separately highlighted and shaded bevel-like locks, dense internal contour strokes and a light rose-brown palette.',
        'Native references use darker low-saturation masses, thin contours, fewer surface strokes and sparse broken highlights.',
        'Male #3/#4 repeated pointed clumps made the fringe/crown and bun transitions feel overly segmented.'
    ],
    'changes':[
        'All 20 front/rear hair layers repainted with built-in image_gen. No code filter or code-drawn replacement was used.',
        'Reduced surface line/shadow detail and replaced light bevel stripes with restrained native-like broken highlights.',
        'Male #3/#4 received limited soft-clump consolidation; whole head proportions, ear roots and accessories retained.',
        'Posterior layers retain closed mass without face-shaped holes or added front bangs. Front layers exclude rear ornaments.',
        'All native face/feature pixels and V6 low-neck clothing retained at original coordinates and scale.'
    ],
    'viewed':[
        'All 20 generated hair layers',
        'Ten native-face full-crown/shoulder composites',
        'Female and male dark-background transparency audits',
        'Female and male independent front/rear sheets',
        'Three rows of actual native style / V6 / V7 comparison, including male #3 and #4'
    ],
    'technicalLimits':[
        'Image generation moved/scaled some central artworks despite fixed corner markers. Registration uses the accepted V6 whole-layer alpha template with one positive uniform scale and translation; no per-axis stretching.',
        'Shape overlap is a technical aid, not proof of aesthetic quality. All composites were also inspected.',
        'Runtime sprites remain 360x360, so raised tufts crossing that canvas are cropped by the current game drawing method. Native-360 overview preserves this behavior.',
        'Full previews add 120 pixels of margin and retain source overscan. Presentation sheets end at the native garment baseline.',
        'Independent asset package; no NIE originals or runtime asset bindings replaced.'
    ],
    'uniformRegistration':fits
})
status_path=OUT.parent/'character-fit-analysis-2026-10-30/revision-status.json'
status=read(status_path)
status['currentTask']='V7 native-style hair repaint across ten sets. V6 broad proportions acknowledged by user; male #3/#4 received limited clump cleanup. Original faces and low-neck clothing preserved. New style awaits user review; no runtime integration.'
status['priorVersions']['loft-v6']='User broadly accepted hair proportions on 2026-10-31, flagged male #3/#4 as odd, and rejected the rendering style. Use as geometry basis only, not style approval.'
status['priorVersions']['native-style-v7']='Twenty hair layers repainted against actual NIE style references, exported and agent reviewed. Not yet user approved.'
status['nextGenerationGuidance']='Keep the V6 broad scale, root attachments and loft. Use NIE original rendering language; avoid dense separately beveled hair locks. V7 is the current style review revision, not a user-approved target until feedback confirms it.'
dump(status_path,status)
print('Recorded V7 visual review and current approval scope.')
