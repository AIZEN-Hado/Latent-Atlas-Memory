import tempfile, unittest
from pathlib import Path
from memory import Memory

class TestMemory(unittest.TestCase):
    def test_restart_repeat_conflict_and_scope(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'memory.sqlite'
            m=Memory(path)
            m.record('repo','topic','v1','s1','a')
            m.record('repo','topic','v1','s1','a')
            self.assertEqual(m.recall('repo','topic','v1'),('evidence','a'))
            m.record('repo','topic','v1','s2','a')
            self.assertEqual(m.recall('repo','topic','v1'),('learned','a'))
            with self.assertRaises(ValueError): m.record('repo','topic','v1','s2','b')
            m.record('repo','topic','v1','s3','b')
            m.db.close()
            m=Memory(path)
            self.assertEqual(m.recall('repo','topic','v1'),('conflict',None))
            self.assertEqual(m.recall('repo','topic','v2'),('unknown',None))
            self.assertEqual(len(m.history('repo','topic','v1')),3)
            self.assertEqual(m.recall('repo','topic','v1',baseline=True),('conflict',None))
            m.db.close()
