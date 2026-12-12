"""Compare uncached production Library methods and cached methods on identical ephemeris splines."""
import pickle,json,itertools
import pandas as pd
import numpy as np
from common import OUT,CACHE,write_json
from external_attribution import normalize,SEED
from run_blackbox_attribution import FACTORS,REFERENCE,Library,consistency,STATIONS,SHAPE
from beyond_panchanga.attribution.identified_set import attribute
D=OUT/'attribution/closure'
X=OUT/'attribution/external'
lib=pickle.loads((CACHE/'closure/lib.pkl').read_bytes())
direct=Library.__new__(Library)
direct.__dict__.update(lib.__dict__)
grid=list(itertools.product(*FACTORS.values()))
refs=json.loads((X/'source_configuration_reference.json').read_text())
pred,sets,accuracy,trace,examples=[],[],[],[],[]
survivors={}
checks=dict(month_guard=0,full_guard=0,tithi_guard=0)
def check(name,args,units):
    a=getattr(direct,name)(*args)
    b=getattr(lib,name)(*args)
    c=getattr(lib,name)(*args)
    assert np.array_equal(a,b) and np.array_equal(b,c)
    pred.append(dict(field=name,args=str(args),units=units,direct=str(np.asarray(a).tolist()),cached=str(np.asarray(b).tolist()),abs_error=0))
def witness(o,vals):
    alt,st,inst,sc,ay,crit,month=vals
    j=o['jd0']
    rise=lib.sunrise(float(alt[:-1]),st,0 if inst=='event' else 5.5/24,j)
    errors={'sunrise':(rise-o['sunrise'])*86400}
    for k in ('tithi','nakshatra','yoga'):
        if k in o:
            e=lib.ends(k,'Lahiri true' if k=='tithi' else ay,sc,j-1.3,j+2.6)
            errors[k]=(e[np.argmin(abs(e-o[k]))]-o[k])*86400
    bad=[k for k,v in errors.items() if abs(v)>(36 if k=='sunrise' else 40)]
    el=float(lib.angle('tithi','Lahiri true',sc,np.array(rise if crit=='sunrise' else j-5.5/24)))%360
    cusp=min(el%12,12-el%12)<=.05
    ti=int(el//12)
    if not cusp and ti!=o['tithi_index']: bad.append('tithi_index')
    m,g=lib.month(ay,'TT',j+.02)
    phase=float(lib.angle('tithi',ay,'TT',np.array(j+.02)))%360
    mi=(m+(month=='purnimanta' and phase>=180))%12
    if 'month' in o and g>=.35 and abs(phase-180)>=8 and mi!=o['month']: bad.append('month')
    return dict(violations=bad,errors_s=errors,tithi=ti,cusp=cusp,month=mi,guard=g,phase_deg=phase)
for i,ref in enumerate(refs):
    obs=list(normalize(json.loads((X/f'observable_outputs/group_{i}.json').read_text())))
    a=b=np.ones(SHAPE,bool)
    masks=[]
    verified=ref['directly_mapped_factors']|{'solar position instant':'event'}
    ref.update(runtime=verified|{'station_coordinates':STATIONS['ujjain'],'family':ref['ayanamsa_family'],'timezone':'Asia/Kolkata' if i<3 else '+05:30'},exact={k:k in verified for k in FACTORS},exact_configuration=False)
    for n,ix in enumerate(np.random.default_rng(SEED).permutation(len(obs))[:30],1):
        o=obs[ix]
        j=o['jd0']
        if i==0 and n<=6:
            for alt,st,p in itertools.product(*list(FACTORS.values())[:3]):
                check('sunrise',(float(alt[:-1]),st,0 if p=='event' else 5.5/24,j),'JD UT1')
            for ay,sc in itertools.product(FACTORS['ayanamsa'],FACTORS['time scale']):
                check('month',(ay,sc,j+.02),'zero-based index, mixed proximity guard')
                for k in ('tithi','nakshatra','yoga'): check('ends',(k,ay,sc,j-1.3,j+2.6),'JD UT1')
        u,v=consistency(direct,o),consistency(lib,o)
        assert np.array_equal(u,v)
        prev=b
        a,b=a&u,b&v
        masks.append(v)
        assert np.array_equal(a,b) and not (b&~prev).any()
        x,y=attribute(a,FACTORS,REFERENCE),attribute(b,FACTORS,REFERENCE)
        rev=attribute(np.flip(b),{k:vals[::-1] for k,vals in FACTORS.items()},REFERENCE)
        assert x.identified==y.identified==rev.identified and (b.any() or not y.identified)
        excluded=[]
        for idx in np.flatnonzero(prev&~b):
            w=witness(o,grid[idx])
            assert w['violations']
            excluded.append([int(idx),w['violations'][0]])
            if i==2 and n>1:
                trace.append(dict(n=n,jd0=j,candidate=grid[idx],observed=o,**w))
        if excluded: examples.append(dict(group=i,n=n,observed=o,excluded=excluded,example=witness(o,grid[excluded[0][0]])))
        sets.append(dict(group=i,n=n,direct=np.flatnonzero(a).tolist(),cached=np.flatnonzero(b).tolist(),direct_factors=x.identified,cached_factors=y.identified))
        if n in [1,3,10,30]:
            survivors[f'{i}/{n}']=[dict(zip(FACTORS,grid[q])) for q in np.flatnonzero(b)]
            for k in FACTORS:
                val=y.identified.get(k)
                result='rejected' if not b.any() else 'ambiguous' if val is None else 'proxy only' if k not in verified else 'correct' if verified[k]==val else 'incorrect'
                accuracy.append(dict(group=i,program=ref['repo'],commit=ref['version'],variant=ref['variant'],days=n,factor=k,runtime=ref['runtime'].get(k,ref['ayanamsa_family'] if k=='ayanamsa' else ref['rise_convention'] if k.startswith('solar altitude') else 'native time conversion'),exact=k in verified,reported=val,result=result,remaining=int(b.sum()),truth_retention='N/A out of space',reason='see Raman trace' if not b.any() else ''))
        if i==0:
            optional={k:v for k,v in o.items() if k!='month'}
            assert (v<=consistency(lib,optional)).all()
            for key in ['month','tithi_index']:
                wrong=consistency(lib,o|{key:-99})
                for idx in np.flatnonzero(v):
                    w=witness(o,grid[idx])
                    skip=w['cusp'] if key=='tithi_index' else w['guard']<.35 or abs(w['phase_deg']-180)<8
                    assert bool(wrong.flat[idx])==skip
                    checks['tithi_guard' if key=='tithi_index' else 'month_guard' if w['guard']<.35 else 'full_guard']+=int(skip)
            try: consistency(lib,{k:v for k,v in o.items() if k!='tithi_index'})
            except KeyError: pass
            else: raise AssertionError
    assert np.array_equal(np.logical_and.reduce(masks[::-1]),b)
    assert all(np.array_equal(m,consistency(lib,obs[q])) for m,q in zip(masks,np.random.default_rng(SEED).permutation(len(obs))))
for name,records in [('direct_vs_cached_predictions',pred),('direct_vs_cached_candidate_sets',sets),('external_factor_accuracy',accuracy),('raman_elimination_trace',trace)]:
    pd.DataFrame(records).to_csv(D/(name+'.csv'),index=False)
def save(name,obj): write_json('attribution/closure/'+name+'.json',obj)
save('external_candidate_sets',survivors)
save('bound_violation_examples',dict(index='zero-based Cartesian order',axes=FACTORS,records=examples))
save('production_proposition_results',dict(predictions=len(pred),prefixes=len(sets),max_error=0,excluded=sum(len(r['excluded']) for r in examples),bounds_seconds=[40,36],guard_counts=checks,checks='exact equality including warm cache, reversed axes, prefix nesting, all first exclusions witnessed, abstention, masks unchanged after prefixes and reversed intersection. Month optional, tithi_index required by consistency (KeyError), normalize drops missing tithi. Incorrect labels exclude except guarded. Tithi cusp 0.05 deg, full moon 8 deg. Month guard is min of days and scaled sign distance (degrees), threshold 0.35, not dimensionally pure. Shared spline model, no independent ephemeris claim.'))
save('external_semantic_alignment',dict(groups=refs,raman='Both anchor 22.410791 deg J2000. External astro/ayanamsa.ts uses (5028.796195 T + 1.1054348 T²)/3600, no explicit longitude nutation. Internal mean uses true precession minus ERFA nut06a, true retains nutation, evaluated on selected time scale. Astronomy Engine and DE440s apparent positions and horizon models differ. No exact grid match. A failed bound is not causal evidence against the Raman constant.',mapping='Event means contemporaneous solar evaluation. Native TT conversion and varying rise thresholds are not verified exact. Swiss BIT_DISC_CENTER uses atmospheric refraction. No complete truth candidate.'))
print(checks,trace[:1])
