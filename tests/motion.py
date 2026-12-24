"""End-to-end motion and decoded Sound cues, in an isolated library."""
import sys
import tempfile
import threading
from pathlib import Path
from playwright.sync_api import sync_playwright
BASE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE))
import studio


def run(page,url):
    errors=[]
    page.set_default_timeout(6500)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("response", lambda r: errors.append(str(r.status)+' '+r.url) if r.status>=400 else None)
    page.add_init_script("""{
      window.played=[];
      const start=AudioBufferSourceNode.prototype.start;
      AudioBufferSourceNode.prototype.start=function(t,...args){
        played.push({ms:Math.round(this.buffer.duration*1000),delay:(t-this.context.currentTime)*1000,state:this.context.state});
        return start.call(this,t,...args);
      };
    }""")
    def act(s):
        page.locator(f'[data-act="{s}"]').first.click()
    def clear():
        page.evaluate("played.length=0")
    def cues(expected):
        page.wait_for_timeout(90)
        played=page.evaluate("played")
        assert [e["ms"] for e in played]==expected,(played,expected)
        assert all(e["state"]=="running" for e in played), played
        clear()
        return played
    def load(key):
        page.evaluate("id=>openGame(id)",key)
        clear()
    def repeat(i):
        return page.evaluate("""n=>{
            go(n);
            return board.getAnimations({subtree:true}).filter(a=>a.id==='chess-slide').map(a=>a.effect.target.closest('.sq').dataset.sq)
        }""",i)
    def cell(s):
        return page.locator('[data-sq="'+s+'"]')
    try:
        page.goto(url)
        page.wait_for_selector('.move.on')
        act('prev')
        page.wait_for_function('played.length>0')
        cues([261])
        assert repeat(19)==['b5']
        assert cell("b5").locator(".fx-brilliant").count()==1
        events=cues([321,690])
        assert 100<events[0]["delay"]<190 and events[1]["delay"]>events[0]["delay"]
        page.wait_for_timeout(145)
        page.screenshot(path=str(BASE/'build'/'motion-brilliant.png'))
        act('tab:stats')
        act('tab:moves')
        act('flip')
        cues([])
        assert sorted(repeat(23))==['c1','d1']
        cues([261,261])
        assert sorted(repeat(22))==['a1','e1']
        cues([261])
        load('ep')
        assert repeat(5)==['d6']
        assert cell("d5").locator('.fxGhost').count()==1
        cues([321])
        page.wait_for_timeout(200)
        assert cell("d5").locator('img').count()==0
        assert repeat(4)==['e5']
        assert cell('d5').locator('.piece').get_attribute('alt')=='p'
        cues([261])
        load('castle960')
        assert repeat(1)==['g1']
        assert cell('g1').locator('.piece').get_attribute('alt')=='K'
        assert cell('f1').locator('.piece').get_attribute('alt')=='R'
        cues([261,261])
        load('tricky')
        assert page.locator('.sq .fx-tricky').count()==1
        act('prev')
        clear()
        act('next')
        cues([261,158])
        load('demo')
        cell('e2').drag_to(cell('e4'))
        assert page.evaluate("board.getAnimations({subtree:true}).every(a=>a.id!=='chess-slide')")
        events=cues([261])
        assert events[0]['delay']<25
        act('mute')
        act('next')
        cues([])
        page.reload()
        page.wait_for_selector('#mute[aria-pressed="false"]')
        act('next')
        cues([])
        act('mute')
        cues([261])
        act('settings')
        page.screenshot(path=str(BASE/'build'/'motion-settings.png'))
        act("sample:blunder")
        cues([261,377])
        act("sample:capture")
        cues([321])
        page.select_option('#motion','0')
        page.select_option('#pace','650')
        page.uncheck('#markSound')
        page.locator('#volume').fill("32")
        act('apply')
        page.wait_for_selector('#modal',state='hidden')
        assert repeat(18)==[]
        cues([261])
        assert repeat(19)==[]
        cues([321])
        page.keyboard.press('Space')
        page.wait_for_timeout(740)
        page.keyboard.press('Space')
        assert page.evaluate('pos')==21
        page.wait_for_timeout(780)
        assert page.evaluate("pos===21&&!autoTimer")
        page.reload()
        page.wait_for_selector(".move.on")
        assert page.evaluate("opts.motion===0 && opts.volume===32 && !opts.markSound && opts.pace===650")
        assert not errors,errors
        print("Passed board motion, Sound timings, castling, promotion controls, mute, playback and settings")
    except Exception:
        print(errors)
        page.screenshot(path=str(BASE/'build'/'motion-error.png'))
        raise


if __name__=="__main__":
    with tempfile.TemporaryDirectory(dir=BASE/'build') as d,sync_playwright() as p:
        studio.DATA=Path(d)
        studio.init()
        for key,pgn in [
          ('ep',"1. e4 a6 2. e5 d5 3. exd6 *"),
          ('castle960','[Variant "Chess960"]\n[FEN "4k3/8/8/8/8/8/8/RK3R2 w FA - 0 1"]\n\n1. O-O *')]:
            g=studio.coach.parse_games(pgn)[0]
            g["id"]=key
            with studio.db() as c:
                studio.save(c,g)
        server=studio.ThreadingHTTPServer(("127.0.0.1",0),studio.Handler)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        browser=p.chromium.launch(channel="msedge",headless=True)
        try:
            run(browser.new_page(viewport={"width":1340,"height":880}),f"http://127.0.0.1:{server.server_port}/")
        finally:
            browser.close()
            server.shutdown()
            server.server_close()
            studio.live.cancel()
            studio.live.close()
            studio.radar.cancel()
            studio.radar.close()
