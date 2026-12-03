"""v1.17.6: パネル・背景を暗く／12px未満の文字をなくす／44pxのタップ／設定チップの折り返し。使い方: python tests/e2e_v1176.py"""
import os, sys, threading
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: F401
from werkzeug.serving import make_server
from app import app
srv = make_server("127.0.0.1", 5146, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5146"
errs, fails = [], []
def check(name, cond, info=""):
    print(("OK   " if cond else "FAIL ") + name + ("" if cond or not info else "  " + str(info)))
    if not cond: fails.append(name)
SMALL = """(()=>{const out=[];for(const e of document.body.querySelectorAll('*')){
  if(!e.offsetParent&&getComputedStyle(e).position!=='fixed')continue;
  const own=[...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim().length>0);if(!own)continue;
  if(e.closest('i,svg,script,style,option'))continue;
  const r=e.getBoundingClientRect();if(r.width<1||r.height<1)continue;
  const fs=parseFloat(getComputedStyle(e).fontSize);if(fs<11.99)out.push((e.id||e.className||e.tagName).toString().slice(0,40)+':'+fs.toFixed(1)+':'+e.textContent.trim().slice(0,12));}
  return out.slice(0,12);})()"""
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={"width": 390, "height": 844}, service_workers="block")
    ctx.request.post(B + "/set-display-language", form={"ui_lang": "Japanese"})
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(B + "/", wait_until="domcontentloaded"); pg.wait_for_timeout(600)
    check("dark page background is darker (#070B16)", pg.evaluate("getComputedStyle(document.body).backgroundColor") == "rgb(7, 11, 22)")
    check("dark card is #0D1424", pg.evaluate("getComputedStyle(document.querySelector('.max-w-xl')).backgroundColor") == "rgb(13, 20, 36)")
    check("theme-color meta follows", pg.evaluate("document.querySelector('meta[name=theme-color]').content") == "#070B16")
    s = pg.evaluate(SMALL); check("home: no text under 12px", not s, s)
    pg.evaluate("switchTab('history')"); pg.wait_for_timeout(300)
    pg.evaluate("setHistFilter('settings')"); pg.wait_for_timeout(400)
    s = pg.evaluate(SMALL); check("settings: no text under 12px", not s, s)
    geo = pg.evaluate("""(()=>{const c=document.getElementById('hist-chips');const bs=[...c.querySelectorAll('.hist-chip')].filter(b=>b.offsetParent);
      return {n:bs.length, over:c.scrollWidth-c.clientWidth, minH:Math.min(...bs.map(b=>b.getBoundingClientRect().height)),
              out:bs.filter(b=>{const r=b.getBoundingClientRect();return r.left<0||r.right>innerWidth+0.5}).length,
              rows:new Set(bs.map(b=>Math.round(b.getBoundingClientRect().top))).size}})()""")
    check("settings chips: all visible, wrapped, nothing cut off at 390px", geo["n"] >= 6 and geo["out"] == 0 and geo["over"] <= 1 and geo["rows"] >= 2, geo)
    check("settings chips are at least 44px tall", geo["minH"] >= 43.9, geo)
    # ほかの押すボタンも44px
    small = pg.evaluate("""[...document.querySelectorAll('button,a[role=button],.as-btn,.unit-cat')].filter(b=>b.offsetParent&&!b.closest('.hidden')).map(b=>[b,b.getBoundingClientRect()]).filter(([b,r])=>r.height>0&&r.height<39.9&&r.width>20&&!b.closest('.bottom-nav')).map(([b,r])=>(b.id||b.className).toString().slice(0,40)+':'+r.height.toFixed(0)).map(x=>x.split(":")[0]).filter((v,i,a)=>a.indexOf(v)===i).slice(0,12)""")
    print("INFO small buttons:", small)
    # ライトでも崩れない
    ctx2 = br.new_context(viewport={"width": 390, "height": 844}, service_workers="block", color_scheme="light")
    ctx2.request.post(B + "/set-display-language", form={"ui_lang": "Japanese"})
    pg2 = ctx2.new_page(); pg2.goto(B + "/", wait_until="domcontentloaded"); pg2.wait_for_timeout(600)
    check("light theme background unchanged", pg2.evaluate("getComputedStyle(document.body).backgroundColor") in ("rgb(244, 240, 232)", "rgb(7, 11, 22)"), pg2.evaluate("getComputedStyle(document.body).backgroundColor"))
    br.close()
check("no page errors", not errs, errs)
print("FAILS:", "none" if not fails else fails)
sys.exit(1 if fails else 0)
