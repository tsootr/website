"""The homepage."""
from parts import *

TEST=TEST.replace('Soa','Ada')
foosa=svg('the-foosa.svg','b','fo',ring=False).replace('<svg ','<svg x="104" y="104" width="192" height="192" ',1)
T=[(0,0,db(B,Y,O,'#fff')),(1,0,star(R,Y,R)),(2,0,cloud(B,'#fff',Y,L)),(0,1,weave(Y,R,O)),(0,2,sun(R,O,Y,B)),(3,2,chip(B,Y,L,K)),(0,3,net(Y,K,R,B)),(1,3,term(N,K,'#fff',Y)),(2,3,boxes(O,R,Y,B)),(3,3,star(B,'#fff',O))]
mosaic='<svg class="mos" viewBox="0 0 400 400" preserveAspectRatio="xMaxYMid slice" role="img" aria-label="Tiles with a foosa in the middle, a database, a cloud, a server rack, a network and a terminal" shape-rendering="geometricPrecision">'+''.join(at(*t) for t in T)+f'<rect x="100" y="100" width="200" height="200" fill="{L}"/><circle cx="200" cy="200" r="94" fill="{Y}"/>{foosa}<g transform="translate(300 0)">{rack}</g></svg>'
strip='<svg class="strip" viewBox="0 0 1200 100" preserveAspectRatio="xMidYMid slice" aria-hidden="true">'+''.join(at(i,0,s) for i,s in enumerate([sun(B,L,Y,R),db(Y,B,L,'#fff'),star(O,Y,R),cloud(L,'#fff',Y,B),net(R,K,Y,L),weave(Y,B,L),chip(O,Y,R,K),term(L,K,'#fff',Y),boxes(Y,O,R,B),star(B,Y,B),sun(N,Y,O,R),weave(O,Y,R)]))+'</svg>'
six=[(R,term(Y,K,'#fff',Y),'Developers first','One tool builds, tests and formats. An error says what is wrong, and what to write instead.'),
(L,cloud(B,'#fff',Y,L),'Made for services','Cloud services and system tools are what the language, library and tools are designed for.'),
(Y,tick(R,Y,K),'Tests are easy','A test stands next to the code. Clock, network and files can be replaced by fakes.'),
(N,eye(Y,'#fff',B,K),'Easy on your eyes','The syntax is simple and the API is elegant, so a long file won’t tire you.'),
(O,idle(K,O,Y),'Quiet when idle','The web service above needs about 1.5 MB of memory, and almost no processor time while it waits.'),
(B,chip(Y,B,R,K),'Memory safe','Ordinary Tsootr can’t corrupt memory. With <code>@system</code> or C you still can.')]
HW='''fn main() -> () {
    val name = "world";
    println("Hello, {name}!")
}
// Output: Hello, world!'''

def home(nav):
    return f'''<main id="main">
<div class="hero"><div class="left"><header class="top"><a class="brand" href="index.html" aria-current="page">{WORD}</a>{nav("index.html")}</header>
<h1>Simple tools for the cloud</h1><p>Tsootr is a programming language for cloud services and system tools. One tool builds, tests and formats your code.</p>
<div class="act"><a class="btn p" href="book/01-getting-started.html">Read chapter 1</a><a class="btn" href="start.html">Build from source</a></div>{pre(HW,"A first program")}</div>{mosaic}</div>
<section class="svc sec g"><div><h2>A whole web service, with its test</h2><p>A signature says how a function can fail. The test calls the same routes that <code>main</code> serves, and needs no network.</p></div><div class="ink">{pre(SERVICE+chr(10)*2+TEST,"A web service with its test")}</div></section>
<section><h2 class="big g">Six promises</h2><ul class="six">{''.join(f'<li style="background:{c}">{tile(t).replace("<svg ","<svg preserveAspectRatio='xMidYMid slice' ",1)}<div><h3>{a}</h3><p>{b}</p></div></li>' for c,t,a,b in six)}</ul>
<div class="no g"><h3>And two things it doesn’t promise</h3><p><b>To be the fastest language.</b> Speed matters, but Tsootr doesn’t chase benchmarks.</p><p><b>Desktop and mobile apps.</b> They may work one day, but they don’t decide the design.</p></div></section>
<section class="err sec g"><div class="ink">{raw(ERR,"Compiler error message")}</div><div><h2>Errors that tell you what to write</h2><p>Each one has a stable code, the place, the reason and, where possible, the fix. <code>tsootr explain E0302</code> tells you more, offline.</p></div></section>
<section class="cap sec g"><div><h2>You choose what the code talks to</h2><p>A function that touches the outside says so: <code>with Weather</code>, <code>with Clock</code>, <code>with Net</code>. Whoever calls it provides the implementation with <code>using</code>: in <code>main</code>, in a test, or anywhere in between. The compiler checks that nothing was forgotten.</p><p><a href="book/12-capabilities.html">Read about capabilities</a></p></div><div class="ink">{pre(CAPS,"A function with a capability")}</div><div class="ink" style="grid-column:1/-1">{pre(CAPTEST,"An implementation, used in main and in a test")}</div></section>
<section class="ts sec g">{handheld(R,'#c9301f',Y,K,Y)}<div><h2>It already plays a whole game</h2><p>Tsidy, an emulator of the first Game Boy, is the largest Tsootr program so far. It has picture, sound and saved games, and plays a whole game to its ending.</p><p><a href="{G}tsidy">See Tsidy’s code</a></p></div></section>
<section class="st"><div style="background:{N}"><h2>Works today</h2><ul><li>Checking, running, testing and formatting programs</li><li>Building them for Linux on x86-64</li></ul></div><div style="background:{Y}"><h2>Still to come</h2><ul><li>A large part of the standard library</li><li>Optimised release builds</li><li>A stable language: it can still change</li></ul></div></section>
{strip}
<section class="end sec g"><div><h2>Write your first program</h2><p>There is no installer yet, so you build the compiler yourself. You need Git and Rust.</p><a class="btn p" href="book/01-getting-started.html">Read chapter 1</a></div><div class="cmd ink"><pre tabindex="0" role="region" aria-label="Build commands"><code id="cmd">{BUILD}</code></pre><button data-copy="cmd">Copy commands</button></div></section>
</main>'''
