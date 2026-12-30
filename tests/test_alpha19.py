"""Synthetic catalog contracts, including the 14/11 discrepancy and disc roots."""
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from fastapi.testclient import TestClient
from core.main import create_app
from core.ingest_external import compare
from core.albums import location
import test_alpha18


class CatalogEditor(unittest.TestCase):
    def setUp(self):
        fixture=test_alpha18.Alpha18()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        fixture.legacy(False)
        self.app=create_app(fixture.db,fixture.root)
        self.api=TestClient(self.app,headers={'X-Resoneth':'1'})
        self.store=self.app.state.ingest.store
        album=self.store.one("SELECT album_id FROM catalog WHERE track_id='0'")['album_id']
        self.store.execute("INSERT INTO external_links VALUES('release',?,'Discogs','42','manual',1)",(album,))
        self.url='/api/v1/studio/editor/'+album
        self.draft=self.api.get(self.url).json()
        self.rev=self.draft['revision']

    def save(self,changes,**kwargs):
        return self.api.put(self.url,json=dict(changes=changes,revision=self.rev,**kwargs))

    def test_scoped_transaction_and_stale(self):
        before=[self.store.all('SELECT * FROM '+table) for table in ('history','preferences','playlist_items','queue_entries')]
        r=self.save({'0':{'title':'New','label':'Test'},'1':{'artist':'Guest'}})
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(self.save({'1':{'title':'Stale'}}).status_code,409)
        self.assertEqual(self.store.all('SELECT id,title FROM tracks ORDER BY id'),
                         [dict(id='0',title='New'),dict(id='1',title='A'),dict(id='2',title='B')])
        self.assertEqual(before,[self.store.all('SELECT * FROM '+table) for table in ('history','preferences','playlist_items','queue_entries')])

    def test_failed_batch_rolls_back(self):
        for bad in [{'2':{'artist':'Out'}},{'0':{'album':'Split'}},{'1':{'discnumber':'1'}},
                    {'0':{'date':'20'}},{'1':{'dr':'1'}}]:
            self.assertIn(self.save(bad,kind='soundtrack').status_code,(409,422))
            self.assertEqual(self.api.get(self.url).json(),self.draft)

    def test_preview_identity_separate_from_changes(self):
        manager=SimpleNamespace(adapters={'Discogs':True},attempt=lambda p,a,q:SimpleNamespace(
            state='ready',retry=0,value=[dict(external_id='45',name='Record',country='US')] if a=='release'
            else dict(name='Record',positions=[dict(title='Z',disc=1,track=1,seconds=100)])))
        with patch.object(self.app.state.ingest,'manager',manager):
            search=self.api.post(self.url+'/external',json=dict(revision=self.rev,provider='Discogs')).json()
            link=dict(token=search['token'],external_id='45')
            info=self.api.post(self.url+'/external/detail',json=dict(revision=self.rev,**link)).json()
            self.assertEqual(len(info['local']),2)
            self.assertTrue(info['local'][0]['strong'])
            self.assertEqual(self.save({},links=[link]).status_code,409)
            self.assertEqual(self.save({},links=[dict(link,replace=True)]).status_code,200)
            self.assertEqual(self.store.one("SELECT title FROM tracks WHERE id='0'")['title'],'Z')

    def test_disc_roots(self):
        def root(p):return location(dict(path=p,disc=0))[0]
        self.assertEqual(root('X/Record/CD1/a.flac'),root('X/Record/CD2/b.flac'))
        self.assertNotEqual(root('X/Record/CD1/a.flac'),root('X/Other/CD2/b.flac'))

    def test_bonus_and_uncertain(self):
        local=[dict(path=str(i),role='audio',selected=True,effective=dict(title=str(i),tracknumber=str(i))) for i in range(1,15)]
        remote=[dict(disc=1,track=i,title=str(i)) for i in range(1,12)]
        remote[2]['title']='different'
        result=compare(local,remote)
        self.assertEqual([r['index'] for r in result],list(range(11))+[None]*3)
        self.assertFalse(result[2]['strong'])
