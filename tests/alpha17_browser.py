"""Control-only acceptance checks. Reuse the ephemeral import smoke server."""
from pathlib import Path
import os
from playwright.sync_api import expect


def verify(browser,base,draft):
    page=browser.new_page()
    page.set_default_timeout(8000)
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.route('**/api/v1/players',lambda r:r.fulfill(json=[dict(id='mock',slug='mock',name='Mock',online=True)]))
    held=[]
    def hold(route):
        held.append(route)
    page.route('**/players/mock/now-playing',hold)
    page.route('**/players/mock/queue?*',lambda r:r.fulfill(json=dict(revision=1,total=0,cursor=0,mode='sequential',items=[])))
    page.goto(base+'/?player=mock')
    page.get_by_text('Zjišťuji stav…',exact=True).wait_for()
    assert not page.get_by_text('Offline',exact=True).count()
    page.unroute('**/players/mock/now-playing')
    for r in held:r.fulfill(json=dict(online=True,mpd='ok',state='stop',track=None,revision=1,total=0,cursor=0,mode='sequential'))
    page.route('**/players/mock/now-playing',lambda r:r.fulfill(json=dict(online=True,mpd='ok',state='stop',track=None,revision=1,total=0,cursor=0,mode='sequential')))
    sizes=[(390,844),(768,1024),(1024,768),(1280,720),(1366,768),(1600,900),(1920,1080)]
    def viewport(name,selector):
        for w,h in sizes:
            page.set_viewport_size(dict(width=w,height=h))
            page.wait_for_timeout(60)
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),(name,w)
            header=page.locator('header.top')
            assert header.evaluate('el=>el.scrollWidth<=el.clientWidth+1'),(name,w)
            if w<1024 and name!='import':
                header.locator('.compact-menu').click()
                expect(header.get_by_role('link')).to_have_count(8)
                for item in header.get_by_role('link').all():
                    b=item.bounding_box()
                    assert b and b['x']>=0 and b['x']+b['width']<=w+1,(name,w,b)
                header.locator('.compact-menu').click()
                if name=='player':
                    for label,target in [('Fronta','.queue-panel'),('Informace','.detail-panel'),('Přehrávání','.hero')]:
                        page.locator('.mobile-tabs').get_by_text(label,exact=True).click()
                        expect(page.locator(target)).to_be_visible()
            if name=='studio' and w<1280:
                for label,target in [('Strom','.ws-tree'),('Detail','.ws-inspector'),('Katalog','.ws-center')]:
                    page.locator('.ws-panes').get_by_text(label,exact=True).click()
                    expect(page.locator(target)).to_be_visible()
                    assert page.locator(target).evaluate('el=>el.getBoundingClientRect().right<=innerWidth+1')
            expect(page.locator(selector).first).to_be_visible()
            if os.environ.get('RESONETH_SCREEN_DIR'):
                page.screenshot(path=Path(os.environ['RESONETH_SCREEN_DIR'])/f'{name}-{w}.png')
    viewport('player','.hero')
    # Main Control palette, the same fixed dark surface for both OS preferences.
    for scheme in ['dark','light']:
        page.emulate_media(color_scheme=scheme)
        contrast=page.evaluate(r"""() => {
          const s=getComputedStyle(document.documentElement);
          function luminance(rgb){
            const [r,g,b]=rgb.match(/\d+/g).map(Number).map(n=>n/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4);
            return .2126*r+.7152*g+.0722*b;
          }
          return (luminance(s.color)+.05)/(luminance(s.backgroundColor)+.05);
        }""")
        assert contrast>4.5,contrast
    page.goto(base+'/studio')
    viewport('studio','.ws-center')
    page.goto(base+'/library')
    page.locator('aside').get_by_text('Skladby',exact=True).click()
    page.get_by_label('Hledat',exact=True).fill('Test')
    page.wait_for_function('history.state?.catalog?.loc.params.q==="Test"')
    page.reload()
    expect(page.get_by_label('Hledat',exact=True)).to_have_value('Test')
    page.locator('aside').get_by_text('Alba',exact=True).click()
    page.go_back()
    expect(page.get_by_label('Hledat',exact=True)).to_have_value('Test')
    page.go_forward()
    page.get_by_role('heading',name='Alba',exact=True).wait_for()
    page.goto(base+'/playlists')
    def create(name):
        page.get_by_role('button',name='Nový playlist').click()
        dialog=page.get_by_role('dialog',name='Playlist')
        dialog.get_by_label('Název').fill(name)
        dialog.get_by_role('button',name='Uložit',exact=True).click()
    create('First')
    page.get_by_role('heading',name='First',exact=True).wait_for()
    held.clear()
    def delay_refresh(route):
        if route.request.method=='GET':held.append(route)
        else:route.continue_()
    page.route('**/studio/playlists',delay_refresh)
    create('Second')
    page.get_by_text('Ukládám playlist…',exact=True).wait_for()
    page.wait_for_timeout(300)
    assert len(held)==1
    assert not page.get_by_role('heading',name='First',exact=True).count()
    page.unroute('**/studio/playlists')
    held.pop().continue_()
    page.get_by_role('heading',name='Second',exact=True).wait_for()
    page.reload()
    page.get_by_role('heading',name='Second',exact=True).wait_for()
    page.goto(base+'/history')
    page.get_by_role('heading',name='Historie',exact=True).first.wait_for()
    page.keyboard.press('Control+k')
    page.get_by_label('Hledat všude',exact=True).wait_for()
    page.keyboard.press('Escape')
    page.wait_for_url('**/history*')
    page.route('**/import/workspace',hold)
    held.clear()
    page.goto(base+'/tools?section=ingest')
    page.get_by_text('Zjišťuji dostupnost Workeru…').wait_for()
    assert not page.get_by_text('Import Worker není povolený',exact=True).count()
    page.wait_for_timeout(400)
    assert len(held)==1
    page.unroute('**/import/workspace')
    held[0].continue_()
    held.clear()
    page.route('**/drafts/*/preview',hold)
    page.locator('.import-drafts button').first.click()
    for _ in range(5):page.get_by_role('button',name='Pokračovat',exact=True).click()
    page.get_by_text('Sestavuji náhled…').first.wait_for()
    page.wait_for_timeout(600)
    assert len(held)==1
    held.pop().fulfill(status=504,body='Gateway Timeout')
    page.get_by_text('Zopakovat náhled',exact=True).click()
    page.wait_for_timeout(500)
    assert len(held)==1
    held.pop().continue_()
    expect(page.get_by_role('dialog').get_by_text('Importovat',exact=True)).to_be_disabled()
    viewport('import','.import-wizard')
    page.get_by_role('button',name='Zavřít',exact=True).click()
    page.get_by_role('button',name='Originály po importu').click()
    page.get_by_text('Žádné originály nečekají na rozhodnutí.').wait_for()
    assert not page.locator('.import-wizard').count()
    assert not errors,errors
    page.close()
    print('alpha.17: 21 viewport combinations, navigation, delayed status, 504 and blocked retry passed')
