import tempfile
import unittest
from pathlib import Path
from core.db import Store
from core.ingest_metadata import infer

def item(path,**tags):
    return dict(role='audio',selected=True,path='_nove/'+path,effective=tags.copy(),original=tags.copy())

class DraftMetadata(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.store=Store(Path(tmp.name)/'db')

    def test_explicit_folder_and_numeric_multidisc(self):
        rows=[item('Artist - Album (2001) [FLAC]/CD1/01.flac'),item('Artist - Album (2001) [FLAC]/CD2/01 - Named song.flac')]
        data=dict(kind='album',files=rows)
        infer(data,self.store,1)
        for i,row in enumerate(rows,1):
            t=row['effective']
            self.assertEqual((t['albumartist'],t['album'],t['artist'],t['date']),('Artist','Album','Artist','2001'))
            self.assertEqual((t['discnumber'],t['disctotal'],t['tracknumber'],t['tracktotal']),(str(i),'2','1','1'))
        self.assertNotIn('title',rows[0]['effective'])
        self.assertEqual(rows[1]['effective']['title'],'Named song')
        self.assertEqual(rows[0]['original'],{})

    def test_manual_conflicts_and_alias(self):
        self.store.execute("INSERT INTO genre_map(alias,main,sub,assigned) VALUES('alt rock','Rock','Alternative Rock',1)")
        rows=[item('Generic/01.flac',album='Different',artist='Guest',genre='Alt Rock'),
              item('Generic/02.flac',album='Other',artist='Other performer')]
        rows[1]['provenance']={'genre':{'source':'manual'}}
        data=dict(kind='album',files=rows)
        infer(data,self.store,1)
        self.assertEqual(rows[0]['effective']['genre'],'Alternative Rock')
        self.assertNotIn('genre',rows[1]['effective'])
        self.assertNotIn('albumartist',rows[0]['effective'])
        self.assertEqual(rows[1]['effective']['album'],'Other')
        self.assertEqual(rows[0]['original']['genre'],'Alt Rock')

    def test_bare_folder_and_missing_disc(self):
        rows=[item('Unknown/CD2/01.flac'),item('Unknown/02.flac')]
        infer(dict(kind='album',files=rows),self.store,1)
        self.assertNotIn('album',rows[0]['effective'])
        self.assertNotIn('artist',rows[0]['effective'])
        self.assertNotIn('discnumber',rows[1]['effective'])
        self.assertNotIn('disctotal',rows[0]['effective'])

    def test_various_artists_not_assigned_as_performer(self):
        row=item('Various Artists - Compilation/01.flac')
        data=dict(kind='album',files=[row]);infer(data,self.store,1)
        self.assertEqual(data['kind'],'compilation')
        self.assertEqual(row['effective']['albumartist'],'Various Artists')
        self.assertNotIn('artist',row['effective'])
