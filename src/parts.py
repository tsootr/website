import re,html
from pathlib import Path
D=str(Path(__file__).resolve().parent/'art')+'/'
G='https://github.com/tsootr/'
def svg(f,p,cls,crop=None,ring=True,label=''):
    s=open(D+f).read()
    s=re.sub(r'<title.*?</title>','',s)
    s=re.sub(r'id="([^"]+)"',rf'id="{p}\1"',s); s=re.sub(r'url\(#',f'url(#{p}',s)
    s=re.sub(r' role="img" aria-labelledby="[^"]+"',f' class="{cls}" '+(f'role="img" aria-label="{label}"' if label else 'aria-hidden="true"'),s)
    if crop: s=re.sub(r'viewBox="[^"]+"',f'viewBox="{crop}"',s,count=1)
    if not ring: s=re.sub(r'<path d="M256 7A249[^>]+/>','',s)
    return re.sub(r'>\s+<','><',s.strip())
_w=open(D+'logo-with-text.svg').read().split('id="wordmark"')[1]
WORD='<svg class="word" viewBox="281 863 684 127" role="img" aria-label="Tsootr" fill="currentColor" fill-rule="evenodd">'+''.join(re.findall(r'<path[^>]+/>',_w))+'</svg>'
KW=set('import fn fails try catch fail with using val mut struct impl for capability trait test if else scope spawn return in variant match export readonly opaque helper self none true false as bench break comptime contract defer derive fuzz guard is own parallel select subscript type where while loop yield requires ensures invariant package const'.split())
STR=re.compile(r'([A-Za-z_]\w*)?("""|")')
def hl(c,interp=True):
    """Highlight Tsootr source. The text itself never changes."""
    o=[];i=0;e=html.escape;n=len(c)
    def span(k,t): o.append(f'<i class="{k}">{e(t)}</i>' if t else '')
    while i<n:
        if c.startswith('//',i):
            j=c.find('\n',i); j=n if j<0 else j
            span('c',c[i:j]); i=j; continue
        m=re.match(r"b?'(\\u\{\w+\}|\\.|[^'\\\n])'",c[i:])
        if m: span('s',m[0]); i+=len(m[0]); continue
        m=STR.match(c,i)
        if m:
            tag,q=m[1] or '',m[2]; raw=tag in('r','b','re')
            b=m[0]; i=m.end()
            while i<n and not c.startswith(q,i):
                if c[i]=='\\' and not(tag in('r','re')): b+=c[i:i+2]; i+=2
                elif q=='"' and c[i]=='\n': break
                elif c[i]=='{' and not raw and c[i:i+2]!='{{':
                    j=close(c,i)
                    if j<0: b+='{'; i+=1; continue
                    span('s',b); b=''; o.append('{'+hl(c[i+1:j])+'}'); i=j+1
                elif c[i:i+2]=='{{': b+='{{'; i+=2
                else: b+=c[i]; i+=1
            if c.startswith(q,i): b+=q; i+=len(q)
            span('s',b); continue
        m=re.match(r'@?[A-Za-z_]\w*|\d[\w.]*\w|\d',c[i:])
        if m:
            w=m[0]; i+=len(w)
            k='k' if w in KW and (w!='helper' or c[i:i+1]==' ') or w[0]=='@' else 't' if w[0].isupper() else 'n' if w[0].isdigit() else 'f' if c[i:i+1]=='(' else ''
            span(k,w) if k else o.append(w); continue
        o.append(e(c[i])); i+=1
    return ''.join(o)
def close(c,i):
    """Index of the brace that closes the one at i, skipping nested strings; -1 if none."""
    d=0
    while i<len(c):
        m=STR.match(c,i)
        if m and d:
            q=m[2]; j=m.end()
            while j<len(c) and not c.startswith(q,j):
                if c[j]=='{' and m[1] not in('r','b','re'):
                    k=close(c,j)
                    if k<0: return -1
                    j=k+1
                else: j+=2 if c[j]=='\\' else 1
            i=j+len(q); continue
        if c[i]=='{': d+=1
        elif c[i]=='}':
            d-=1
            if not d: return i
        i+=1
    return -1
def pre(c,label): return f'<pre tabindex="0" role="region" aria-label="{label}"><code>{hl(c)}</code></pre>'
def raw(c,label): return f'<pre tabindex="0" role="region" aria-label="{label}"><code>{c}</code></pre>'
IMPORT='import std/http.{BadRequest, Request, Response, Router, Server, Status, TestClient};'
ROUTES='fn routes() -> Router => Router.new().get("/hello/:name", hello);'
HELLO='''fn hello(req: Request) -> Response fails BadRequest {
    Response.text(Status.Ok, "Hello, {try req.param("name")}!")
}'''
MAIN='''fn main() -> () fails Error {
    try (try Server.bind("127.0.0.1:8080")).serve(routes());
}'''
TEST='''test "it greets" {
    val app = TestClient.new(routes());
    expect_eq(app.get("/hello/Soa").text(), "Hello, Soa!");
}'''
SERVICE='\n\n'.join([IMPORT,ROUTES,HELLO,MAIN])
CAPS='''capability trait Weather {
    fn degrees(self, city: Str) -> Int;
}

fn advice(city: Str) -> Str with Weather {
    if Weather.degrees(city) > 25 { "Take a hat" } else { "Take a coat" }
}'''
CAPTEST='''struct FixedWeather { value: Int }

impl Weather for FixedWeather {
    fn degrees(self, city: Str) -> Int {
        self.value
    }
}

fn main() -> () {
    using Weather = FixedWeather { value: 18 } { println(advice("Oslo")) }
}
// Output: Take a coat

test "a hot day" {
    using Weather = FixedWeather { value: 31 } { expect_eq(advice("Cairo"), "Take a hat") }
}'''
TEAM='''fn main() -> () {
    val names = ["Soa", "Rivo"];
    val team = Team { names };
    println("{names}");
    println("{team.names}")
}'''
ERR='''<b class="e">error[E0302]</b>: `names` is used later (line 6)
  --> team.tsr:5:23
   |
 5 |     val team = Team { names };
   |                       <b class="e">^^^^^</b> this use needs to own the value
 6 |     println("{names}");
   |               ----- used here
   <b class="h">= help:</b> write `names: names.copy()` to keep an independent copy
   <b class="h">= fix:</b> replace `names` (5:23) with `names: names.copy()`'''
BUILD='''git clone --recurse-submodules https://github.com/tsootr/bootstrap
cd bootstrap
cargo build
target/debug/tsootr new hello'''
def handheld(body,shade,screen,ink,btn):
    return f'''<svg class="hand" viewBox="0 0 260 400" role="img" aria-label="Drawing of a handheld game console"><path d="M22 0H238a22 22 0 0 1 22 22V340a60 60 0 0 1-60 60H22a22 22 0 0 1-22-22V22A22 22 0 0 1 22 0Z" fill="{body}"/><path d="M238 0a22 22 0 0 1 22 22V340a60 60 0 0 1-60 60H180a60 60 0 0 0 60-60V0Z" fill="{shade}"/><rect x="24" y="26" width="196" height="164" rx="10" fill="{ink}"/><rect x="52" y="44" width="140" height="126" fill="{screen}"/><g fill="{ink}"><path d="M52 158H192V170H52Z"/><path d="M66 128h36v8H66zM132 104h40v8h-40z"/><path d="M78 108h12v6h6v8h-6v6h-4v-5h-4v5h-4zM144 66h10v10h-10zM166 84h10v10h-10zM112 58h6v6h-6z"/></g><g fill="{ink}"><path d="M52 238h24v24h24v24H76v24H52V286H28V262H52Z"/></g><circle cx="208" cy="250" r="19" fill="{btn}"/><circle cx="160" cy="276" r="19" fill="{btn}"/><g stroke="{ink}" stroke-width="9" stroke-linecap="round"><path d="M86 350l22-10M130 350l22-10"/></g></svg>'''

# Tiles
R,O,Y,B,L,N,K='#ef4430','#f4813e','#f3d559','#3a9bc8','#63bcda','#6db351','#171310'
def r(c): return f'<rect width="100" height="100" fill="{c}"/>'
def sun(g,a,b,c): return r(g)+''.join(f'<path d="M0 0H{x}A{x} {x} 0 0 1 0 {x}Z" fill="{k}"/>' for x,k in((100,a),(68,b),(36,c)))
def star(g,a,b): return r(g)+f'<path d="M50 0Q54 46 100 50Q54 54 50 100Q46 54 0 50Q46 46 50 0Z" fill="{a}"/><circle cx="50" cy="50" r="11" fill="{b}"/>'
def weave(g,a,b): return r(g)+''.join(f'<rect x="{x*25}" y="{y*25}" width="25" height="25" fill="{a if (x//2+y//2)%2 else b}"/>' for x in range(4) for y in range(4) if (x+y)%2)
def eye(g,a,b,c): return r(g)+f'<path d="M0 50Q50 -14 100 50Q50 114 0 50Z" fill="{a}"/><circle cx="50" cy="50" r="25" fill="{b}"/><ellipse cx="50" cy="50" rx="7" ry="20" fill="{c}"/>'
CL='M24 74A17 17 0 0 1 24 40A25 25 0 0 1 71 33A21 21 0 0 1 78 74Z'
def cloud(g,a,b,c): return r(g)+f'<path d="M30 58V84M50 58V84M70 58V84" stroke="{c}" stroke-width="6"/><g transform="translate(0 -8)"><path d="{CL}" fill="{a}"/></g><g fill="{b}"><circle cx="30" cy="85" r="8"/><circle cx="50" cy="85" r="8"/><circle cx="70" cy="85" r="8"/></g>'
def db(g,a,b,c): return r(g)+f'<path d="M18 24V78A32 13 0 0 0 82 78V24Z" fill="{a}"/><path d="M18 42A32 13 0 0 0 82 42V60A32 13 0 0 1 18 60Z" fill="{b}"/><ellipse cx="50" cy="24" rx="32" ry="13" fill="{c}"/>'
def net(g,a,b,c): return r(g)+f'<path d="M20 22L50 50L82 24M50 50L22 80M50 50L80 78" stroke="{a}" stroke-width="7" fill="none"/><circle cx="50" cy="50" r="19" fill="{b}"/><g fill="{c}"><circle cx="20" cy="22" r="12"/><circle cx="82" cy="24" r="12"/><circle cx="22" cy="80" r="12"/><circle cx="80" cy="78" r="12"/></g>'
def term(g,a,b,c): return r(g)+f'<path d="M12 18H88V82H12Z" fill="{a}"/><path d="M12 18H88V32H12Z" fill="{b}"/><path d="M25 44L39 56L25 68M47 69H69" stroke="{c}" stroke-width="8" fill="none"/>'
def chip(g,a,b,c): return r(g)+f'<path d="M32 6V94M50 6V94M68 6V94M6 32H94M6 50H94M6 68H94" stroke="{b}" stroke-width="7"/><path d="M20 20H80V80H20Z" fill="{a}"/><path d="M37 37H63V63H37Z" fill="{c}"/>'
def boxes(g,a,b,c): return r(g)+f'<path d="M52 52H90V90H52Z" fill="{a}"/><path d="M10 52H48V90H10Z" fill="{b}"/><path d="M31 10H69V48H31Z" fill="{c}"/><path d="M50 10V24M29 52V66M71 52V66" stroke="{g}" stroke-width="8"/>'
def tick(g,a,b): return r(g)+f'<circle cx="50" cy="50" r="38" fill="{a}"/><path d="M31 51L45 65L70 37" stroke="{b}" stroke-width="10" fill="none"/>'
def idle(g,a,b): return r(g)+f'<circle cx="50" cy="50" r="38" fill="{a}"/><path d="M0 50H38L45 34L54 66L61 50H100" stroke="{b}" stroke-width="6" fill="none"/>'
rack=f'<rect width="100" height="200" fill="{O}"/><path d="M14 22H86V200H14Z" fill="{K}"/>'+''.join(f'<path d="M23 {y}H77V{y+30}H23Z" fill="{k}"/><circle cx="67" cy="{y+15}" r="5" fill="{K}"/><path d="M31 {y+11}H52M31 {y+19}H52" stroke="{K}" stroke-width="4"/>' for y,k in((32,Y),(70,L),(108,R),(146,Y)))
def at(x,y,s): return f'<g transform="translate({x*100} {y*100})">{s}</g>'
def tile(s): return f'<svg viewBox="0 0 100 100" aria-hidden="true">{s}</svg>'
