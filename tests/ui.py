"""Offline browser test. Use a disposable data directory, never the player's library."""
import os, sys, tempfile, threading
import struct
from pathlib import Path
from playwright.sync_api import sync_playwright
BASE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE))
import studio

def exercise(page, url):
    errors=[]
    page.on("pageerror",lambda e: errors.append(str(e)))
    page.on("console",lambda msg: print('console',msg.text) if msg.type=='error' else None)
    page.set_default_timeout(5000)
    page.goto(url)
    def act(s):
        page.locator(f'[data-act="{s}"]:visible').first.click()
    def sq(s):
        return page.locator(f'[data-sq="{s}"]')
    def snap(name):
        page.screenshot(path=str(BASE/'build'/f'{name}.png'),full_page=True)
    def check_arrow(move, player):
        arrow=page.locator("#board svg.arrow")
        arrow.first.wait_for()
        assert arrow.count()==1 and arrow.get_attribute('data-uci')==move
        assert page.locator('#'+player+'Player .bestMove').count()==1
        assert page.evaluate("""()=>{
          const arrow=board.querySelector('.arrow')
          const uci=arrow.dataset.uci
          const rot=arrow.querySelector('g').transform.baseVal.consolidate().matrix
          const [x,y]=center(uci.slice(0,2)), [a,b]=center(uci.slice(2,4))
          const distance=Math.hypot(a-x,b-y)
          return cur().legal.includes(uci) && rot.e===x && rot.f===y &&
            Math.abs(rot.a*distance+x-a)<.01 && Math.abs(rot.b*distance+y-b)<.01
        }""")
    def check_multi(expected, gaps):
        page.wait_for_selector('#board svg.arrow')
        data=page.locator('#board svg.arrow').evaluate_all("""arrows=>arrows.map(a=>{
          const fill=getComputedStyle(a.querySelector('g')).fill
          const [r,g,b]=fill.match(/[0-9.]+/g).map(Number)
          return [a.dataset.uci,Number(a.dataset.gap),r*.2126+g*.7152+b*.0722]
        })""")
        assert [s[0] for s in data]==expected,data
        assert [s[1] for s in data]==gaps,data
        for a,b in zip(data,data[1:]):
            assert (a[2]<b[2] if a[1]<b[1] else a[2]==b[2]),data
    try:
        page.wait_for_selector('.move.on')
        assert page.title()=='ChessLab · 国际象棋分析'
        assert page.locator('.brand').inner_text()=='ChessLab'
        assert page.evaluate("""()=>{
          const us=['a7a8q','a7a8n','b6c7','b6d8']
          function pick(turn, scores){
            const f={legal:us,fen:'test '+turn}
            const lines=scores.map(([i,cp,mate])=>({uci:[us[i]],cp,mate,first:us[i]}))
            return candidates(f,{lines},50).filter(c=>c.shown)
          }
          const black=pick('b',[[0,34],[2,-16],[3,-33]])
          const tied=pick('w',[[0,0],[1,0],[2,0]])
          const win=pick('w',[[0,9997,3],[2,9999,1],[3,800]])
          const avoid=pick('b',[[0,9999,1],[2,400],[3,9996,4]])
          const defend=pick('w',[[0,-9999,-1],[2,-9995,-5],[3,-9994,-6]])
          const exact=pick('w',[[0,50],[2,0],[3,-1]])
          return black.length===2&&black[0].u===us[3]&&black[1].gap===17&&
            tied.length===2&&tied[0].shade===tied[1].shade&&
            win.length===1&&win[0].u===us[2]&&avoid.length===1&&avoid[0].u===us[2]&&
            defend.length===2&&defend[0].u===us[3]&&defend[1].gap===1&&
            exact.length===2&&exact[1].gap===50
        }""")
        assert page.locator('.sq .badge').inner_text()=='!!'
        check_arrow('e7b4','top')
        act('first')
        check_multi(['e2e4','d2d4','g1f3'],[0,5,6])
        act('next')
        check_multi(['e7e5','c7c6','c7c5'],[0,11,12])
        assert page.locator('.arrow[data-uci="c7c5"] path').get_attribute('transform')!='translate(0 0)'
        act('flip')
        check_multi(['e7e5','c7c6','c7c5'],[0,11,12])
        act('flip')
        act('tab:engine')
        assert 'c6' in page.locator('.pv').nth(1).inner_text()
        assert '差 0.11 兵' in page.locator('.pv').nth(1).inner_text()
        page.wait_for_timeout(300)
        snap('arrows-engine')
        act('alternative:1')
        page.wait_for_selector('[data-act="back"]')
        assert page.evaluate("cur().uci")=='c7c6'
        page.wait_for_selector('#board .arrow')
        act('back')
        act('go:10')
        check_multi(['f3b3','f1c4'],[0,35])
        act('go:3')
        check_multi(['b8c6','g8f6','d7d6'],[0,10,46])
        page.wait_for_timeout(300)
        snap('arrows-review')
        act('settings')
        page.select_option('#arrowGap','25')
        act('apply')
        page.wait_for_selector('#modal',state='hidden')
        check_multi(['b8c6','g8f6'],[0,10])
        act('go:10')
        check_arrow('f3b3','bot')
        act('go:19')
        act('prev')
        check_arrow('c3b5','bot')
        act('flip')
        check_arrow('c3b5','top')
        act('next')
        check_arrow('e7b4','bot')
        act('flip')
        act('tab:stats')
        check_arrow('e7b4','top')
        act('tab:moves')
        act('currentBest')
        page.wait_for_selector('[data-act="back"]')
        assert page.evaluate("cur().uci")=='e7b4'
        act('back')
        check_arrow('e7b4','top')
        page.wait_for_timeout(400)
        snap("review")
        page.set_viewport_size({"width":1280,"height":720})
        snap("compact")
        act("retry")
        assert not page.locator('.arrow,.bestMove').count()
        act("hint")
        assert page.locator('.arrow').get_attribute('data-uci')=='c3b5'
        sq('c3').drag_to(sq('b5'))
        page.wait_for_selector('.move.on')
        act("best")
        page.wait_for_selector('[data-act="back"]')
        act("back")
        act("tab:stats")
        act("find:mistake")
        act('first')
        act('flip')
        act('flip')
        act("nav:book")
        page.wait_for_selector('#search')
        snap("study")
        page.fill('#search','B90')
        assert page.locator('.lesson').count()>=1
        act('lesson:1')
        page.wait_for_selector('#board .arrow')
        assert page.locator('#board .arrow').count() in [1,2,3]
        act('train:b')
        page.wait_for_timeout(600)
        assert not page.locator('.arrow,.bestMove').count()
        act('hint')
        sq('c7').click()
        sq('c5').click()
        page.wait_for_timeout(700)
        assert page.locator('.step').inner_text().startswith("3 /")
        act('endtrain')
        act('nav:review')
        act('import')
        page.fill('#text','[White "Test"]\n[Black "Tester"]\n\n1. f3 e5 2. g4 Qh4# 0-1')
        act('importReview')
        page.get_by_text("Tester",exact=True).wait_for()
        act('go:3')
        page.wait_for_selector('[data-act="key"]',timeout=18000)
        assert page.evaluate("!awaitingReport && evaluation()===report().evals[3]")
        assert page.locator('.sq .badge').inner_text()=='??'
        check_arrow('d8h4','top')
        snap("blunder")
        act('go:4')
        assert page.locator('.sq.check').count()==1
        assert not page.locator('.arrow,.bestMove').count()
        act('tab:engine')
        act('first')
        act('pv:0')
        page.wait_for_selector('[data-act="back"]')
        act('back')
        act('import')
        page.fill('#text','8/P7/7k/8/8/8/8/4K3 w - - 0 1')
        act('importOnly')
        page.wait_for_selector('[data-sq="a7"] img[alt="P"]')
        sq('a7').click()
        sq('a8').click()
        act('play:a7a8q')
        page.wait_for_selector('[data-act="save"]')
        assert sq('a8').locator("img.piece").get_attribute("alt")=='Q'
        page.wait_for_selector('.fxGhost',state='detached')
        assert sq('a8').locator('img').count()==1
        act('nav:library')
        page.wait_for_selector('[data-act="open:tricky"]')
        snap("library")
        act('open:tricky')
        page.wait_for_selector('.info .mark')
        assert page.locator('.sq .badge').inner_text()=='!?'
        snap("tricky")
        act('evidence')
        page.wait_for_selector('.probBar')
        assert 'Maia-2' in page.locator('#modal').inner_text()
        snap('maia-tricky')
        act('close')
        act('tab:engine')
        act('human')
        page.wait_for_selector('.humanRow')
        assert page.locator('.humanRow').count()==6 and 'Bxf6' in page.locator('#modal').inner_text()
        snap('maia-human')
        page.locator('.humanRow').first.click()
        page.wait_for_selector('.trial')
        assert page.evaluate('branch&&pos===2')
        act('back')
        act('nav:library')
        act('open:demo')
        act('go:19')
        act('evidence')
        page.wait_for_selector('.auditPv')
        assert 'cxb5' in page.locator('.auditPv').inner_text()
        snap('maia-sacrifice')
        act('acceptLine')
        page.wait_for_selector('.trial')
        assert page.evaluate("branch&&pos===20&&cur().uci==='c6b5'")
        act('back')
        page.set_viewport_size({"width":390,"height":844})
        snap("mobile")
        check_arrow('e7b4','top')
        act("settings")
        page.uncheck("#bestArrow")
        act("apply")
        page.wait_for_selector("#modal",state='hidden')
        assert not page.locator('.arrow,.bestMove').count()
        page.reload()
        page.wait_for_selector('.move.on')
        assert page.evaluate('opts.arrowGap')==25
        assert not page.locator('.arrow,.bestMove').count()
        act("settings")
        page.check("#bestArrow")
        act("apply")
        page.wait_for_selector("#modal",state='hidden')
        check_arrow('e7b4','top')
        act('import')
        page.fill('#text','1. d4 d5 *')
        act('importOnly')
        page.wait_for_selector('#modal',state='hidden')
        page.wait_for_function("()=>g.moves[0]==='d2d4' && !livePending && board.querySelector('.arrow')")
        assert page.evaluate("!g.report && !pos && tab==='moves' && cur().legal.includes(board.querySelector('.arrow').dataset.uci)")
        assert not errors, errors
        print("UI PASS")
    except Exception:
        print(errors)
        snap("error")
        raise

if __name__=="__main__":
    with tempfile.TemporaryDirectory(dir=BASE/'build') as d, sync_playwright() as p:
        studio.DATA=Path(d)
        studio.init()
        server=studio.ThreadingHTTPServer(("127.0.0.1",0),studio.Handler)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        browser=p.chromium.launch(channel="msedge",headless=True)
        try:
            # Package the original vector logo as the executable's multi-resolution icon.
            logo=browser.new_page()
            logo.goto(f"http://127.0.0.1:{server.server_port}/logo.svg")
            sizes=[16,24,32,48,64,128,256]
            pixels,entries=b'',b''
            for size in sizes:
                logo.set_viewport_size(dict(width=size,height=size))
                png=logo.screenshot(omit_background=True)
                entries+=struct.pack('<BBBBHHII',size%256,size%256,0,0,1,32,len(png),6+16*len(sizes)+len(pixels))
                pixels+=png
            (BASE/'web'/'logo.ico').write_bytes(struct.pack('<HHH',0,1,len(sizes))+entries+pixels)
            logo.close()
            exercise(browser.new_page(viewport={"width":1440,"height":920}),f"http://127.0.0.1:{server.server_port}/")
        finally:
            browser.close()
            server.shutdown()
            server.server_close()
            studio.live.cancel()
            studio.live.close()
            studio.radar.cancel()
            studio.radar.close()
