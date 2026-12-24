"""Headless Edge, isolated chess library, real Stockfish. No account or network needed."""
import sys, tempfile, threading
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE))
import studio


def exercise(page,url):
    errors=[]
    page.set_default_timeout(16000)
    page.on("pageerror",lambda e: errors.append(str(e)))
    def click(a):
        page.locator(f'[data-act="{a}"]:visible').first.click()
    def snap(name):
        page.wait_for_timeout(300)
        page.screenshot(path=str(BASE/'build'/f'sense-{name}.png'))
    def alert(text):
        page.wait_for_selector('.senseAlert')
        assert text in page.locator('.senseAlert').inner_text()
    def load(text):
        before=page.evaluate('g.id')
        click('import')
        page.fill('#text',text)
        click('importOnly')
        page.wait_for_function('id=>g.id!==id&&!branch&&pos===0',arg=before)
    def concealed(san):
        assert page.locator('[data-act="senseReveal"] small').inner_text()=='揭示'
        assert page.locator('#board .arrow,.candidateMoves,.pv,[data-act="human"],[data-act="evidence"]').count()==0
        assert san not in page.locator('#panel').inner_text()
    page.goto(url)
    page.wait_for_selector('.move.on')
    click('prev')
    assert page.evaluate('pos===18')
    alert('白方有 !! 机会')
    assert page.locator('#board .arrow[data-uci="c3b5"]').count()==1
    assert page.locator('.bestMove').count()==1
    assert "Nxb5" not in page.locator('.senseAlert').inner_text()
    snap('warning')
    click('senseOpen')
    assert 'Nxb5' in page.locator('.senseIntro').inner_text()
    assert 'cxb5' in page.locator('.senseLine').nth(1).inner_text()
    snap('brilliant')
    click('flip')
    assert page.locator('#board .arrow').count()==1
    assert page.locator('#board .arrow').get_attribute('data-uci')=='c3b5'
    for width in (1100,961,860,480,375,320):
        page.set_viewport_size({'width':width,'height':820})
        bad=page.evaluate("""()=>['.senseBody','.senseHeader','.senseIntro','.senseFooter'].filter(
             q=>{const e=$(q);return e.scrollWidth>e.clientWidth+1})""")
        assert not bad,(width,bad)
    page.set_viewport_size({'width':1400,'height':900})
    click('senseStep:1:1')
    page.wait_for_function('()=>pos===20&&branch&&cur().uci==="c6b5"')
    click('back')
    assert page.evaluate('!branch&&pos===18&&g.moves.length===33')
    alert('白方有 !! 机会')
    click('senseOpen')
    page.keyboard.press('Escape')
    assert not page.locator('.senseBody').count()
    click('retry')
    assert not page.locator('.senseAlert').count()
    click('back')
    click('go:30')
    alert('白方有强制将杀')
    snap('mate-warning')
    click('senseOpen')
    assert '2 步强制将杀' in page.locator('.senseIntro').inner_text()
    assert 'Rd8#' in page.locator('.senseLine').inner_text()
    snap('mate')
    click('senseLine:0')
    page.wait_for_function('()=>branch&&pos===31&&cur().san==="Qb8+"')
    click('last')
    assert page.evaluate('!!cur().end') and not page.locator('.senseAlert').count()
    click('back')
    click('go:1')
    page.wait_for_timeout(550)
    assert not page.locator('.senseAlert').count()
    # A trial in which the continuation is absent from both the original game and the branch.
    load('1. f3 e5 2. d3 *')
    click('go:2')
    page.evaluate("play('g2g4')")
    alert('黑方有强制将杀')
    assert page.evaluate("branch&&branch.frames.length===4&&!g.report")
    assert page.locator('#board .arrow[data-uci="d8h4"]').count()==1
    click('senseOpen')
    assert 'Qh4#' in page.locator('.senseIntro').inner_text()
    snap('trial')
    click('senseLine:0')
    page.wait_for_function('()=>branch&&pos===4&&!!cur().end')
    assert page.evaluate("g.moves[2]==='d2d3'")
    click('back')
    # No stale result after quickly replacing g4 by g3.
    page.evaluate("async()=>{go(2);await play('g2g4');go(2);await play('g2g3')}")
    page.wait_for_function("()=>!livePending&&cur().uci==='g2g3'")
    page.wait_for_timeout(600)
    assert not page.locator('.senseAlert').count()
    # Black missed mate in one. Block the API while checking for a one-frame leak.
    load('1. g4 e5 2. f3 Nc6 3. e3 *')
    held=[]
    page.route('**/api/tactics',lambda route:held.append(route),times=1)
    click('go:3')
    page.wait_for_function('()=>senseView?.running')
    page.wait_for_timeout(150)
    assert page.locator('#board .arrow,.candidateMoves,.pv').count()==0
    assert 'Qh4' not in page.locator('#panel').inner_text()
    held.pop().continue_()
    alert('黑方有强制将杀')
    concealed('Qh4')
    click('flip')
    concealed('Qh4')
    click('tab:engine')
    concealed('Qh4')
    click('tab:moves')
    page.wait_for_selector('#toast',state='hidden')
    snap('hidden')
    click('senseReveal')
    assert page.evaluate('pos===3&&!branch')
    assert page.locator('#board .arrow').get_attribute('data-uci')=='d8h4'
    assert 'Qh4#' in page.locator('.bestMove').inner_text()
    snap('revealed')
    click('tab:engine')
    assert 'Qh4#' in page.locator('.pv').first.inner_text()
    click('senseOpen')
    assert 'Nc6' in page.locator('.senseActual').inner_text()
    click('senseClose')
    click('next')
    assert page.evaluate('pos===4')
    click('prev')
    alert('黑方有强制将杀')
    concealed('Qh4')
    click('next')
    assert page.evaluate('pos===3') and page.locator('.bestMove').count()==1
    click('next')
    assert page.evaluate('pos===4')
    click('prev')
    alert('黑方有强制将杀')
    concealed('Qh4')
    page.keyboard.press('ArrowRight')
    assert page.evaluate('pos===3') and page.locator('.bestMove').count()==1
    page.keyboard.press('ArrowRight')
    assert page.evaluate('pos===4')
    # The same position as the verified demo, but the recorded player chose another move.
    load('1.e4 e5 2.Nf3 d6 3.d4 Bg4 4.dxe5 Bxf3 5.Qxf3 dxe5 6.Bc4 Nf6 7.Qb3 Qe7 8.Nc3 c6 9.Bg5 b5 10.Bxf6 *')
    click('go:18')
    alert('白方有 !! 机会')
    concealed('Nxb5')
    snap('missed-brilliant')
    page.set_viewport_size({'width':320,'height':820})
    assert page.locator('.senseAlert small').is_visible()
    assert page.locator('.senseAlert').evaluate('b=>b.scrollWidth<=b.clientWidth+1')
    page.set_viewport_size({'width':1400,'height':900})
    click('senseReveal')
    assert page.evaluate('pos===18&&!branch') and 'Nxb5' in page.locator('.senseAlert').inner_text()
    assert page.locator('#board .arrow[data-uci="c3b5"]').count()==1
    click('senseOpen')
    assert 'Bxf6' in page.locator('.senseActual').inner_text()
    click('senseClose')
    # A concrete fork at the end of the recorded game with no precomputed report.
    click('import')
    page.fill('#text','[SetUp "1"]\n[FEN "4k3/q6p/8/3N4/8/8/7P/4K3 b - - 0 1"]\n\n1... Qa8 *')
    click('importOnly')
    page.wait_for_function('()=>g.moves.length===1&&pos===0')
    click('next')
    alert('白方有强制战术')
    concealed('Nc7')
    assert page.locator('[data-act="next"]').is_enabled()
    click('senseReveal')
    assert page.locator('[data-act="next"]').is_disabled()
    click('senseOpen')
    assert '将军抽子' in page.locator('.senseIntro').inner_text()
    assert 'Nxa8' in page.locator('.senseSteps').inner_text()
    page.wait_for_selector('#toast',state='hidden')
    snap('fork')
    click('senseClose')
    click('settings')
    page.locator('#tactics').uncheck()
    click('apply')
    page.wait_for_function('()=>!modal.open&&!opts.tactics&&!livePending')
    assert not page.locator('.senseAlert').count()
    assert not errors,errors
    print('PASS: saved brilliant, acceptance, mate, trial, fork, toggles, orientation, 6 widths, stale requests')


if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir=BASE/'build') as temp, sync_playwright() as p:
        studio.DATA=Path(temp)
        studio.init()
        server=studio.ThreadingHTTPServer(('127.0.0.1',0),studio.Handler)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        browser=p.chromium.launch(channel='msedge',headless=True)
        page=browser.new_page(viewport={'width':1400,'height':900})
        try:
            exercise(page,f'http://127.0.0.1:{server.server_port}/')
        except Exception:
            page.screenshot(path=str(BASE/'build'/'sense-error.png'))
            raise
        finally:
            browser.close()
            server.shutdown()
            server.server_close()
            for worker in (studio.live,studio.radar,studio.plans):
                worker.cancel()
                worker.close()
