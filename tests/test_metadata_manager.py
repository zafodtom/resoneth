import unittest
from core.metadata_manager import MetadataManager, Result

class ManagerTests(unittest.TestCase):
    def test_fallback_and_independent_limits(self):
        now = [0]
        calls = []
        def broken(*args):
            calls.append('a')
            return Result('temporary', retry=60)
        def good(*args):
            calls.append('b')
            return Result('ready', 'match')
        m = MetadataManager({'a':broken,'b':good},{'a':30,'b':30},lambda:now[0])
        self.assertEqual([r.state for _,r in m.search(['a','b'],'album',{})],['temporary','ready'])
        self.assertEqual([r.state for _,r in m.search(['a','b'],'album',{})],['waiting','waiting'])
        now[0]=2
        self.assertEqual(m.search(['a','b'],'album',{})[-1][1].value,'match')
        self.assertEqual(calls,['a','b','b'])
        now[0]=60
        self.assertEqual(m.attempt('a','album',{}).state,'temporary')

    def test_recovery_and_auth(self):
        now=[0]
        responses=iter([Result('temporary'),Result('temporary'),Result('missing'),Result('temporary'),Result('auth')])
        m=MetadataManager({'a':lambda *args:next(responses)},{'a':30},lambda:now[0])
        self.assertEqual(m.attempt('a','album',{}).retry,15)
        now[0]=15
        self.assertEqual(m.attempt('a','album',{}).retry,30)
        now[0]=45
        self.assertEqual(m.attempt('a','album',{}).state,'missing')
        now[0]=47
        self.assertEqual(m.attempt('a','album',{}).retry,15)
        now[0]=62
        self.assertEqual(m.attempt('a','album',{}).state,'auth')
        self.assertEqual(m.attempt('a','album',{}).state,'disabled')

    def test_review_is_not_success(self):
        m=MetadataManager({'a':lambda *args:Result('review',[1]),'b':lambda *args:Result('ready',2)},
                          {'a':30,'b':30})
        self.assertEqual([r.state for _,r in m.search(['a','b'],'album',{})],['review','ready'])

    def test_cache_expiry_and_bound(self):
        now=[0]
        calls=[]
        def adapter(op,q):
            calls.append(q)
            return Result('ready',q)
        m=MetadataManager({'a':adapter},{'a':60},lambda:now[0],{'a':10},1)
        self.assertEqual(m.attempt('a','album',{'id':1}).state,'ready')
        self.assertEqual(m.attempt('a','album',{'id':1}).state,'ready')
        self.assertEqual(len(calls),1)
        now[0]=1
        m.attempt('a','album',{'id':2})
        now[0]=2
        m.attempt('a','album',{'id':1})
        self.assertEqual(len(calls),3)
        now[0]=12
        m.attempt('a','album',{'id':1})
        self.assertEqual(len(calls),4)
