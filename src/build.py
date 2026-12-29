#!/usr/bin/env python3
"""Builds the Tsootr website from the documentation repositories beside this one.

    python3 src/build.py                   write every page
    python3 src/build.py --check-modules   ask the compiler which modules exist, then build

Needs markdown-it-py. Pages are plain files: no server is needed to read them.
"""
import hashlib,html,json,os,posixpath,re,subprocess,sys,tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from markdown_it import MarkdownIt
from parts import *
from home import home

SITE=Path(__file__).resolve().parent.parent
REPOS=SITE.parent
BUILT=SITE/'src'/'built-modules.txt'
md=MarkdownIt('commonmark').enable('table')
esc=html.escape
written=set()

SECTIONS={ # folder: name, colour, tile
 'book':('Book',Y,boxes(B,Y,R,O)),
 'reference':('Reference',L,term(Y,K,'#fff',Y)),
 'std':('Standard library',N,db(Y,B,'#fff',O)),
 'examples':('Examples',O,net(K,'#fff',Y,L))}

# ---------- where every source page goes
pages={}
for f in sorted((REPOS/'book').glob('*.md')):
    pages['book',f.name]=f"book/{'index' if f.name=='README.md' else f.stem}.html"
STD='docs/std/'
for f in sorted((REPOS/'lang'/STD).glob('*.md')):
    pages['lang',STD+f.name]=f"std/{'index' if f.name=='README.md' else f.stem}.html"
for part,folder in(('reference',''),('rules','rules/'),('errors','errors/')):
    for f in sorted((REPOS/'lang/docs'/part).glob('*.md')):
        pages['lang',f'docs/{part}/{f.name}']=f"reference/{folder}{'index' if f.name=='README.md' else f.stem}.html"
# the page of each error code
codes={c:pages['lang',f'docs/errors/{f.name}'] for f in sorted((REPOS/'lang/docs/errors').glob('*.md')) for c in re.findall(r'^### (E\d{4})',f.read_text(),re.M)}
pages['examples','README.md']='examples/index.html'
for f in sorted((REPOS/'examples').glob('*/*.tsr')):
    pages['examples',f"{f.parent.name}/{f.name}"]=f'examples/{f.parent.name}/{f.stem}.html'
projects=sorted(p.name for p in (REPOS/'examples/projects').iterdir() if (p/'src').is_dir())
for p in projects: pages['examples','projects/'+p]=f'examples/projects/{p}.html'
pages['tsootr','README.md']='index.html'

def rel(out,to): return posixpath.relpath(to,posixpath.dirname(out) or '.')
def resolve(repo,src,out,href):
    """A link of the documentation, as a link of the website."""
    m=re.match(r'https://github\.com/tsootr/([\w-]+)(?:/(?:blob|tree)/main/([^#]*))?(#.*)?$',href)
    if m: r2,path,frag=m[1],(m[2] or 'README.md').rstrip('/'),m[3] or ''
    elif re.match(r'[a-z]+:',href) or href.startswith('#'): return href
    else:
        path,_,frag=href.partition('#'); frag='#'+frag if frag else ''
        r2,path=repo,posixpath.normpath(posixpath.join(posixpath.dirname(src),path))
    if (r2,path) in pages: return rel(out,pages[r2,path])+frag
    if (r2,path+'/README.md') in pages: return rel(out,pages[r2,path+'/README.md'])+frag
    kind='tree' if (REPOS/r2/path).is_dir() else 'blob'
    return f'{G}{r2}/{kind}/main/{path}{frag}'

# ---------- Markdown
def fence(tokens,i,options,env):
    t=tokens[i]; info=t.info.split(); code=t.content.rstrip('\n'); cap=''
    lang=info[0] if info else ''
    for k,x in enumerate(info[1:]):
        if x.startswith('file='): cap=f'<figcaption>{esc(x[5:])}</figcaption>'
        if x=='compile_fail':
            e=info[k+2] if len(info)>k+2 else ''
            href=rel(env['out'],codes[e])+'#'+e.lower() if e else ''
            cap=f'<figcaption class="bad">Does not compile'+(f': <a href="{href}">{esc(e)}</a>' if e else '')+'</figcaption>'
        if x=='no_run': cap='<figcaption>Not run</figcaption>'
    # setup lines that start with "# " are compiled, but not shown (doc-tests.md, rule 7)
    if lang=='tsootr': code=re.sub(r'^#(?: .*)?(?:\n|\Z)','',code,flags=re.M).strip('\n')
    body=hl(code) if lang=='tsootr' else output(code)
    return f'<figure class="code">{cap}<pre tabindex="0"><code>{body}</code></pre></figure>\n'
def output(code):
    t=esc(code)
    t=re.sub(r'^(error(?:\[E\d+\])?)',r'<b class="e">\1</b>',t,flags=re.M)
    t=re.sub(r'^(\s*= (?:help|fix):)',r'<b class="h">\1</b>',t,flags=re.M)
    return re.sub(r'^(\$ )',r'<i class="c">\1</i>',t,flags=re.M)
md.renderer.rules['fence']=fence
md.renderer.rules['code_block']=lambda t,i,o,e:f'<figure class="code"><pre tabindex="0"><code>{esc(t[i].content.rstrip())}</code></pre></figure>\n'
md.renderer.rules['table_open']=lambda *a:'<div class="tw"><table>'
md.renderer.rules['table_close']=lambda *a:'</table></div>'

def links(tokens,env):
    for t in tokens:
        for c in t.children or []:
            if c.type=='link_open': c.attrSet('href',resolve(env['repo'],env['src'],env['out'],c.attrGet('href')))
            if c.type=='image': c.attrSet('src',resolve(env['repo'],env['src'],env['out'],c.attrGet('src')))
def inline(text,env):
    t=md.parseInline(text); links(t,env); return md.renderer.render(t,md.options,env)
def plain(tok): return ''.join(c.content for c in tok.children if c.type in('text','code_inline'))
def document(text,env):
    """(title, lead, body, headings) of a Markdown page."""
    t=md.parse(text); links(t,env)
    seen={}; heads=[]
    for i,x in enumerate(t):
        if x.type=='heading_open':
            name=plain(t[i+1]); s=re.sub(r'[^\w\- ]','',name.strip().lower()).replace(' ','-')
            n=seen.get(s,0); seen[s]=n+1
            if n: s+=f'-{n}'
            x.attrSet('id',s); heads.append((int(x.tag[1]),s,name))
    title=lead=''; draw=lambda a:md.renderer.render(a,md.options,env)
    if t and t[0].type=='heading_open' and t[0].tag=='h1':
        title=draw([t[1]]); t=t[3:]
        if t and t[0].type=='paragraph_open' and len(plain(t[1]))<420: lead=draw([t[1]]); t=t[3:]
    return title,lead,draw(t),heads
def section(text,name):
    m=re.search(rf'^## {re.escape(name)}\n(.*?)(?=^## |\Z)',text,re.M|re.S)
    if not m: sys.exit(f'no section "{name}"')
    return m[1]
def rows(text):
    """Tables of a Markdown text, as (heading, rows)."""
    out=[]; head=''; cur=None
    for l in text.splitlines():
        if l.startswith('|'):
            if cur is None: cur=[]; out.append((head,cur))
            cur.append([c.strip().replace('\\|','|') for c in re.split(r'(?<!\\)\|',l.strip())[1:-1]])
        else:
            cur=None
            if m:=re.match(r'#+ (.*)|\*\*(.+?)\*\*',l): head=m[1] or m[2]
    return [(h,r[2:]) for h,r in out]
LINK=re.compile(r'\[(.+?)\]\((.+?)\)')

# ---------- pages
NAVS=[('book/index.html','Book'),('reference/index.html','Reference'),('std/index.html','Standard library'),('examples/index.html','Examples')]
def nav(out):
    top=out.split('/')[0]
    a=''.join(f'<a href="{rel(out,h)}"{" aria-current=page" if h==out else " class=in" if top==h.split("/")[0] else ""}>{n}</a>' for h,n in NAVS)
    return f'<nav aria-label="Main">{a}<a href="{G}">GitHub</a></nav>'
# The names change with the contents, so that no cache can answer with an old file. A ?v= isn't enough: Railway ignores it.
def versioned(f):
    name,ext=f.split('.'); return f"assets/{name}.{hashlib.sha256((SITE/'src'/f).read_bytes()).hexdigest()[:8]}.{ext}"
ASSETS={f:versioned(f) for f in('style.css','site.js')}
GITHUB='<svg width="28" height="28" viewBox="0 0 16 16" fill="currentColor" aria-hidden="true"><path d="M8 0c4.42 0 8 3.58 8 8a8.013 8.013 0 0 1-5.45 7.59c-.4.08-.55-.17-.55-.38 0-.27.01-1.13.01-2.2 0-.75-.25-1.23-.54-1.48 1.78-.2 3.65-.88 3.65-3.95 0-.88-.31-1.59-.82-2.15.08-.2.36-1.02-.08-2.12 0 0-.67-.22-2.2.82-.64-.18-1.32-.27-2-.27-.68 0-1.36.09-2 .27-1.53-1.03-2.2-.82-2.2-.82-.44 1.1-.16 1.92-.08 2.12-.51.56-.82 1.28-.82 2.15 0 3.06 1.86 3.75 3.64 3.95-.23.2-.44.55-.51 1.07-.46.21-1.61.55-2.33-.66-.15-.24-.6-.83-1.23-.82-.67.01-.27.38.01.53.34.19.73.9.82 1.13.16.45.68 1.31 2.69.94 0 .67.01 1.3.01 1.49 0 .21-.15.45-.55.38A7.995 7.995 0 0 1 0 8c0-4.42 3.58-8 8-8Z"/></svg>'
def write(out,title,desc,main,colour=None,root=None):
    r=lambda p: (root+p) if root is not None else rel(out,p)
    bar='' if out=='index.html' else f'<header class="bar g" style="background:{colour}"><a class="brand" href="{r("index.html")}">{WORD}</a>{nav(out) if root is None else nav("index.html").replace(chr(34)+"book/",chr(34)+root+"book/").replace(chr(34)+"reference/",chr(34)+root+"reference/").replace(chr(34)+"std/",chr(34)+root+"std/").replace(chr(34)+"examples/",chr(34)+root+"examples/")}</header>'
    # Some hosts answer /book with the page of /book/, where its relative links would be wrong.
    d=posixpath.dirname(out); slash=''
    if d and posixpath.basename(out)=='index.html':
        slash=f"<script>if(location.pathname.endsWith('/{d}'))location.replace(location.pathname+'/'+location.search+location.hash)</script>\n"
    page=f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
{slash}<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="icon" href="{r('assets/favicon.ico')}">
<link rel="preload" href="{r('assets/fonts/familjen-grotesk-v11-latin.woff2')}" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{r(ASSETS['style.css'])}">
<script src="{r(ASSETS['site.js'])}" defer></script>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
{bar}{main}
<footer class="g ink"><span>Tsootr is open source under MIT or Apache 2.0, as you choose.</span><a href="{G}" aria-label="Tsootr on GitHub" title="Tsootr on GitHub">{GITHUB}</a><a class="pv" href="{r("privacy.html")}">Privacy</a></footer>
</body></html>'''
    p=SITE/out; p.parent.mkdir(parents=True,exist_ok=True); p.write_text(page); written.add(out)
def strip_tags(s): return html.unescape(re.sub(r'<[^>]+>','',s))
def cover(s): return s.replace('<svg ','<svg preserveAspectRatio="xMidYMid slice" ',1)
def hero(colour,title,lead,tiles,act=''):
    art='<svg class="art" viewBox="0 0 300 200" preserveAspectRatio="xMaxYMid slice" aria-hidden="true">'+''.join(at(i%3,i//3,t) for i,t in enumerate(tiles))+'</svg>'
    return f'<div class="lead" style="background:{colour}"><div class="g"><h1>{title}</h1><p>{lead}</p>{act}</div>{art}</div>'

def doc(repo,src,out,label,side,prev=None,nxt=None,note='',body=None):
    folder=out.split('/')[0]; name,colour,art=SECTIONS[folder]; env={'repo':repo,'src':src,'out':out}
    title,lead,text,heads=body or document((REPOS/repo/src).read_text(),env)
    toc=''.join(f'<li><a href="#{i}">{esc(n)}</a></li>' for l,i,n in heads if l==2)
    items=''
    for h,ls in side:
        items+=f'<h2>{h}</h2><ul>'+''.join(f'<li><a href="{rel(out,o)}"{" aria-current=page" if o==out else ""}>{l}</a></li>' for o,l in ls)+'</ul>'
    step=''
    if prev or nxt:
        step='<nav class="step" aria-label="Previous and next">'+(f'<a href="{rel(out,prev[0])}"><span>Previous</span>{prev[1]}</a>' if prev else '<span></span>')+(f'<a class="nx" href="{rel(out,nxt[0])}" style="background:{colour}"><span>Next</span>{nxt[1]}</a>' if nxt else '')+'</nav>'
    kind='tree' if (REPOS/repo/src).is_dir() else 'blob'
    main=f'''<div class="title" style="background:{colour}"><div class="g"><a class="up" href="{rel(out,folder+'/index.html')}">{name}</a><h1>{title}</h1></div>{cover(tile(art))}</div>
<div class="doc"><div class="side"><button class="menu" aria-expanded="false" aria-controls="side">All of {name.lower() if repo!='book' else 'the book'}</button><nav id="side" aria-label="{name}">{items}</nav></div>
<main id="main" class="text">{note}{f'<p class="intro">{lead}</p>' if lead else ''}{text}<p class="edit"><a href="{G}{repo}/{kind}/main/{src}">See this page on GitHub</a></p>{step}</main>
<aside class="toc">{f'<nav aria-label="On this page"><h2>On this page</h2><ul>{toc}</ul></nav>' if toc else ''}</aside></div>'''
    write(out,f'{strip_tags(title)} · Tsootr',strip_tags(lead)[:200] or f'{strip_tags(title)}, in the Tsootr {name.lower()}.',main,colour)
def sequence(repo,flat,side,note=lambda src:''):
    for i,(src,label) in enumerate(flat):
        p=lambda k:(pages[repo,flat[k][0]],flat[k][1])
        doc(repo,src,pages[repo,src],label,side,p(i-1) if i else None,p(i+1) if i+1<len(flat) else None,note(src))

def book():
    out='book/index.html'; env={'repo':'book','src':'README.md','out':out}; text=(REPOS/'book/README.md').read_text()
    groups=[(h,r) for h,r in rows(text) if r and r[0][0].isdigit()]
    flat=[]; side=[]; body=''
    for (h,rs),c in zip(groups,(Y,L,O,N)):
        ls=[]; li=''
        for n,link,after in rs:
            name,src=LINK.search(link).groups(); flat.append((src,f'{n}. {esc(name)}')); ls.append((pages['book',src],f'<b>{n}</b>{esc(name)}'))
            li+=f'<li><a href="{rel(out,pages["book",src])}"><b>{n}</b><h3>{esc(name)}</h3><p>{inline(after[0].upper()+after[1:],env)}</p></a></li>'
        side.append((h,ls)); body+=f'<section class="part"><h2 style="background:{c}">{h}</h2><ol>{li}</ol></section>'
    write(out,'The Tsootr book','An ordered path through Tsootr, from a first program to a production web service.',
     hero(Y,'The Tsootr book','From a first program to a production web service. You don’t need to know another programming language.',[boxes(B,Y,R,O),star(R,Y,R),term(L,K,'#fff',Y),sun(O,R,Y,B),weave(Y,B,L),tick(B,Y,K)],'<div class="act"><a class="btn p" href="01-getting-started.html">Read chapter 1</a><a class="btn" href="14-building-a-web-service.html">Build a web service</a></div>')
     +f'<main id="main">{body}<p class="g note"><b>The compiler is still being built.</b> Many examples don’t run yet, because a large part of the standard library is missing.</p></main>',Y)
    sequence('book',flat,side)

def finder(what,extra=''): return f'<div class="find g"><label for="q">Find {what}</label><input id="q" type="search" autocomplete="off" spellcheck="false">{extra}<p id="count" role="status"></p></div>'
def reference():
    out='reference/index.html'; src='docs/reference/README.md'; env={'repo':'lang','src':src,'out':out}; text=(REPOS/'lang'/src).read_text()
    flat=[]; side=[]; body=''
    def group(h,entries):
        nonlocal body
        ls=[]; li=''
        for f,name,desc in entries:
            o=pages['lang',f]; flat.append((f,name)); ls.append((o,name))
            li+=f'<li data-f><a href="{rel(out,o)}"><h3>{name}</h3></a><p>{desc[0].upper()+desc[1:]}</p></li>'
        side.append((h,ls)); body+=f'<section class="cards g"><h2>{h}</h2><ul>{li}</ul></section>'
    for h,rs in rows(text):
        group(h,[(f'docs/reference/{m[2]}',inline(m[1],env),inline(desc,env)) for link,desc in rs for m in [LINK.match(link)]])
    for part,h,first in(('rules','Rules','what a rule is, and how it is numbered'),('errors','Error codes','how the codes are numbered')):
        folder=f'docs/{part}/'; e={**env,'src':folder+'README.md'}
        table=rows((REPOS/'lang'/folder/'README.md').read_text())[0][1]
        def name(f): return inline((REPOS/'lang'/folder/f).read_text().split('\n',1)[0][2:],e)
        group(h,[(folder+'README.md','Overview',first)]+[(folder+f,name(f),inline(f'{numbers}: {concern}',e)) for numbers,concern,link in table for f in [LINK.match(link)[2]]])
    count=sum(len(re.findall(r'^### R\d{4}',f.read_text(),re.M)) for f in (REPOS/'lang/docs/rules').glob('*.md') if f.name!='README.md')
    goals=document(section(text,'Design goals'),env)[2]; non=document(section(text,'Non-goals'),env)[2]
    write(out,'Tsootr reference','The exact rules of the Tsootr language, its syntax, types and tools.',
     hero(L,'Language reference','The exact rules, for looking things up. To learn the language, start with <a href="../book/index.html">the book</a>.',[term(Y,K,'#fff',Y),chip(B,Y,L,K),weave(Y,R,O),tick(R,Y,K),star(B,'#fff',O),sun(N,Y,O,R)],f'<div class="act"><a class="btn p" href="grammar.html">Read the grammar</a><a class="btn" href="errors/index.html">Look up an error code</a></div>')
     +f'<main id="main">{finder("a page, a keyword or a topic")}{body}<section class="goals"><div class="text g" style="background:{Y}"><h2 id="design-goals">Design goals</h2>{goals}</div><div class="text g" style="background:{O}"><h2 id="non-goals">Not goals</h2>{non}<p>The language has {count} numbered rules, and {len(codes)} error codes that name them.</p></div></section></main>',L)
    sequence('lang',flat,side)

# The pages of the reference that had another address once. Links from elsewhere still find them.
MOVED={'attributes':'compile-time','builtin-types':'built-in-types','cli':'tool','concurrency':'tasks','diagnostics':'errors/index',
 'interop':'calling-c','keywords':'grammar','names-and-bindings':'names','testing':'tests',
 'kernels':G+'reference/blob/main/kernels.md'}
def moved():
    for old,new in MOVED.items():
        find=''; to=new if ':' in new else new+'.html'
        if old=='diagnostics': # diagnostics.html#e0302 was the place of an error
            find=f"const pages={json.dumps({c.lower():rel('reference/',o) for c,o in codes.items()})},code=location.hash.slice(1);if(pages[code])location.replace(pages[code]+location.hash);else "
        out=f'reference/{old}.html'
        (SITE/out).write_text(f'''<!DOCTYPE html>
<html lang="en">
<meta charset="utf-8">
<title>Moved · Tsootr</title>
<link rel="canonical" href="{to}">
<script>{find}location.replace("{to}")</script>
<noscript><meta http-equiv="refresh" content="0; url={to}"></noscript>
<p>This page is <a href="{to}">here</a> now.</p>
</html>
'''); written.add(out)

def std():
    out='std/index.html'; env={'repo':'lang','src':STD+'README.md','out':out}; text=(REPOS/'lang'/STD/'README.md').read_text()
    built=set(BUILT.read_text().split()); tabs=rows(section(text,'Modules'))
    always,imported=tabs[0][1],tabs[1][1]
    flat=[]; planned=set(); a=t=''; s1=[]; s2=[]
    for link,desc in always:
        name,src=LINK.search(link).groups(); src=STD+src; flat.append((src,name)); s1.append((pages['lang',src],name))
        a+=f'<li data-f data-now><a href="{rel(out,pages["lang",src])}"><h3>{name}</h3></a><p>{inline(desc[0].upper()+desc[1:] if desc[0]!="`" else desc,env)}</p></li>'
    for mod,link,cap,desc in imported:
        mod=mod.strip('`'); src=STD+LINK.search(link)[2]; ok=mod in built
        if not ok: planned.add(src)
        flat.append((src,mod)); s2.append((pages['lang',src],mod+('' if ok else ' <small>planned</small>')))
        t+=f'<tr data-f{" data-now" if ok else ""}><th scope="row"><a href="{rel(out,pages["lang",src])}">{mod}</a></th><td>{inline(desc[0].upper()+desc[1:] if desc[0]!="`" else desc,env)}</td><td>{inline(cap,env)}</td><td><span class="tag{" ok" if ok else ""}">{"In the compiler" if ok else "Planned"}</span></td></tr>'
    how=document(section(text,'How to read these pages'),env)[2]; n=len(imported); k=sum(m[0].strip('`') in built for m in imported)
    write(out,'Tsootr standard library','Every module, type and function of the Tsootr standard library.',
     hero(N,'Standard library','Everything a production web service needs, without a third-party package. That is the goal. '+f'Today the compiler includes {k} of the {n} modules you can import.',[db(Y,B,'#fff',O),cloud(B,'#fff',Y,L),net(K,'#fff',Y,L),chip(O,Y,R,K),boxes(L,R,Y,B),star(R,Y,R)],'<div class="act"><a class="btn p" href="prelude.html">See what is always there</a><a class="btn" href="http.html">Open std/http</a></div>')
     +f'''<main id="main">{finder("a module or a type",'<label class="chk"><input type="checkbox" id="now"> Only what the compiler includes</label>')}
<section class="cards g"><h2>Always there, without an import</h2><ul>{a}</ul></section>
<section class="g mods"><h2>With an import</h2><p>A module that is in the compiler can still miss parts of what its page describes.</p><div class="tw"><table><thead><tr><th>Module</th><th>What is in it</th><th>Capability</th><th>State</th></tr></thead><tbody>{t}</tbody></table></div></section>
<section class="goals one"><div class="text g" style="background:{Y}"><h2>How to read these pages</h2>{how}</div></section></main>''',N)
    warn='<p class="warn"><b>This module is planned.</b> The compiler doesn’t include it yet. The page describes how it will work.</p>'
    sequence('lang',flat,[('Always there',s1),('With an import',s2)],lambda src:warn if src in planned else '')

ART={'shorty':cloud(B,'#fff',Y,L),'logstat':term(L,K,'#fff',Y),'tinygen':chip(Y,B,R,K),'ledger':db(R,Y,O,'#fff'),'tasks':tick(Y,B,'#fff'),'crawler':net(K,'#fff',Y,L),'notes':boxes(B,Y,O,'#fff'),'gzip':weave(Y,R,K)}
def needs(files):
    """A notice, when an example imports modules that the compiler doesn't include."""
    built=set(BUILT.read_text().split())
    known=re.findall(r'^\| `(std/[a-z/]+)`',(REPOS/'lang'/STD/'README.md').read_text(),re.M)
    want=set()
    for f in files:
        for i in re.findall(r'^import (std/[\w/]+)',f.read_text(),re.M):
            m=max((k for k in known if i==k or i.startswith(k+'/')),key=len,default=None)
            if m and m not in built: want.add(m)
    if not want: return ''
    w=[f'<code>{m}</code>' for m in sorted(want)]; t=w[0] if len(w)==1 else ', '.join(w[:-1])+' and '+w[-1]
    return f'<p class="warn"><b>This example doesn’t run yet.</b> It needs {t}, which the compiler doesn’t include yet.</p>'
def examples():
    out='examples/index.html'; env={'repo':'examples','src':'README.md','out':out}; text=(REPOS/'examples/README.md').read_text()
    pro={}; groups=[]
    for h,rs in rows(text):
        if h=='Projects' or LINK.search(rs[0][0])[2].startswith('projects/'):
            for r in rs: m=LINK.search(r[0]); pro[m[1]]=r[1]
        else: groups.append((h,[(LINK.search(r[0])[2],r) for r in rs]))
    missing=[p for p in projects if p not in pro]
    if missing: sys.exit(f'projects without a description: {missing}')
    cols=[R,L,Y,N,O,B,Y,L]
    big=''.join(f'<li style="background:{c}"><a href="projects/{p}.html">{cover(tile(ART.get(p,star(B,Y,B))))}<div><h3>{p}</h3><p>{inline(d[0].upper()+d[1:],{**env,"out":out})}</p></div></a></li>' for c,(p,d) in zip(cols*3,pro.items()))
    # links inside a linked tile are not allowed
    big=re.sub(r'(<p>.*?</p>)',lambda m:re.sub(r'</?a\b[^>]*>','',m[1]),big)
    label=lambda src:posixpath.basename(src)
    body=''
    for h,rs in groups:
        body+=f'<section class="g exs"><h2 id="{h.lower().replace(' ','-')}">{h}</h2><ul>'+''.join(f'<li><a href="{rel(out,pages["examples",s])}">{label(s)}</a><p>{inline(r[-1][0].upper()+r[-1][1:],env)}</p></li>' for s,r in rs)+'</ul></section>'
    write(out,'Tsootr examples','Complete, commented Tsootr programs.',
     hero(O,'Examples','Complete, commented programs, from one trait in one file to a whole web service with its tests.',[net(K,'#fff',Y,L),star(B,Y,R),boxes(Y,O,R,B),db(R,Y,O,'#fff'),tick(Y,B,'#fff'),cloud(L,'#fff',Y,B)],f'<div class="act"><a class="btn p" href="projects/notes.html">Open a web service</a><a class="btn" href="{G}examples">Get them all on GitHub</a></div>')
     +f'<main id="main"><h2 class="big g">Whole projects</h2><ul class="six pro">{big}</ul>{body}</main>',O)
    side=[('Projects',[(pages['examples','projects/'+p],p) for p in pro])]+[(h,[(pages['examples',s],label(s)) for s,_ in rs]) for h,rs in groups]
    desc={s:r[-1] for _,rs in groups for s,r in rs}
    flat=[('projects/'+p,p) for p in pro]+[(s,label(s)) for _,rs in groups for s,_ in rs]
    for i,(src,l) in enumerate(flat):
        o=pages['examples',src]; e={'repo':'examples','src':'README.md','out':o}; path=REPOS/'examples'/src
        if path.is_dir():
            files=sorted((f for f in path.rglob('*') if f.is_file() and f.suffix in('.tsr','.toml','.sql') and 'target' not in f.parts),key=lambda f:(f.suffix!='.toml',f.name!='main.tsr',str(f)))
            heads=[]; t=''
            for f in files:
                name=str(f.relative_to(path)); hid=re.sub(r'[^\w]+','-',name); heads.append((2,hid,name)); code=f.read_text().rstrip()
                t+=f'<h2 id="{hid}">{esc(name)}</h2><figure class="code"><pre tabindex="0"><code>{hl(code) if f.suffix==".tsr" else esc(code)}</code></pre></figure>'
            d=pro[l]
        else: heads=[]; t=f'<figure class="code"><figcaption>{esc(src)}</figcaption><pre tabindex="0"><code>{hl(path.read_text().rstrip())}</code></pre></figure>'; d=desc[src]
        p=lambda k:(pages['examples',flat[k][0]],flat[k][1])
        doc('examples',src,o,l,side,p(i-1) if i else None,p(i+1) if i+1<len(flat) else None,needs([f for f in path.rglob('*.tsr') if 'target' not in f.parts] if path.is_dir() else [path]),body=(esc(l),inline(d[0].upper()+d[1:],e),t,heads))

def start():
    rust=re.search(r'channel = "(.+?)"',(REPOS/'bootstrap/rust-toolchain.toml').read_text())[1]
    def cmd(i,t): return f'<div class="cmd ink"><pre tabindex="0"><code id="{i}">{esc(t)}</code></pre><button data-copy="{i}">Copy commands</button></div>'
    steps=[(Y,boxes(B,Y,R,O),'Get the compiler',f'You need Git, and Rust from <a href="https://rustup.rs">rustup</a>. Rustup picks the right version ({rust}) by itself.',cmd('c1','git clone --recurse-submodules https://github.com/tsootr/bootstrap\ncd bootstrap')),
     (L,chip(Y,B,R,K),'Build it','The result is one program, <code>tsootr</code>. The last line lets you call it from any folder, until you close the terminal.',cmd('c2','cargo build\nexport PATH="$PWD/target/debug:$PATH"')),
     (O,term(Y,K,'#fff',Y),'Make a project','A new project already has a first program. It prints “Hello, world!”.',cmd('c3','cd ..\ntsootr new hello\ncd hello\ntsootr run'))]
    li=''.join(f'<li style="background:{c}">{cover(tile(t))}<div class="tx"><h2>{h}</h2><p>{p}</p></div>{x}</li>' for c,t,h,p,x in steps)
    tools=[('run','checks a project or a file, and runs it'),('test','runs the tests of a project'),('check','reports every error, without building'),('fmt','formats your code; there is nothing to configure'),('build','writes the program to target/debug'),('explain E0302','explains an error code')]
    write('start.html','Build Tsootr from source','Build the Tsootr compiler and run a first program.',
     hero(R,'Build from source','There is no installer yet. You need a computer with Linux on x86-64, and three steps.',[term(Y,K,'#fff',Y),chip(B,Y,L,K),star(O,Y,R),cloud(L,'#fff',Y,B),weave(Y,R,O),tick(N,Y,K)])
     +f'''<main id="main"><ol class="steps">{li}</ol>
<section class="g tools"><h2>One tool for the rest</h2><dl>{''.join(f'<div><dt><code>tsootr {a}</code></dt><dd>{b[0].upper()+b[1:]}</dd></div>' for a,b in tools)}</dl><p><a href="reference/tool.html">See every command</a></p></section>
<section class="goals"><div class="text g" style="background:{B}"><h2>Your editor</h2><p>There is an extension for Visual Studio Code, with highlighting and snippets. You build it yourself, too.</p><p><a href="{G}editors/tree/main/vscode">Set up the extension</a></p></div><div class="text g" style="background:{Y}"><h2>Next</h2><p>Chapter 1 of the book explains what you just ran, and goes on from there.</p><p><a class="btn p" href="book/01-getting-started.html">Read chapter 1</a></p></div></section></main>''',R)
# Who answers for the site, and where to write to them.
OWNER='Liva Ramarolahy'
CONTACT='liva.ramarolahy@gmail.com'
def privacy():
    write('privacy.html','Privacy · Tsootr','What tsootr.org collects about its visitors, why, and how to refuse.',
     f'''<div class="title" style="background:{L}"><div class="g"><h1>Privacy</h1></div>{cover(tile(eye(Y,'#fff',B,K)))}</div>
<main id="main" class="text">
<p class="intro">You can read all of tsootr.org without an account and without cookies. If you agree, we use Google Analytics to see which pages are read.</p>
<p>Last changed: 28 December 2026</p>
<h2>Who is responsible</h2>
<p>{OWNER} runs tsootr.org and decides how the data described here is used. Write to <a href="mailto:{CONTACT}">{CONTACT}</a> with any question or request.</p>
<h2>Google Analytics, only if you accept</h2>
<p>Nothing is sent to Google Analytics until you choose Accept. After that, it records the pages you visit, when, the site you came from, your type of device, browser and language, and your approximate location. We use this to learn which pages help and which need work.</p>
<p>It sets cookies whose names start with <code>_ga</code>. They hold a random number that recognises your browser, and last up to two years. Google processes the data for us, and may do so outside your country, including in the United States. See <a href="https://policies.google.com/technologies/partner-sites">how Google uses this data</a>.</p>
<p>The legal basis is your consent. You can withdraw it at any time: choose Cookies at the bottom of any page, then Decline. That deletes the cookies and stops the recording in that browser. What was recorded before stays in Google Analytics until its retention period ends.</p>
<h2>What happens on every visit</h2>
<ul>
<li><strong>Your choice about cookies</strong> is kept in your browser’s local storage, so that we don’t ask again. It isn’t sent to us. You can remove it by clearing this site’s data in your browser.</li>
<li><strong>Hosting</strong> is by Railway, and the pages reach you through Cloudflare. To deliver them and keep the service secure, both process your IP address and the address of the page you ask for. This is our legitimate interest. See the privacy policies of <a href="https://railway.com/legal/privacy">Railway</a> and <a href="https://www.cloudflare.com/privacypolicy/">Cloudflare</a>.</li>
</ul>
<h2>Your rights</h2>
<p>Depending on where you live, you can ask for a copy of your data, ask us to correct or delete it, or object to its use. We may be unable to tell which records are yours, because we don’t know your name. In the EU and the UK you can also complain to your data protection authority.</p>
<h2>Changes</h2>
<p>If this page changes, so does the date at the top. The site’s <a href="{G}website">history on GitHub</a> shows every earlier version.</p>
</main>''',L)
def missing():
    head=svg('the-foosa.svg','z','lost',ring=False)
    write('404.html','Page not found · Tsootr','This page doesn’t exist.',f'<main id="main" class="nf g" style="background:{Y}"><div><h1>There is nothing here</h1><p>The page may have moved, or the address has a mistake.</p><div class="act"><a class="btn p" href="/index.html">Go to the homepage</a><a class="btn" href="/book/index.html">Open the book</a></div></div>{head}</main>',Y,root='/')

def check_modules():
    exe=REPOS/'bootstrap/target/debug/tsootr'
    mods=re.findall(r'^\| `(std/[a-z/]+)`',(REPOS/'lang'/STD/'README.md').read_text(),re.M)
    def ok(m):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'m.tsr'; f.write_text(f'import {m};\n\nfn main() -> () {{}}\n')
            r=subprocess.run([exe,'check',f],capture_output=True,text=True)
            return 'E1206' not in r.stdout+r.stderr
    with ThreadPoolExecutor(8) as p: found=[m for m,k in zip(mods,p.map(ok,mods)) if k]
    BUILT.write_text('\n'.join(found)+'\n'); print(len(found),'of',len(mods),'modules exist')

if __name__=='__main__':
    if '--check-modules' in sys.argv: check_modules()
    write('index.html','Tsootr','Tsootr is a programming language for cloud services and system tools. Simple, memory safe and quiet when idle.',home(nav))
    book(); reference(); moved(); std(); examples(); start(); privacy(); missing()
    for old in(SITE/'assets').iterdir():
        if re.fullmatch(r'(style(\.[0-9a-f]{8})?\.css|site(\.[0-9a-f]{8})?\.js)',old.name): old.unlink()
    for f,to in ASSETS.items(): (SITE/to).write_text((SITE/'src'/f).read_text())
    print(len(written),'pages')
