import unittest
from unittest.mock import patch
from core import providers

def claim(qid,rank="normal"):
    return {"rank":rank,"mainsnak":{"datavalue":{"value":{"id":qid}}}}

class WikidataCandidateTests(unittest.TestCase):
    def test_only_type_compatible_results(self):
        hits={"search":[{"id":"Q1","label":"Example"},{"id":"Q2","label":"Example"},{"id":"Q3","label":"Example"}]}
        claims={"entities":{"Q1":{"claims":{"P31":[claim("Q7366")]}},
                            "Q2":{"claims":{"P31":[claim("Q5")]}},
                            "Q3":{"claims":{"P31":[claim("Q7366","deprecated")]}}}}
        with patch.object(providers,"get",side_effect=[hits,hits,claims]) as get:
            candidates=providers.wikidata_candidates("Example","track")
        self.assertEqual([x["id"] for x in candidates],["Q1"])
        self.assertEqual(get.call_count,3)
        self.assertFalse(providers.wikidata_type_matches({"claims":{}}, "track"))

    def test_search_distinguishes_catalog_editions(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from core.db import Store
        from core.library import search
        with TemporaryDirectory() as d:
            store=Store(Path(d)/"test.sqlite")
            with store.connect() as c:
                c.execute("INSERT INTO albums(id,title,artist) VALUES('a','Album','Artist')")
                for i,year in enumerate(("1999","2020")):
                    tid=f"t{i}"; rid=f"r{i}"
                    c.execute("INSERT INTO tracks(id,path,title,artist,album,album_artist,genre,disc,track,duration,codec,mtime_ns,size) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                              (tid,f"edition{i}/track.flac","Example","Artist","Album","Artist","Rock",1,1,140,"FLAC",1,1))
                    c.execute("INSERT INTO releases(id,album_id,folder) VALUES(?,?,?)",(rid,"a",f"edition{i}"))
                    c.execute("INSERT INTO catalog(track_id,release_id,issues,year,edition,compilation,soundtrack) VALUES(?,?,?,?,?,?,?)",
                              (tid,rid,"[]",year,f"Edition {i}",0,0))
            result=search(store,"Example",0,30)
            self.assertEqual(result["total"],2)
            self.assertEqual({(t["year"],t["edition"]) for t in result["items"]},{("1999","Edition 0"),("2020","Edition 1")})
