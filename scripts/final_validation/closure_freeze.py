"""Package existing evidence without re-running the experiments."""
from common import OUT as O,ROOT,sha,git,write_json,read_json
import pandas as pd
import json,hashlib,platform,sys,shutil,zipfile,subprocess
from importlib.metadata import distributions
from datetime import datetime,timezone
from pathlib import Path
from xml.etree import ElementTree
named=["verification/layers/summary.json","verification/layers/table_xi_original_vs_corrected.csv","verification/layers/layer_detection_matrix.csv","verification/defect_corpus/transcription_fidelity.json","verification/prospective/coverage_and_recall.json","attribution/hidden_program/table_xiv_compatible_fresh.csv","attribution/baselines/matched_coverage_results.csv","attribution/baselines/risk_coverage_curves.csv","attribution/baselines/frozen_thresholds.json","attribution/external/summary.json","attribution/external/factor_validation.csv","attribution/external/blind_attribution_results.csv","attribution/external/source_configuration_reference.json","attribution/near_miss/summary.json","attribution/near_miss/rejection_curves.csv","attribution/outliers/summary.json","attribution/outliers/retention_vs_corruption.csv","modern/clock_offset/hypothesis_results.csv","modern/clock_offset/rounding_model_comparison.csv","modern/nirlon/interpolation_error_summary.json","modern/yoga/offset_decomposition.json","modern/anchor/development_interval.json","modern/anchor/heldout_interval.json","modern/anchor/combined_retrospective_interval.json","modern/anchor/exclusion_sensitivity.csv","modern/ingresses/metrics_by_year.json","modern/residuals/residual_summary_by_element.csv","statistics/dependence/block_bootstrap_results.csv","statistics/dependence/block_length_sensitivity.csv","statistics/dependence/likelihood_ratio_results.json","classical/imd_mean_elements/hypothesis_results.csv","classical/khandakhadyaka/algorithm_comparison.csv","classical/vararuci/parameter_manifest.json","classical/vararuci/metrics.json","classical/dershowitz_reingold/reference_manifest.json","classical/dershowitz_reingold/mismatch_classification.csv","uncertainty/label_flip/calibration_metrics.json","mutation/fresh_summary_uncertainty.json"]
B=O/'independent_review_bundle'
Z=O/'independent_review_bundle.zip'
B.mkdir(exist_ok=True)
relative=lambda p:p.relative_to(O).as_posix()
rootrel=lambda p:p.relative_to(ROOT).as_posix()
closure=sorted(relative(p) for p in O.glob('*/closure/*') if p.is_file())
extra=['verification/prospective/second_cohort_summary.json','verification/prospective/second_cohort_results.csv','verification/prospective/layer_results.csv','verification/prospective/original_program_results.csv','verification/prospective/external_defects.csv','verification/prospective/freeze_manifest.json','attribution/near_miss/base_scenarios.csv','attribution/near_miss/perturbation_manifest.json','uncertainty/physical_budget/contributions.csv','mutation/fresh_holdout_mutants_uncertainty.csv']
missing=[]
for name in named+closure+extra:
    if not (O/name).is_file():
        missing.append(name)
        continue
    path=B/name
    path.parent.mkdir(exist_ok=True,parents=True)
    shutil.copyfile(O/name,path)
    assert sha(path)==sha(O/name)
(B/'availability.json').write_text(json.dumps(dict(explicit=len(named),missing=missing,closure=len(closure),supplemental=extra),indent=2))
hashes={p.relative_to(B).as_posix():sha(p) for p in sorted(B.rglob('*')) if p.is_file() and p.name!='SHA256SUMS'}
(B/'SHA256SUMS').write_text(''.join(f'{h}  {k}\n' for k,h in hashes.items()),encoding='utf8')
with zipfile.ZipFile(Z,'w',zipfile.ZIP_DEFLATED) as z:
    for k in [*hashes,'SHA256SUMS']: z.write(B/k,k)
with zipfile.ZipFile(Z) as z:
    assert z.testzip() is None and all(hashlib.sha256(z.read(k)).hexdigest()==sha(B/k) for k in z.namelist())
def save(name,value):
    (O/name).write_text(value,encoding='utf8')
def update(name,body):
    p=O/name
    old=p.read_text(encoding='utf8')
    marker='## Closure review, 13 December 2026'
    if marker not in old:
        with p.open('a',encoding='utf8') as w: w.write('\n\n'+marker+'\n\n'+body+'\n')
update('UNRESOLVED_ISSUES.md','''The preceding list records the inherited validation phase. [Current dispositions](CLOSURE_STATUS.csv) supersede it. The cache comparison, prefix extension, physical budget checks and timeout replay are complete within the recorded limits. The Raman rejection follows different intercalary month treatment. No exact application truth candidate exists.

No independent new prospective pair qualified. The archived 15 consequences include two import failures. Historical commands, some exact fault triggers and source provenance remain unavailable. Confirmatory likelihood-ratio significance is withdrawn. The Saura residual, Khandakhadyaka mismatch, source labels and clock ambiguity remain open. See [technical closure](TECHNICAL_CLOSURE_REPORT.md).''')
update('CODE_CHANGES.md','''The scripts under scripts/final_validation/closure_*.py add evidence extraction, retrospective adapter windows, independent checks and packaging. They leave the production engines, strict estimator, manuscript, profiles and frozen mutation counts unchanged. The historical logs and earlier ledger remain in place.

Run with the project Python 3.12 environment and compatible pyswisseph on PYTHONPATH. The script order is closure_long, closure_metrics, closure_attribute, closure_stats, closure_timeout, closure_pairs, closure_uncertainty, closure_audit and closure_freeze. The adapter is imported. The long run reuses per-case checkpoints under tmp/final_validation_cache/closure for this snapshot only. Use a fresh cache if source inputs change. The full test command is recorded in the manifest.''')
index=pd.read_csv(O/'ARTIFACT_INDEX.csv')
historical=[]
for r in index.itertuples():
    if r.path.startswith(('modern/','classical/','reproducibility/replays/')):
        p=O/r.path
        h=sha(p) if p.exists() else None
        historical.append(dict(path=r.path,prior=r.sha256,current=h,match=h==r.sha256,prior_bytes_prefix=p.exists() and hashlib.sha256(p.read_bytes()[:r.bytes]).hexdigest()==r.sha256))
pd.DataFrame(historical).to_csv(O/'HISTORICAL_HASH_CHECK.csv',index=False)
diffs=[r['path'] for r in historical if not r['match']]
test=ElementTree.parse(O/'closure_regression.xml').find('testsuite').attrib
assert int(test['tests'])==84 and int(test['errors'])==int(test['failures'])==0
partial=pd.read_csv(O/'EXECUTION_STATUS.csv',dtype=str,keep_default_na=False)
T,S,U,E,F,K=['Technically completed','Completed within declared scope','Unresolved scientific discrepancy','External source dependency','Optional extension deferred','Blocked']
states={'0.2':K,'1.3':E,'1.5':K,'2.2':S,'2.3':S,'3.1':U,'3.2':U,'3.5':E,'4.1':E,'4.2':U,'4.6':F,'5.2':S,'5.3':U,'6.3':E,'8.1':S,'8.2':S,'8.5':T,'8.7':F,'8.8':K,'10.2':K,'10.4':F}
assert set(partial[partial.status=='Partial'].task_id)==set(states)
details={'1.5':('verification/closure/prospective_summary.json','Retrospective windows only. No independent cohort.'),'2.2':('mutation/closure/additional_reference_tests.csv','36 physical checks. Correlated propagation unsupported.'),'2.3':('mutation/closure/timeout_investigation.json','Finite timeout replay, nine survivor reviews. Historical environment incomplete.'),'5.2':('statistics/closure/inference_disposition.json','Confirmatory LR withdrawn. Retain effect intervals.'),'8.1':('attribution/closure/direct_vs_cached_predictions.csv','All axes covered on shared splines. Mixed-unit month guard documented.'),'8.2':('attribution/closure/production_proposition_results.json','All first exclusions witnessed. Guard and label checks scoped to tested observations.'),'8.5':('attribution/closure/near_miss_summary.json','100 configurations at all four prefixes.')}
partial['closure_status']=partial.task_id.map(states).fillna('Completed in prior validation')
partial['closure_evidence']=[details.get(r.task_id,(r.evidence,''))[0] for r in partial.itertuples()]
partial['closure_note']=[details.get(r.task_id,('',r.unresolved_or_blocker))[1] for r in partial.itertuples()]
partial.to_csv(O/'CLOSURE_STATUS.csv',index=False)
items=[
('Random 12 reliable, full','7','6','verification/closure/corrected_random_suite_metrics.csv','corrected historical'),
('Covering 12 reliable, full','9','8','verification/closure/corrected_covering_suite_metrics.csv','corrected historical'),
('Random plain to covering full','5 to 9','5 to 8','verification/closure/manuscript_claim_corrections.json','corrected historical'),
('Covering plain reliable','8','8','verification/closure/corrected_covering_suite_metrics.csv','corrected historical'),
('Conditional prospective recall','empty denominator','undefined','verification/closure/prospective_summary.json','blocked'),
('Adapter changed and pre-only windows','','21 changed, 9 pre-only of 29','verification/closure/adapter_development_results.csv','retrospective development'),
('Direct and cached predictions','','564 identical','attribution/closure/production_proposition_results.json','implementation check'),
('Long-prefix configurations','12','100','attribution/closure/near_miss_rejection_curves.csv','sensitivity'),
('Raman surviving at 3 observations','0','0, month rule mismatch','attribution/closure/raman_elimination_trace.csv','out of space'),
('LR significance','archived estimates','withdrawn','statistics/closure/inference_disposition.json','not confirmatory'),
('Uncertainty reference comparisons','','36 passed','mutation/closure/additional_reference_tests.csv','physical budget'),
('Mutant 042','timeout','killed after 377.4 s, aggregate unchanged','mutation/closure/timeout_investigation.json','isolated diagnostic'),
('Regression','57 baseline tests','84 passed','closure_regression.xml','current working tree')]
comp=pd.read_csv(O/'BASELINE_COMPARISON.csv',dtype=str)
claims=pd.read_csv(O/'CLAIMS_EVIDENCE_MAPPING.csv',dtype=str)
for i,(metric,old,new,file,role) in enumerate(items,1):
    comp.loc[len(comp)]=[metric,old,'',new,role,file]
    claims.loc[len(claims)]=[f'CL-{i:02}',metric,old,new,file,f'closure-{i}',role,role]
comp.to_csv(O/'FINAL_NUMERICAL_COMPARISON.csv',index=False)
claims.to_csv(O/'FINAL_CLAIMS_EVIDENCE_MAPPING.csv',index=False)
data=dict(regression=test,previous_partial=partial[partial.status=='Partial'].closure_status.value_counts().to_dict(),bundle=dict(files=len(hashes),sha256=sha(Z),missing=missing),historical_checked=len(historical),index_exceptions=diffs)
for key,file in dict(verification='verification/closure/manuscript_claim_corrections',prospective='verification/closure/prospective_summary',production='attribution/closure/production_proposition_results',near_miss='attribution/closure/near_miss_summary',external='attribution/closure/external_semantic_alignment',inference='statistics/closure/inference_disposition',mutation='mutation/fresh_summary_uncertainty',timeout='mutation/closure/timeout_investigation').items(): data[key]=read_json(file+'.json')
write_json('CLOSURE_RESULTS.json',data)
print(data['previous_partial'],diffs,len(historical),len(hashes),missing)

save('TECHNICAL_CLOSURE_REPORT.md',"""# Technical closure and evidence extraction

13 December 2026 · Working-tree candidate · No publication or manuscript changes

## Verification

**The historical 5-to-9 claim becomes 5 to 8 out of 13.** The structural rule has no Saka 1946 hit for the negative-epoch defect. Its seven epoch probes are separate tests. Covering dates alone reach eight reliable detections here. Adding structural checks to those suites provides no additional reliable detection.

| Check | Random expected | Random reliable | Covering expected | Covering reliable |
|---|---:|---:|---:|---:|
| Golden | 6.3924 | 4 | 7 | 7 |
| Original property | 0 | 0 | 0 | 0 |
| Metamorphic | 0.9512 | 1 | 1 | 1 |
| Differential | 7.3938 | 5 | 8 | 8 |
| Structural | 4.5891 | 3 | 5.111 | 5 |
| Original without structural | 7.4175 | 5 | 8 | 8 |
| Original full | 7.5542 | 6 | 8 | 8 |
| Development property alone | 3.7811 | 3 | 4.077 | 4 |
| Development without structural | 7.5542 | 6 | 8 | 8 |
| Development full | 7.5542 | 6 | 8 | 8 |

Random probabilities use sampling without replacement from 365 dates. Covering probabilities use the original 2,000 greedy suites of 12 dates and seed 20261212. Reliable means at least 0.95. The corrected replay also incorporates the earlier transcription repairs. The original property suite remains separate from development checks. [Random subsets](verification/closure/corrected_random_suite_metrics.csv) and [covering subsets](verification/closure/corrected_covering_suite_metrics.csv) include the omitted layers, individual probabilities, overlaps and lost detections. The historical full suite has 546 defect-date hits unique to one layer and 1,042 shared hits. Five defects have no hit.

## Upstream applicability

All 30 pairs executed across three frozen populations with zero changed daily records under the frozen comparator. Conditional recall is undefined. The original 15 upstream consequences include 13 pairs with named pre-only failures and two import failures confirmed by loading the updated tests against their parents. The missing imports were mean_longitude and moonset_jd. No computational trigger is asserted for failed reproductions. The [matrix](verification/closure/prospective_applicability_matrix.csv) records the available exact fixture bodies, changed functions and field scope. It separates original from development reachability. Seventeen corrected revisions had some flag. Without a clean truth label this is a flag rate, not an established false-positive rate.

Retrospective development used 29 four-day windows across 11 revisions, including polar stations and controlled zero-phase fixtures. Ten revisions changed raw fields. Of 21 changed windows, 18 passed the one-second observability criterion or changed discrete outputs. Nine had pre-only flags across five revisions and nine did not. A flag within a window need not identify the specific bug. The property, structural and eastward metamorphic rules were unchanged. New sites lack frozen differential bounds and golden references.

No independent cohort qualified. The public HEAD matched the examined snapshot. The three second-cohort Node pairs were already evaluated, including targeted probes. All new-cohort rates remain unavailable.

## Attribution

The direct and cached Library calls shared the production spline model. All 564 comparisons matched exactly on six dates across all factor values. All 120 prefix masks and reports agreed. The [exclusion ledger](attribution/closure/bound_violation_examples.json) records first violations for 7,660 eliminations. Empty sets abstained, reversed axes preserved reports, and masks remained fixed. Missing month is optional. Normalization drops missing tithi records and the low-level comparator requires a tithi index. A separate cusp control verified the 0.05 degree guard. The month guard combines distances in days and scaled sign distances in degrees under one heuristic threshold. Its units warrant caution. No production rule was changed.

The extended grid contains 35,200 cases. Original dates were retained and 88 short schedules were extended within their original year windows. All 15,488 overlapping short rows matched on size and reported values. Rejections at 1, 3, 10 and 30 observations were 1,704, 2,674, 3,497 and 4,031 of 8,800 respectively, including controls. Bounds remain 40 seconds for events and 36 for sunrise. Neither sign of a one-arcsecond shift was rejected after 30 observations. For +1 arcsecond, 86 of 100 cases reported a listed sidereal value. This reflects finite resolution. Error curves count any reported off-grid factor separately from unaffected-factor mistakes.

| External configuration | 1 | 3 | 10 | 30 |
|---|---:|---:|---:|---:|
| Application default | 32 | 8 | 8 | 8 |
| Engine default | 32 | 8 | 8 | 8 |
| Raman application | 32 | 0 | 0 | 0 |
| Webresh | 16 | 4 | 4 | 4 |

Counts are surviving joint configurations. Across 112 factor-prefix cells there were 22 exact agreements, 26 proxy reports, 43 ambiguities and 21 rejected cells. No complete external configuration has exact grid semantics. The [factor table](attribution/closure/external_factor_accuracy.csv) distinguishes selector agreement from semantic agreement.

Raman observation 2 at JD 2461235.5 retains the intercalary name externally. All 16 Purnimanta candidates advance the month and fail. Observation 3 at JD 2461263.5 advances the regular month externally. The remaining 16 Amanta candidates fail the month label and eight also fail the tithi label. Both Raman realizations start at 22.410791 degrees at J2000. The application uses quadratic precession and the grid distinguishes true and mean precession through nutation. The [trace](attribution/closure/raman_elimination_trace.csv) isolates the month rule. No fitted adjustment was made.

## Inference and uncertainty

**Withdraw confirmatory likelihood-ratio p-values, including adjusted values.** The archived statistics are 2.486 for 1946, 7.106 for 1948 and 10.563 jointly. Translated printed residuals do not preserve the possible minute values conditional on the calculated phases. [Controls](statistics/closure/synthetic_controls.csv) with serially dependent common shocks and fresh minute rounding exceeded the archived 28-day cutoff in 1 of 60 shared-offset and 60 of 60 separated-offset cases. Fixed-cutoff transfer cannot validate the size of the refitted test. The 7, 14, 28 and 56 day null summaries remain diagnostic. The 1946 Yoga minus Tithi estimate is −2.582 seconds with 28-day block 95% interval [−5.006, −0.113] and simultaneous interval [−5.875, 1.107]. [All effect intervals](statistics/dependence/block_bootstrap_results.csv) are preserved.

All 36 physical-budget comparisons passed within 0.01 seconds, maximum absolute difference 0.00374 seconds or less. Correlated-input propagation is unsupported. Historical held-out mutation tests omitted the dedicated uncertainty tests included in the baseline test log. The 169/195 covered statements cannot establish killing power. Exact historical shell commands and environment equivalence are unavailable. Nine survivors were reviewed across functions without removing any from the denominator. The dispatch mutant completed and was killed after 377.4 seconds under the longer limit. The original result remains **70 killed, 69 survived, one timeout in 140**.

## Freeze

The full suite passed 84 tests with one Starlette deprecation warning. Of 121 indexed historical and replay files, 120 matched. The original 599-byte mean-Moon findings note matches the prefix of the extended note. No indexed numerical change was found. This was an integrity comparison, with no repeat of successful historical experiments. The +8.6103 arcsecond Saura discrepancy and the 256 versus 257 arcminute mismatch remain unresolved.

The [ledger](CLOSURE_STATUS.csv) retains 47 original entries. Of 21 partial entries, one is technically complete, five complete within scope, four scientific discrepancies, four external dependencies, three optional deferrals and four blocked. Historical provenance remains incomplete. The [bundle](independent_review_bundle.zip) contains every explicitly requested artifact and the closure outputs. SHA256SUMS covers its payload.

A separate concurrent study named S52-likelihood-ratio-size was marked running during capture. Its mutable manifest and any later output are outside the closure checksums and inference. Its working-tree state is recorded in the patch.\n\nThe inherited baseline names 60d666e. HEAD advanced externally during the session. The [freeze manifest](FINAL_FREEZE_MANIFEST.json) identifies the actual dirty snapshot and its hashes. The patch includes tracked changes and new source and evidence files, excluding duplicate bundle copies and self-referential freeze metadata. No commit, push or publication was performed by the closure scripts.
""")
meta=['FINAL_WORKING_TREE.patch','FINAL_FREEZE_MANIFEST.json','FINAL_SHA256SUMS','FINAL_WORKING_TREE_STATUS.txt']
head=git('rev-parse','HEAD').strip()
status=git('status','--short','-uall')
save('FINAL_WORKING_TREE_STATUS.txt',status)
patch=subprocess.check_output(['git','diff','HEAD','--binary','--no-ext-diff'])
for name in git('ls-files','--others','--exclude-standard').splitlines():
    p=ROOT/name
    if not p.is_file() or B in p.parents or p==Z or p.name in meta: continue
    r=subprocess.run(['git','diff','--binary','--no-index','--','/dev/null',name],capture_output=True)
    assert r.returncode==1,(name,r.stderr)
    patch+=r.stdout
(O/meta[0]).write_bytes(patch)
def digest(paths):
    return {rootrel(p):sha(p) for p in sorted(set(paths)) if p.is_file() and '__pycache__' not in p.parts and p.suffix!='.pyc'}
source=digest([p for base in ('scripts','src','tests') for p in (ROOT/base).rglob('*')]+[ROOT/'pyproject.toml',ROOT/'uv.lock'])
datasets=digest((ROOT/'data').rglob('*'))
profiles={k:v for k,v in datasets.items() if k.startswith('data/profiles/')}
artifacts=digest([p for p in O.rglob('*') if p.name not in meta[1:3]+['S52-likelihood-ratio-size.json','likelihood_ratio_size.json']])
dependencies={d.metadata['Name']:d.version for d in distributions() if d.metadata['Name']}
import swisseph
manifest=dict(created_utc=datetime.now(timezone.utc).isoformat(),head=head,dirty=bool(status),branch=git('branch','--show-current').strip(),source=source,profiles=profiles,datasets=datasets,artifacts=artifacts,python=sys.version,platform=platform.platform(),dependencies=dependencies,swiss_binary=sha(Path(swisseph.__file__)),swiss_version=swisseph.version,source_digest=hashlib.sha256(json.dumps(source,sort_keys=True).encode()).hexdigest(),regression_command='.venv/Scripts/python -X utf8 -m pytest --junitxml=reports/final_validation/closure_regression.xml',regression=test,cache=digest([ROOT/'tmp/final_validation_cache'/k for k in ('fault_context.pkl','analysis_original.py','closure/lib.pkl')]),limitations='Current file snapshot. Historical commands and environments are not inferred. Concurrent S52-likelihood-ratio-size manifest and output excluded. Separate work may change the workspace after capture. SHA256SUMS sidecar covers this manifest. Patch excludes ZIP and duplicate bundle payload, status precedes final metadata.',commands='See CODE_CHANGES.md for runner sequence. Git diff HEAD --binary and git diff --binary --no-index for untracked files.')
write_json(meta[1],manifest)
artifacts[rootrel(O/meta[1])]=sha(O/meta[1])
save(meta[2],''.join(f'{v}  {k}\n' for k,v in sorted(artifacts.items())))
for k,v in (artifacts|source|datasets|manifest['cache']).items():
    assert sha(ROOT/k)==v,k
assert git('rev-parse','HEAD').strip()==head
print('Verified',len(artifacts),len(source),len(datasets),head,sha(Z))


