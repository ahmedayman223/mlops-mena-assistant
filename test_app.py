import unittest
from app import app
from retrieval import docs


class ChatTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def ask(self, question):
        response = self.client.post("/api/chat", json={"question": question})
        self.assertEqual(response.status_code, 200)
        return response.json["answers"]

    def test_contacts(self):
        for q in [
            "Community channels? Contact email?",
            "ايه قنوات التواصل؟ ازاي اتواصل معاكم؟",
        ]:
            items = self.ask(q)
            self.assertEqual([a["id"] for a in items], ["channels", "contact"])
            self.assertIn("hello@mlopsmena.com", items[1]["text"])
            self.assertTrue(all(a["evidence"] for a in items))
        self.assertEqual(self.ask("social media channels")[0]["id"], "channels")

    def test_intents(self):
        for query, expected in [
            ("متى تأسس المجتمع", "year"),
            ("Who started MLOps MENA?", "founder"),
            ("What is the Python course fee?", "unknown"),
        ]:
            self.assertEqual(self.ask(query)[0]["id"], expected)

    def test_invalid(self):
        for value in ["", [], 0, None, "_", "؟", "x" * 401]:
            self.assertEqual(
                self.client.post("/api/chat", json={"question": value}).status_code, 400
            )
        self.assertEqual(
            self.client.post(
                "/api/chat", data="x" * 9000, content_type="application/json"
            ).status_code,
            413,
        )

    def test_records(self):
        for d in docs:
            self.assertTrue(
                all(d[k] for k in ["ar", "en", "section", "evidence", "pages"])
            )
            self.assertTrue(all(1 <= page <= 19 for page in d["pages"]))

    def test_http(self):
        self.assertEqual(self.client.get("/health").json["records"], len(docs))
        for path in ["/", "/static/chat.js", "/static/style.css"]:
            with self.client.get(path) as r:
                self.assertEqual(r.status_code, 200)
