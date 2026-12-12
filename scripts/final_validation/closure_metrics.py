import itertools,json
import numpy as np
import pandas as pd
from verification import OUT,ROOT,GOLD,HELD,context,LAYERS,detection
from run_fault_study import Almanac,day_features,covering_suites
V=OUT/'verification'
D=V/'closure'
D.mkdir(exist_ok=True)
flags=np.load(V/'layers/flags.npz')
ids=list(dict.fromkeys(k.split('__')[0] for k in flags))
days=[r['gregorian_date'] for r in json.loads((ROOT/GOLD).read_text(encoding='utf8'))['daily'][:365]]
data={k:np.stack([flags[f+'__'+k] for f in ids]) for k in LAYERS+['property_strengthened','trigger']}
pd.DataFrame(dict(defect=np.repeat(ids,365),date=days*13,**{k:v.ravel() for k,v in data.items()})).to_csv(D/'corrected_detection_matrix.csv',index=False)
de,_,aya=context()
suites,fit=covering_suites(day_features(Almanac(de,aya,HELD)),12,2000,np.random.default_rng(20261212))
np.savetxt(D/'covering_indices.csv',suites,fmt='%d',delimiter=',')
summary={'seed':20261212,'greedy_success':fit,'covering_n':len(suites),'year':'Saka 1946','denominator':13,'unique':'Exactly one selected layer hits, per date or across entire year per defect. Omitted lists all removed layers.'}
comparison=[]
for sampling in ['random','covering']:
    rows=[]
    for prop,label in [('property','historical corrected'),('property_strengthened','development')]:
        layers=[prop if k=='property' else k for k in LAYERS]
        for n in range(5,0,-1):
            for subset in itertools.combinations(layers,n):
                counts=np.stack([data[k] for k in subset])
                hits=counts.sum(0)
                annual=counts.any(2).sum(0)
                p=np.array([detection(int((r>0).sum()),365) if sampling=='random' else r[suites].any(1).mean() for r in hits])
                metrics=dict(expected=float(p.sum()),reliable=int((p>=.95).sum()),never=int((p==0).sum()))
                if n==5: full=metrics
                row=dict(experiment=label,layers='+'.join(subset),omitted='+'.join(x for x in layers if x not in subset),**metrics,
                    lost_expected=full['expected']-metrics['expected'],lost_reliable=full['reliable']-metrics['reliable'],
                    unique_dates=int((hits==1).sum()),overlap_dates=int((hits>1).sum()),
                    unique_defects=' '.join(np.array(ids)[annual==1]),overlap_defects=' '.join(np.array(ids)[annual>1]),**dict(zip(ids,p)))
                rows.append(row)
                if n==5 or row['omitted']=='structural' or subset==(prop,) or subset==('structural',):
                    comparison.append(dict(sampling=sampling,**row))
                    summary[sampling+' '+label+' '+row['layers']]=metrics
    pd.DataFrame(rows).to_csv(D/f'corrected_{sampling}_suite_metrics.csv',index=False)
pd.DataFrame(comparison).to_csv(D/'original_vs_strengthened_properties.csv',index=False)
base=summary['random historical corrected '+'+'.join(LAYERS[:-1])]['reliable']
end=summary['covering historical corrected '+'+'.join(LAYERS)]['reliable']
summary.update(original_claim=[5,9],corrected=[base,end],valid=[base,end]==[5,9])
(D/'manuscript_claim_corrections.json').write_text(json.dumps(summary,indent=2))
print(base,end)
