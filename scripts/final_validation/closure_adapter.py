"""General daily windows plus optional upstream boundary fixtures. No new checks."""
import sys,json,subprocess
from common import ROOT,OUT,sha
from upstream import extract,External,property_flags,structural_flags,metamorphic_flags,gregorian_to_jd
from pathlib import Path
import numpy as np
P=OUT/'verification/prospective'
repo='bdsatish/drik-panchanga'
runner=P/'frozen_source/upstream_runner.py'
def window(rev,lat,lon,tz,ymd,fixture=None):
    tree=extract(repo,rev)
    j=gregorian_to_jd(*ymd)
    cmd=[sys.executable,'-X','utf8',str(runner),str(tree),str(lat),str(lon),str(tz),str(j-1),'4']
    rows=[json.loads(x) for x in subprocess.check_output(cmd,cwd=tree,text=True,encoding='utf8').splitlines() if x.startswith('{')]
    if fixture:
        code="""import panchanga as p,json
from unittest.mock import patch
from contextlib import ExitStack
j,lat,lon,tz,fixture=ARGS
with ExitStack() as stack:
    for key,fn in dict(lunar_phase=lambda *a:0.,sunrise=lambda *a:j,lunar_longitude=lambda t:12.2*(t-j),solar_longitude=lambda t:0.).items():
        if key in fixture: stack.enter_context(patch.object(p,key,side_effect=fn))
    print(json.dumps({k:getattr(p,k)(j,p.Place(lat,lon,tz)) for k in fixture['outputs']}))
"""
        vals=json.loads(subprocess.check_output([sys.executable,'-X','utf8','-c',code.replace('ARGS',repr((j,lat,lon,tz,fixture)))],cwd=tree,text=True).splitlines()[-1])
        rows[1]['rise']=j
        for k,v in vals.items(): rows[1][k]=[v[l:l+2] for l in range(0,len(v),2)]
    return External(rows,tz)
def evaluate(rev,lat,lon,tz,ymd,fixture=None):
    a=window(rev,lat,lon,tz,ymd,fixture)
    east=window(rev,lat,lon+5,tz,ymd,fixture)
    return a,dict(property=property_flags(a),structural=np.any(list(structural_flags(a).values()),axis=0),metamorphic=metamorphic_flags(a,east))

