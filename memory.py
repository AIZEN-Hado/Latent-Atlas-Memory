"""Persistent exact-key memory baseline; no ML or network dependencies."""
import sqlite3

class Memory:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS evidence(
              repo TEXT, topic TEXT, scope TEXT, source TEXT, value TEXT,
              PRIMARY KEY(repo,topic,scope,source));
            CREATE TABLE IF NOT EXISTS summary(
              repo TEXT, topic TEXT, scope TEXT, value TEXT, support INTEGER,
              PRIMARY KEY(repo,topic,scope,value));
        """)

    def record(self, repo, topic, scope, source, value):
        with self.db:
            existing = self.db.execute(
                "SELECT value FROM evidence WHERE repo=? AND topic=? AND scope=? AND source=?",
                (repo,topic,scope,source)).fetchone()
            if existing:
                if existing[0] != value:
                    raise ValueError("source identifier reused with different value")
                return
            self.db.execute("INSERT INTO evidence VALUES(?,?,?,?,?)",(repo,topic,scope,source,value))
            self.db.execute("""INSERT INTO summary VALUES(?,?,?,?,1)
              ON CONFLICT(repo,topic,scope,value) DO UPDATE SET support=support+1""",
              (repo,topic,scope,value))

    def recall(self, repo, topic, scope, *, baseline=False):
        if baseline:
            sql = """SELECT value, COUNT(*) FROM evidence WHERE repo=? AND topic=? AND scope=?
                   GROUP BY value ORDER BY COUNT(*) DESC,value LIMIT 2"""
        else:
            sql = """SELECT value,support FROM summary WHERE repo=? AND topic=? AND scope=?
                   ORDER BY support DESC,value LIMIT 2"""
        ranked=self.db.execute(sql,(repo,topic,scope)).fetchall()
        if not ranked: return ("unknown",None)
        value,support=ranked[0]
        if len(ranked)>1: return ("conflict",None)
        return ("learned" if support >= 2 else "evidence",value)

    def history(self, repo, topic, scope):
        return self.db.execute("""SELECT source,value FROM evidence
                 WHERE repo=? AND topic=? AND scope=? ORDER BY source""",(repo,topic,scope)).fetchall()
