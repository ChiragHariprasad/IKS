import mutation as m
from common import write_json,sha,read_json,ROOT
fr=read_json('mutation/freeze_manifest.json')
assert all(sha(ROOT/k)==v for k,v in (fr['tests']|fr['targets']).items())
site,code,tests=next(job for job in m.fresh_jobs() if job[0]['id']=='analysis__new042')
m.TIMEOUT=1200
result=m.evaluate(site,code,tests)
write_json('mutation/closure/timeout_investigation.json',dict(original_limit=180,replay_limit=m.TIMEOUT,replay=result,selection=tests,interpretation='Inverted engine dispatch sends Skyfield to a finite loop over range(mc_samples) with full horizon solves instead of vectorized calculation. No unbounded loop introduced. '+('Replay terminated. Runtime sensitivity, original resource contention not measured.' if result['status']!='timeout' else 'Still timed out. Nontermination unproved.'),aggregate='unchanged'))
