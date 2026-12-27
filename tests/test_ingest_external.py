import unittest
from core.ingest_external import compare
from core.edition_evidence import brainz_record,apple_record,discogs_record

def item(path,title='',disc='1',track='1',seconds=60):
    return dict(path=path,role='audio',selected=True,effective=dict(title=title,discnumber=disc,tracknumber=track),technical=dict(duration=seconds))

class ExternalMatchingTests(unittest.TestCase):
    def test_number_only_and_multidisc(self):
        remote=[dict(disc=1,track=1,title='One',seconds=60),dict(disc=2,track=1,title='Two',seconds=62)]
        self.assertEqual([x['index'] for x in compare([item('a'),item('b',disc='2')],remote)],[0,1])
    def test_conflict_and_duplicate(self):
        remote=[dict(disc=1,track=1,title='One',seconds=60)]
        self.assertIsNone(compare([item('a',seconds=120)],remote)[0]['index'])
        self.assertEqual([x['index'] for x in compare([item('a'),item('b')],remote)],[None,None])
    def test_title_and_duration_without_position(self):
        remote=[dict(disc=2,track=5,title='Česká píseň',seconds=60)]
        self.assertEqual(compare([item('a','Ceska pisen',track='')],remote)[0]['index'],0)
    def test_provider_evidence(self):
        mb=brainz_record({'country':'CZ','media':[{'tracks':[{'title':'Title','length':60000,'recording':{'id':'record','artist-credit':[{'name':'Guest'}]}}]}]})
        self.assertEqual(mb['positions'][0]['artist'],'Guest')
        self.assertEqual(mb['positions'][0]['external_id'],'record')
        mb=brainz_record({'media':[{'tracks':[{'title':'Song','recording':{'isrcs':['CZAAA2600001'],'relations':[{'type':'producer','artist':{'name':'Producer'}}]}}]}]})
        self.assertEqual(mb['positions'][0]['producer'],'Producer')
        self.assertEqual(mb['positions'][0]['isrc'],'CZAAA2600001')
        dc=discogs_record({'tracklist':[{'title':'Title','position':'2-1','duration':'1:00'}]})
        self.assertEqual(dc['positions'][0]['disc'],2)
        ap=apple_record({'collectionId':1,'trackCount':1},[{'wrapperType':'track','collectionId':1,'trackNumber':1,'trackName':'Title','artistName':'Guest'}])
        self.assertEqual(ap['positions'][0]['artist'],'Guest')
