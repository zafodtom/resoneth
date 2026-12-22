import unittest
from core.matching import score_candidate


class CandidateMatchingTests(unittest.TestCase):
    def test_exact_album_with_missing_evidence_has_full_score_and_partial_coverage(self):
        score=score_candidate('album',{'album':'Record','album_artist':'Band','year':'2004','track_count':10},
                              {'name':'Record','credit':'Band'})
        self.assertEqual(score,{'score':100,'coverage':40,'matches':['interpret','název'],'conflicts':[],'confidence':'review','hard_conflicts':[]})

    def test_missing_values_are_not_conflicts(self):
        score=score_candidate('release',{'album':'Record','album_artist':'Band','year':'2004','track_count':10},
                              {'name':'Record'})
        self.assertEqual(score['score'],100)
        self.assertEqual(score['coverage'],20)
        self.assertEqual(score['conflicts'],[])

    def test_strong_contradictions_are_exposed(self):
        score=score_candidate('album',{'album':'Record','album_artist':'Band','year':'2004','track_count':10},
                              {'name':'Unrelated','credit':'Other Band','year':'1990','count':3})
        self.assertLess(score['score'],50)
        self.assertIn('název',score['conflicts'])
        self.assertIn('interpret',score['conflicts'])

    def test_artist_comparison_ignores_diacritics(self):
        score=score_candidate('artist',{'artist':'Žlutý Pes'},{'name':'Zluty Pes'})
        self.assertEqual(score['score'],100)
        self.assertEqual(score['coverage'],100)
