"""One-off migration of public, already-referenced media from Zefamedia."""
import concurrent.futures, json, os, pathlib, re, urllib.request, urllib.parse, hashlib
ROOT=pathlib.Path(__file__).resolve().parent
ORIGIN='https://www.zefamedia.com'
HOSTS={'www.zefamedia.com','zefamedia.com'}
ALLOWED={'.jpeg','.jpg','.png','.gif','.pdf','.woff2'}
class Redirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self, req, fp, code, msg, headers, newurl):
  p=urllib.parse.urlsplit(newurl)
  if p.scheme!='https' or p.hostname not in HOSTS:
   raise ValueError('redirect outside permitted origin')
  return super().redirect_request(req,fp,code,msg,headers,newurl)
def valid(data,suffix):
 return ((suffix in ('.jpg','.jpeg') and data.startswith(b'\xff\xd8\xff')) or
 (suffix=='.png' and data.startswith(b'\x89PNG\r\n\x1a\n')) or
 (suffix=='.gif' and data.startswith((b'GIF87a',b'GIF89a'))) or
 (suffix=='.pdf' and data.startswith(b'%PDF-')) or
 (suffix=='.woff2' and data.startswith(b'wOF2')))
def recover(path):
 try:
  p=urllib.parse.urlsplit(path)
  decoded=urllib.parse.unquote(p.path)
  if p.netloc or p.scheme or p.query or p.fragment or not decoded.startswith(('/wp-content/uploads/','/wp-content/themes/papanek/assets/fonts/')):raise ValueError('invalid path')
  dest=ROOT/decoded.lstrip('/')
  suffix=dest.suffix.lower()
  if suffix not in ALLOWED or not dest.resolve().is_relative_to(ROOT) or '\\' in decoded:raise ValueError('invalid destination')
  if dest.is_file() and valid(dest.read_bytes(),suffix):return path, str(dest.relative_to(ROOT)), None
  url=ORIGIN+urllib.parse.quote(decoded,safe="/-._~")
  req=urllib.request.Request(url,headers={'User-Agent':'Zefamedia static migration/1.0','Accept':'image/*, application/pdf, font/woff2, */*;q=0.1'})
  with urllib.request.build_opener(Redirect()).open(req,timeout=25) as res:
   data=res.read(40*1024*1024+1)
  if len(data)>40*1024*1024 or not valid(data,suffix):raise ValueError('unexpected file type or size')
  dest.parent.mkdir(parents=True,exist_ok=True)
  dest.write_bytes(data)
  return path,str(dest.relative_to(ROOT)),None
 except Exception as e:return path,None,str(e)
manifest=json.loads((ROOT/'media-manifest.json').read_text())
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:results=list(ex.map(recover,manifest))
success={p:dest for p,dest,e in results if dest}
failure={p:e for p,dest,e in results if e}
# Replace only exact references to verified local files. Retain any failures on the original site.
for f in [*ROOT.rglob('*.html'),ROOT/'style.css']:
 s=f.read_text()
 prefix='../'*len(f.parent.relative_to(ROOT).parts)
 for path,dest in success.items():
  local=prefix+urllib.parse.quote(dest,safe='/-._~')
  for host in HOSTS:
   for scheme in ('https://','http://'):
    s=s.replace(scheme+host+path,local)
 f.write_text(s)
report={'restored':len(success),'total':len(manifest),'missing':failure}
(ROOT/'media-recovery-report.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
