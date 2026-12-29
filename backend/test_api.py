from fastapi.testclient import TestClient
import ai, main

client = TestClient(main.app)
SHOP = "Build a modern e-commerce website for my clothing business."

def test_fallback_when_no_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert client.post("/api/analyse", json={"request": SHOP}).json()["source"] == "rules"

def test_ai_cannot_confirm_an_invented_item(monkeypatch):
    monkeypatch.setattr(ai, "extract", lambda _: [{"title": "Login", "quote": "customer login"}])
    items = client.post("/api/analyse", json={"request": SHOP}).json()["items"]
    assert {i["title"]: i["status"] for i in items}["Login"] == "Unclear"

def test_blank_and_huge_input_rejected():
    for text in ["   ", "a" * 4001]:
        assert client.post("/api/analyse", json={"request": text}).status_code == 422

def test_client_reply_raises_the_score():
    body = {"request": SHOP, "replies": {"payments": "Yes, take UPI payments."}}
    out = client.post("/api/reply", json=body).json()
    assert out["agreed"] == 2 and "payments" not in [m["topic"] for m in out["missing"]]
