from pathlib import Path
import json
OUT=Path(__file__).resolve().parent
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def dump(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
plan=read(OUT/'plan.json')
plan['implementation']='Single local foreground edit. Existing closed V9 posterior is sufficient for behind-face occlusion and is retained byte-identically. No new crown or rear design.'
plan['approvedScope']='User explicitly approved V9 crown height; V10 cheek repair awaits user feedback.'
dump(OUT/'plan.json',plan)
report=read(OUT/'fit-report.json')
for part in ['hair_hou','cloth']:
    spec=report['parts'][part]
    if 'rawSource' in spec:spec['previousRevisionRawSource']=spec.pop('rawSource')
dump(OUT/'fit-report.json',report)
dump(OUT/'visual-review.json',{
    'date':'2026-10-31','status':'Agent-reviewed local cheek-occlusion repair; not yet user approved.',
    'userFeedback':'头顶对了但是左侧脸部头发和脸部重叠有点穿帮了',
    'approvedBasis':'V9 crown height. Original native face/features, ear and neck pixels remain unmodified at (0,0), scale1.',
    'diagnosis':'Broad dark inner upper-braid sheet in the front layer occluded the native viewer-left cheek and created a hard false diagonal jaw boundary.',
    'repair':['Remove the erroneous inner upper-root sheet from foreground so original skin appears over the already-closed posterior layer.','Keep the separate curved temple wisp in front of the ear and the shoulder-front woven braid connected.','Rear hair and clothing are byte-identical to V9; no crown/posterior regeneration was selected.'],
    'generationSelection':'generation-02 front only. Both generation-01 outputs are superseded: front contained a baked face/body, and new rear was unnecessary.',
    'viewed':['Old/new viewer-left ear/cheek/jaw enlargements','Complete original-face before/after assembly','Dark-background composite','Native 360 portrait','Separate front/rear layers'],
    'findings':['The artificial diagonal cheek cut is gone; native cheek/jaw contour is visible.','Ear-front slender wisp and shoulder braid remain connected, with no new transparent gap at the temple/ear junction.','Dense upper-crown row measures native y14 in V9 and y15 in V10, within one pixel; rear crown/knot/pin are unchanged.','428 native face pixels are revealed within the fixed cheek review region; this is an alpha-occlusion change, not skin repainting.'],
    'technicalLimits':['Foreground pose fitted using unchanged crown/forehead/opposite temple only; cheek repair excluded from registration. Positive uniform scale and translation only.','Current runtime canvas remains360x360 and clips hair crossing its edges. Full preview adds120 pixels of margin.','Independent asset package; no NIE originals or runtime bindings overwritten. Technical/agent review is not user aesthetic acceptance.']
})
status_path=OUT.parent/'character-fit-analysis-2026-10-30/revision-status.json';status=read(status_path)
status['currentTask']='V10 Gui Xiu local left-cheek occlusion repair delivered. Approved V9 crown height retained; V9 rear and clothing unchanged byte for byte. Original face/features retained. V10 awaits user feedback; no runtime integration.'
status['priorVersions']['guixiu-raised-crown-v9']='User approved crown height, then reported viewer-left hair/face overlap. Preserve height; correct foreground upper-braid occlusion.'
status['priorVersions']['guixiu-cheek-overlap-v10']='Foreground cheek sheet removed; closed V9 rear reused, native cheek contour revealed; agent-reviewed and exported, not user approved yet.'
status['nextGenerationGuidance']='Keep approved V9 crown height. Front temple wisps may overlap the ear naturally, but hidden upper-braid sheets must not cut across native cheek/jaw. Shoulder-front braid remains in foreground; closed posterior supplies hair behind skin. V10 is the current local repair for review.'
dump(status_path,status)
print('Recorded local cheek repair review and user-approved crown scope.')
