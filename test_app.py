from contextlib import closing
import sqlite3
import tempfile
import unittest
from pathlib import Path
from uuid import uuid4

from app import create_app


class Accounts(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(folder) / "test.sqlite3"
        self.app = create_app(self.path)
        self.client = self.app.test_client()
        self.credentials = {"username": "rider_one", "password": "frontier-pass"}
        self.run = dict(key=str(uuid4()), username="rider_one", mode="arcade",
                        difficulty="medium", level=1, score=500, misses=2,
                        elapsed=0, outcome="cleared")

    def post(self, action, data):
        return self.client.post("/api/" + action, json=data)

    def test_save_relogin_restart_and_duplicate(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.post("register", self.credentials).status_code, 200)
        self.assertEqual(self.post("save", self.run).status_code, 200)
        self.assertEqual(self.post("save", self.run).status_code, 200)
        self.assertEqual(self.post("save", dict(self.run, level=21)).status_code, 400)
        self.post("logout", {})
        self.assertEqual(self.client.get("/api/profile").json["results"], [])
        self.client = create_app(self.path).test_client()
        self.assertEqual(self.post("login", self.credentials).status_code, 200)
        rows = self.client.get("/api/profile").json["results"]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["score"], 500)

    def test_second_account_and_wrong_password(self):
        self.post("register", self.credentials)
        self.post("save", self.run)
        self.post("logout", {})
        self.assertEqual(self.post("login", dict(self.credentials, password="incorrect")).status_code, 401)
        self.post("register", dict(self.credentials, username="rider_two"))
        self.assertEqual(self.client.get("/api/profile").json["results"], [])
        self.assertEqual(self.post("save", self.run).status_code, 409)

    def test_expired_session(self):
        self.post("register", self.credentials)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE login SET expires=0")
        self.assertIsNone(self.client.get("/api/profile").json["account"])
        self.assertEqual(self.post("save", self.run).status_code, 401)

    def test_account_updates_and_session_rotation(self):
        self.post("register", self.credentials)
        self.assertEqual(self.post("name", {"display": "Trail Rider"}).status_code, 200)
        self.assertEqual(self.client.get("/api/profile").json["account"]["display"], "Trail Rider")
        self.assertEqual(self.post("password", {"current": "incorrect", "replacement": "new-pass-123"}).status_code, 401)
        other = self.app.test_client()
        other.post("/api/login", json=self.credentials)
        self.assertEqual(self.post("password", {"current": "frontier-pass", "replacement": "new-pass-123"}).status_code, 200)
        self.assertIsNone(other.get("/api/profile").json["account"])
        self.post("logout", {})
        self.assertEqual(self.post("login", self.credentials).status_code, 401)
        self.assertEqual(self.post("login", dict(self.credentials, password="new-pass-123")).status_code, 200)


if __name__ == "__main__":
    unittest.main()

