"""Refine applicability and test exceptional-label guard cases without changing the verifier."""
import ast,json,subprocess,sys,pickle
import pandas as pd
import numpy as np
from common import CACHE,OUT,ROOT,read_json,write_json
from run_blackbox_attribution import FACTORS,consistency,STATIONS
from upstream import External,differ
from hidden_program import CachedLibrary
V=OUT/'verification/closure'
A=OUT/'attribution/closure'
M=pd.read_csv(V/'prospective_applicability_matrix.csv').set_index('commit')
R=pd.read_csv(V/'adapter_development_results.csv')
for c,missing in [('bd7197f','mean_longitude'),('4a38174','moonset_jd')]:
    t=ROOT/f'tmp/external/versions/tests_{c}_before'
    r=subprocess.run([sys.executable,'-X','utf8','-m','unittest','tests.test_panchanga'],cwd=t,capture_output=True,text=True,encoding='utf8')
    assert f"cannot import name '{missing}'" in r.stderr
    M.loc[c,'trigger']='Post-fix tests.test_panchanga cannot load against parent. '+'ImportError on '+missing
M.loc['308f117','functions']='using_coordinate_selection'
M.loc['4cc0b21','functions']='module-level Garga endpoint table'
M.loc['e8410e8','field']='sunrise anchor'
M.loc['b1b0df1','field']='solar transit anchor and midnight display'
M.loc['abeee5a','field']='no-sunrise display, input mutation and unequal Garga mode (adapter selects equal)'
M.loc['abeee5a','functions']='unwrap_angles, nakshatra, day_details, sun_moon_lines'
for idx,r in R.iterrows():
    tz=ast.literal_eval(r.inputs)[2]
    pre,post=[External(ast.literal_eval(x),tz) for x in (r.pre,r.post)]
    mask=differ(pre,post,1,1)
    R.loc[idx,'frozen_differ_days']=str(np.flatnonzero(mask).tolist())
    R.loc[idx,'observable']=bool(mask.any())
    R.loc[idx,'classification']=('Observable and detected' if r.detected else 'Observable and undetected') if mask.any() else ('Reachable but not observable' if r.changed else 'In scope but unreachable under selected inputs')
    R.loc[idx,'role']='retrospective adapter development'
R.to_csv(V/'adapter_development_results.csv',index=False)
for c,r in M.iterrows():
    cases=R[R.commit==c]
    M.loc[c,'development_windows']=len(cases)
    M.loc[c,'development_changed']=cases.changed.sum()
    M.loc[c,'development_pre_only']=cases.detected.sum()
    M.loc[c,'development_trigger_inputs']=json.dumps(cases[cases.changed].inputs.tolist())
    M.loc[c,'adapter_supports_selected_field']=r.in_scope
    M.loc[c,'frozen_observable']=False
    if len(cases):
        M.loc[c,'development_classification']=next(k for k in ['Observable and detected','Observable and undetected','Reachable but not observable','In scope but unreachable under selected inputs'] if k in set(cases.classification))
M.to_csv(V/'prospective_applicability_matrix.csv')
s=read_json('verification/closure/prospective_summary.json')
s.update(remote_head_checked='git ls-remote origin HEAD returned 3d12545d56266ebd4a0a6b008a55097e972a6300',import_failures={'bd7197f':'mean_longitude','4a38174':'moonset_jd'},dev_counts=R.classification.value_counts().to_dict(),development_changed_pairs=R[R.changed].commit.nunique(),development_pre_only_pairs=R[R.detected].commit.nunique(),scope_note='Classification is frozen-population evidence, separate development columns use targeted windows. Observable uses frozen differ at 1 s. Pre-only flags are window-level. Corrected-output flags may reflect other defects or assumptions, no truth labels for specificity.')
write_json('verification/closure/prospective_summary.json',s)
lib=pickle.loads((CACHE/'closure/lib.pkl').read_bytes())
q=read_json('attribution/closure/production_proposition_results.json')
for j in np.arange(2460310.5,2461310.5):
    rise=lib.sunrise(-47.,'ujjain',0.,j)
    angle=float(lib.angle('tithi','Lahiri true','TT',np.array(rise)))%360
    if min(angle%12,12-angle%12)<=.05:
        o=dict(jd0=j,sunrise=rise,tithi_index=-99)
        key=(0,FACTORS['station'].index('ujjain'),0,0,0,0,0)
        assert consistency(lib,o)[key]
        assert consistency(lib,o|dict(tithi_index=int(angle//12)))[key]
        q['cusp_control']=dict(observation=o,candidate=key,angle_deg=angle,wrong_label_ignored=True)
        break
assert 'cusp_control' in q
write_json('attribution/closure/production_proposition_results.json',q)
s=read_json('attribution/closure/external_semantic_alignment.json')
s['elimination']='Observation 2, JD 2461235.5, is adhika. The application keeps zero-based 3 under Purnimanta, the grid shifts to 4 and loses all 16 Purnimanta candidates. Observation 3, JD 2461263.5, is regular. The application shifts to 4, all 16 remaining Amanta candidates predict 3. Eight also fail tithi. See src/lib/panchanga/masa.ts computeMasa at pinned commit. This is a discrete rule difference. No timing correction justified.'
s['exactness']='Family names alone do not ensure identical algorithms. Purnimanta is a matched selector only, not an exact mathematical rule. Amanta uses start sign externally vs end-sign adjustment internally, differing for double ingress. Internal label evaluation uses guarded TT at JD0+0.02. Swiss application uses SIDM_LAHIRI, BIT_DISC_CENTER and native time handling.'
for g in s['groups']:
    g['selector_matches']=dict(g['exact'])
    g['exact']['month naming']=False
    g['runtime']['time scale']='Astronomy Engine native' if g['observable_id']<3 else 'Swiss calc_ut'
    g['runtime']['solar altitude at sunrise']=g['rise_convention']
    g['runtime']['ayanamsa']=g['ayanamsa_family']
write_json('attribution/closure/external_semantic_alignment.json',s)
f=pd.read_csv(A/'external_factor_accuracy.csv')
for idx,r in f.iterrows():
    g=s['groups'][r.group]
    f.loc[idx,'documented']=g['runtime'][r.factor]
    f.loc[idx,'runtime']=g['runtime'][r.factor]
    f.loc[idx,'exact']=g['exact'][r.factor]
    f.loc[idx,'semantic_result']='proxy only' if r.result=='correct' and not g['exact'][r.factor] else r.result
f.to_csv(A/'external_factor_accuracy.csv',index=False)
print(s['elimination'],q['cusp_control'])
