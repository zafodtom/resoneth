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

    def test_vector_meter_rounding_and_boundaries(self):
        try:import numpy as np
        except ImportError:self.skipTest('NumPy unavailable')
        from worker.analysis import pcm_block
        import struct
        samples=np.array([-(1<<23),-1,0,1,(1<<23)-1,400],dtype=np.int32)
        packed=b''.join(int(x).to_bytes(3,'little',signed=True) for x in samples)
        self.assertEqual(pcm_block(packed,3,2).flatten().tolist(),samples.tolist())
        rng=np.random.default_rng(42)
        for width in (2,3,4):
            for channels in (1,2,6):
                frames=rng.integers(-(1<<(8*width-1)),1<<(8*width-1),size=(1103,channels),dtype=np.int64).astype(np.float64)/(1<<(8*width-1))
                scalar=Meter(100,channels);vector=Meter(100,channels)
                for x in frames.flat:scalar.add(float(x))
                for start in range(0,len(frames),113):vector.add_frames(frames[start:start+113])
                a,b=scalar.finish(),vector.finish()
                self.assertEqual((a['value'],a['blocks'],a['used']),(b['value'],b['blocks'],b['used']))
                self.assertAlmostEqual(a['db'],b['db'],places=9)

    def test_reference_peaks_and_energy(self):
        # Ten blocks. Second peak 0.5. Top two mean energies (1 + 0.25)/30.
        r=self.measure([1]+[0]*29+([.5]+[0]*29)*9)
        self.assertAlmostEqual(r['db'],20*math.log10(.5/math.sqrt(1.25/30)))
        self.assertEqual((r['blocks'],r['used'],r['value']),(10,2,8))
        r=self.measure(([1]+[0]*29)*5)
        self.assertAlmostEqual(r['db'],10*math.log10(15))
        self.assertEqual(r['value'],12)

    def test_case_reference_group(self):
        # Equivalent duty cycles to the four tagged calibration FLACs.
        mono=self.measure([0,1,0,-1]*375,100)
        stereo=self.measure([x for i in range(3000) for x in (int(i%40<4),int(i%40==0))],100,2)
        variable=self.measure([(.8 if i<300 else .2) if i%25==0 else 0 for i in range(1900)],100)
        short=self.measure([int(i%50==0) for i in range(200)],100)
        readings=[mono,stereo,variable,short]
        self.assertEqual([x['value'] for x in readings],[0,10,11,14])
        self.assertEqual(variable['used'],1)
        self.assertAlmostEqual(variable['db'],10*math.log10(12.5))
        self.assertEqual(album([dict(dynamic_range=r) for r in readings])['value'],9)
        self.assertIsNone(album([dict(dynamic_range=dict(variable,method='resoneth-dr-v1'))])['value'])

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
        self.assertEqual(self.measure([1]+[0]*89)['value'],12)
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
            rid=store.one('SELECT id FROM albums')['id']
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
            # Cached measurement is also used on restart without another worker decode.
            request_count=len(list(req.glob('*.catalog_dr.json')))
            dr_catalog.control(engine,rid,'start');engine.tick()
            self.assertEqual(dr_catalog.status(engine)['reused'],1)
            self.assertEqual(len(list(req.glob('*.catalog_dr.json'))),request_count)
            from core.library import search
            self.assertEqual(search(store,'',0,10)['items'][0]['dr_source'],'resoneth-dr-v2')
            store.execute("UPDATE tracks SET dr=NULL,album_dr=NULL")
            displayed=search(store,'',0,10)['items'][0]
            self.assertEqual((displayed['dr'],displayed['album_dr'],displayed['dr_source']),('41','41','resoneth-dr-v2'))
            self.assertIsNone(store.one('SELECT dr FROM tracks')['dr'])
            self.assertEqual(dr_catalog.control(engine,rid,'start_missing')['total'],0)
            store.execute("UPDATE sources SET digest='other'")
            self.assertIsNone(dr_catalog.results(engine,rid)['album']['value'])

    @unittest.skipUnless(shutil.which('ffmpeg'),'ffmpeg unavailable')
    def test_global_missing_dr_batch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);music=root/'music';folder=music/'Artist'/'Release';folder.mkdir(parents=True)
            req=root/'requests';res=root/'results';req.mkdir();res.mkdir()
            path=folder/'1.flac'
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','sine=frequency=997:sample_rate=8000:duration=1','-c:a','flac',str(path)],check=True)
            before=file_hash(path)
            app=create_app(root/'db',music);engine=app.state.ingest;engine.requests=req;engine.results=res
            def fixture(f,rel):
                return dict(title='Track',artist='Artist',album='Release',album_artist='Artist',genre='Test',
                    track=1,disc=1,duration=1,sample_rate=8000,bits=16,channels=1,codec='FLAC',dr='',album_dr='')
            engine.store.execute("INSERT INTO jobs(id,state,started) VALUES('fixture','running',1)")
            scan(engine.store,music,'fixture',read=fixture)
            run_once(music,req,res)
            self.assertEqual(dr_catalog.control(engine,'all','start_missing')['total'],1)
            engine.tick();dr_catalog.control(engine,'all','pause');run_once(music,req,res)
            engine=Ingest(engine.store,music,req,res);engine.tick()
            self.assertEqual(dr_catalog.status(engine)['state'],'paused')
            dr_catalog.control(engine,'all','resume');engine.tick();engine.tick()
            self.assertEqual(dr_catalog.status(engine)['state'],'completed')
            self.assertEqual(dr_catalog.control(engine,'all','start_missing')['total'],0)
            self.assertEqual(file_hash(path),before)

    @unittest.skipUnless(shutil.which('ffmpeg'),'ffmpeg unavailable')
    def test_compare_tagged_copy_against_original(self):
        try:
            from mutagen.flac import FLAC
        except ImportError:self.skipTest('mutagen unavailable locally')
        import json,io
        from contextlib import redirect_stdout
        from scripts.dr_reference import compare
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);copies=root/'copies';copies.mkdir()
            path=root/'variable.flac'
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i',
                "aevalsrc='if(lt(t,3),0.8,0.2)*if(lt(mod(n,100),4),1,0)':s=44100:d=19",
                '-c:a','flac',str(path)],check=True)
            data={'tracks':[dict(file=path.name,sha256=file_hash(path))]}
            (root/'reference.json').write_text(json.dumps(data))
            copy=copies/path.name;shutil.copyfile(path,copy)
            f=FLAC(copy);f['dynamic range']=['11'];f['album dynamic range']=['11'];f.save()
            output=io.StringIO()
            with redirect_stdout(output):compare(root,None,'fixture',copies)
            self.assertIn('variable.flac Resoneth 11 reference 11',output.getvalue())
            self.assertIn('Album Resoneth 11 reference 11',output.getvalue())
            copy.write_bytes(copy.read_bytes()[:-1])
            with self.assertRaises(ValueError):compare(root,None,'fixture',copies)
