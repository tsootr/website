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
from markdown_it.token import Token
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
# The pages with a number: folder in lang/docs, letter, folder here, name, section to show among others
KINDS=[('reference','L','','Reference','Description'),('rules','R','rules/','Rules','Rule'),('errors','E','errors/','Errors','Description'),('optimizations','Z','optimizations/','Optimisations','Transformation')]
# The topics that had a page with this address before each number had its own. Their anchors still work.
STEMS={'rules':{'Names':'01-names','Expressions':'02-expressions','Memory':'03-memory','Functions':'04-functions','Types':'05-types','Traits':'06-traits','Errors':'07-errors','Tasks':'09-tasks','Capabilities':'10-capabilities','Modules':'12-modules','Compile time':'13-compile-time','Contracts':'17-contracts','System layer':'19-system-layer','Life of a value':'20-life-of-a-value','Numbers and operators':'21-numbers-and-operators','Built-in types':'22-built-in-types','Generics':'23-generics','Tests':'24-tests','Calling C':'25-calling-c','Programs without a system':'26-programs-without-a-system','Grammar':'27-grammar','Runtime':'28-runtime','The tool':'29-tool','Versions':'30-versions','Layout':'31-layout'},
 'errors':{'Text of a program':'00-general','Names':'01-names','Types and expressions':'02-expressions','Memory':'03-memory','Functions':'04-functions','Traits and generics':'06-traits','Failing functions':'07-errors','Tasks':'09-tasks','Capabilities':'10-capabilities','Modules and packages':'12-modules','Compile time':'13-compile-time','Formats':'14-formats','Contracts':'17-contracts','System code and C':'19-system-layer'},
 'reference':{'The tool':'tool','Numbers and operators':'operators'}}
def slug(s): return re.sub(r'[^\w\- ]','',s.strip().lower()).replace(' ','-')
def contents(kind,letter):
    """The list of a folder: [(topic, text, [(heading or '', [(number, title)])])], and the text after it."""
    topics=[]; rest=''
    for part in re.split(r'^## ',(REPOS/'lang/docs'/kind/'README.md').read_text(),flags=re.M)[1:]:
        name,body=part.split('\n',1); entry=re.compile(rf'^- \[({letter}\d{{4}})\]\([^)]*\) (.*)$',re.M)
        if not entry.search(body): rest+='## '+part; continue
        groups=[]
        for g in re.split(r'^### ',body,flags=re.M):
            h='' if g is body or not groups else g.split('\n',1)[0].split(' / ',1)[1]
            groups.append((h,entry.findall(g)))
        text=re.split(r'^(?:### |- \[)',body,flags=re.M)[0].strip()
        topics.append((name.strip(),text,[g for g in groups if g[1]]))
    return topics,rest
CONTENTS={}; codes={} # codes: the page of each number
for kind,letter,folder,_,_ in KINDS:
    CONTENTS[kind]=contents(kind,letter)
    for f in sorted((REPOS/'lang/docs'/kind).glob('*.md')):
        if f.name=='template.md': continue
        out=pages['lang',f'docs/{kind}/{f.name}']=f"reference/{folder}{'index' if f.name=='README.md' else f.stem}.html"
        if re.fullmatch(r'[RELZ]\d{4}',f.stem): codes[f.stem]=out
pages['lang','docs/conventions.md']='reference/conventions.html'
def topic_page(kind,topic): return f"reference/{dict((k,f) for k,_,f,_,_ in KINDS)[kind]}{STEMS.get(kind,{}).get(topic,slug(topic))}.html"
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
    elif re.match(r'[a-z]+:',href): return href
    elif href.startswith('#'): return href if pages.get((repo,src),out)==out else rel(out,pages[repo,src])+href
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
            href=rel(env['out'],codes[e]) if e else ''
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
        if t.children and t.type=='inline': t.children=numbers(t.children,env)
def numbers(children,env):
    """Makes links of the numbers in a text, such as R0304."""
    out=[]; depth=0
    for c in children:
        depth+=(c.type=='link_open')-(c.type=='link_close')
        if c.type!='text' or depth or env.get('plain') or not re.search(r'\b[RELZ]\d{4}\b',c.content): out.append(c); continue
        def one(m):
            to=codes.get(m[0]); return m[0] if not to or to==env['out'] else f'<a href="{rel(env["out"],to)}">{m[0]}</a>'
        n=Token('html_inline','',0); n.content=re.sub(r'\b[RELZ]\d{4}\b',one,esc(c.content,quote=False)); out.append(n)
    return out
def inline(text,env):
    t=md.parseInline(text); links(t,env); return md.renderer.render(t,md.options,env)
def plain(tok): return ''.join(re.sub(r'<[^>]+>','',html.unescape(c.content)) if c.type=='html_inline' else c.content for c in tok.children if c.type in('text','code_inline','html_inline'))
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
# The headings that these pages had as sections, where the title is another one now.
OLD={'L0001': 'Statements', 'L0007': 'Values', 'L0008': 'Order', 'L0013': 'Labels', 'L0016': 'Declarations', 'L0025': 'Structs without names, or without fields', 'L0028': 'Layout', 'L0029': 'Declaring and implementing', 'L0030': 'One implementation', 'L0037': 'Values', 'L0064': 'The signature says it', 'L0078': 'Three clauses', 'L0081': 'Traits', 'L0082': 'When they are checked', 'L0084': 'Many inputs', 'L0087': 'Items', 'L0088': 'Types', 'L0089': 'Statements', 'L0090': 'Expressions', 'L0091': 'Patterns', 'L0092': 'Words', 'L0094': 'Two meanings', 'L0103': 'Overview', 'L0106': 'Derives', 'L0108': 'Tasks', 'L0109': 'Panics', 'L0111': 'Commands', 'L0112': 'Flags', 'L0118': 'Declaring a function', 'L0119': 'When it runs', 'L0124': 'Testing it', 'L0126': 'What works'}
# The titles from before `enum` became `variant`: links to their places still work.
BEFORE={'R0115': 'Four variants and the tags of templates are in lower case', 'R0227': 'Variants in patterns need no enum name', 'R0516': 'An enum has variants', 'R0517': 'How a variant is written', 'R0518': 'Only variants that exist can be named', 'R0519': 'Variants have different names', 'R0520': '`@repr(Int)` stores each variant as a number', 'R0521': 'The number of a variant', 'R0522': 'Variants have different numbers', 'R0524': 'A number can become a variant again', 'R0538': "A variant's name isn't used again", 'R0539': 'A method can have the name of a field or a variant', 'R0548': 'An enum has no fixed layout', 'R0712': '`fail .Variant` finds the enum in the error set', 'R0747': 'The attributes of an error stand on the struct or the variant', 'R1323': 'What a `Variant` can tell', 'R2060': 'A variant is destroyed before its fields', 'R2224': 'The derived `Debug` of an enum', 'R2226': '`Show` is derived only for an enum without data', 'R2229': 'A derived `Default` of an enum', 'R3127': 'Attributes and invariants break a struct or an enum', 'E0204': 'The type has no such field, variant or method', 'E0703': 'No single error type has this variant'}
def fields(body):
    """The fields at the start of a page with a number."""
    return re.sub(r'^\s*<ul>',r'<ul class="facts">',body,count=1)
def numbered(kind,letter,folder,name,main):
    """The pages with a number, and one for each topic that shows them together."""
    topics,_=CONTENTS[kind]; readme=f'docs/{kind}/README.md'
    others=[(f'reference/{f}index.html',n) for k,_,f,n,_ in KINDS if k!=kind]
    tops=[(topic_page(kind,t),esc(t)) for t,_,_ in topics]; side=[(name,tops),('Other numbers',others)]
    flat=[(i,t,topic,h) for topic,_,gs in topics for h,es in gs for i,t in es]
    title=lambda i,t: f'{i} '+inline(t,{'repo':'lang','src':readme,'out':'','plain':True})
    for n,(topic,text,gs) in enumerate(topics):
        out=topic_page(kind,topic); env={'repo':'lang','src':readme,'out':out}; body=''; heads=[]
        for h,es in gs:
            if h: body+=('<a id="enums"></a>' if h=='Variants' else '')+f'<h2 id="{slug(h)}">{inline(h,env)}</h2>'; heads.append((2,slug(h),h))
            for i,t in es:
                src=f'docs/{kind}/{i}.md'; whole=(REPOS/'lang'/src).read_text()
                part=document(section(whole,main),{**env,'src':src})[2]
                # the address that this had among others
                old=slug(f'{i} {t}') if kind!='reference' else slug(OLD.get(i,t))
                also=f'<a id="{i.lower()}"></a>'
                if i in BEFORE: also+=f'<a id="{slug(f"{i} {BEFORE[i]}")}"></a>'
                if i=='L0026': also+='<a id="enums"></a>'
                body+=f'{also}<h3 id="{old}"><a href="{rel(out,codes[i])}">{title(i,t)}</a></h3>{part}'
                if not h: heads.append((2,old,plain_text(t)))
        lead=document(text,env)[2] if text else ''
        p=lambda k:tops[k] if 0<=k<len(tops) else None
        doc('lang',readme,out,topic,side,p(n-1),p(n+1),body=(esc(topic),'',lead+body,heads))
    ofs={topic:[(codes[i],title(i,t)) for h,es in gs for i,t in es] for topic,_,gs in topics}
    at=lambda k:(codes[flat[k][0]],title(*flat[k][:2])) if 0<=k<len(flat) else None
    for n,(i,t,topic,h) in enumerate(flat):
        out=codes[i]; src=f'docs/{kind}/{i}.md'; env={'repo':'lang','src':src,'out':out}
        ti,lead,text,heads=document((REPOS/'lang'/src).read_text(),env)
        doc('lang',src,out,i,[(f'<a href="{rel(out,topic_page(kind,topic))}">{esc(topic)}</a>',ofs[topic])],at(n-1),at(n+1),body=(ti,lead,fields(text),heads))
def plain_text(t): return t.replace('`','')
def cards(kind,out,env):
    """The topics of a kind, as tiles."""
    li=''
    for topic,text,gs in CONTENTS[kind][0]:
        n=sum(len(es) for _,es in gs); first=inline(re.split(r'(?<=[.])\s',text,maxsplit=1)[0],{**env,'plain':True}) if text else ''
        li+=f'<li data-f><a href="{rel(out,topic_page(kind,topic))}"><h3>{esc(topic)}</h3></a><p>{first} <small>{n} page{"s" if n!=1 else ""}</small></p></li>'
    return f'<ul>{li}</ul>'
def reference():
    out='reference/index.html'; src='docs/reference/README.md'; env={'repo':'lang','src':src,'out':out}; text=(REPOS/'lang'/src).read_text()
    body=f'<section class="cards g"><h2>Reference</h2>{cards("reference",out,env)}</section>'
    count={k:sum(len(es) for _,_,gs in c[0] for _,es in gs) for k,c in CONTENTS.items()}
    about={'rules':f'{count["rules"]} rules: what holds in the language.','errors':f'{count["errors"]} errors: what each means, a wrong program and the corrected one.','optimizations':f'{count["optimizations"]} optimisations: what a release build changes, and why no program notices it.'}
    more=''.join(f'<li data-f><a href="{f}index.html"><h3>{n}</h3></a><p>{about[k]}</p></li>' for k,_,f,n,_ in KINDS[1:])
    more+='<li data-f><a href="glossary.html"><h3>Glossary</h3></a><p>The terms of the language.</p></li><li data-f><a href="conventions.html"><h3>How the documents are written</h3></a><p>Numbers, fields, sections, and what is binding.</p></li>'
    body+=f'<section class="cards g"><h2>Everything with a number</h2><ul>{more}</ul></section>'
    goals=document(section(text,'Design goals'),env)[2]; non=document(section(text,'Non-goals'),env)[2]
    ids=''.join(f'<a id="{slug(t)}"></a>' for t,_,_ in CONTENTS['reference'][0])
    write(out,'Tsootr reference','The exact rules of the Tsootr language, its syntax, types and tools.',
     hero(L,'Language reference','The exact rules, for looking things up. To learn the language, start with <a href="../book/index.html">the book</a>.',[term(Y,K,'#fff',Y),chip(B,Y,L,K),weave(Y,R,O),tick(R,Y,K),star(B,'#fff',O),sun(N,Y,O,R)],f'<div class="act"><a class="btn p" href="grammar.html">Read the grammar</a><a class="btn" href="errors/index.html">Look up an error code</a></div>')
     +f'<main id="main">{ids}{finder("a page, a keyword or a topic")}{body}<section class="goals"><div class="text g" style="background:{Y}"><h2 id="design-goals">Design goals</h2>{goals}</div><div class="text g" style="background:{O}"><h2 id="non-goals">Not goals</h2>{non}</div></section></main>',L)
    side=[('All numbers',[(f'reference/{f}index.html',n) for _,_,f,n,_ in KINDS])]
    for kind,letter,folder,name,_ in KINDS:
        if kind!='reference': doc('lang',f'docs/{kind}/README.md',f'reference/{folder}index.html',name,[(name,[(topic_page(kind,t),esc(t)) for t,_,_ in CONTENTS[kind][0]]),*side])
    for f in('docs/reference/glossary.md','docs/conventions.md'): doc('lang',f,pages['lang',f],f,side)
    for k in KINDS: numbered(*k)

# The pages of the reference that had another address once. Links from elsewhere still find them.
MOVED={'attributes':'compile-time','builtin-types':'built-in-types','cli':'tool','concurrency':'tasks','diagnostics':'errors/index',
 'interop':'calling-c','keywords':'grammar','names-and-bindings':'names','testing':'tests',
 'kernels':G+'reference/blob/main/kernels.md'}
def moved():
    for old,new in MOVED.items():
        assert ':' in new or f'reference/{new}.html' in written,new
        find=''; to=new if ':' in new else new+'.html'
        if old=='diagnostics': # diagnostics.html#e0302 was the place of an error
            find=f"const pages={json.dumps({c.lower():rel('reference/',o) for c,o in codes.items()})},code=location.hash.slice(1);if(pages[code])location.replace(pages[code]+location.hash);else "
        redirect(f'reference/{old}.html',to,find)
    redirect('book/05-structs-and-enums.html','05-structs-and-variants.html')

def redirect(out,to,find=''):
    """A page that leads to another one."""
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
    def cmd(i,t): return f'<div class="cmd ink"><pre tabindex="0"><code id="{i}">{esc(t)}</code></pre><button data-copy="{i}">Copy commands</button></div>'
    steps=[(Y,boxes(B,Y,R,O),'Install it',f'This puts the compiler, the standard library and the documents into your home folder. It needs no administrator. You can <a href="{G}lang/blob/main/tools/release/install.sh">read the script</a> first.',cmd('c1','curl -fsSL https://tsootr.org/install.sh | sh')),
     (L,chip(Y,B,R,K),'Make a project','A new project already has a first program.',cmd('c2','tsootr new hello\ncd hello')),
     (O,term(Y,K,'#fff',Y),'Run it','It prints “Hello, world!”.',cmd('c3','tsootr run'))]
    li=''.join(f'<li style="background:{c}">{cover(tile(t))}<div class="tx"><h2>{h}</h2><p>{p}</p></div>{x}</li>' for c,t,h,p,x in steps)
    tools=[('run','checks a project or a file, and runs it'),('test','runs the tests of a project'),('check','reports every error, without building'),('fmt','formats your code; there is nothing to configure'),('build','writes the program to target/debug'),('explain E0302','explains an error code')]
    write('start.html','Install Tsootr','Install the Tsootr compiler and run a first program.',
     hero(R,'Install Tsootr','You need a computer with Linux on x86-64, and three steps.',[term(Y,K,'#fff',Y),chip(B,Y,L,K),star(O,Y,R),cloud(L,'#fff',Y,B),weave(Y,R,O),tick(N,Y,K)])
     +f'''<main id="main"><ol class="steps">{li}</ol>
<section class="g tools"><h2>One tool for the rest</h2><dl>{''.join(f'<div><dt><code>tsootr {a}</code></dt><dd>{b[0].upper()+b[1:]}</dd></div>' for a,b in tools)}</dl><p><a href="reference/tool.html">See every command</a></p><p>To remove Tsootr, delete <code>~/.local/share/tsootr</code> and <code>~/.local/bin/tsootr</code>. To build it yourself, follow <a href="{G}bootstrap">bootstrap</a>.</p></section>
<section class="goals"><div class="text g" style="background:{B}"><h2>Your editor</h2><p>There are colours and more for Neovim, Sublime Text, Visual Studio Code and Zed.</p><p><a href="{G}lang/blob/main/editors/README.md">Set up your editor</a></p></div><div class="text g" style="background:{Y}"><h2>Next</h2><p>Chapter 1 of the book explains what you just ran, and goes on from there.</p><p><a class="btn p" href="book/01-getting-started.html">Read chapter 1</a></p></div></section></main>''',R)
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
    # curl -fsSL https://tsootr.org/install.sh | sh
    (SITE/'install.sh').write_text((REPOS/'lang/tools/release/install.sh').read_text())
    print(len(written),'pages')
