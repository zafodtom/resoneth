"""PYTHONPATH=. python tests/bench_alpha18_browser.py after Control build; synthetic render timings, no live services."""
import tempfile,threading,socket,time,statistics,shutil
from bench_alpha17 import seed
from core.main import create_app
import uvicorn
from playwright.sync_api import sync_playwright
from pathlib import Path
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp);music=root/'music';music.mkdir()
    app=create_app(root/'db',music,Path.cwd()/'control/dist')
    seed(app.state.store)
    # Represent real role identities in this render benchmark.
    with app.state.store.connect() as c:
        c.execute("INSERT INTO contributors SELECT DISTINCT 'p-'||artist,artist FROM tracks")
        c.execute("INSERT INTO roles SELECT id,'artist','p-'||artist,0 FROM tracks")
        c.execute("INSERT INTO roles SELECT id,'album_artist','p-'||album_artist,0 FROM tracks")
    server=uvicorn.Server(uvicorn.Config(app,log_level='error'))
    with socket.socket() as sock,sync_playwright() as pw:
        sock.bind(('127.0.0.1',0))
        thread=threading.Thread(target=server.run,kwargs={'sockets':[sock]},daemon=True);thread.start()
        for _ in range(200):
            if server.started:break
            time.sleep(.05)
        base='http://127.0.0.1:'+str(sock.getsockname()[1])
        browser=pw.chromium.launch(executable_path=shutil.which('google-chrome') or shutil.which('chromium'))
        page=browser.new_page(viewport={'width':1366,'height':768})
        page.set_default_timeout(12000)
        page.goto(base+'/library?section=tracks')
        page.locator('.s-table tbody tr').first.wait_for()
        for kind,selector in [('tracks','.s-table tbody tr'),('albums','.s-tiles article'),('artists','.s-tiles article')]:
            times=[];ttfb=[]
            for _ in range(4):
                a=time.perf_counter()
                page.goto(base+'/library?section='+kind)
                page.locator(selector).first.wait_for()
                times.append((time.perf_counter()-a)*1000)
                timing=page.evaluate('''() => performance.getEntriesByType("resource").find(r=>r.name.includes("/studio/catalog?") && r.name.includes("view="+new URLSearchParams(location.search).get("section")))?.toJSON()''')
                if timing:ttfb.append(round(timing["responseStart"]-timing["requestStart"],1))
            print(kind,'navigate+first rendered row/card ms',[round(v,1) for v in times],'p50 warm',round(statistics.median(times[1:]),1),'catalog HTTP TTFB ms',ttfb,flush=True)
        for width,height in ((360,844),(390,844),(768,1024),(1024,768),(1280,720),(1366,768),(1440,900),(1600,900),(1920,1080)):
            page.set_viewport_size(dict(width=width,height=height))
            for route in ('/overview','/library?section=albums','/'):
                page.goto(base+route)
                page.locator('.top').wait_for()
                page.wait_for_timeout(350)
                dims=page.evaluate('({width:innerWidth,scroll:document.documentElement.scrollWidth})')
                print('layout',width,route,dims,flush=True)
                assert dims['scroll']<=dims['width']+1,(route,dims)
        browser.close();server.should_exit=True;thread.join(10)
