import os
import tempfile
import unittest

from app import app


class HotelTestCase(unittest.TestCase):
    def setUp(self):
        fd, path = tempfile.mkstemp()
        os.close(fd)
        app.config.update(TESTING=True, DATABASE=path, SECRET_KEY="test-secret")
        from app import init_db
        init_db()
        self.client = app.test_client()

    def tearDown(self):
        os.unlink(app.config["DATABASE"])

    def test_home_page(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"bluer horizon", response.data.lower())

    def test_registration_and_login_verification_flow(self):
        response = self.client.post("/register", data={
            "name": "Test Guest", "email": "guest@example.com", "password": "password123"
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)

        login = self.client.post("/login", data={
            "email": "guest@example.com", "password": "password123"
        }, follow_redirects=True)
        self.assertIn(b"verify your email", login.data.lower())


if __name__ == "__main__":
    unittest.main()
