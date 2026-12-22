import unittest
from unittest.mock import patch
from core.metadata_adapters import musicbrainz, discogs
from core.metadata_manager import MetadataManager

class ProviderIntegration(unittest.TestCase):
    def test_fallback_preserves_musicbrainz_uniqueness(self):
        from core.communication import Temporary
        row = dict(artist='ABBA',album_artist='ABBA',album='Arrival')
        with patch('core.metadata_adapters.request_json',return_value=__import__('core.metadata_manager',fromlist=['Result']).Result('temporary',retry=30)), patch('core.providers.search',return_value=([{'mbid':'example','name':'Arrival'}],True)):
            manager=MetadataManager({'Discogs':discogs('test'),'MusicBrainz':musicbrainz},{'Discogs':30,'MusicBrainz':30})
            results=dict(manager.search(['Discogs','MusicBrainz'],'release',row))
            self.assertEqual(results['Discogs'].state,'temporary')
            self.assertEqual(results['MusicBrainz'].state,'review')
            self.assertTrue(results['MusicBrainz'].value[0]['unique'])
            self.assertEqual(manager.attempt('Discogs','release',row).state,'waiting')
