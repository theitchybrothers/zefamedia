"""Reinstate historical article archives and redirect known legacy paths."""
import collections, html, json, os, pathlib, posixpath, re
from urllib.parse import urlsplit, unquote, parse_qs, quote
ROOT=pathlib.Path(__file__).resolve().parent
articles=json.loads((ROOT/'public-article-index.json').read_text())
articles.sort(key=lambda p:p['date'],reverse=True)
archive=collections.defaultdict(list)
names={}
for p in articles:
 for r in (p['date'][:4],p['date'][:7].replace('-','/')):
  archive[r].append(p);names[r]=r
 for t in p['terms']:
  r=t['kind']+'/'+t['slug'];archive[r].append(p);names[r]=t['name']
sample=(ROOT/'articles/index/index.html').read_text()
header=re.search(r'<header>.*?</header>',sample,re.S)[0]
footer=re.search(r'<footer>.*?</footer>',sample,re.S)[0]
def relative(r,d):
 return '../'*d+r.strip('/')+'/' if r else '../'*d or './'
def archive_page(route,entries):
 d=len(pathlib.PurePosixPath(route).parts)
 title=names[route]
 nav=header.replace('../../','../'*d)
 foot=footer.replace('../../','../'*d)
 body='<h1>'+html.escape(title)+'</h1><ul>'+''.join('<li><a href="'+relative(p['slug'],d)+'">'+html.escape(p['title'])+'</a> <small>'+p['date']+'</small></li>' for p in entries)+'</ul>'
 return '<!doctype html><html lang="en-NZ"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+html.escape(title)+' | Zef Fugaz</title><link rel="stylesheet" href="'+('../'*d)+'style.css"></head><body>'+nav+'<main class="content">'+body+'</main>'+foot+'</body></html>'
for route,entries in archive.items():
 file=ROOT/route/'index.html'
 if not file.exists():
  file.parent.mkdir(parents=True,exist_ok=True);file.write_text(archive_page(route,entries))
# Known public routes including aliases; no arbitrary guessed targets.
pages={p.parent.relative_to(ROOT).as_posix().strip('.') for p in ROOT.rglob('index.html')}
slugs={p['slug'] for p in articles}
redirects={}
def match(path):
 p=unquote(path).strip().strip('/').strip()
 if p.endswith('/%20'):p=p[:-4]
 if p in pages:return p
 bits=p.split('/')
 if len(bits)==2 and bits[1] in slugs and bits[0] not in ('projects','work','articles','category','tag'):
  return bits[1]
 m=re.fullmatch(r'blog/\d{4}/\d{1,2}/\d{1,2}/([^/]+)\.html',p,re.I)
 if m and m[1] in slugs:return m[1]
 return None
media=collections.defaultdict(list)
for path in json.loads((ROOT/'media-manifest.json').read_text()):
 dest=ROOT/unquote(path).lstrip('/')
 if dest.exists():media[dest.name.casefold()].append(dest)
def media_target(u,depth):
 candidate=None
 if u.path.lower()=='/display/showimage':candidate=parse_qs(u.query).get('imageUrl',[None])[0]
 elif u.path.startswith('/storage/'):candidate=u.path
 if not candidate:return None
 name=pathlib.PurePosixPath(unquote(candidate)).name.casefold()
 options=media.get(name,[])
 if len(options)==1:return '../'*depth+quote(options[0].relative_to(ROOT).as_posix(),safe='/-._~')
 return None
unresolved=collections.Counter();fixed=0
pattern=re.compile(r'(<a\b[^>]*?\bhref\s*=\s*)(["\'])(.*?)\2',re.I|re.S)
for file in list(ROOT.rglob('*.html')):
 depth=len(file.parent.relative_to(ROOT).parts)
 def rewrite(m):
  global fixed
  raw=html.unescape(m[3]); u=urlsplit(raw)
  is_old=u.hostname in ('zefamedia.com','www.zefamedia.com')
  if not is_old and (u.scheme or u.netloc):return m[0]
  if not u.path or u.path.startswith(('/wp-content/','/gallery/')):return m[0]
  recovered=media_target(u,depth)
  if recovered:
   fixed+=1
   return m[1]+m[2]+html.escape(recovered,quote=True)+m[2]
  if u.path in ('/admin/Pages/www.flickr.com','/admin/Pages/CoffeeRatings.com'):
   fixed+=1
   return m[1]+m[2]+'https://'+u.path.rsplit('/',1)[-1]+'/'+m[2]
  if not is_old and not u.path.startswith('/'):
   p=(file.parent/unquote(u.path)).resolve()
   if p.exists() or (p/'index.html').exists():return m[0]
   if u.path.startswith('www.'):return m[1]+m[2]+'https://'+html.escape(raw,quote=True)+m[2]
   # Existing relative references may point to missing historical archives.
   if p.is_relative_to(ROOT):path=p.relative_to(ROOT).as_posix()
   else:return m[0]
  else:path=u.path
  target=match(path)
  if target is not None:
   fixed+=1
   legacy=unquote(path).strip('/')
   if legacy!=target and legacy and '..' not in pathlib.PurePosixPath(legacy).parts and not legacy.endswith('.html'):redirects[legacy]=target
   value=relative(target,depth)+('?' + u.query if u.query else '')+('#'+u.fragment if u.fragment and u.fragment!='comments' else '')
   return m[1]+m[2]+html.escape(value,quote=True)+m[2]
  if (is_old or u.path.startswith('/') or not (file.parent/unquote(u.path)).exists()):
   unresolved[raw]+=1
  return m[0]
 s=file.read_text(); new=pattern.sub(rewrite,s)
 if new!=s:file.write_text(new)
for route,target in redirects.items():
 file=ROOT/route/'index.html'
 if file.exists():continue
 file.parent.mkdir(parents=True,exist_ok=True)
 dest=relative(target,len(pathlib.PurePosixPath(route).parts))
 file.write_text('<!doctype html><html lang="en-NZ"><head><meta charset="utf-8"><meta http-equiv="refresh" content="0;url='+html.escape(dest)+'"><title>Page moved</title></head><body><a href="'+html.escape(dest)+'">Continue to the article</a></body></html>')
report={'archives':len(archive),'updated_links':fixed,'legacy_redirects':len(redirects),'unresolved_historical_links':dict(unresolved)}
(ROOT/'link-repair-report.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
