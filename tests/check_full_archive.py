"""Recheck every archived manifestation against the exact released generator.

Usage: python tests/check_full_archive.py
"""
import csv,json,time,sys
from pathlib import Path
R=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(R))
from phybora import make_placed_instance
with (R/'fullscale/planned_instance_matrix.csv').open(newline='') as f:
    rows=list(csv.DictReader(f))
with (R/'data/aggregated/qualification_results.csv').open(newline='') as f:
    ref=list(csv.DictReader(f))
key=lambda r:(r['base_id'],r['pattern'],str(r['geometry_seed']),format(float(r['strength']),'.12g'))
index={key(r):r['instance_sha256'] for r in ref}
if len(index)!=3100:raise AssertionError(f'Unexpected reference size {len(index)}')
start=time.perf_counter();bad=[]
for i,r in enumerate(rows):
    obj=make_placed_instance(r['family'],int(r['dimension']),int(r['instance_seed']),
      int(r['placement_seed']),int(r['geometry_seed']),r['pattern'],float(r['strength']),
      mode='free',regime=r['regime'],controls=json.loads(r['controls_json']),source_mode='spread')
    value=obj.archived_manifest()['instance_sha256']
    if value!=index[key(r)]:bad.append([i,r['base_id'],value,index[key(r)]])
print(json.dumps({'checked':len(rows),'mismatches':len(bad),'elapsed_s':round(time.perf_counter()-start,2),
                  'first_mismatches':bad[:5]},indent=2))
if bad:raise SystemExit(1)
