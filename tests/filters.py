"""Exercise library filters against a disposable database copy, including actual PGN samples."""
from pathlib import Path
import os, sys, sqlite3, tempfile, threading
from playwright.sync_api import sync_playwright

BASE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE))
import studio


def exercise(page, url, player):
    errors=[]
    page.on("pageerror",lambda e: errors.append(str(e)))
    page.set_default_timeout(10000)
    page.goto(url)
    page.wait_for_selector('.sq')
    def click(act):
        page.locator(f'[data-act="{act}"]').first.click()
    click("nav:library")
    page.wait_for_selector("#libPlayer")
    accounts={a["owner"] for a in studio.api("home",{})["games"] if a.get("owner")}
    if len(accounts)>1:
        owned=[g for g in studio.api("home",{})["games"] if g.get("owner")]
        assert page.locator("#libPlayer").input_value()=="@all-accounts"
        assert page.locator("#libScope").input_value()=="mine"
        assert page.locator("#matchCount b").inner_text()==f"{len(owned)} 局"
        assert page.evaluate("""()=>libraryRows.every(({a})=>a[ownSide(a)]===a.owner &&
            reviewSide(a)===ownSide(a) && selectedSides(a)[0]===a.side)""")
        for name in [*sorted(accounts),"@all-accounts"]:
            page.select_option("#libPlayer",name)
            subset=[a for a in owned if name=="@all-accounts" or a["owner"]==name]
            for k in ("brilliant","tricky","blunder"):
                click("markFilter:"+k)
                expected=[a for a in subset if k in a["marksBySide"][a["side"]]]
                assert page.locator("#matchCount b").inner_text()==f"{len(expected)} 局"
                click("clearFilters")
            for colour in ("white","black"):
                page.select_option("#libColor",colour)
                sidegames=[a for a in subset if a["side"]==colour]
                assert page.locator("#matchCount b").inner_text()==f"{len(sidegames)} 局"
                if sidegames and name!=player and name!="@all-accounts":
                    page.locator(".game .open").first.click()
                    page.wait_for_selector("#main:not([hidden])")
                    assert page.locator("#botPlayer b").first.inner_text()==name
                    click("nav:library")
                    page.wait_for_selector("#libPlayer")
            click("clearFilters")
        page.screenshot(path=str(BASE/"build/combined.png"))
        print("Verified combined and per-account filters:",len(owned))
        page.select_option("#libOpening","Vienna Game")
        variant=next(a["opening"]["name"] for a in owned if (a.get("opening") or {}).get("name","").startswith("Vienna Game: ") and a["opening"].get("id") is not None)
        page.select_option("#libVariation",variant)
        games=[a for a in owned if (a["opening"] or {}).get("name")==variant]
        assert page.locator("#matchCount b").inner_text()==f"{len(games)} 局"
        assert page.locator('.libOpening').first.get_attribute('title')==variant
        page.screenshot(path=str(BASE/"build/english-library.png"))
        page.locator(".game .open").first.click()
        page.wait_for_selector("#main:not([hidden])")
        assert page.locator(".phead h2").inner_text()==variant
        lesson_id=int(page.locator('.studyTitle').get_attribute('data-act').split(':')[1])
        lesson=studio.coach.BOOK[lesson_id]
        assert variant in (lesson["name"],lesson.get("alias"))
        page.locator(".studyTitle").click()
        page.wait_for_selector('.explorerTabs')
        assert page.locator(".phead h2").inner_text()==lesson["name"]
        click("explore:personal")
        page.wait_for_selector(".outcomes")
        page.wait_for_function("()=>!livePending && document.querySelector('.outcomes')")
        page.screenshot(path=str(BASE/"build/english-explorer.png"))
        click("first")
        page.wait_for_function("()=>!livePending && document.querySelector('.outcomes')")
        expected=sum(g["variant"]=="Standard" for g in owned)
        assert page.evaluate("""()=>Array.from(document.querySelectorAll('.branch>small')).reduce((n,el)=>n+parseInt(el.textContent),0)""")==expected
        click("play:e2e4")
        page.wait_for_selector('[data-act="play:e7e5"]')
        assert page.locator(".phead h2").inner_text()=="King's Pawn Opening"
        click("nav:library")
        page.wait_for_selector("#libVariation")
        assert page.locator("#libVariation").input_value()==variant
        click("clearFilters")
    page.select_option("#libPlayer",player)
    games=[g for g in studio.api("home",{})["games"] if player in [g["white"],g["black"]]]
    assert page.evaluate("""({games,player})=>games.every(a=>a[reviewSide(a)]===player)""",
                         dict(games=games,player=player))
    assert page.locator("#matchCount b").inner_text()==f"{len(games)} 局"
    def matching(k,side="mine",family=None):
        def plies(a):
            own="white" if a["white"]==player else "black"
            chosen=own if side=="mine" else ("white" if own=="black" else "black")
            return a["marksBySide"][chosen].get(k,[])
        return {g["id"]:plies(g) for g in games if plies(g) and (not family or (g["opening"] or {}).get("name","").split(":")[0]==family)}
    for k in ["brilliant","tricky"]:
        click("markFilter:"+k)
        valid=matching(k)
        assert valid and page.locator("#matchCount b").inner_text()==f"{len(valid)} 局"
        card=page.locator(".game .open").first
        ident=card.get_attribute("data-act").split(":")[1]
        assert ident in valid
        card.click()
        page.wait_for_selector(".move.on")
        assert page.locator("#botPlayer b").first.inner_text()==player
        assert page.locator('.step').inner_text().startswith(str(valid[ident][0])+" /")
        if len(valid[ident])>1:
            click("nextFocus")
            assert page.locator('.step').inner_text().startswith(str(valid[ident][1])+" /")
        click("nav:library")
        page.wait_for_selector("#libScope")
        assert page.locator(f'[data-act="markFilter:{k}"]').get_attribute("aria-pressed")=="true"
        page.select_option("#libScope","opponent")
        assert page.locator("#matchCount b").inner_text()==f"{len(matching(k,'opponent'))} 局"
        click("clearFilters")
    page.select_option("#libOpening","Pirc Defense")
    page.select_option("#libColor","black")
    assert page.locator("#matchCount b").inner_text()==f"{sum(g['side']=='black' and (g['opening'] or {}).get('name','').split(':')[0]=='Pirc Defense' for g in games)} 局"
    page.select_option("#libColor","")
    click("markFilter:tricky")
    assert page.locator("#matchCount b").inner_text()==f"{len(matching('tricky',family='Pirc Defense'))} 局"
    click("clearFilters")
    page.select_option("#libOpening","Modern Defense")
    modern=next(g for g in games if (g.get("opening") or {}).get("name","").startswith("Modern Defense:"))
    page.fill("#gameQuery",modern["opening"]["eco"]+" "+modern["id"])
    assert page.locator(".game").count()==1
    click("clearFilters")
    page.select_option("#libPlayer","")
    black=next(a for a in games if a["black"]==player)
    page.fill("#gameQuery",black["id"])
    click("open:"+black["id"])
    page.wait_for_selector("#main:not([hidden])")
    assert page.locator("#botPlayer b").first.inner_text()==player
    assert page.locator(".sq").first.get_attribute("data-sq")=="h1"
    page.wait_for_function("home.prefs.recent===g.id")
    page.reload()
    page.wait_for_selector(".sq")
    assert page.locator("#botPlayer b").first.inner_text()==player
    click("studyHere")
    page.wait_for_selector("#branches")
    assert page.locator("#botPlayer b").first.inner_text()==player
    click("nav:review")
    page.wait_for_selector(".moves")
    assert page.locator("#botPlayer b").first.inner_text()==player
    click("nav:library")
    page.wait_for_selector("#libPlayer")
    page.select_option("#libPlayer",player)
    click("clearFilters")
    click("libPage:2")
    assert page.locator("#pageNav span").inner_text().startswith("2 /")
    page.fill("#gameQuery","chess960")
    assert page.locator(".game").count()>=3
    click("clearFilters")
    click("markFilter:brilliant")
    page.screenshot(path=str(BASE/"build/filtered.png"))
    page.set_viewport_size(dict(width=390,height=844))
    assert page.evaluate("document.documentElement.scrollWidth<=window.innerWidth")
    assert not errors,errors
    print("filter QA passed",len(games),len(matching('brilliant')),len(matching('tricky')))


if __name__=="__main__":
    with tempfile.TemporaryDirectory(dir=BASE/'build') as d, sync_playwright() as p:
        with studio.db() as source:
            studio.DATA=Path(d)
            with studio.db() as dest:
                source.backup(dest)
        studio.init()
        server=studio.ThreadingHTTPServer(("127.0.0.1",0),studio.Handler)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        browser=p.chromium.launch(channel="msedge",headless=True)
        try:
            exercise(browser.new_page(viewport=dict(width=1440,height=900)),f"http://127.0.0.1:{server.server_port}/",sys.argv[1])
        finally:
            browser.close()
            server.shutdown()
            server.server_close()
            studio.live.cancel()
            studio.live.close()
            studio.radar.cancel()
            studio.radar.close()
