"""Public PHYBORA branding with frozen experimental-identity regression."""
import csv, hashlib, json
from pathlib import Path
from phybora import PROJECT_NAME, PROJECT_SUITE, make_placed_instance
ROOT=Path(__file__).resolve().parents[1]

def test_public_manifest_brand_and_hash_integrity():
    assert PROJECT_NAME == "PHYBORA"
    assert PROJECT_SUITE.startswith("PHYBORA-")
    instance=make_placed_instance('elastic_network',2,1000,2000,geometry_seed=9,
                                  pattern='local',strength=1.4,source_mode='spread')
    public=instance.manifest()
    archive=instance.archived_manifest()
    assert public['generator']=='PHYBORA' and public['suite']==PROJECT_SUITE
    assert public['archived_instance_sha256']==archive['instance_sha256']
    payload={k:v for k,v in public.items() if k != 'instance_sha256'}
    expected=hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    assert expected==public['instance_sha256']
    assert abs(float(instance(instance.minimizer)))<1e-11

def test_archived_fingerprint_exactly_matches_qualification_table():
    with (ROOT/'fullscale/planned_instance_matrix.csv').open(newline='') as f:
        row=next(csv.DictReader(f))
    with (ROOT/'data/aggregated/qualification_results.csv').open(newline='') as f:
        refs=list(csv.DictReader(f))
    key=(row['base_id'],row['pattern'],str(row['geometry_seed']),format(float(row['strength']),'.12g'))
    expected=next(r['instance_sha256'] for r in refs if
                  (r['base_id'],r['pattern'],r['geometry_seed'],format(float(r['strength']),'.12g'))==key)
    instance=make_placed_instance(row['family'],int(row['dimension']),int(row['instance_seed']),
        int(row['placement_seed']),int(row['geometry_seed']),row['pattern'],float(row['strength']),
        regime=row['regime'],controls=json.loads(row['controls_json']),source_mode='spread')
    assert instance.archived_manifest()['instance_sha256']==expected
    assert instance.manifest()['archived_instance_sha256']==expected
