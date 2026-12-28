"""Restore referenced media from the owner's existing .tar.gz backup (no network)."""
import json, tarfile, sys, shutil
from pathlib import Path
from urllib.parse import quote, unquote
root=Path(__file__).resolve().parent
required=set(json.loads((root/'media-manifest.json').read_text()))
found=set()
with tarfile.open(sys.argv[1],'r|gz') as archive:
 for member in archive:
  if not member.isfile():continue
  for prefix in ('/wp-content/','/gallery/'):
   if prefix not in '/'+member.name:continue
   candidate=prefix+('/'+member.name).split(prefix,1)[1]
   if candidate not in required:
    candidate=quote(candidate,safe="/-_.~")
   if candidate not in required:continue
   target=root/unquote(candidate).lstrip('/')
   if not target.resolve().is_relative_to(root):raise ValueError(candidate)
   target.parent.mkdir(parents=True,exist_ok=True)
   with archive.extractfile(member) as src,target.open('wb') as dst:shutil.copyfileobj(src,dst)
   found.add(candidate)
missing=required-found
if missing:
 print(f'Missing {len(missing)} of {len(required)} assets; no HTML links changed.')
 print('\n'.join(sorted(missing)));sys.exit(1)
for file in list(root.rglob('*.html'))+[root/'style.css']:
 prefix='../'*len(file.parent.relative_to(root).parts)
 s=file.read_text()
 for path in found:
  s=s.replace('https://www.zefamedia.com'+path,prefix+path.lstrip('/'))
 file.write_text(s)
print(f'Restored {len(found)} assets and rewrote references.')
