import json, pickle, ast
from multiprocessing import Pool
from near_miss import *
from common import CACHE
A=OUT/'attribution/closure'
N=OUT/'attribution/near_miss'
T=CACHE/'closure'
def init():
    global lib
    lib=pickle.loads((T/'lib.pkl').read_bytes())
def case(row):
    i,cfg,dates=row
    path=T/f'case{i}.parquet'
    schedule=json.loads((N/'perturbation_manifest.json').read_text())['schedule']
    masks=[np.ones(SHAPE,bool) for _ in schedule]
    records=[]
    for n,d in enumerate(dates,1):
        seen={}
        for p,ok in zip(schedule,masks):
            if ok.any():
                obs=Perturbed(cfg,p).day(date.fromisoformat(d))
                key=tuple(obs.values())
                if key not in seen: seen[key]=consistency(lib,obs)
                ok &= seen[key]
            if n in (1,3,10,30):
                got=attribute(ok,FACTORS,REFERENCE)
                changed={FACTOR[k] for k in p if k in FACTOR}
                u={k:v for k,v in got.identified.items() if k not in changed}
                correct=sum(cfg[k]==v for k,v in u.items())
                collision='altitude' in p and len(p)==1 and f"{-47+p['altitude']:g}'" in FACTORS['solar altitude at sunrise']
                records.append(dict(base_id=i,perturbation=str(p),days=n,status='candidate collision' if collision else ('foreign' if p else 'unperturbed'),
                    rejected=not got.n_consistent,set_size=got.n_consistent,reported=str(got.identified),
                    unaffected_correct=correct,unaffected_wrong=len(u)-correct,apparent_perturbed_factor_reported=len(got.identified)-len(u),
                    incorrect=len(got.identified)-correct,complete=len(got.identified)==7,partial=0<len(got.identified)<7,
                    overlap=bool(got.n_consistent),base_retained=ok[tuple(FACTORS[k].index(v) for k,v in cfg.items())]))
    pd.DataFrame(records).to_parquet(path,index=False)
    return i

if __name__=='__main__':
    T.mkdir(exist_ok=True,parents=True)
    A.mkdir(exist_ok=True,parents=True)
    rows=[]
    rng=np.random.default_rng(SEED)
    space=[c for c in itertools.product(*FACTORS.values()) if c[0]=="-47'" and c[2]=='event']
    rng.choice(len(space),100,replace=False)
    for i,c,ds in pd.read_csv(N/'base_scenarios.csv').itertuples(index=False):
        start=date(2026,3,22)+timedelta(days=int(rng.integers(-730,365)))
        dates=json.loads(ds)
        assert dates==[(start+timedelta(days=int(j))).isoformat() for j in rng.choice(365,len(dates),replace=False)]
        pool=[(start+timedelta(days=j)).isoformat() for j in range(365)]
        dates+=list(np.random.default_rng(SEED+i+1).choice([x for x in pool if x not in dates],30-len(dates),replace=False))
        rows.append((i,json.loads(c),dates))
    (A/'extended_dates.json').write_text(json.dumps(rows))
    if not (T/'lib.pkl').exists(): (T/'lib.pkl').write_bytes(pickle.dumps(CachedLibrary()))
    f=pd.read_parquet(N/'raw_results.parquet')
    with Pool(7,init) as workers:
        for i in workers.imap_unordered(case,[r for r in rows[12:] if not (T/f'case{r[0]}.parquet').exists()]): print(i,flush=True)
    g=pd.concat([pd.read_parquet(T/f'case{i}.parquet') for i in range(12,100)])
    keys=['base_id','perturbation','days']
    match=f[f.base_id>=12].merge(g,on=keys)
    assert len(match)==15488 and (match.set_size_x==match.set_size_y).all() and (match.reported_x==match.reported_y).all()
    h=f[f.base_id<12].copy()
    h['incorrect']=h.unaffected_wrong+h.apparent_perturbed_factor_reported
    sizes=h.reported.map(lambda x:len(ast.literal_eval(x)))
    h['complete']=sizes==7
    h['partial']=sizes.between(1,6)
    h['overlap']=~h.rejected
    out=pd.concat([h.drop(columns='abstained'),g]).sort_values(keys)
    out.to_parquet(A/'near_miss_long_prefix_results.parquet',index=False)
    groups=out.groupby(['perturbation','days','status'])
    groups.agg(cases=('days','size'),empty_rate=('rejected','mean'),rejection_rate=('rejected','mean'),overlap=('overlap','mean'),complete=('complete','mean'),partial=('partial','mean'),median_size=('set_size','median')).to_csv(A/'near_miss_rejection_curves.csv')
    groups[['incorrect','unaffected_correct','unaffected_wrong','apparent_perturbed_factor_reported']].mean().to_csv(A/'near_miss_factor_error_curves.csv')
    (A/'near_miss_summary.json').write_text(json.dumps(dict(rows=len(out),rejected=out.groupby('days').rejected.sum().to_dict(),matched=len(match),notes="First 12 reused verbatim for shared metrics; base_retained unavailable there. Remaining windows append without replacement seed SEED+id+1. Overlap = any survivor. Errors are mean counts including any reported off-grid factor. Clock has no factor. Complete and partial describe reported factors regardless of correctness.",bounds_s=[40,36]),indent=2))
