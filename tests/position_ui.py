"""Real engine and browser integration. Uses a temporary database and public opening positions."""
import re
import sys
import tempfile
import threading
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE))
import studio

def exercise(page,url):
    errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.on("console",lambda m:print(m.type,m.text[:200]) if m.type in ("error","warning") else None)
    page.set_default_timeout(12000)
    def click(s):
        page.locator(f'[data-act="{s}"]').first.click()
    def analyze():
        click("planToggle")
        page.wait_for_function("()=>positionView && !positionView.pending")
        assert not page.evaluate("positionView.error||positionView.warning||positionView.analysis.record.error"),page.locator("#panel").inner_text()
        assert page.evaluate("positionView.analysis.fen===cur().fen && positionView.turn===color(cur())")
        descriptions=page.evaluate("""() => {
          const p=positionView
          return [...Object.values(p.lists).flat(),...p.facts].flatMap(c=>
            [c.title,c.why,c.risk,c.engine?.note,...(c.steps||[]).map(s=>s.text)]).filter(Boolean)
        }""")
        untranslated=[s for s in descriptions if re.search(r"[A-Za-z]{4,}(?![a-zA-Z0-9])|undefined|NaN|null",s)]
        assert not untranslated,untranslated
    def snap(n):
        page.screenshot(path=str(BASE/'build'/f'position-{n}.png'))
    page.goto(url)
    page.wait_for_selector('.move.on')
    facts=page.evaluate("""() => {
      const a=ChessPlans.read('4k3/4n3/8/8/8/8/4R3/4K3 b - - 0 20',[]).sides
      const b=ChessPlans.read('3qk3/8/5n2/6B1/8/8/8/3QK3 b - - 0 20',[]).sides
      return [a.w.likes,a.b.dislikes,b.b.dislikes].map(items=>items.map(p=>p.title+p.text).join(' '))
    }""")
    assert '多一车，少一个轻子' in facts[0] and '多一个轻子，少一车' in facts[1],facts
    assert '不能离开牵制线' in facts[1] and 'g5 的象' in facts[2] and 'd8 的后' in facts[2],facts
    click("import")
    page.fill('#text','1.e4 c5 2.Nf3 Nc6 3.d4 cxd4 4.Nxd4 Nf6 5.Nc3 e5 6.Ndb5 d6 *')
    click("importOnly")
    page.wait_for_function('()=>g.moves.length===12')
    click("last")
    analyze()
    assert '白方行棋' in page.locator('.plMeta').inner_text()
    card=page.locator('.plCard').inner_text()
    assert '争夺 d5 格' in card and 'f6 的马' in card and 'd6 的落后兵' in card,card
    assert page.evaluate("positionView.checks.has('c1g5')&&positionView.checks.has('c3d5')")
    print(page.locator('.plCard').inner_text(),flush=True)
    page.wait_for_selector('#toast',state='hidden')
    snap('overview')
    click('planStep:0')
    assert page.locator('svg.strategicArrow').count()==1
    before=page.locator('svg.strategicArrow').inner_html()
    click('flip')
    assert page.locator('svg.strategicArrow').inner_html()!=before
    assert '白方行棋' in page.locator('.plMeta').inner_text()
    click('flip')
    click('planTab:facts')
    page.get_by_text("开放式西西里兵形",exact=True).first.wait_for()
    click('planFact:1')
    snap('facts')
    click('planTab:opponent')
    assert page.locator('.plBody').get_by_text('对手计划',exact=True).count()
    assert page.locator('.plLine').count()==0
    click('planTab:routes')
    snap('routes')
    assert 'c3 → d5' in page.locator('.plCard').inner_text()
    click('planItem:1')
    assert 'f1 → c4 → d5' in page.locator('.plCard').inner_text()
    assert page.locator('svg.strategicArrow [stroke-dasharray]').count()==1
    assert page.evaluate("positionView.checks.has('f1c4')")
    click('planShow')
    assert page.locator('svg.strategicArrow').count()==0
    click('planShow')
    click('planTab:plans')
    for width in [1100,961,860,480,375,320]:
        page.set_viewport_size({'width':width,'height':820})
        if width==375:page.screenshot(path=str(BASE/'build'/'position-mobile.png'),full_page=True)
        overflow=page.evaluate("""()=>['#controls','.planTabs','.plFoot'].map(s=>{let a=$(s);return a.scrollWidth-a.clientWidth})""")
        assert max(overflow)<=1,(width,overflow)
    page.set_viewport_size({'width':1400,'height':900})
    click("planLine:0")
    page.wait_for_function("()=>!positionView && branch && pos===13 && !livePending")
    assert page.evaluate("cur().uci")== "c1g5"
    analyze()
    assert '黑方行棋' in page.locator('.plMeta').inner_text()
    snap('black')
    page.keyboard.press("Escape")
    assert page.locator('.trial').count() and page.evaluate("!!branch")
    click('back')
    assert page.evaluate("!branch&&pos===12&&g.report===null")
    analyze()
    click("prev")
    click('planToggle')
    click('prev')
    page.wait_for_timeout(850)
    assert page.evaluate("!positionView && pos===10")
    click("studyHere")
    page.wait_for_selector('.explorerTabs')
    analyze()
    click('planToggle')
    page.wait_for_selector('.explorerTabs')
    click('train:w')
    assert page.locator('.planButton').is_disabled()
    click("nav:review")
    click("import")
    page.fill('#text','1.f3 e5 2.g4 Qh4# 0-1')
    click("importOnly")
    page.wait_for_function('()=>g.moves.length===4')
    page.evaluate('go(3)')
    analyze()
    assert '黑方有强制将杀' in page.locator('.plCard').inner_text()
    assert page.evaluate("positionView.lists.plans.length===1 && positionView.checks.has('d8h4') && !positionView.lists.opponent")
    click("last")
    assert page.locator('.planButton').is_disabled()
    assert page.evaluate("!positionView")
    assert not errors, errors
    print("PASS: plans, routes, active color, flip, variations, cancellation, 6 widths, study and mate")

if __name__=="__main__":
    with tempfile.TemporaryDirectory(dir=BASE/'build') as temp, sync_playwright() as p:
        studio.DATA=Path(temp)
        studio.init()
        server=studio.ThreadingHTTPServer(('127.0.0.1',0),studio.Handler)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        browser=p.chromium.launch(channel="msedge",headless=True)
        page=browser.new_page(viewport={'width':1400,'height':900})
        try:
            exercise(page,f"http://127.0.0.1:{server.server_port}/")
        except Exception:
            page.screenshot(path=str(BASE/'build'/'position-error.png'))
            raise
        finally:
            browser.close()
            server.shutdown()
            server.server_close()
            for worker in (studio.live,studio.plans,studio.radar):
                worker.cancel()
                worker.close()
