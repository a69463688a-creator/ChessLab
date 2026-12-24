"""Trial moves and private sound overrides in a fresh local library."""
import base64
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
    page.set_default_timeout(8500)
    page.add_init_script("""{
      window.played=[];
      const start=AudioBufferSourceNode.prototype.start;
      AudioBufferSourceNode.prototype.start=function(...args){
        played.push([Math.round(this.buffer.duration*1000),this.playbackRate.value]);
        return start.call(this,...args);
      };
    }""")
    def act(s):
        page.locator(f'[data-act="{s}"]').first.click()
    def sq(s):
        return page.locator(f'[data-sq="{s}"]')
    def wait(uci):
        page.wait_for_function("""u=>cur().uci===u && !livePending && !!markAt(pos)""",arg=uci)
        assert page.locator('.trial .badge').count()==1
        assert page.locator('.sq .badge').count()==1
    def move(uci):
        sq(uci[:2]).click()
        sq(uci[2:]).click()
        wait(uci)
    def snap(n):
        page.screenshot(path=str(BASE/'build'/f'{n}.png'))
    def meter():
        return page.locator("#meter").evaluate("""m=>[
            m.firstElementChild.style.height, m.lastElementChild.textContent, m.lastElementChild.className
        ]""")
    def delayed_move(uci):
        previous=meter()
        assert previous[1] and previous[0]!="50%"
        held=[]
        page.route("**/api/live",lambda route:held.append(route),times=1)
        sq(uci[:2]).click()
        sq(uci[2:]).click()
        page.wait_for_function("u=>cur().uci===u && livePending",arg=uci)
        page.wait_for_timeout(350)  # Longer than the full height transition.
        assert meter()==previous
        assert page.locator("#board .arrow, .trial .badge, .pv").count()==0
        act('flip')
        assert meter()==previous
        act('flip')
        held[0].continue_()
        wait(uci)
        assert page.evaluate("()=>$('#meter').title==='白方视角 '+score(evaluation())")
    page.goto(url)
    page.wait_for_selector('.move.on')
    original_meter=meter()
    delayed_move("a7a6")
    changed=meter()
    assert changed!=original_meter
    act("prev")
    assert meter()==original_meter
    act("next")
    assert meter()==changed
    act("back")
    assert meter()==original_meter
    act('best')
    page.wait_for_selector('.trial .badge')
    wait("c3b5")
    assert sq("b5").locator('.badge').inner_text()=='!!'
    assert page.evaluate('played.some(e=>e[0]===690)')
    assert page.locator('.trail .sel .badge').inner_text()=='!!'
    snap("trial-brilliant")
    act("back")
    assert page.locator('.move.on').count()==1
    act('settings')
    page.fill('#accounts','MyName, AnotherPlayer')
    page.locator('.customSounds summary').click()
    clip=BASE/'web/sounds/tricky.wav'
    page.set_input_files('#audio-move',clip)
    page.wait_for_selector('[data-act="restore:move"]')
    record=studio.api("sounds",{})["move"]
    assert base64.b64decode(record["audio"])==clip.read_bytes()
    snap("trial-sounds")
    act('apply')
    page.wait_for_selector('#modal',state='hidden')
    page.reload()
    page.wait_for_selector('.move.on')
    act('first')
    page.evaluate("played.length=0")
    act('next')
    page.wait_for_function('played.length>0')
    assert page.evaluate("played")==[[158,1]]
    act('settings')
    page.locator('.customSounds summary').click()
    act("restore:move")
    page.wait_for_selector('[data-act="restore:move"]',state='detached')
    assert not studio.api("sounds",{})
    act('close')
    act('import')
    page.fill('#text','[White "Test"]\n[Black "MYNAME"]\n\n1. e4 c5 *')
    act('importOnly')
    page.get_by_text('MYNAME',exact=True).wait_for()
    assert page.locator('#botPlayer b').first.inner_text()=='MYNAME'
    original=page.evaluate("g.id")
    move('f2f3')
    move('e7e5')
    page.evaluate("played.length=0")
    move('g2g4')
    assert sq('g4').locator('.badge').inner_text()=='??'
    assert page.evaluate('played.some(e=>e[0]===377)')
    assert page.locator('.trial .mark').inner_text()=='严重失误'
    assert page.locator('#botPlayer b').first.inner_text()=='MYNAME'
    snap("trial-blunder")
    assert meter()[1]=="M1"
    delayed_move("d8h4")
    assert meter()[1]=="#"
    assert page.locator('.trial .mark').inner_text()=='最佳'
    assert page.locator('.trail .badge').count()==4
    act("prev")
    wait('g2g4')
    act("tryBest")
    page.wait_for_function("()=>cur().uci!=='g2g4' && pos===3 && !livePending && !!markAt(pos)")
    assert page.locator('.trial .mark').inner_text()!='严重失误'
    assert page.locator('.trail .badge').count()==3
    # Jump two plies before the intermediate evaluation is available.
    act("prev")
    baseline=meter()
    page.evaluate("""async()=>{await play('g2g4');await play('d8h4')}""")
    assert meter()==baseline
    wait('d8h4')
    assert meter()[1]=="#"
    # Switch lines before the previous result arrives, including the same ply.
    page.evaluate("""async()=>{
      go(2);await play('g2g4');await new Promise(r=>setTimeout(r,65))
      go(2);await play('d2d3')
    }""")
    wait("d2d3")
    page.wait_for_timeout(500)
    assert page.locator('.trial h3').inner_text().endswith('d3')
    assert not sq("g4").locator('.badge').count()
    act('save')
    page.wait_for_function('id=>g.id!==id',arg=original)
    assert page.evaluate('flipped') is True
    assert studio.get_game(original)["moves"]==["e2e4","c7c5"]
    assert studio.get_game(original)["report"] is None
    act("nav:book")
    page.wait_for_selector("#search")
    move("e2e4")
    assert page.locator('.trial .mark').inner_text()=='定式'
    assert not errors, errors
    print("PASS: held meter / live !! / ?? / mate / variation switching / opening / orientation / sound import and restore")


if __name__=="__main__":
    with tempfile.TemporaryDirectory(dir=BASE/'build') as d,sync_playwright() as p:
        studio.DATA=Path(d)
        studio.init()
        server=studio.ThreadingHTTPServer(("127.0.0.1",0),studio.Handler)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        browser=p.chromium.launch(channel="msedge",headless=True)
        page=browser.new_page(viewport={"width":1340,"height":880})
        try:
            exercise(page,f"http://127.0.0.1:{server.server_port}/")
        except Exception:
            page.screenshot(path=str(BASE/'build'/'trial-error.png'))
            raise
        finally:
            browser.close()
            server.shutdown()
            server.server_close()
            studio.live.cancel()
            studio.live.close()
            studio.radar.cancel()
            studio.radar.close()
