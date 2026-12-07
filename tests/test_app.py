import tempfile
import unittest
from pathlib import Path

from app import create_app


class TrackerTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE": str(Path(self.temp_dir.name) / "test.db")})
        self.client = self.app.test_client()

    def tearDown(self):
        self.temp_dir.cleanup()

    def create_team(self, name="Falcons"):
        return self.client.post("/teams/new", data={"name": name, "sport": "Football", "season": "2026"}, follow_redirects=True)

    def create_player(self, jersey="7", **kwargs):
        data = {"team_id": "1", "first_name": "Maya", "last_name": "Shah", "jersey_number": jersey,
                "position": "Forward", "email": "maya@example.com", "phone": "", "status": "Active", "joined_on": "2026-01-10"}
        data.update(kwargs)
        return self.client.post("/players/new", data=data, follow_redirects=True)

    def test_create_and_search_player(self):
        self.create_team()
        response = self.create_player()
        self.assertIn(b"Player added to the roster", response.data)
        response = self.client.get("/?q=Maya")
        self.assertIn(b"Maya Shah", response.data)

    def test_duplicate_jersey_is_rejected(self):
        self.create_team()
        self.create_player()
        response = self.create_player(first_name="Arjun", jersey="7")
        self.assertIn(b"already used on this team", response.data)

    def test_invalid_email_is_rejected(self):
        self.create_team()
        response = self.create_player(email="not-an-email")
        self.assertIn(b"Enter a valid email address", response.data)


if __name__ == "__main__":
    unittest.main()
