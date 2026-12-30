"""Integration smoke test against built Control, temporary v1 data and local Core only."""
import re
import shutil
import socket
import sqlite3
import tempfile
import threading
import time
from pathlib import Path

import uvicorn
from playwright.sync_api import sync_playwright
from core.db import SCHEMA
from core.main import create_app


def check(page):
    def hit(name):
        page.get_by_role('button',name=name,exact=True).first.click()

    def tab(name):
        page.locator('aside').get_by_text(name,exact=True).click()

    page.locator('.s-stats').wait_for()
    nav=page.get_by_role('navigation',name='Hlavní navigace')
    assert nav.get_by_role('link',name='Přehled',exact=True).get_attribute('aria-current')=='page'
    assert nav.locator('a svg').count()==8
    assert nav.locator('.global-find svg').count()==1
    assert page.locator('.top .brand .mark svg').count()==1
    original=page.viewport_size
    for width in (320,360,600,1024,1440):
        page.set_viewport_size({'width':width,'height':768})
        assert page.locator('.top').evaluate('el => el.scrollWidth <= el.clientWidth+1')
        assert nav.evaluate('el => el.getBoundingClientRect().right <= innerWidth')
    page.set_viewport_size(original)
    assert page.locator('.s-dashboard-summary').count()==2
    assert page.locator('.s-stats button').count()==5
    assert page.locator('.s-dashboard-summary .s-tools').first.evaluate('el => parseFloat(getComputedStyle(el).gap)>0')
    assert page.locator('.area-overview aside').count()==0
    page.keyboard.press("Control+k")
    search=page.get_by_label("Hledat všude",exact=True)
    search.fill("Artist 9")
    page.locator(".find-title").first.wait_for()
    search.press("ArrowDown")
    assert page.locator(".find-title").first.evaluate('el=>el===document.activeElement')
    page.keyboard.press("Escape")
    nav.get_by_role("link",name="Přehled",exact=True).click()
    nav.get_by_role('link',name='Playlisty',exact=True).click()
    hit('Nový playlist')
    dialog=page.get_by_role('dialog',name='Playlist')
    dialog.get_by_label('Název').fill('Selection')
    dialog.get_by_label('Popis').fill('Smoke test')
    save=dialog.get_by_role('button',name='Uložit')
    save.focus()
    assert save.get_attribute('title')=='Uložit'
    assert save.evaluate('e=>e.getBoundingClientRect().height')==32
    held_lists=[]
    def delay_playlist_list(route):
        if route.request.method=='GET':held_lists.append(route)
        else:route.continue_()
    page.route('**/studio/playlists',delay_playlist_list)
    save.click()
    dialog.get_by_role('button',name='Ukládám playlist…').wait_for()
    for _ in range(100):
        if held_lists:break
        page.wait_for_timeout(50)
    assert held_lists,'Missing refresh after playlist creation'
    assert dialog.get_by_role('button',name='Ukládám playlist…').is_disabled()
    for route in held_lists:route.fulfill(response=route.fetch())
    page.unroute('**/studio/playlists',delay_playlist_list)
    page.get_by_text('Smoke test',exact=True).wait_for()
    nav.get_by_role('link',name='Knihovna',exact=True).click()
    tab('Alba')
    page.get_by_label('Typ alba').select_option('compilation')
    assert not page.locator('aside').get_by_text('Kompilace',exact=True).count()
    assert not page.locator('aside').get_by_text('Oblíbené',exact=True).count()
    nav.get_by_role('link',name='Playlisty',exact=True).click()
    tab('Oblíbené')
    page.get_by_role('heading',name='Oblíbené',exact=True).wait_for()
    tab('Neoblíbené')
    page.get_by_role('heading',name='Neoblíbené',exact=True).wait_for()
    assert '/playlists' in page.url
    tab('Selection')
    nav.get_by_role('link',name='Knihovna',exact=True).click()
    tab('Interpreti')
    tile=page.locator('.s-tiles article').first
    tile.wait_for()
    assert tile.evaluate('''el => {
        const icons=Array.from(el.querySelectorAll(".entity-info,.s-add"),b=>b.getBoundingClientRect()).sort((a,b)=>a.left-b.left)
        return icons.length===3 && icons.slice(1).every((b,i)=>icons[i].right<=b.left)
    }''')
    page.locator('.s-tiles button').first.click()
    page.get_by_role('heading',name='Alba',exact=True).wait_for()
    page.locator('.s-cover').first.click()
    page.get_by_role('heading',name='Skladby').wait_for()
    page.locator('.s-title').first.click()
    assert page.locator('.s-stream-header th').count()==page.locator('.s-stream tbody tr:not(.day-row)').first.locator('td').count()
    widths=page.locator('.s-stream-header th').evaluate_all('els => els.map(e=>e.getBoundingClientRect().width)')
    body=page.locator('.s-stream tbody tr:not(.day-row)').first.locator('td').evaluate_all('els => els.map(e=>e.getBoundingClientRect().width)')
    assert all(abs(a-b)<2 for a,b in zip(widths,body)), (widths,body)
    hit('Líbí')
    page.locator('.s-detail [aria-pressed=true]').wait_for()
    assert page.get_by_role('button',name='Kopírovat cestu').count()==0
    assert page.locator('.s-detail-summary .s-cover').count()==1
    assert page.locator('.s-detail').evaluate('el => el.getBoundingClientRect().width <= innerWidth')
    page.get_by_label('Playlist',exact=True).select_option(label='Selection (0)')
    hit('Přidat do playlistu')
    page.get_by_text('Přidáno do playlistu Selection').wait_for()
    hit('Zavřít')
    nav.get_by_role('link',name='Playlisty',exact=True).click()
    page.locator('.playlist-rows input[type=checkbox]').first.check()
    hit('Odebrat výběr (1)')
    page.get_by_text('Žádné položky.').wait_for()
    nav.get_by_role('link',name='Knihovna',exact=True).click()
    tab('Alba')
    sorting=page.get_by_label('Řadit podle',exact=True)
    sorting.select_option('year')
    hit('Seznam')
    assert sorting.input_value()=='year'
    header=page.locator('.s-stream-header')
    header.get_by_role('button',name='Rok').click()
    header.get_by_text('Rok ↓',exact=True).wait_for()
    assert sorting.input_value()=='year' and 'Obsah' not in header.inner_text()
    sorting.select_option('name')
    hit('A')
    page.get_by_text('Celkem 100',exact=True).wait_for()
    page.locator('.s-stream').evaluate('el => el.scrollTop=el.scrollHeight')
    page.locator('.s-title').last.wait_for()
    page.get_by_text('Album 99',exact=True).click()
    page.get_by_role('heading',name='Skladby').wait_for()
    hit('Zpět')
    page.get_by_text('Album 99',exact=True).wait_for()
    assert page.locator('.s-stream').evaluate('el => el.scrollTop > 0')
    page.evaluate('window.studioNavigationProbe = 1')
    coords=nav.get_by_role('link').evaluate_all("els=>els.map(e=>e.getBoundingClientRect().left)")
    page.get_by_role('link',name='Přehrávač',exact=True).click()
    assert coords==nav.get_by_role('link').evaluate_all("els=>els.map(e=>e.getBoundingClientRect().left)")
    page.get_by_role('link',name='Knihovna',exact=True).click()
    assert page.evaluate('window.studioNavigationProbe') == 1
    page.get_by_text('Album 99',exact=True).wait_for()
    assert page.locator('.s-stream').evaluate('el => el.scrollTop > 0')
    page.set_viewport_size({'width':390,'height':844})
    assert page.evaluate('document.body.scrollWidth <= innerWidth')
    nav.locator('.compact-menu').click()
    nav.get_by_role('link',name='Knihovna',exact=True).click()
    tab('Skladby')
    page.get_by_placeholder('Hledat v knihovně').fill('Track 999')
    page.get_by_text('Celkem 1',exact=True).wait_for()
    page.get_by_role('button',name='Vybrat vše',exact=True).click()
    page.get_by_text('Vybráno: 1',exact=True).wait_for()
    assert page.get_by_label('Vybrat Track 999',exact=True).is_checked()
    # Verify icon-only presentation and offline safety without a physical agent.
    trigger=page.get_by_role('button',name='Fronta · Vybrané skladby',exact=True)
    assert trigger.inner_text()==''
    assert trigger.is_disabled()
    hit('Zrušit výběr')
    page.get_by_text('Vybráno: 0',exact=True).wait_for()
    # Hold the select-all response until the search has changed.
    held=[]
    def hold_selection(route):
        if 'limit=100' in route.request.url and 'offset=0' in route.request.url:
            held.append(route)
        else:
            route.continue_()
    page.route('**/api/v1/studio/catalog?*',hold_selection)
    hit('Vybrat vše')
    for _ in range(100):
        if held:
            break
        page.wait_for_timeout(20)
    assert held
    page.get_by_placeholder('Hledat v knihovně').fill('Track 998')
    page.get_by_label('Vybrat Track 998',exact=True).wait_for()
    with page.expect_response(lambda response: response.url==held[0].request.url):
        held[0].continue_()
    page.get_by_role('button',name='Vybrat vše',exact=True).wait_for()
    from playwright.sync_api import expect
    expect(page.get_by_role('button',name='Vybrat vše',exact=True)).to_be_enabled()
    assert page.get_by_text('Vybráno: 0',exact=True).is_visible()
    assert not page.get_by_label('Vybrat Track 998',exact=True).is_checked()
    page.unroute('**/api/v1/studio/catalog?*',hold_selection)
    page.get_by_placeholder('Hledat v knihovně').fill('Track 999')
    page.get_by_label('Vybrat Track 999',exact=True).wait_for()
    page.route('**/api/v1/players', lambda route: route.fulfill(json=[{'id':'fixture','slug':'fixture','name':'Fixture','online':True},{'id':'other','name':'Other','slug':'other','online':True}]))
    page.get_by_label('Vybrat Track 999',exact=True).check()
    from playwright.sync_api import expect
    expect(trigger).to_be_enabled(timeout=10000)
    trigger.click()
    menu=page.get_by_role('group',name='Operace fronty')
    expect(menu).to_be_visible()
    assert menu.get_by_role('button').all_text_contents()==['Přidat do fronty','Přehrát jako další','Vyčistit a přidat']
    page.keyboard.press('Escape')
    expect(menu).to_have_count(0)
    expect(trigger).to_be_focused()
    requests=[]
    def queue_fixture(route):
        if route.request.method=='POST':
            requests.append(route.request.post_data_json)
        route.fulfill(json={'revision':1,'cursor':0,'total':100,'items':[],'mode':'sequential'})
    page.route('**/api/v1/players/fixture/queue*',queue_fixture)
    page.route('**/api/v1/players/other/queue*',queue_fixture)
    trigger.click()
    menu.get_by_role('combobox').select_option('other')
    with page.expect_response(lambda r:'/other/queue' in r.url and r.request.method=='POST'):
        hit('Přidat do fronty')
    assert page.locator('.zone summary').get_attribute('data-slug')=='fixture'
    assert page.get_by_label('Vybrat Track 999',exact=True).is_checked()
    assert requests[-1]['operation']=='append' and not requests[-1].get('start')
    assert not page.get_by_text('Výběr hudby',exact=True).count()
    page.set_viewport_size(original)
    nav.get_by_role('link',name='Přehled',exact=True).click()
    for operation,label in [('append','Přidat do fronty'),('insert','Přehrát jako další'),('replace','Vyčistit a přidat')]:
        page.get_by_role('button',name='Fronta · Náhodný výběr',exact=True).click()
        with page.expect_response(lambda response: '/fixture/queue' in response.url and response.request.method=='POST'):
            hit(label)
        expect(page.get_by_text('Fronta aktualizována · Fixture · 100 skl.',exact=True)).to_be_visible()
        assert requests[-1]['scope']=='random_sample' and requests[-1]['operation']==operation
        assert not requests[-1].get('start',False)
    nav.get_by_role('link',name='Playlisty',exact=True).click()
    tab('Oblíbené')
    page.locator('.playlist-rows input[type=checkbox]').first.check()
    for mode,label in [('sequential','Nahradit a přehrát'),('random','Nahradit a přehrát náhodně')]:
        hit('Fronta · Výběr')
        menu.get_by_role('combobox').select_option('other')
        menu.get_by_role('button',name=label,exact=True).click()
        with page.expect_response(lambda r:'/other/queue' in r.url and r.request.method=='POST'):
            page.get_by_role('dialog',name='Potvrzení změny').get_by_text('Potvrdit',exact=True).click()
        sent=requests[-1]
        assert sent['operation']=='replace' and sent['mode']==mode and sent['start']
        assert sent['scope']=='playlist' and sent['value']=='liked' and len(sent['values'])==1
        assert 'playlist_revision' in sent and sent['playlist_sort']=='name'
    nav.get_by_role('link',name='Přehled',exact=True).click()
    page.unroute('**/api/v1/players/fixture/queue*')
    page.unroute('**/api/v1/players')
    tips=[]
    def tip_fixture(route):
        tips.append(1)
        route.continue_()
    page.route('**/api/v1/studio/tips/album*',tip_fixture)
    nav.get_by_role('link',name='Přehled',exact=True).click()
    for kind in ('interpreta','album','skladbu'):
        expect(page.get_by_role('heading',name='Tip na '+kind)).to_be_visible()
    page.get_by_role('region',name='Tip na album').locator('.s-cover').wait_for()
    assert page.get_by_role('region',name='Tip na album').locator('.s-cover').evaluate('el => el.getBoundingClientRect().width <= 77')
    page.wait_for_function("document.querySelectorAll('.s-stats button').length===5")
    # Wait for an actual 30-second overview polling response, not a short sleep.
    with page.expect_response('**/api/v1/studio/overview',timeout=40000):
        page.wait_for_timeout(31000)
    assert len(tips)==0
    previous_tip=page.get_by_role('region',name='Tip na album').locator('.s-tip-title').inner_text()
    page.get_by_role('link',name='Přehrávač',exact=True).click()
    page.get_by_role('link',name='Přehled',exact=True).click()
    assert page.get_by_role('region',name='Tip na album').locator('.s-tip-title').inner_text()==previous_tip
    assert not tips
    with page.expect_response('**/api/v1/studio/tips/album*'):
        page.get_by_role('button',name='Další tip · album').click()
    assert len(tips)==1
    page.unroute('**/api/v1/studio/tips/album*')
    nav.get_by_role('link',name='Nástroje',exact=True).click()
    tab('Žánry')
    hit('Struktura')
    page.get_by_placeholder('Hlavní žánr').fill('Music')
    page.get_by_placeholder('Podžánr (volitelný)').fill('Guitar')
    hit('Uložit žánr')
    page.get_by_text('Žánr uložen').wait_for()
    hit('Přiřadit žánry')
    page.get_by_label('rock',exact=True).check()
    page.get_by_label('Hlavní žánr',exact=True).select_option(label='Music')
    page.get_by_label('Podžánr',exact=True).select_option(label='Guitar')
    hit('Přiřadit')
    page.get_by_role('dialog',name='Potvrzení změny').get_by_text('Potvrdit',exact=True).click()
    page.get_by_text('Přiřazení uloženo').wait_for()
    page.get_by_text('Music / Guitar',exact=True).wait_for()
    nav.get_by_role('link',name='Knihovna',exact=True).click()
    tab('Skladby')
    page.get_by_label('Žánr',exact=True).select_option(label='Music')
    page.get_by_label('Podžánr',exact=True).select_option(label='Guitar')
    page.locator('[aria-label="Procházení žánru"]').get_by_role('button',name='Alba').click()
    page.get_by_text('Celkem 100',exact=True).wait_for()
    assert page.get_by_label('Podžánr',exact=True).input_value()=='Guitar'
    page.locator('[aria-label="Procházení žánru"]').get_by_role('button',name='Interpreti').click()
    page.get_by_text('Celkem 10',exact=True).wait_for()
    nav.get_by_role('link',name='Nástroje',exact=True).click()
    tab('Indexace')
    page.locator('summary').filter(has_text='Pokročilé nastavení').click()
    page.get_by_text('Zdroj hudby není dostupný.',exact=True).wait_for()
    page.locator('summary').filter(has_text='Historie indexace').click()
    page.get_by_text('Záznamy katalogu zachovány, žádné soubory nebyly změněny.',exact=True).wait_for()
    page.get_by_text('Indexace přerušena nebo zdroj hudby není dostupný. Stávající katalog zachován.',exact=True).wait_for()
    page.get_by_role('checkbox').check()
    page.get_by_text('Uloženo').wait_for()
    page.reload()
    tab('Indexace')
    page.locator('summary').filter(has_text='Pokročilé nastavení').click()
    page.get_by_text('Zdroj hudby není dostupný.',exact=True).wait_for()
    page.locator('input[type=checkbox]:checked').wait_for()
    tab('Dynamický rozsah')
    page.get_by_role('heading',name='Měření dynamického rozsahu').wait_for()
    page.get_by_text('Import Worker není dostupný. Uložené výsledky lze prohlížet.',exact=True).wait_for()
    assert page.get_by_role('button',name='Změřit chybějící DR v celé knihovně').is_disabled()
    nav.get_by_role('link',name='Studio',exact=True).click()
    page.wait_for_url(re.compile(r'/studio(?:\?.*)?$'))
    assert page.get_by_role('button',name='Import alb',exact=True).count()==0
    nav.get_by_role('link',name='Nástroje',exact=True).click()
    tab('Import alb')
    page.get_by_role('button',name='Vyhledat nová alba',exact=True).wait_for()
    page.get_by_text('Import Worker není povolený',exact=True).wait_for()
    nav.get_by_role('link',name='Systém',exact=True).click()
    page.get_by_text('SQLite v8',exact=False).wait_for()
    tab('Zařízení')
    assert not page.locator('.ambient-options').count()
    hit('Vytvořit párovací kód')
    page.locator('.pair-code').wait_for()
    tab("Systém")
    page.get_by_text("Stav systému",exact=True).wait_for()
    page.route("**/api/v1/system/communication",lambda route:route.fulfill(json=[
        dict(id=1,at=1700000000,service="Discogs",operation="Lookup fixture",status=429,outcome="Limit",ms=50,retry=60),
        dict(id=2,at=1700000001,service="iTunes",operation="Search fixture",status=200,outcome="OK",ms=20,retry=0)]))
    tab("Diagnostika komunikace")
    page.get_by_role("cell",name="Lookup fixture",exact=True).wait_for()
    hit("Pozastavit zobrazení")
    page.get_by_label("Hledat v komunikaci").fill("429")
    page.get_by_text("1 / 2 událostí · Pozastaveno",exact=True).wait_for()
    assert page.get_by_role("cell",name="Search fixture",exact=True).count()==0
    page.get_by_label("Hledat v komunikaci").fill("")
    hit("Živý přehled")
    page.unroute("**/api/v1/system/communication")
    nav.get_by_role('link',name='Historie',exact=True).click()
    tab("Statistiky poslechu")
    page.get_by_text("Za zvolené období nejsou žádné záznamy.",exact=True).wait_for()
    nav.get_by_role('link',name='Nástroje',exact=True).click()
    tab("Duplicity")
    page.get_by_text("Shodné otisky",exact=True).wait_for()
    def issues(route):
        from urllib.parse import urlparse,parse_qs
        query=parse_qs(urlparse(route.request.url).query).get('q',[''])[0]
        rows=[dict(id="1",title="Příliš žluťoučký",artist="Test",album="Album",path="1.flac",field="genre",reason="Žánr",severity=2),
              dict(id="2",title="Other",artist="Test",album="Album",path="2.flac",field="genre",reason="Žánr",severity=2)]
        if query=='prilis zlutoucky':
            rows=rows[:1]
        route.fulfill(json=dict(total=len(rows),items=rows))
    page.route("**/api/v1/manage/review?*",issues)
    tab("Kontrola knihovny")
    page.get_by_role("button",name="Studio · Příliš žluťoučký",exact=True).wait_for()
    page.get_by_placeholder("Hledat skladbu, album, interpreta nebo cestu").fill("prilis zlutoucky")
    page.get_by_text("Odpovídá filtru: 1",exact=True).wait_for()
    assert page.get_by_role("button",name="Studio · Other",exact=True).count()==0
    page.unroute("**/api/v1/manage/review?*")
    page.get_by_placeholder("Hledat skladbu, album, interpreta nebo cestu").fill("")
    page.locator(".review").get_by_text("1–25 / 100",exact=True).wait_for()
    last=page.locator(".review button").filter(has_text="Studio ·").nth(24)
    name=last.inner_text().split(" · ",1)[1]
    last.click()
    status=page.locator(".ws-inspector .finding[role=status] p")
    status.filter(has_text=name+" ·").wait_for()
    hit("Další nález")
    page.locator(".ws-inspector .finding[role=status] p").filter(has_text=name+" ·").wait_for(state="hidden")
    hit("Zpět ke kontrole")
    page.locator(".review").get_by_text("26–50 / 100",exact=True).wait_for()
    page.locator(".review button").filter(has_text="Studio ·").first.click()
    hit("Předchozí nález")
    status.filter(has_text=name+" ·").wait_for()
    hit("Zpět ke kontrole")
    page.locator(".review").get_by_text("1–25 / 100",exact=True).wait_for()


def main(root):
    path = root/'demo.sqlite'
    c = sqlite3.connect(path)
    c.executescript(SCHEMA+'PRAGMA user_version=1;')
    c.executemany("INSERT INTO tracks VALUES("+','.join('?'*19)+")",(
        (str(i),f'Artist {i//100}/Album {i//10}/{i}.flac',f'Track {i}',f'Artist {i//100}',
         f'Album {i//10}',f'Artist {i//100}','Rock',1,i%10+1,158,44100,16,2,'FLAC','11','12',None,1,1)
        for i in range(1000)))
    c.execute("INSERT INTO jobs(id,state,message,started,ended) VALUES(?,?,?,?,?)", ('legacy','failed','Music root is unavailable.',1,2))
    c.executemany("INSERT INTO jobs(id,state,message,started,ended) VALUES(?,?,?,?,?)", [('legacy2','completed','Catalog entries retained; no files modified',-3,-2),('legacy3','failed','Scan interrupted or music root unavailable; existing catalog retained',-5,-4)])
    c.commit()
    c.close()
    import os
    os.environ['RESONETH_TOUCH_PLAYERS']='save-fixture'
    app = create_app(path,root,Path.cwd()/'control/dist')
    app.state.metadata_manager.set_enabled(app.state.store,"MusicBrainz",True)
    server = uvicorn.Server(uvicorn.Config(app,log_level='warning'))
    with socket.socket() as sock, sync_playwright() as pw:
        sock.bind(('127.0.0.1',0))
        thread = threading.Thread(target=server.run,kwargs={'sockets':[sock]},daemon=True)
        thread.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(.05)
            assert server.started
            browser = pw.chromium.launch(executable_path=shutil.which('google-chrome') or shutil.which('chromium'))
            page = browser.new_page()
            errors = []
            page.on('pageerror',lambda error:errors.append(str(error)))
            page.set_default_timeout(10000)
            delayed=[]
            page.route("**/studio/overview",lambda r:delayed.append(r))
            page.goto(f'http://127.0.0.1:{sock.getsockname()[1]}/overview')
            page.locator('.s-album-tip').first.wait_for()
            page.get_by_role("heading",name="Rychlé akce").wait_for()
            tip_box=page.locator(".s-home-top > section").first.bounding_box()
            quick_box=page.locator(".s-home-top > section").nth(3).bounding_box()
            assert tip_box and quick_box
            assert abs(tip_box["y"]-quick_box["y"])<3
            assert tip_box["x"]+tip_box["width"]<=quick_box["x"]
            assert len(delayed)==1
            delayed[0].continue_()
            page.unroute("**/studio/overview")
            check(page)
            # Exercise new Studio controls on a synthetic indexed row.
            from core.management import project,FIELDS
            import json
            with app.state.store.connect() as db:
                row=dict(db.execute("SELECT * FROM tracks WHERE id='987'").fetchone())
                db.execute("INSERT INTO sources VALUES('987',NULL)")
                project(db,row)
            page.get_by_role('link',name='Studio',exact=True).click()
            page.locator('.ws-tree').wait_for()
            assert not page.get_by_role('button',name='Tabulkový editor').count()
            page.get_by_role('link',name='Nástroje',exact=True).click()
            assert not page.locator('aside').get_by_text('Tabulkový editor',exact=True).count()
            page.get_by_role('link',name='Studio',exact=True).click()
            page.get_by_role('button',name='Všechny skladby').click()
            page.get_by_label('Filtrovat tabulku').fill('Track 987')
            page.get_by_text("Celkem 1",exact=True).wait_for()
            checkbox=page.get_by_label("Vybrat Track 987",exact=True)
            before=checkbox.bounding_box()
            checkbox.check()
            detail=page.locator(".ws-inspector")
            detail.get_by_text('Výběr · 1',exact=True).wait_for()
            assert checkbox.bounding_box()==before
            detail.get_by_placeholder("Nová hodnota").fill("Manual title")
            detail.get_by_role("button",name="Náhled",exact=True).click()
            detail.get_by_role("button",name="Potvrdit změny").click()
            page.get_by_text("Uloženo v Core",exact=True).wait_for()
            assert app.state.store.one("SELECT title FROM tracks WHERE id='987'")['title']=='Manual title'
            page.get_by_label('Filtrovat tabulku').fill('Manual title')
            page.get_by_role('button',name='Manual title',exact=True).click()
            page.route("**/info/987/track/lyrics",lambda route:route.fulfill(json={"text":"[00:02]Synthetic line"}))
            detail.get_by_role("button",name="Vyhledat text v LRCLIB").click()
            detail.get_by_text("Synthetic line",exact=True).wait_for()
            page.route("**/info/987/track/search",lambda route:route.fulfill(json=[
                {"name":"Fixture recording","detail":"Studio","mbid":"15052112-3082-49e3-942c-5f6b2b26c109"}]))
            detail.get_by_text("Propojit s MusicBrainz",exact=True).click()
            detail.get_by_role("button",name="Vyhledat podle knihovny").click()
            detail.get_by_role("button",name="Fixture recording").wait_for()
            detail.get_by_label("Osobní poznámky").fill("Offline fixture")
            detail.get_by_role("button",name="Uložit ruční údaje").click()
            detail.get_by_text("Uloženo",exact=True).first.wait_for()
            page.locator(".ws-center").get_by_label("Zpět v editoru").click()
            page.get_by_role('link',name='Přehled',exact=True).click()
            # S01/S02 use the same local catalog, without a paired player.
            with app.state.store.connect() as db:
                for source in db.execute("SELECT * FROM tracks WHERE artist='Artist 9' AND id!='987'").fetchall():
                    row=dict(source)
                    db.execute("INSERT OR IGNORE INTO sources VALUES(?,NULL)",(row['id'],))
                    project(db,row)
            page.get_by_role('link',name='Studio',exact=True).click()
            workspace=page.locator('.ws')
            center=workspace.locator('.ws-center')
            tree=workspace.locator('.ws-tree')
            assert tree.is_visible()
            root=tree.get_by_role('button',name='Interpreti',exact=True)
            root.click()
            assert root.get_attribute('aria-expanded')=='false'
            root.click()
            center.get_by_role('button',name='Artist 9',exact=True).click()
            inspector=workspace.locator('.ws-inspector')
            center.get_by_role('button',name='Poznámky',exact=True).click()
            center.get_by_label('Osobní poznámky').fill('Artist fixture')
            center.get_by_role('button',name='Uložit ruční údaje').click()
            workspace.get_by_text('Uloženo v Core',exact=True).wait_for()
            center.get_by_role('button',name='Diskografie',exact=True).click()
            center.get_by_role('button',name='Album 98',exact=True).click()
            # The selected album stays marked in the artist tree.
            browse=tree.get_by_role('button',name='Procházet knihovnu',exact=True)
            if browse.is_visible():
                browse.click()
            from playwright.sync_api import expect
            expect(tree.locator('.branch-node section button[aria-current="true"]').filter(has_text='Album 98')).to_be_visible()
            assert center.get_by_role('button',name='Vydání (1)').count()==0
            def join_fixture(route):
                target={'id':route.request.url.split('/')[-1],'title':'Album 98','n':4,'first_disc':1,'last_disc':1}
                source=dict(target,id='second')
                route.fulfill(json=[target,source] if route.request.method=='GET' else
                    dict(target=target,source=source,disc=2,token='preview',conflicts=[dict(name='cs:history',source='B',target='A')]))
            page.route('**/manage/discs/*',join_fixture)
            center.get_by_role('button',name='Obaly a média').click()
            join=center.locator('.disc-join')
            join.locator('summary').click()
            join.locator('select').select_option('second')
            preview=join.get_by_role('button',name='Náhled sloučení')
            preview.hover()
            assert preview.get_attribute('title')=='Náhled sloučení'
            preview.click()
            confirm=join.get_by_role('button',name='Zálohovat a sloučit CD')
            confirm.wait_for()
            assert confirm.get_attribute('title')=='Zálohovat a sloučit CD'
            assert confirm.is_disabled()
            join.get_by_label('Připojované · B').check()
            assert confirm.is_enabled()
            join.get_by_role('button',name='Zrušit').click()
            assert not confirm.count()
            center.locator('.ws-tabs button').first.click()
            calls=[]
            from urllib.parse import parse_qs,urlsplit
            page.route("**/discovery/providers",lambda r:r.fulfill(json={"providers":[
                {"name":p,"enabled":True} for p in ("Discogs","iTunes")]}))
            def candidates(route):
                calls.append(route.request.url)
                route.fulfill(json={"sources":[{"provider":p,"state":"review","retry":0,
                    "candidates":[{"name":"Album 98","external_id":"123","confidence":"strong"}]}
                    for p in parse_qs(urlsplit(route.request.url).query)['provider']]})
            page.route("**/discovery/candidates/**",candidates)
            page.route("**/discovery/confirm/**",lambda route:route.fulfill(json={"ok":True}))
            page.route("**/wikidata-search*",lambda route:route.fulfill(json=[]))
            # Existing release links are useful even if the album has no links.
            page.route("**/info/*/release",lambda r:r.fulfill(json={
                "external_ids":[{"provider":"iTunes","external_id":"123"}],"rows":[]}))
            page.route("**/info/*/release/external",lambda r:r.fulfill(json={
                "sources":[{"provider":"iTunes","state":"ready","data":{"name":"Edition fixture","genres":"Jazz fixture"},
                            "token":"edition-preview","eligible":["genres"]}]}))
            selections=[]
            def save_fields(route):
                selections.append(route.request.post_data_json)
                route.fulfill(json={"ok":True})
            page.route("**/info/*/release/external/select",save_fields)
            center.get_by_role("button",name="Zdroje encyklopedie",exact=True).click()
            modal=center.get_by_role('dialog',name='Získat údaje')
            modal.get_by_label('Vyhledávací dotaz').wait_for()
            assert modal.get_by_label('Vyhledávací dotaz').input_value()=='Album 98'
            assert not calls
            modal.get_by_label('Poskytovatel').select_option('Discogs')
            modal.locator('.source-list summary').filter(has_text='Discogs').first.wait_for()
            assert len(calls)==1
            modal.get_by_label('Poskytovatel').select_option('iTunes')
            modal.locator('.source-list summary').filter(has_text='iTunes').first.wait_for()
            assert not modal.locator('.source-list summary').filter(has_text='Discogs').count()
            modal.get_by_role('button',name='Ruční zápis').click()
            modal.get_by_label("Historie",exact=True).fill("Private fixture")
            modal.get_by_role("button",name="Uložit 1 změn").wait_for()
            modal.get_by_role("button",name="Zavřít").click()
            assert not app.state.store.one("SELECT 1 FROM articles WHERE data LIKE '%Private fixture%'")
            center.get_by_role("button",name="Zdroje encyklopedie",exact=True).click()
            modal.get_by_label('Poskytovatel').select_option('iTunes')
            buttons=center.get_by_role("button",name="Potvrdit ID",exact=True)
            center.get_by_text("Edition fixture",exact=True).wait_for()
            genre=modal.get_by_role("button",name="Jazz fixture",exact=True)
            genre.click()
            if genre.get_attribute("aria-pressed")!="true":
                genre.click()
            modal.get_by_role("button",name="Uložit vybrané údaje (1)",exact=True).click()
            modal.get_by_text("Uloženo do knihovny. Výběr byl potvrzen.",exact=True).wait_for()
            assert selections==[dict(token="edition-preview",fields=["genres"],titles=[])]
            modal.get_by_label('Poskytovatel').select_option('Discogs')
            modal.locator(".source-list summary").filter(has_text="Discogs").first.click()
            buttons.first.click()
            center.get_by_text("Discogs · Propojeno",exact=True).wait_for()
            assert len(calls)==4
            modal.get_by_label('Poskytovatel').select_option('iTunes')
            modal.locator(".source-list summary").filter(has_text="iTunes").first.click()
            assert buttons.count()==1 and len(calls)==5
            assert modal.locator('.candidate').count()==1
            page.keyboard.press('Escape')
            modal.wait_for(state='detached')
            center.get_by_role('heading',name='Album 98',exact=True).wait_for()
            center.get_by_role("button",name="Skladby",exact=True).click()
            center.get_by_role('button',name='Upravit album',exact=True).click()
            album_editor=center.get_by_role('dialog',name='Upravit album a skladby')
            album_editor.locator('.import-table tbody tr').first.wait_for()
            hit={'external_id':'42','name':'Test pressing','credit':'Artist 9','year':'1999','count':1}
            page.route('**/studio/editor/*/external',lambda route:route.fulfill(json={
                'token':'test','state':'ready','hits':[hit]}))
            page.route('**/studio/editor/*/external/detail',lambda route:route.fulfill(json={
                **hit,'state':'ready','tracks':[{'title':'Remote title','disc':1,'track':1}],
                'local':[{'path':'987','strong':True,'index':0}]}))
            album_editor.get_by_role('button',name='Získat údaje',exact=True).click()
            compare=page.get_by_role('dialog',name='Porovnat údaje')
            compare.get_by_role('button',name='Vyhledat',exact=True).click()
            compare.get_by_role('button',name='Test pressing').click()
            compare.get_by_role('button',name='Názvy',exact=True).click()
            compare.get_by_text('Chráněné ruční hodnoty přeskočeny · 1',exact=True).wait_for()
            compare.locator('.metadata-song details summary').click()
            compare.get_by_role('button',name='Remote title',exact=True).click()
            compare.get_by_role('button',name='Použít vybrané údaje (1)').click()
            expect(album_editor.get_by_label('Název 987',exact=True)).to_have_value('Remote title')
            assert app.state.store.one("SELECT title FROM tracks WHERE id='987'")['title']=='Manual title'
            album_editor.get_by_label('Název 987',exact=True).fill('Manual title')
            album_editor.get_by_role('button',name='Zrušit',exact=True).click()
            branch=tree.get_by_role('button',name='Sbalit Album 98',exact=True)
            branch.click()
            tree.get_by_role('button',name='Rozbalit Album 98',exact=True).click()
            expect(branch).to_have_attribute('aria-expanded','true')
            center.get_by_label('Vybrat Manual title',exact=True).check()
            workspace.locator('.ws-inspector').get_by_text('Výběr · 1',exact=True).wait_for()
            center.get_by_role('button',name='Manual title',exact=True).click()
            inspector=workspace.locator('.ws-inspector')
            inspector.get_by_label('Žánr',exact=True).fill('Jazz')
            with page.expect_response(lambda response:response.url.endswith('/manage/edit') and bool(response.request.post_data_json.get('confirm'))):
                inspector.get_by_role('button',name='Uložit změny',exact=True).click()
                page.get_by_role('dialog',name='Potvrzení změny').get_by_text('Potvrdit',exact=True).click()
            workspace.get_by_text('Uloženo v Core',exact=True).wait_for()
            assert app.state.store.one("SELECT genre FROM tracks WHERE id='987'")['genre']=='Jazz'
            center.get_by_label('Zpět v editoru').click()
            center.get_by_role('heading',name='Artist 9',exact=True).wait_for()
            center.get_by_label('Vpřed v editoru').click()
            center.get_by_role('heading',name='Album 98',exact=True).wait_for()
            original=page.viewport_size
            for width in (390,1024,1440):
                page.set_viewport_size({'width':width,'height':820})
                assert page.evaluate('document.body.scrollWidth <= innerWidth')
                icon=center.locator('.dr-album button .icon').first
                assert icon.evaluate('e=>e.getBoundingClientRect().width<=20 && e.getBoundingClientRect().height<=20'),width
            page.set_viewport_size(original)
            workspace.get_by_role('button',name='Přehled',exact=True).click()
            page.locator('.s-stats').wait_for()
            # Use a real persisted offline queue, no physical agent required.
            app.state.store.execute("INSERT INTO devices VALUES('save-fixture','save-fixture','Save fixture','fixture',0)")
            app.state.store.execute("INSERT INTO queues VALUES('save-fixture',7,0,'sequential','{}')")
            app.state.store.execute("INSERT INTO queue_entries VALUES('save-a','save-fixture',0,'2')")
            app.state.store.execute("INSERT INTO queue_entries VALUES('save-b','save-fixture',1,'1')")
            app.state.store.execute("INSERT INTO queue_entries VALUES('save-c','save-fixture',2,'2')")
            page.goto(f'http://127.0.0.1:{sock.getsockname()[1]}/system?player=save-fixture')
            page.locator('aside').get_by_text('Zařízení',exact=True).click()
            page.get_by_label('Nečinnost (sekundy)').fill('90')
            page.get_by_role('button',name='Uložit pro Save fixture').click()
            page.get_by_text('Uloženo. Displej načte změnu',exact=False).wait_for()
            page.reload()
            page.locator('aside').get_by_text('Zařízení',exact=True).click()
            page.locator('.ambient-options input[type=number]').first.wait_for()
            assert page.get_by_label('Nečinnost (sekundy)').input_value()=='90'
            page.get_by_role('link',name='Přehrávač',exact=True).click()
            page.get_by_role('button',name='Uložit frontu jako playlist',exact=True).click()
            assert page.get_by_role('navigation',name='Hlavní navigace').get_by_role('link',name='Přehrávač',exact=True).get_attribute('aria-current')=='page'
            page.locator('.top').get_by_role('img',name='Offline',exact=True).wait_for()
            dialog=page.get_by_role('dialog',name='Uložit frontu jako playlist')
            dialog.get_by_label('Název playlistu').fill('Saved queue')
            before=page.locator('.queue-rows').bounding_box()
            dialog.get_by_role('button',name='Uložit playlist').click()
            page.locator('.queue-toast').get_by_text('Playlist uložen · Saved queue',exact=True).wait_for()
            assert page.locator('.queue-rows').bounding_box()==before
            page.get_by_role('button',name='Uložit frontu jako playlist').click()
            dialog.get_by_label('Název playlistu').fill('Saved queue')
            dialog.get_by_role('button',name='Uložit playlist').click()
            dialog.get_by_role('alert').get_by_text('Název již existuje',exact=True).wait_for()
            dialog.get_by_role('button',name='Zrušit').click()
            page.get_by_role('link',name='Přehled',exact=True).click()
            page.locator('.s-stats').wait_for()
            page.get_by_role('link',name='Playlisty',exact=True).click()
            lists=page.get_by_role('complementary',name='Moje playlisty')
            lists.get_by_placeholder('Hledat playlist').fill('saved')
            lists.get_by_text('Saved queue',exact=True).click()
            items=page.locator('.playlist-rows tbody tr')
            items.nth(1).wait_for()
            assert items.count()==3
            before=items.locator('td:nth-child(2)').all_inner_texts()
            assert not page.get_by_role('button',name='Uložit pořadí').count()
            assert not page.locator('.playlist-rows tr[draggable=true]').count()
            with page.expect_response(lambda r:'/studio/playlists/' in r.url and 'desc=true' in r.url and r.status==200):
                page.locator('.playlist-rows thead').get_by_text('Skladba').click()
            items.nth(2).wait_for()
            assert items.locator('td:nth-child(2)').all_inner_texts()==before[::-1]
            # Playlist menu action from the listening catalog, independent of player availability.
            page.get_by_role('link',name='Knihovna',exact=True).click()
            page.locator('aside').get_by_text('Skladby',exact=True).click()
            direct=page.get_by_role('button',name=re.compile(r'^Fronta · Track '))
            direct.first.wait_for()
            direct.first.click()
            page.get_by_role('group',name='Operace fronty').get_by_text('Přidat do playlistu').click()
            picker=page.get_by_role('dialog',name='Přidat výběr do playlistu')
            picker.get_by_label('Playlist',exact=True).select_option(label='Saved queue (3)')
            with page.expect_response(lambda r:r.url.endswith('/batch') and r.status==200) as appended:
                picker.get_by_role('button',name='Přidat výběr').click()
            payload=appended.value.request.post_data_json
            assert payload['action']=='add' and len(payload['ids'])==1,payload
            page.get_by_role('link',name='Nástroje',exact=True).click()
            page.locator("aside").get_by_text("Nástroje",exact=True).click()
            page.locator('.task-grid').wait_for()
            assert page.locator('.task-grid button').count()==7
            assert 'Import alb' in page.locator('.task-grid button').first.inner_text()
            # Non-empty history: verify actual column geometry, including the day separator.
            def history_fixture(route):
                route.fulfill(json={"total":1,"items":[{"id":"2","event_id":"history-fixture","name":"Long fixture track title","artist":"Fixture artist","album":"Fixture album","duration":180,"elapsed":28,"ended":1766620800,"player":"Osiris","reason":"change","codec":"FLAC","dr":"6","track":3}]})
            page.route("**/studio/catalog?**view=history**",history_fixture)
            page.get_by_role('link',name='Historie',exact=True).click()
            page.locator('aside').get_by_text('Historie',exact=True).click()
            row=page.locator(".s-history-table tbody tr:not(.day-row)").first
            row.wait_for()
            assert row.locator("td").count()==9
            header=page.locator(".s-history-table thead th")
            for i in range(9):
                h=header.nth(i).bounding_box()
                b=row.locator("td").nth(i).bounding_box()
                assert h and b and abs(h["x"]-b["x"])<3 and abs(h["width"]-b["width"])<3,(i,h,b)
            assert row.bounding_box()["height"]<120
            assert row.locator("td").nth(1).bounding_box()["width"]>150
            day=page.locator(".s-history-table .day-row td")
            assert day.bounding_box()["width"]>=row.bounding_box()["width"]-3
            page.unroute("**/studio/catalog?**view=history**")
            # No real player: verify direct handoff to an active target and automatic selection.
            source = {"id":"save-fixture","slug":"save-fixture","name":"Source","online":True}
            target = {"id":"target","slug":"target","name":"Target","online":True}
            sent = []
            source_state = ["play"]
            def transfer(route):
                sent.append(route.request.post_data_json)
                route.fulfill(json={"ok":True})
            page.route("**/api/v1/players",lambda r:r.fulfill(json=[source,target]))
            page.route("**/players/save-fixture/now-playing",lambda r:r.fulfill(json={
                "online":True,"mpd":"ok","state":source_state[0],"revision":7,"cursor":0,
                "total":3,"mode":"sequential","track":app.state.store.queue("save-fixture")["items"][0]}))
            page.route("**/players/target/status",lambda r:r.fulfill(json={
                **target,"state":"play","mpd":"ok","queue_total":4,"queue_revision":9}))
            page.route("**/players/save-fixture/transfer",transfer)
            page.goto(f'http://127.0.0.1:{sock.getsockname()[1]}/?player=save-fixture')
            assert not page.get_by_role("button",name="Přesunout",exact=True).count()
            page.wait_for_function("document.title.startsWith('▶')")
            expect(page.locator(".zone summary .player-state")).to_have_attribute("aria-label","Hraje")
            expect(page.get_by_label("Cílový přehrávač",exact=True).locator("option").first).to_have_text("Přesunout · nahradí frontu cíle")
            assert page.locator("link[rel=icon]").count()==1
            actions=page.locator(".queue-head-actions")
            actions.get_by_role("button",name="100 náhodných skladeb").wait_for()
            assert actions.locator("button").count()==3
            assert actions.locator("svg text").text_content()=="100"
            # GUI-08: failed edit remains visible after authoritative queue reload.
            def failed_edit(route):
                if route.request.method=="POST":
                    route.fulfill(status=409,json={"detail":"Fixture edit conflict"})
                else:
                    route.continue_()
            queue_pattern="**/players/save-fixture/queue*"
            page.route(queue_pattern,failed_edit)
            remove=page.locator('[data-queue-position="1"]').get_by_role("button",name=re.compile("^Odstranit z fronty:"))
            expect(remove).to_be_enabled()
            remove.click()
            warning=page.get_by_role("alert").filter(has_text="Fixture edit conflict")
            expect(warning).to_be_visible()
            expect(remove).to_be_enabled()
            expect(warning).to_be_visible()
            assert "Obnovuji" not in warning.inner_text()
            warning.get_by_role("button",name="Zavřít upozornění fronty").click()
            expect(warning).to_have_count(0)
            page.unroute(queue_pattern,failed_edit)
            seeks=[]
            page.route("**/info/*/track",lambda r:r.fulfill(json={"rows":[
                {"language":"cs","data":{"translation":"Volný překlad"}},
                {"language":"en","data":{"lyrics":"[00:00]First line\n[00:04]Second line\n[00:10]Third line\n[01:10]Final line"}}]}))
            def seek(route):
                seeks.append(route.request.post_data_json)
                route.fulfill(json={"ok":True})
            page.route("**/players/save-fixture/transport",seek)
            page.get_by_role("button",name="Text",exact=True).click()
            page.get_by_text("Final line",exact=True).wait_for()
            page.get_by_label("Zobrazení textu").select_option("both")
            assert page.get_by_text("Volný překlad").get_attribute("aria-current") is None
            page.get_by_role("button",name="Pozastavit sledování").click()
            page.get_by_role("button",name="Zpět na aktuální řádek").click()
            page.get_by_text("Second line",exact=True).click()
            page.wait_for_timeout(150)
            assert seeks==[{"action":"seek","position":4}],seeks
            questions=[]
            def unexpected(dialog):
                questions.append(dialog.message)
                dialog.dismiss()
            page.on("dialog",unexpected)
            page.get_by_label("Cílový přehrávač",exact=True).select_option("target")
            page.wait_for_url("**/?player=target")
            assert page.locator('.zone summary').get_attribute('data-slug')=="target"
            assert not questions,questions
            assert sent==[dict(target_id="target",source_revision=7,target_revision=9,
                               entry_id="save-a",state="play")],sent
            source_state[0]="stop"
            page.goto(f'http://127.0.0.1:{sock.getsockname()[1]}/?player=save-fixture')
            page.get_by_label("Cílový přehrávač",exact=True).select_option("target")
            page.wait_for_url("**/?player=target")
            assert page.locator('.zone summary').get_attribute('data-slug')=="target"
            assert not questions,questions
            assert sent[-1]==dict(target_id="target",source_revision=7,target_revision=9,
                                  entry_id="save-a",state="stop"),sent
            # R-01/R-02: delayed paused state on a new mount never presents
            # "ready", then displays authoritative track DR and fits transport.
            source_state[0]="pause"
            held=[]
            def delayed_now(route):
                held.append(route)
            page.route("**/players/save-fixture/now-playing",delayed_now)
            page.goto(f'http://127.0.0.1:{sock.getsockname()[1]}/?player=save-fixture')
            expect(page.locator(".now h1")).to_have_text("Načítám přehrávač…")
            assert not page.get_by_text("Připraveno k přehrávání",exact=True).count()
            assert len(held)==1
            paused={"online":True,"mpd":"ok","state":"pause","revision":7,"cursor":0,
                    "total":3,"mode":"sequential","track":app.state.store.queue("save-fixture")["items"][0]}
            held[0].fulfill(json=paused)
            page.unroute("**/players/save-fixture/now-playing",delayed_now)
            expect(page.locator(".statusline")).to_contain_text("Pozastaveno")
            expect(page.locator(".audio-info")).to_contain_text("DR 11")
            original=page.viewport_size
            for width in (360,390):
                page.set_viewport_size(dict(width=width,height=844))
                for selector in (".transport",".timeline",".playback"):
                    assert page.locator(selector).evaluate("el=>el.scrollWidth<=el.clientWidth+1"),(selector,width)
                assert page.locator(".timeline input").evaluate("el=>el.getBoundingClientRect().right<=el.parentElement.getBoundingClientRect().right+1"),width
            page.set_viewport_size(original)
            # Errors and explicit offline responses cannot enable transport.
            route_pattern="**/players/save-fixture/now-playing"
            timeout_response=lambda r:r.fulfill(status=504,json={"detail":"synthetic timeout"})
            page.route(route_pattern,timeout_response)
            expect(page.locator(".statusline")).to_contain_text("Stav se nepodařilo obnovit")
            page.unroute(route_pattern,timeout_response)
            offline_response=lambda r:r.fulfill(json={**paused,"online":False,"track":None,"state":"stop"})
            page.route(route_pattern,offline_response)
            expect(page.locator(".now h1")).to_have_text("Přehrávač offline")
            page.unroute(route_pattern,offline_response)
            expect(page.locator(".statusline")).to_contain_text("Pozastaveno")
            # Player->Studio must follow the actual artist identity, not the
            # shared displayed text. The fixture never contacts a real player.
            with app.state.store.connect() as c:
                c.execute("INSERT INTO contributors VALUES('precise-artist','Artist 0')")
                c.execute("""INSERT INTO roles VALUES('2','artist','precise-artist',0)
                    ON CONFLICT(track_id,role,position) DO UPDATE SET person=excluded.person""")
            page.get_by_role("button",name="Interpret",exact=True).click()
            page.get_by_role("button",name="Otevřít ve Studiu",exact=True).click()
            expect(page.locator(".ws .ws-hero h1")).to_have_text("Artist 0")
            page.wait_for_function("history.state?.place?.path?.[0]?.id==='person:precise-artist'")
            assert len(sent)==2,sent
            assert not errors,errors
            from touch_browser import check_touch
            check_touch(browser)
            browser.close()
        finally:
            server.should_exit = True
            thread.join(5)


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        main(Path(tmp))
