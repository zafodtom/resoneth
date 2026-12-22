import unittest
from threading import Barrier
from core.metadata_manager import MetadataManager,Result

class IndependentProviders(unittest.TestCase):
    def test_outage_does_not_block_other_provider(self):
        barrier=Barrier(2,timeout=3)
        def unavailable(op,query):
            barrier.wait()
            return Result('temporary')
        def available(op,query):
            barrier.wait()
            return Result('ready',{'name':'Album'})
        manager=MetadataManager({'A':unavailable,'B':available},{'A':30,'B':30},clock=lambda:100)
        results=dict(manager.independent([('A','detail',{}),('B','detail',{})]))
        self.assertEqual(results['A'].state,'temporary')
        self.assertEqual(results['B'].state,'ready')
        status={x['provider']:x for x in manager.status()}
        self.assertEqual(status['A']['retry'],15)
        self.assertEqual(status['B']['failures'],0)
        self.assertEqual(manager.attempt('A','detail',{}).state,'waiting')
