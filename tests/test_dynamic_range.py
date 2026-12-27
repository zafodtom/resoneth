import math
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from core.dr import Meter,album,tag_number
from core import dr_catalog
from core.main import create_app
from core.ingest import Ingest
from core.library import scan
from core.ingest_shared import file_hash
from worker.ingest import run_once
from worker.analysis import analyze

class TestRange(unittest.TestCase):
    def measure(self,samples,rate=10,channels=1):
        m=Meter(rate,channels)
        for x in samples:m.add(x)
        return m.finish()

    def test_reference_peaks_and_energy(self):
        # Ten blocks. Second peak 0.5. Top two mean energies (1 + 0.25)/30.
        r=self.measure([1]+[0]*29+([.5]+[0]*29)*9)
        self.assertAlmostEqual(r['db'],20*math.log10(.5/math.sqrt(1.25/30)))
        self.assertEqual((r['blocks'],r['used'],r['value']),(10,2,8))
        r=self.measure(([1]+[0]*29)*5)
        self.assertAlmostEqual(r['db'],10*math.log10(15))
        self.assertEqual(r['value'],12)

    def test_stereo_channels_and_incomplete_album(self):
        frames=[x for i in range(150) for x in (int(i%30==0),int(i%10==0))]
        r=self.measure(frames,channels=2)
        self.assertAlmostEqual(r['db'],5*math.log10(15*5))
        self.assertIsNone(album([dict(dynamic_range=r),{}])['value'])
        self.assertEqual(album([dict(dynamic_range=r)])['value'],r['value'])
        self.assertEqual(tag_number('DR08'),8)
        self.assertIsNone(tag_number('unknown'))

    def test_silence_short_and_tail(self):
        self.assertIsNone(self.measure([])['value'])
        self.assertIsNone(self.measure([0]*90)['value'])
        self.assertEqual(self.measure([1,0,0])['status'],'short')
        self.assertEqual(self.measure([1]*31)['blocks'],2)
        self.assertIsNone(self.measure([1]+[0]*89)['value'])
        self.assertEqual(self.measure([1]*90)['value'],0)
        with self.assertRaises(ValueError):self.measure([1],channels=2)

    @unittest.skipUnless(shutil.which('ffmpeg'),'ffmpeg unavailable')
    def test_catalog_restart_and_audio_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);music=root/'music';folder=music/'Artist'/'Release';folder.mkdir(parents=True)
            req=root/'requests';res=root/'results';req.mkdir();res.mkdir()
            path=folder/'1.flac'
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','aevalsrc=if(eq(mod(n\\,24000)\\,0)\\,0.5\\,0):s=8000:d=9','-c:a','flac',str(path)],check=True)
            before=file_hash(path)
            a=analyze(path)
            self.assertEqual(a['dynamic_range']['value'],41)
            app=create_app(root/'db',music)
            engine=app.state.ingest;engine.requests=req;engine.results=res
            store=engine.store
            def fixture(f,rel):
                return dict(title='Track',artist='Artist',album='Release',album_artist='Artist',genre='Test',
                    track=1,disc=1,duration=9,sample_rate=8000,bits=24,channels=1,codec='FLAC',dr='07',album_dr='08')
            store.execute("INSERT INTO jobs(id,state,started) VALUES('fixture','running',1)")
            scan(store,music,'fixture',read=fixture)
            rid=store.one('SELECT id FROM releases')['id']
            run_once(music,req,res)
            client=TestClient(app,headers={'X-Resoneth':'1'})
            url='/api/v1/import/dr'
            self.assertEqual(client.get(url+'?q=artist').json()['items'][0]['id'],rid)
            self.assertEqual(client.post(url+'/'+rid+'/start',json={}).status_code,200)
            engine.tick()
            dr_catalog.control(engine,rid,'pause')
            run_once(music,req,res)
            engine=Ingest(store,music,req,res)
            engine.tick()
            self.assertEqual(dr_catalog.status(engine)['state'],'paused')
            dr_catalog.control(engine,rid,'resume');engine.tick()
            self.assertEqual(dr_catalog.status(engine)['state'],'completed')
            result=client.get(url+'/'+rid).json()
            self.assertEqual(result['album']['value'],41)
            self.assertEqual(result['tracks'][0]['dr'],'07')
            self.assertEqual(result['tracks'][0]['album_dr'],'08')
            self.assertEqual(file_hash(path),before)
            store.execute("UPDATE sources SET digest='other'")
            self.assertIsNone(dr_catalog.results(engine,rid)['album']['value'])
