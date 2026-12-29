"""Isolated UI smoke for the alpha.14 import workspace; no real media or providers."""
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
            dialog.get_by_text('1 / 8 · Původní údaje').wait_for()
            step.click()
            dialog.get_by_text('2 / 8 · Externí zdroje').wait_for()
            step.click()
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
            assert table.get_by_role('checkbox',name='Importovat').is_checked()
            table.get_by_role('button',name='Detail').click()
            page.get_by_label('Název',exact=True).wait_for()
            step.click()
            page.get_by_text('Obaly a doprovodné materiály',exact=True).wait_for()
            assert page.locator('summary').filter(has_text='Možná duplicita').count()==1
            assert page.locator('summary').filter(has_text='2×').count()==1
            dialog.get_by_role('button',name='Zavřít',exact=True).click()
            page.get_by_role('button',name='Chybové úlohy').click()
            page.get_by_role('heading',name='Chybové úlohy').wait_for()
            page.get_by_role('button',name='Aktivní importy').click()
            page.locator('.import-drafts button').first.click()
            dialog.get_by_text('5 / 8 · Obaly a soubory').wait_for()
            step.click()
            dialog.get_by_text('6 / 8 · Dynamický rozsah').wait_for()
            assert not errors,errors
            from alpha17_browser import verify
            verify(browser,f'http://127.0.0.1:{sock.getsockname()[1]}',draft)
            browser.close()
        finally:
            server.should_exit=True;thread.join(5)

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:check(Path(tmp))
    print('Import workspace smoke passed')
