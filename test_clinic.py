from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

from fastapi.testclient import TestClient

import clinic
from api import app


def signup(client, name="first", code=""):
    return client.post(
        "/api/register",
        json={
            "name": name,
            "login": name,
            "password": "fictional-example",
            "invite": code,
            "clinic": "" if code else "Sample Clinic",
        },
    )


class ClinicTests(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        patch = mock.patch.object(clinic, "DB", Path(folder.name) / "test.db")
        patch.start()
        self.addCleanup(patch.stop)
        self.client = TestClient(app)
        self.assertEqual(signup(self.client).status_code, 200)

    def report(self, text="TSH", **fields):
        return self.client.post(
            "/api/analyze", data=dict(kind="report", subject="P10", text=text, **fields)
        )

    def teammate(self, role="staff"):
        invite = self.client.post("/api/invite", json={"role": role}).json()["code"]
        client = TestClient(app)
        self.assertEqual(signup(client, role, invite).status_code, 200)
        self.assertEqual(signup(TestClient(app), "replay", invite).status_code, 403)
        return client

    def test_isolation(self):
        result = self.report().json()
        self.assertEqual(result["subject"], "P10")
        other = TestClient(app)
        self.assertEqual(other.get("/api/history").status_code, 401)
        signup(other, "second")
        self.assertEqual(other.get("/api/history").json()["records"], [])
        staff = self.teammate()
        self.assertEqual(
            staff.post("/api/invite", json={"role": "reviewer"}).status_code, 403
        )
        self.assertEqual(
            staff.get("/api/history").json()["records"][0]["id"], result["id"]
        )

    def test_login(self):
        client = self.client
        client.post("/api/bookmark", json={"source": "test source", "saved": True})
        self.report()
        cookie = client.cookies.get(clinic.COOKIE)
        client.post("/api/logout")
        client.cookies.set(clinic.COOKIE, cookie)
        self.assertEqual(client.get("/api/history").status_code, 401)
        new = TestClient(app)
        data = {"login": "first", "password": "incorrect-1234"}
        self.assertEqual(new.post("/api/login", json=data).status_code, 401)
        data["password"] = "fictional-example"
        self.assertEqual(new.post("/api/login", json=data).status_code, 200)
        state = new.get("/api/history").json()
        self.assertEqual(state["saved"], ["test source"])
        self.assertEqual(len(state["records"]), 1)
        self.assertNotIn(b"fictional-example", clinic.DB.read_bytes())
        with mock.patch("clinic.now", return_value=clinic.now() + clinic.TTL + 1):
            self.assertEqual(new.get("/api/history").status_code, 401)

    def test_compare(self):
        a = self.report(
            "HbA1c: 5.7 % (4.1 - 5.8)\nTSH 1.1 mIU/L", collected="2026-01-01"
        ).json()
        b = self.report("HbA1c 6.2%\nTSH 1.0 uIU/mL", collected="2026-02-02").json()
        url = f"/api/compare?first={b['id']}&second={a['id']}"
        results = self.client.get(url).json()["changes"]
        self.assertEqual(results[0]["delta"], "+0.5")
        self.assertEqual(results[0]["earlier"]["range"], "4.1 - 5.8")
        self.assertIsNone(results[1]["delta"])
        other = TestClient(app)
        signup(other, "other")
        self.assertEqual(other.get(url).status_code, 404)
        c = self.client.post(
            "/api/analyze",
            data={
                "kind": "report",
                "subject": "B",
                "text": "HbA1c 5.9%",
                "collected": "2026-04-01",
            },
        ).json()
        self.assertEqual(
            self.client.get(
                f"/api/compare?first={a['id']}&second={c['id']}"
            ).status_code,
            422,
        )

    def test_extract(self):
        import labs

        rows = labs.extract(
            "TSH: <0.1 mIU/L\nWBC | 8.5 | 10^9/L | 4–10\nHemoglobin: 12.4 g/dL\nNotes only"
        )
        self.assertEqual([r["unit"] for r in rows], ["mIU/L", "10^9/L", "g/dL"])
        self.assertEqual(labs.extract("HbA1c\nTSH 0.4-4.0\nWBC 9,999"), [])
        self.assertIsNone(labs.differences(rows, rows)[0]["delta"])
        self.assertIsNone(labs.differences(rows + rows, rows)[1]["delta"])

    def test_retrieval(self):
        self.assertIn(
            "Complete blood count",
            self.report("Hgb", linked=True).json()["sources"][0]["source"],
        )
        self.assertIn(
            "A1C",
            self.report("Hemoglobin A1c", linked=True).json()["sources"][0]["source"],
        )
        self.assertEqual(
            self.report("headache", linked=True).json()["status"], "no_match"
        )
        self.assertTrue(
            self.report("dyspnea").json()["sources"][0]["text"].startswith("Shortness")
        )

    def test_review(self):
        reviewer = self.teammate("reviewer")
        staff = self.teammate()
        item = self.report().json()
        route = f"/api/cases/{item['id']}/"

        def act(client, action, version):
            return client.post(
                route + "review",
                json={
                    "action": action,
                    "comment": f"{action} v{version}",
                    "version": version,
                },
            )

        self.assertEqual(reviewer.get(route + "export").status_code, 409)
        self.assertEqual(act(reviewer, "submit", 1).status_code, 403)
        self.assertEqual(act(self.client, "submit", 1).json()["state"], "pending")
        self.assertEqual(act(staff, "approve", 2).status_code, 403)
        self.assertEqual(act(self.client, "approve", 2).status_code, 403)
        other = TestClient(app)
        signup(other, "outside")
        self.assertEqual(act(other, "approve", 2).status_code, 404)
        self.assertEqual(act(reviewer, "return", 2).json()["state"], "returned")
        self.assertEqual(act(reviewer, "approve", 2).status_code, 409)
        self.assertEqual(act(self.client, "submit", 3).status_code, 200)
        result = act(reviewer, "approve", 4).json()
        self.assertEqual(result["state"], "approved")
        self.assertEqual(len(result["events"]), 5)
        self.assertEqual(act(self.client, "submit", 5).status_code, 409)
        self.assertEqual(act(reviewer, "return", 5).status_code, 409)
        self.assertEqual(other.get(route + "export").status_code, 404)
        self.assertEqual(
            staff.get(route + "export").json()["approvedText"], "submit v3"
        )
        self.assertEqual(
            self.client.get(
                "/api/history", headers={"X-Workspace": "guest"}
            ).status_code,
            409,
        )

    def test_no_evidence(self):
        item = self.report("password reset").json()
        decision = {"action": "submit", "comment": "no evidence", "version": 1}
        self.assertEqual(
            self.client.post(
                f"/api/cases/{item['id']}/review", json=decision
            ).status_code,
            422,
        )
