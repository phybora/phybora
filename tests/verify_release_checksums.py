"""Verify every file from the archived release manifest (excluding the manifest)."""
import hashlib, json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
manifest=json.loads((root/'CHECKSUMS.json').read_text())
missing=[];modified=[]
for entry in manifest['files']:
    path=root/entry['file']
    if not path.is_file():
        missing.append(entry['file'])
    elif (hashlib.sha256(path.read_bytes()).hexdigest()!=entry['sha256'] or
          path.stat().st_size!=entry['bytes']):
        modified.append(entry['file'])
print(json.dumps({'release':manifest['release'], 'checked':len(manifest['files']),
                  'missing':missing,'modified':modified},indent=2))
if missing or modified:raise SystemExit(1)
