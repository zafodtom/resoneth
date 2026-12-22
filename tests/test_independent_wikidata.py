import unittest
from unittest.mock import patch
from core.providers import wikidata_candidates

class IndependentWikidata(unittest.TestCase):
    def test_search_deduplicates_and_validates_ids(self):
        with patch('core.providers.get',side_effect=[
            {'search':[{'id':'Q1','label':'Test'},{'id':'bad','label':'Invalid'}]},
            {'search':[{'id':'Q1','label':'Duplicate'},{'id':'Q2','label':'Other'}]}
        ]) as get:
            self.assertEqual([x['id'] for x in wikidata_candidates('Test')],['Q1','Q2'])
            self.assertEqual([c.kwargs['language'] for c in get.call_args_list],['cs','en'])
            self.assertTrue(all(c.args[0]=='https://www.wikidata.org/w/api.php' for c in get.call_args_list))
