from common import ROOT,OUT,CACHE,sha,read_json,write_json
from physical_budget import HIMALAYA,context,load_benchmark_locations,gregorian_to_jd,refraction_arcmin
from mutation import U,U_TESTS
import numpy as np,pandas as pd,json
from scipy.optimize import brentq
from xml.etree import ElementTree
D=OUT/'mutation/closure'
D.mkdir(exist_ok=True)
e=context()[0]
sites=load_benchmark_locations(ROOT)
rows=[]
for r in pd.read_csv(OUT/'uncertainty/physical_budget/contributions.csv').itertuples():
    if r.input in ['latitude','longitude']: continue
    lat,lon=(HIMALAYA[r.site][:2] if r.site in HIMALAYA else (sites[r.site].latitude_deg,sites[r.site].longitude_deg))
    j=gregorian_to_jd(2026,*{'equinox':(3,22),'June solstice':(6,21),'December solstice':(12,21)}[r.season])
    def altitude(s):
        eq,dec=e.eot_dec(j+s/86400)
        ha=2*np.pi*(s/86400+eq+lon/360-.5)
        phi=np.deg2rad(lat)
        return 60*np.rad2deg(np.arcsin(np.sin(phi)*np.sin(dec)+np.cos(phi)*np.cos(dec)*np.cos(ha)))
    t=brentq(lambda s:altitude(s)+50,-9000,20000)
    da=2/(altitude(t+1)-altitude(t-1))
    temp=2.5 if r.site=='Leh' else 25
    refr=34*(r.pressure_hpa/1010)/(1+(temp-10)/283)
    assert abs(refr-refraction_arcmin(r.pressure_hpa,temp))<1e-10
    # Direct quadrature of the dip distribution, independent of closed-form moments.
    x,w=np.polynomial.legendre.leggauss(100)
    dip=1.76*np.sqrt(5*(x+1))
    sd=np.sqrt(np.dot(w,(dip-w@dip/2)**2)/2)
    ref={'temperature':da*refr/(273+temp)*(35 if r.site=='Leh' else 40)/np.sqrt(12),'solar semidiameter':da*.27/np.sqrt(3),'height via horizon depression':da*sd}[r.input]
    err=abs(ref-r.analytical_output_standard_uncertainty_s)
    rows.append(dict(site=r.site,season=r.season,input=r.input,reference_s=ref,archived_s=r.analytical_output_standard_uncertainty_s,error_s=err,tolerance_s=.01,passed=err<=.01))
pd.DataFrame(rows).to_csv(D/'additional_reference_tests.csv',index=False)
f=pd.read_csv(OUT/'mutation/fresh_holdout_mutants_uncertainty.csv')
notes={4:'Equivalent branches both assign identical ±1.96 sigma limits',8:'Gap when multiple events span anchor. Nearest changes to farthest',15:'Default seed changed. Explicit seed comparisons cannot check default stream',55:'Seconds conversion biased by 1/86400 for nonzero time differences',64:'Nonzero latitude derivative scaled by 86401/86400, precision gap',72:'Nearest vs farthest event. Equivalent on singleton lists only',101:'Equivalent on positive phase rates only. Negative rate would hit floor',118:'Negative delta yields negative half-width. Sign assertion gap if exercised',120:'Nonzero scenario offsets scaled by 86401/86400, precision gap'}
lines=json.loads((CACHE/'coverage_final.json').read_text())['files'][U.replace('/','\\')]['executed_lines']
sub=f[f.id.str[-3:].astype(int).isin(notes)].copy()
assert set(sub.status)=={'survived'}
sub['reachable']=sub.line.map(lambda l:'line hit in final coverage, mutant activation unmeasured' if l in lines else 'no line evidence')
sub['equivalence']=sub.id.map(lambda x:notes[int(x[-3:])])
sub.to_csv(D/'survivor_classification.csv',index=False)
before=read_json('baseline/coverage_raw.json')
write_json('mutation/closure/coverage_cohort_reconciliation.json',dict(historical=dict(kills=0,n=130,mode='held_out',selection=(ROOT/'scripts/run_ast_mutation.py').read_text(encoding='utf8').split("if mode == 'held_out':")[1].split('if mode ==')[0],source=sha(CACHE/'analysis_original.py'),source_basis='Preserved original with 130 matched AST sites. Exact execution command and environment unretained.',evidence='mutation/historical/fresh.json'),coverage=dict(meta=before['meta'],statements='169/195',branches='14/40',environment='baseline/environment.json and baseline/test_execution.log, Windows Python 3.12.11 pytest 9.2.0',baseline_junit=[t.attrib for t in ElementTree.parse(OUT/'baseline/junit.xml').iter('testcase')],source_candidate=sha(CACHE/'analysis_original.py'),limit='Baseline JUnit identifies tests including test_uncertainty.py. Exact coverage invocation, source checksum at capture and identity of sessions not established.'),fresh=dict(source=sha(ROOT/U),selection=U_TESTS,counts=read_json('mutation/fresh_summary_uncertainty.json')),compatible=read_json('mutation/exact_historical_development_summary_compatible_subset.json'),interpretation='Historical held-out selection omits dedicated uncertainty tests. Statement execution does not imply detection. No exclusions. Survivor judgements static, coverage from separate run. Independent horizon root and implicit derivatives check existing physical budget, not a weather model. Correlated-input propagation unsupported, production covariance diagonal.'))
print(max(r['error_s'] for r in rows))
assert all(r['passed'] for r in rows)
