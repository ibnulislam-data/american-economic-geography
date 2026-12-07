# Offline accessibility audit (Playwright + stubbed CDNs): heading order, names, contrast (light and dark), skip link, keyboard focus. Run: AEG_D3_PATH=.../d3.min.js python tests/browser/a11y_audit.py
import functools, http.server, threading, glob, os, json, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[2]/"docs"
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*a): pass
srv=http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(Q,directory=str(ROOT))); port=srv.server_address[1]; threading.Thread(target=srv.serve_forever,daemon=True).start()
d3=Path(os.environ["AEG_D3_PATH"]).read_text() if os.environ.get("AEG_D3_PATH") else None   # unset: use the real CDNs (runner)
pages=[os.path.relpath(p,ROOT) for p in sorted(glob.glob(str(ROOT/"*.html"))+glob.glob(str(ROOT/"chapters/*.html")))]
JS=r"""()=>{
const out={};
const lum=c=>{const [r,g,b]=c.map(v=>{v/=255;return v<=.03928?v/12.92:Math.pow((v+.055)/1.055,2.4)});return .2126*r+.7152*g+.0722*b};
const parse=s=>{const m=s.match(/rgba?\(([^)]+)\)/);if(!m)return null;const p=m[1].split(',').map(Number);return [p[0],p[1],p[2],p.length>3?p[3]:1]};
const bgOf=e=>{let stack=[];for(;e;e=e.parentElement){const c=parse(getComputedStyle(e).backgroundColor);if(c&&c[3]>0){stack.push(c);if(c[3]>=1)break}}let base=[255,255,255];stack.reverse().forEach(c=>{base=base.map((b,i)=>c[i]*c[3]+b*(1-c[3]))});return base};
const low=[];
const seen=new Set();
document.querySelectorAll('body *').forEach(e=>{
 if(!e.childNodes||![...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim().length>1))return;
 const cs=getComputedStyle(e);if(cs.visibility==='hidden'||cs.display==='none')return;
 if(e.closest('svg')){}
 const fg=parse(cs.color);if(!fg)return;const bg=bgOf(e);
 const f=fg.slice(0,3).map((v,i)=>v*fg[3]+bg[i]*(1-fg[3]));
 const L1=lum(f),L2=lum(bg);const cr=(Math.max(L1,L2)+.05)/(Math.min(L1,L2)+.05);
 const size=parseFloat(cs.fontSize),bold=parseInt(cs.fontWeight)>=700;const large=size>=24||(size>=18.66&&bold);
 const need=large?3:4.5;
 if(cr<need){const k=e.tagName+'.'+e.className+'|'+cr.toFixed(2);if(!seen.has(k)){seen.add(k);low.push({el:e.tagName+'.'+(e.getAttribute('class')||''),cr:+cr.toFixed(2),need,txt:e.textContent.trim().slice(0,40),fg:cs.color})}}
});
out.lowContrast=low.slice(0,12);
const hs=[...document.querySelectorAll('h1,h2,h3,h4,h5,h6')].map(h=>+h.tagName[1]);let skips=0;for(let i=1;i<hs.length;i++)if(hs[i]-hs[i-1]>1)skips++;out.headingSkips=skips;out.h1=hs.filter(x=>x==1).length;
out.landmarks={header:!!document.querySelector('header'),nav:!!document.querySelector('nav'),main:!!document.querySelector('main'),footer:!!document.querySelector('footer'),skip:!!document.querySelector('a.skip,a[href="#main"]')};
out.svgNoName=[...document.querySelectorAll('svg')].filter(s=>!s.getAttribute('aria-label')&&!s.getAttribute('aria-labelledby')&&!s.querySelector('title')&&s.getAttribute('aria-hidden')!=='true'&&s.getAttribute('role')!=='presentation').length;
out.svgTotal=document.querySelectorAll('svg').length;
out.svgWithRole=[...document.querySelectorAll('svg')].filter(s=>s.getAttribute('role')).length;
out.noNameCtl=[...document.querySelectorAll('input,select,button,textarea,a[href]')].filter(e=>{const n=(e.getAttribute('aria-label')||e.innerText||e.value||'').trim();const lab=e.labels&&e.labels.length;const lb=e.getAttribute('aria-labelledby');return !n&&!lab&&!lb&&e.type!=='hidden'}).map(e=>e.tagName+'.'+e.className).slice(0,5);
out.tinyTargets=[...document.querySelectorAll('button,select,input:not([type=hidden]),a[href]')].filter(e=>{const r=e.getBoundingClientRect();return r.width>0&&(r.height<24||r.width<24)&&getComputedStyle(e).display!=='inline'}).map(e=>e.tagName+':'+(e.getAttribute('aria-label')||e.innerText||'').trim().slice(0,20)+':'+Math.round(e.getBoundingClientRect().width)+'x'+Math.round(e.getBoundingClientRect().height)).slice(0,8);
out.liveRegions=document.querySelectorAll('[aria-live],[role=status],[role=alert]').length;
out.mapSvgs=[...document.querySelectorAll('svg')].filter(s=>s.querySelectorAll('path').length>500).map(s=>({role:s.getAttribute('role'),label:s.getAttribute('aria-label'),tab:s.getAttribute('tabindex')}));
out.tabbable=document.querySelectorAll('a[href],button,select,input,[tabindex="0"]').length;
out.pathsTabbable=document.querySelectorAll('svg path[tabindex]').length;
out.noscript=!!document.querySelector('noscript');
return out}"""
res={}
with sync_playwright() as pw:
    b=pw.chromium.launch()
    for scheme in ("light","dark"):
        ctx=b.new_context(viewport={"width":1200,"height":900},color_scheme=scheme)
        def r(route):
            u=route.request.url
            if u.startswith("http://127"): route.continue_()
            elif "d3" in u: route.fulfill(body=d3,content_type="application/javascript")
            else: route.fulfill(body="window.topojson={feature:()=>({features:[]}),mesh:()=>null};",content_type="application/javascript")
        if d3: ctx.route("**/*",r)
        for p in pages:
            pg=ctx.new_page(); pg.goto(f"http://127.0.0.1:{port}/{p}"); pg.wait_for_timeout(1300)
            res[f"{scheme}:{p}"]=pg.evaluate(JS)
            if scheme=="light":
                # keyboard: tab through first 40 stops, check focus indicator exists
                bad=[];n=0
                for i in range(40):
                    pg.keyboard.press("Tab")
                    info=pg.evaluate("""()=>{const e=document.activeElement;if(!e||e===document.body)return null;const cs=getComputedStyle(e);const cs2=getComputedStyle(e,':focus-visible');return {t:e.tagName+':'+(e.getAttribute('aria-label')||e.innerText||'').trim().slice(0,18),ol:cs.outlineStyle+' '+cs.outlineWidth,bs:cs.boxShadow,vis:e.getBoundingClientRect().width>0}}""")
                    if not info: break
                    n+=1
                    if info['ol'].startswith('none') and info['bs']=='none': bad.append(info['t'])
                res[f"{scheme}:{p}"]['kbd']={'stops':n,'noFocusStyle':bad[:6]}
            pg.close()
    b.close()
fails=[]
for k,v in res.items():
    if v['h1']!=1: fails.append(k+': h1 count')
    if v['headingSkips']: fails.append(k+': heading level skipped')
    if v['svgNoName']: fails.append(k+': chart/map svg without an accessible name')
    if v['lowContrast']: fails.append(k+': low contrast '+json.dumps(v['lowContrast'][:2]))
    if v['noNameCtl']: fails.append(k+': control without a name')
    if not v['landmarks']['skip'] or not v['landmarks']['main']: fails.append(k+': missing skip link or main landmark')
    if v.get('kbd',{}).get('noFocusStyle'): fails.append(k+': focus not visible '+str(v['kbd']['noFocusStyle']))
print('accessibility audit:', 'passed' if not fails else 'FAILED'); [print(' -',f) for f in fails]; sys.exit(1 if fails else 0)
agg={}
for k,v in []:
    print(k.ljust(48),'h1',v['h1'],'skips',v['headingSkips'],'svg',v['svgTotal'],'noname',v['svgNoName'],'lowC',len(v['lowContrast']),'tiny',len(v['tinyTargets']),'kbdbad',len(v.get('kbd',{}).get('noFocusStyle',[])) if 'kbd' in v else '-','live',v['liveRegions'])
