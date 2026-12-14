"""Run python restore.py inside or outside archive/ to verify and join ZIP parts."""
from pathlib import Path
import json,hashlib,shutil,sys
base=Path(__file__).resolve().parent
manifest=json.loads((base/'manifest.json').read_text(encoding='utf8'))
verify='--verify' in sys.argv
for name,(sha,parts) in manifest.items():
    dest=base/name
    if any(Path(n).name!=n or n in ('.','..') or ':' in n for n in [name,*parts]):
        raise ValueError(name)
    temp=None
    if not verify and len(parts)>1 and not dest.exists():
        temp=dest.with_suffix('.zip.tmp')
        with temp.open('xb') as out:
            for n in parts:
                with (base/n).open('rb') as f:
                    shutil.copyfileobj(f,out,1024*1024)
    h=hashlib.sha256()
    for n in ([temp] if temp else ([dest] if dest.exists() and not verify else [base/p for p in parts])):
        with n.open('rb') as f:
            for b in iter(lambda:f.read(1024*1024),b''):
                h.update(b)
    if h.hexdigest()!=sha:
        raise ValueError('SHA256 mismatch: '+name)
    if temp:
        temp.rename(dest)
    print('OK',name)
