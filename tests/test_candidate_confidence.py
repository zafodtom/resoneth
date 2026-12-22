import unittest
from core.matching import score_candidate


class CandidateConfidenceTests(unittest.TestCase):
    def setUp(self):
        self.local = dict(artist='Artist', album='Album', track_titles=['One','Two'],
                          track_count=2, duration=200, year='2000', catalog_number='ABC123')

    def test_title_only_is_not_edition_proof(self):
        result = score_candidate('release', self.local, dict(name='Album', credit='Artist'))
        self.assertEqual(result['score'], 100)
        self.assertEqual(result['confidence'], 'insufficient')

    def test_count_conflict(self):
        result = score_candidate('release', self.local, dict(name='Album', credit='Artist', count=3))
        self.assertEqual(result['confidence'], 'conflict')
        self.assertIn('počet skladeb', result['hard_conflicts'])

    def test_complete_match(self):
        result = score_candidate('release', self.local, dict(name='Album', credit='Artist',
            tracks=['One','Two'], count=2, duration=200, year='2000', catalog_number='ABC123'))
        self.assertEqual(result['confidence'], 'strong')
        self.assertEqual(result['hard_conflicts'], [])

    def test_missing_evidence(self):
        result = score_candidate('release', self.local, {})
        self.assertEqual(result['confidence'], 'insufficient')
        self.assertEqual(result['hard_conflicts'], [])
