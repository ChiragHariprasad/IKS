from closure_adapter import *
from common import write_json
from datetime import datetime,timezone
import ast,pandas as pd,re
D=OUT/'verification/closure'
db=ROOT/'tmp/external/bdsatish_drik-panchanga'
def git(*args):
    return subprocess.check_output(['git','-C',str(db),*args],encoding='utf8',errors='replace')
fr=json.loads((P/'freeze_manifest.json').read_text())
assert all(sha(ROOT/f)==h for f,h in fr['files'].items())
policy='Unexamined upstream fix commits changing panchanga.py, after last observed upstream HEAD, addressing a daily field with an executable parent and child. Exclude prior transcriptions, inspections, forks of inspected fixes, previous cohorts and targeted fixtures. Fixed default populations in upstream.py plus listed polar windows. Require pre-only flags and a field change. No new reference calibration.'
freeze=D/'frozen_adapter_manifest.json'
if not freeze.exists():
    write_json('verification/closure/frozen_adapter_manifest.json',dict(utc=datetime.now(timezone.utc).isoformat(),eligibility=policy,cutoff='3d12545d56266ebd4a0a6b008a55097e972a6300',files=fr['files']|{'scripts/final_validation/closure_adapter.py':sha(Path(__file__).with_name('closure_adapter.py'))},limits='Property, structural and east-shift metamorphic checks on four-day windows. No golden or independently calibrated differential oracle at new sites. Boundary fixtures retrospective only.'))
f=pd.read_csv(P/'external_defects.csv')
runs=pd.read_csv(P/'original_program_results.csv').groupby('commit').sum(numeric_only=True)
fields='names|no-sunrise display and unwrap|Saptarsi longitude|moonrise and moonset|time conversion|muhurta|Garga endpoint|sandhya|set|set|set|rise|rise|set|moon event|HMS formatting|DST formatted ending|Garga skip|ascendant|docstring|karana index|tithi and karana ending|ksaya|rise/set|set|rise and day labels|coordinate state|Saptarshi century|nakshatra skip and raw longitude|pada'.split('|')
v=(67.50867,64.05216,3)
windows=[(*v,(2023,7,14)),(*v,(2026,7,15)),(67.58267,33.39649,3,(2024,1,6))]
fixture={'lunar_phase':1,'sunrise':1,'outputs':['karana']}
cases={'63029a4':[(12.972,77.594,5.5,(2009,7,15),fixture)],'300f36a':[(12.972,77.594,5.5,(2009,7,15),fixture|{'solar_longitude':1,'lunar_longitude':1,'outputs':['tithi','karana']})]}
for c in f.commit.iloc[8:14].tolist()+['ef03147','af9e4f5','433f609']: cases[c]=windows
records,dev=[],[]
for i,r in f.iterrows():
    c=r['commit']
    modules=json.loads(r.upstream_tests_changed)
    fails=json.loads(r.tests_failing_only_before_fix)
    probes={}
    for file in modules:
        src=git('show',c+':'+file)
        for fn in ast.walk(ast.parse(src)):
            if isinstance(fn,ast.FunctionDef) and fn.name in fails:
                probes[file+':'+fn.name]=ast.get_source_segment(src,fn)
    diff=git('diff','-U0',c+'^',c,'--','panchanga.py')
    funcs=set()
    for rev,side in [(c+'^',1),(c,2)]:
        src=git('show',rev+':panchanga.py')
        for line in re.finditer(r'^@@ -(\d+)(?:,\d+)? \+(\d+)',diff,re.M):
            x=int(line[side])
            funcs.update(n.name for n in ast.parse(src).body if isinstance(n,ast.FunctionDef) and n.lineno<=x<=n.end_lineno)
    scope=c in cases or c=='1ebc585'
    orig=bool(probes)
    records.append(dict(commit=c,subject=r.subject,pre_success=runs.loc[c].program_errors_before==0,post_success=runs.loc[c].program_errors_after==0,archived_consequence=r.reproducible_output_consequence,reproduced=orig,trigger=json.dumps(probes,ensure_ascii=False) if probes else 'not established. '+str(fails),functions=sorted(funcs),field=fields[i],in_scope=scope,reachable_frozen_inputs=False,layer_can_read_field=scope,classification='Reproduction failed' if not orig else 'In scope but unreachable under selected inputs' if scope else 'Outside verifier scope'))
    for args in cases.get(c,[]):
        a,pre=evaluate(c+'~1',*args)
        b,post=evaluate(c,*args)
        changes={str(q):[k for k in ('rise','set','vara','tithi','nakshatra','yoga','karana','masa') if x[k]!=y[k]] for q,(x,y) in enumerate(zip(a.rows,b.rows))}
        dev.append(dict(commit=c,inputs=str(args),changed=any(changes.values()),fields=changes,pre=a.rows,post=b.rows,flags_before={k:x.tolist() for k,x in pre.items()},flags_after={k:x.tolist() for k,x in post.items()},pre_only={k:np.where(x&~post[k])[0].tolist() for k,x in pre.items()},detected=any((x&~post[k]).any() for k,x in pre.items())))
pd.DataFrame(records).to_csv(D/'prospective_applicability_matrix.csv',index=False)
pd.DataFrame(dev).to_csv(D/'adapter_development_results.csv',index=False)
assert not git('log','--oneline','3d12545d56266ebd4a0a6b008a55097e972a6300..HEAD','--','panchanga.py').strip()
for name,cols in [('new_prospective_defects','project commit parent eligibility'),('prospective_detection_results','commit reachable observable detected post_flag')]:
    pd.DataFrame(columns=cols.split()).to_csv(D/(name+'.csv'),index=False)
l=pd.read_csv(P/'layer_results.csv')
write_json('verification/closure/prospective_summary.json',dict(archived_pairs=30,archived_consequences=15,named_pre_only_tests_pairs=sum(r['reproduced'] for r in records),caveat='test_panchanga module-level failures alone do not prove fault reproduction. Exact triggers are pinned post-fix test bodies with module globals and setup at cited commits. Scope refers to the selected output, not every change in bundled fixes. Daily execution success excludes upstream test failures.',frozen_changed_pairs=0,conditional_recall=None,end_to_end='0/30 pre-only flags, not a recall estimate',post_flag_pair_count=l[l.flagged_after>0]['commit'].nunique(),false_positive_rate=None,development='Retrospective only. Boundary inputs from upstream tests are controlled fixtures, other fields from daily calls. Pre-only flag does not establish causal detection. No transferable calibrated reference outside frozen populations.',development_windows=len(dev),changed_windows=sum(r['changed'] for r in dev),pre_only_windows=sum(r['detected'] for r in dev),new=dict(n=0,reachability=None,observability=None,conditional_recall=None,end_to_end=None,false_positive_rate=None,blocker='No later pairs in local snapshot. Node three-pair second cohort already executed, including targeted cases. Previously inspected histories cannot establish independence.')))
