import unittest
from unittest.mock import patch
from core.metadata_adapters import discogs,audiodb,itunes

class VerifyLinks(unittest.TestCase):
    def test_discogs_exact_id(self):
        with patch('core.metadata_adapters.request_json',return_value={'id':123}) as request:
            self.assertEqual(discogs('test')('verify',dict(kind='album',external_id='123')).state,'ready')
            self.assertIn('/masters/123',request.call_args.args[1])
            self.assertEqual(discogs('test')('verify',dict(kind='album',external_id='124')).state,'invalid')
    def test_audiodb_exact_id(self):
        with patch('core.metadata_adapters.request_json',return_value={'album':[{'idAlbum':'123'}]}):
            self.assertEqual(audiodb('verify',dict(kind='album',external_id='123')).state,'ready')
            self.assertEqual(audiodb('verify',dict(kind='album',external_id='124')).state,'missing')

    def test_audiodb_release_uses_exact_album_id(self):
        with patch('core.metadata_adapters.request_json',return_value={'album':[{'idAlbum':'777'}]}):
            self.assertEqual(audiodb('verify',dict(kind='release',external_id='777')).state,'ready')
            self.assertEqual(audiodb('verify',dict(kind='release',external_id='778')).state,'missing')

    def test_itunes_exact_collection_id(self):
        body={'results':[{'wrapperType':'collection','collectionId':123}]}
        with patch('core.metadata_adapters.request_json',return_value=body) as request:
            self.assertEqual(itunes('verify',dict(kind='release',external_id='123')).state,'ready')
            self.assertEqual(itunes('verify',dict(kind='release',external_id='124')).state,'missing')
            self.assertIn('/lookup',request.call_args.args[1])
            self.assertEqual(itunes('verify',dict(kind='release',external_id='bad')).state,'invalid')
