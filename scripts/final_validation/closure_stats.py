"""Stress test the existing centered-block null. Synthetic controls are diagnostic only."""
from statistics_gaps import *
from scipy.signal import lfilter
D=OUT/'statistics/closure'
D.mkdir(exist_ok=True)
old=read_json('statistics/dependence/likelihood_ratio_results.json')
pd.DataFrame(old).drop(columns=['p_chi2_independent','p_block_bootstrap','p_block_bonferroni_8']).to_csv(D/'likelihood_ratio_comparison.csv',index=False)
rng=np.random.default_rng(20261213)
# The synthetic reference uses independent uniform sub-minute phases and serially dependent physical jitter.
# Simulate the printed minute, never translate an observed printed minute.
rows=[]
n=365
for rep in range(60):
    common=lfilter([1.2],[1,-.8],rng.normal(size=n+100))[100:]
    latent=common+rng.normal(size=(3,n))
    phase=rng.uniform(-30,30,(3,n))
    for name,b in [('shared',[-2]*3),('separate',[-6,-2,2])]:
        e=60*np.rint((phase+latent+np.array(b)[:,None])/60)-phase
        ts=[day_tables(x,np.arange(n),n) for x in e]
        stat=float(lr(ts,[np.ones((1,n))]*3)[0])
        rows.append(dict(rep=rep,scenario=name,lr=stat,**{f'above_archived_q95_{r["block_days"]}':stat>r['null_95_percentile'] for r in old if r['years']=='1946'}))
f=pd.DataFrame(rows)
f.to_csv(D/'synthetic_controls.csv',index=False)
write_json('statistics/closure/null_calibration_results.json',dict(seed=20261213,design='60 paired 365-day controls. Three independent uniform phases/day. AR(1) 0.8 shared noise with innovation SD 1.2 s and 100 day burn-in plus independent SD 1 s. Offsets -2 across elements or -6,-2,+2 s. Round before scoring. Comparison with fixed 1946 cutoffs measures transfer only, not empirical size of refitted bootstrap.',summary=f.groupby('scenario').mean().to_dict(),null_quantiles=f[f.scenario=='shared'].lr.quantile([.05,.5,.95]).tolist(),archived_null='See likelihood_ratio_comparison.csv for 7/14/28/56-day summaries of translated residual null. Draws not retained.'))
write_json('statistics/closure/inference_disposition.json',dict(status='withdraw confirmatory LR inference',nominal=None,adjusted=None,reason='Archived procedure translates already censored series to a fitted common center. This changes the possible minute lattice conditional on calculated timestamps. Serial joint latent errors and phase dependence are unidentified. Synthetic common-shock scenarios do not establish size under actual irregular dates, missing events or the joint nuisance distribution. Combined comparison also allows year differences. No validated confirmatory null.',retain='statistics/dependence/block_bootstrap_results.csv (28-day effect intervals including simultaneous bounds) and block_length_sensitivity.csv',effects=pd.read_csv(OUT/'statistics/dependence/block_bootstrap_results.csv').to_dict('records')))
