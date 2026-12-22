import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image

from core import ambient
from core.main import create_app
from resoneth_touch.client import Core


class AmbientTest(unittest.TestCase):
    def test_crop_license_history_and_network_limits(self):
        image = io.BytesIO()
        Image.new("RGB", (1280,720)).save(image, "PNG")
        def page(id, license):
            return dict(pageid=id,title="File:Lake.jpg",imageinfo=[dict(
                mime="image/png",thumburl="https://thumb.wikimedia.org/p",
                width=1280,height=720,extmetadata=dict(
                    LicenseShortName={"value":license},Artist={"value":"<b>Anna</b>"},
                    LicenseUrl={"value":"https://creativecommons.org/licenses/by/4.0/"}))])
        pages = {"a":page(1,"CC BY 4.0"),"b":page(2,"unknown"),"c":page(3,"CC BY 4.0")}
        with patch.object(ambient,"download",side_effect=[json.dumps(dict(query=dict(pages=pages))),image.getvalue()]):
            meta, data = ambient.select(0,[1])
        self.assertEqual((meta["page"],meta["author"]),(3,"Anna"))
        self.assertEqual(Image.open(io.BytesIO(data)).size,(800,480))
        with self.assertRaises(ValueError):
            ambient.download("https://thumb.wikimedia.org.example.org/a",32)
        with self.assertRaises(OSError):
            ambient.prepare(b"not an image")

    def test_settings_isolation_rotation_restart_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = create_app(Path(tmp)/"db.sqlite",tmp)
            players = app.state.players
            def path(name):
                return "/api/v1/players/"+players.pair(players.issue_code()["code"],name)["id"]+"/ambient"
            url, other = path("A"), path("B")
            calls = []
            def fake(index, history):
                calls.append((index,history))
                return dict(page=index+1,id="slide",created=1), b"jpeg"
            with TestClient(app,headers={"X-Resoneth":"1"}) as client, patch.object(ambient,"select",fake):
                self.assertEqual(client.get(url).json()["status"],"off")
                self.assertEqual(client.put(url,json={"idle":0}).status_code,422)
                self.assertEqual(client.put(url,json={"enabled":True}).status_code,200)
                self.assertEqual(client.get(other).json()["status"],"off")
                self.assertEqual(client.get(url).json()["status"],"loading")
                self.assertEqual(client.get(url+"/slide").content,b"jpeg")
                self.assertEqual(client.get(url+"/wrong").status_code,404)
                self.assertEqual(client.get(url).json()["photo"]["page"],1)
                self.assertEqual(calls,[(0,[])])
            for i in [1,2,0]:
                with patch.object(ambient,"select",fake), TestClient(create_app(Path(tmp)/"db.sqlite",tmp)) as client:
                    client.get(url)
                    self.assertEqual(calls[-1][0],i)
            with patch.object(ambient,"select",side_effect=TimeoutError), TestClient(create_app(Path(tmp)/"db.sqlite",tmp)) as client:
                client.get(url)
                self.assertEqual(client.get(url).json()["status"],"error")
                self.assertEqual(client.get(url+"/slide").content,b"jpeg")

    def test_sokar_cache_survives_core_outage(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"slide.json"
            config = dict(id="1"*32,core_url="http://localhost")
            digest = hashlib.sha256(b"image").hexdigest()
            data = json.dumps(dict(photo=dict(id=digest))).encode()
            core = Core(config,path)
            with patch.object(core,"request",side_effect=[(200,"application/json",data),(200,"image/jpeg",b"image")]):
                core.route("/ambient",None)
            core = Core(config,path)
            with patch.object(core,"request",side_effect=TimeoutError):
                self.assertEqual(core.route("/ambient",None)[2],data)
                self.assertEqual(core.route("/photo/"+digest,None)[2],b"image")
                self.assertEqual(core.route("/photo/anything",None)[0],404)
