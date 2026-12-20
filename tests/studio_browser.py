"""Integration smoke test against built Control, temporary v1 data and local Core only."""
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
    tab('Playlisty')
    page.get_by_placeholder('Nový playlist').fill('Selection')
    hit('Vytvořit')
    page.get_by_text('Uloženo').wait_for()
    tab('Interpreti')
    page.locator('.s-tiles button').first.click()
    page.locator('.s-cover').first.click()
    page.get_by_role('heading',name='Vydání').wait_for()
    page.locator('.s-cover').first.click()
    page.locator('.s-title').first.click()
    hit('Líbí')
    page.locator('[aria-pressed=true]').wait_for()
    hit('Přidat do playlistu')
    page.get_by_text('Přidáno do playlistu Selection').wait_for()
    hit('Zavřít')
    tab('Playlisty')
    page.locator('.s-title').first.wait_for()
    hit('Odebrat')
    page.get_by_text('Žádné položky.').wait_for()
    tab('Alba')
    hit('Seznam')
    hit('Další stránka')
    page.get_by_text('37–72 / 100').first.wait_for()
    page.set_viewport_size({'width':390,'height':844})
    assert page.evaluate('document.body.scrollWidth <= innerWidth')
    tab('Skladby')
    page.get_by_placeholder('Hledat v knihovně').fill('Track 999')
    page.get_by_text('1–1 / 1',exact=True).wait_for()
    tab('Indexace')
    page.get_by_role('checkbox').check()
    page.get_by_text('Uloženo').wait_for()
    page.reload()
    tab('Indexace')
    page.locator('input[type=checkbox]:checked').wait_for()
    tab('Zařízení')
    hit('Vytvořit párovací kód')
    page.locator('.pair-code').wait_for()


def main(root):
    path = root/'demo.sqlite'
    c = sqlite3.connect(path)
    c.executescript(SCHEMA+'PRAGMA user_version=1;')
    c.executemany("INSERT INTO tracks VALUES("+','.join('?'*19)+")",(
        (str(i),f'Artist {i//100}/Album {i//10}/{i}.flac',f'Track {i}',f'Artist {i//100}',
         f'Album {i//10}',f'Artist {i//100}','Rock',1,i%10+1,158,44100,16,2,'FLAC','11','12',None,1,1)
        for i in range(1000)))
    c.commit()
    c.close()
    app = create_app(path,root,Path.cwd()/'control/dist')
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
            browser = pw.chromium.launch(executable_path=shutil.which('google-chrome'))
            page = browser.new_page()
            errors = []
            page.on('pageerror',lambda error:errors.append(str(error)))
            page.set_default_timeout(10000)
            page.goto(f'http://127.0.0.1:{sock.getsockname()[1]}/studio')
            check(page)
            assert not errors,errors
            browser.close()
        finally:
            server.should_exit = True
            thread.join(5)


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        main(Path(tmp))
