"""Isolated UI smoke for the alpha.14 import workspace; no real media or providers."""
import os
import socket
import shutil
import tempfile
import threading
import time
from pathlib import Path
from unittest.mock import patch
import uvicorn
from playwright.sync_api import sync_playwright
from core.main import create_app
from test_ingest import tags

def check(root):
    music=root/'music';incoming=music/'_nove'/'fixture';incoming.mkdir(parents=True)
    (incoming/'01.flac').write_bytes(b'fixture only')
    from PIL import Image
    for name,color in [('front',68),('copy',68),('variant',69),('back',170)]:
        Image.new('RGB',(100,100),(color,color,color)).save(incoming/(name+'.jpg'))
    # More than a screenful of attachments, with variable source aspect ratios.
    for i in range(20):
        (incoming/f'booklet-{i:02}.pdf').write_bytes(b'%PDF-1.4 synthetic booklet')
    app=create_app(root/'core.sqlite',music,Path.cwd()/'control/dist')
    engine=app.state.ingest
    engine.discover()
    engine.store.execute('UPDATE import_drafts SET stable_since=0')
    with patch('core.ingest.read_tags',tags):engine.discover()
    draft=engine.list()[0]
    assert draft['state']=='draft'
    fixture=engine.draft(draft['id'])
    from worker.ingest import analyze_request
    for item in fixture['payload']['files']:
        if item['role']=='artwork':
            request=dict(files=[dict(source=item['path'],size=item['size'],mtime_ns=item['mtime_ns'])])
            item['analysis']=analyze_request(music,request)['files'][0]
    audio_index=next(i for i,f in enumerate(fixture['payload']['files']) if f['role']=='audio')
    engine.save(fixture,fixture['payload'],'draft')
    server=uvicorn.Server(uvicorn.Config(app,log_level='warning'))
    with socket.socket() as sock,sync_playwright() as pw:
        sock.bind(('127.0.0.1',0))
        thread=threading.Thread(target=server.run,kwargs={'sockets':[sock]},daemon=True);thread.start()
        try:
            for _ in range(100):
                if server.started:break
                time.sleep(.05)
            assert server.started
            browser=pw.chromium.launch(executable_path=shutil.which('google-chrome') or shutil.which('chromium'))
            page=browser.new_page(viewport={'width':1200,'height':800})
            errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
            page.goto(f'http://127.0.0.1:{sock.getsockname()[1]}/tools')
            card=page.locator('.task-grid button').first
            assert 'Import alb' in card.inner_text()
            card.click()
            page.locator('.import-drafts button').first.click()
            dialog=page.get_by_role('dialog',name='Import alba')
            step=dialog.get_by_role('button',name='Pokračovat',exact=True)
            dialog.get_by_text('1 / 7 · Obsah importu').wait_for()
            dialog.get_by_role('button',name='Zrušit výběr skladeb').click()
            assert step.is_disabled()
            dialog.get_by_role('button',name='Vybrat všechny skladby').click()
            assert dialog.get_by_role('checkbox',name='Importovat').is_checked()
            step.click()
            dialog.get_by_text('2 / 7 · Album a metadata').wait_for()
            page.locator('.import-fields').get_by_label('Album',exact=True).fill('Edited fixture')
            page.wait_for_function("document.querySelector('.import-fields input') !== null")
            for _ in range(70):
                current=engine.draft(draft['id'])
                if current['payload']['files'][audio_index]['effective']['album']=='Edited fixture':break
                time.sleep(.1)
            assert engine.draft(draft['id'])['payload']['files'][audio_index]['effective']['album']=='Edited fixture'
            step.click()
            table=page.locator('.import-table')
            assert table.get_by_role('textbox',name='Název').input_value()=='Tone'
            table.get_by_role('checkbox',name='Upravit').check()
            assert table.get_by_role('checkbox',name='Importovat').count()==0
            table.get_by_role('button',name='Detail').click()
            detail=page.get_by_role('dialog',name='Detail skladby')
            page.set_viewport_size(dict(width=390,height=844))
            assert detail.evaluate('e=>e.scrollWidth<=e.clientWidth+1')
            evidence=os.getenv('RESONETH_UI_EVIDENCE')
            if evidence:
                Path(evidence).mkdir(parents=True,exist_ok=True)
                page.screenshot(path=Path(evidence)/'import-detail-390.png')
            detail.get_by_label('Název',exact=True).fill('Cancelled name')
            detail.get_by_role('button',name='Zrušit',exact=True).click()
            assert table.get_by_role('textbox',name='Název').input_value()=='Tone'
            assert table.get_by_role('button',name='Detail').evaluate('e=>document.activeElement===e')
            step.click()
            page.get_by_text('Obaly a doprovodné materiály',exact=True).wait_for()
            assert page.locator('summary').filter(has_text='Možná duplicita').count()==1
            assert page.locator('summary').filter(has_text='2×').count()==1
            cards=page.locator('.import-artwork article')
            assert cards.count()>=24
            for width in (360,390,768,1440):
                page.set_viewport_size(dict(width=width,height=844))
                sizes=cards.locator('.import-thumb').evaluate_all('els=>els.map(e=>[e.clientWidth,e.clientHeight])')
                assert all(abs(w-h)<=2 and abs(w-sizes[0][0])<=2 for w,h in sizes), (width,sizes)
                assert dialog.evaluate('e=>e.scrollWidth<=e.clientWidth+1'),width
                labels=dialog.locator('.import-cover-policy>label').evaluate_all('els=>els.map(e=>{const r=e.getBoundingClientRect();return [r.left,r.top,r.right,r.bottom]})')
                assert len(labels)==3
                for i,(l,t,r,b) in enumerate(labels):
                    for ll,tt,rr,bb in labels[i+1:]:
                        assert r<=ll or rr<=l or b<=tt or bb<=t,(width,labels)
                if evidence and width in (360,1440):
                    page.screenshot(path=Path(evidence)/f'import-artwork-{width}.png')
            page.set_viewport_size(dict(width=1200,height=800))
            dialog.get_by_role('button',name='Zavřít',exact=True).click()
            page.get_by_role('button',name='Chybové úlohy').click()
            page.get_by_role('heading',name='Chybové úlohy').wait_for()
            page.get_by_role('button',name='Aktivní importy').click()
            page.locator('.import-drafts button').first.click()
            dialog.get_by_text('4 / 7 · Obaly a soubory').wait_for()
            step.click()
            dialog.get_by_text('5 / 7 · Dynamický rozsah').wait_for()
            assert not errors,errors
            from alpha17_browser import verify
            verify(browser,f'http://127.0.0.1:{sock.getsockname()[1]}',draft)
            browser.close()
        finally:
            server.should_exit=True;thread.join(5)

def publication():
    """Submit a real isolated preview through the wizard and retain the original."""
    from test_ingest import ImportFixture
    from worker.ingest import run_once
    from core.ingest_shared import file_hash
    from playwright.sync_api import expect
    case=ImportFixture()
    case.setUp()
    stop=threading.Event()
    try:
        draft,_=case.ready()
        original=file_hash(case.source)
        app=create_app(case.root/'db',case.music,Path.cwd()/'control/dist')
        engine=app.state.ingest
        engine.requests,engine.results=case.requests,case.results
        def worker():
            while not stop.wait(.15):run_once(case.music,case.requests,case.results)
        run_once(case.music,case.requests,case.results)
        server=uvicorn.Server(uvicorn.Config(app,log_level='warning'))
        with socket.socket() as sock,sync_playwright() as pw,patch('core.ingest.read_tags',tags):
            sock.bind(('127.0.0.1',0))
            thread=threading.Thread(target=server.run,kwargs={'sockets':[sock]},daemon=True)
            side=threading.Thread(target=worker,daemon=True)
            thread.start()
            side.start()
            try:
                for _ in range(100):
                    if server.started:break
                    time.sleep(.05)
                assert server.started
                browser=pw.chromium.launch(executable_path=shutil.which('google-chrome') or shutil.which('chromium'))
                page=browser.new_page(viewport={'width':1280,'height':800})
                errors=[]
                page.on('pageerror',lambda error:errors.append(str(error)))
                page.goto(f'http://127.0.0.1:{sock.getsockname()[1]}/tools?section=ingest')
                page.locator('.import-drafts button').first.click()
                dialog=page.get_by_role('dialog',name='Import alba')
                step=dialog.get_by_role('button',name='Pokračovat',exact=True)
                for _ in range(3):step.click()
                dialog.get_by_text('4 / 7 · Obaly a soubory').wait_for()
                page.reload()
                dialog.get_by_text('4 / 7 · Obaly a soubory').wait_for()
                step.click()
                step.click()
                publish=dialog.get_by_role('button',name='Importovat',exact=True)
                expect(publish).to_be_enabled(timeout=15000)
                assert not engine.store.one('SELECT 1 FROM import_jobs')
                # The workspace summary may straddle registration. A missing list
                # entry must never close a known job while its detail is available.
                gaps=[]
                def omit_from_summary(route):
                    response=route.fetch()
                    data=response.json()
                    gaps.append(True)
                    route.fulfill(response=response,json=dict(data,jobs=[],sources=[]))
                page.route('**/api/v1/import/workspace',omit_from_summary)
                publish.dblclick()
                dialog.get_by_text('7 / 7 · Dokončení').wait_for(timeout=45000)
                assert gaps
                page.unroute('**/api/v1/import/workspace',omit_from_summary)
                page.reload()
                dialog.get_by_text('7 / 7 · Dokončení').wait_for()
                assert engine.store.one('SELECT count(*) n FROM tracks')['n']==1
                assert file_hash(case.source)==original and len(engine.pending_sources())==1
                page.once('dialog',lambda d:d.accept())
                dialog.get_by_role('button',name='Ponechat originály').click()
                dialog.wait_for(state='hidden')
                assert not engine.pending_sources() and file_hash(case.source)==original
                assert not errors,errors
                browser.close()
            finally:
                stop.set()
                server.should_exit=True
                thread.join(5)
                side.join(5)
    finally:
        case.doCleanups()


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:check(Path(tmp))
    publication()
    print('Import workspace, F5, publication and keep originals passed')
