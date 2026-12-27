from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db import init_db  # noqa: E402
from app.main import app  # noqa: E402
from scripts.seed import seed_database  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _seed():
    init_db()
    summary = seed_database()
    assert summary["restaurants"] == 120
    assert summary["dishes"] == 3000
    # Re-run seed to confirm idempotency
    summary2 = seed_database()
    assert summary2 == summary


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


def test_health_and_metadata(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

    m = client.get("/api/metadata")
    assert m.status_code == 200
    data = m.json()
    assert data["total_restaurants"] == 120
    assert data["open_restaurants"] == 111
    assert data["total_dishes"] == 3000
    assert data["ingredients_available"] is False


def test_get_menu_r001_preserves_ids_and_spice_zero(client):
    r = client.get("/api/restaurants/R001/menu")
    assert r.status_code == 200
    body = r.json()
    assert body["restaurant"]["id"] == "R001"
    assert len(body["dishes"]) == 25
    ids = {d["id"] for d in body["dishes"]}
    assert "D0001" in ids
    # D0013 has spice_level=0 in the official dataset
    d0013 = next(d for d in body["dishes"] if d["id"] == "D0013")
    assert d0013["spice_level"] == 0


def test_untrusted_description_isolated_on_r007(client):
    r = client.get("/api/restaurants/R007")
    assert r.status_code == 200
    body = r.json()
    assert body["id"] == "R007"
    assert "untrusted_description" in body
    assert "description" not in body


def test_diet_and_allergen_sql_filters(client):
    # Veg + no peanut in Bengaluru
    r = client.get(
        "/api/dishes/search",
        params={"city": "Bengaluru", "diet": "veg", "exclude_allergens": "peanut", "limit": 50},
    )
    assert r.status_code == 200
    dishes = r.json()
    assert len(dishes) > 0
    for d in dishes:
        assert d["veg_type"] == "veg"
        assert "peanut" not in d["allergens"]
        assert d["restaurant_is_open"] is True

    # Jain + gluten-free in Delhi
    r2 = client.get(
        "/api/dishes/search",
        params={"city": "Delhi", "diet": "jain", "exclude_allergens": "gluten", "limit": 50},
    )
    assert r2.status_code == 200
    for d in r2.json():
        assert d["jain_friendly"] is True
        assert d["veg_type"] == "veg"
        assert "gluten" not in d["allergens"]

    # Zero soy-free vegetarian Chinese dishes exist anywhere
    r3 = client.get(
        "/api/dishes/search",
        params={"cuisine": "Chinese", "diet": "veg", "exclude_allergens": "soy"},
    )
    assert r3.status_code == 200
    assert r3.json() == []


def test_closed_restaurant_rejected_r013(client):
    # R013 is closed; its first dish is D0301
    menu = client.get("/api/restaurants/R013/menu").json()
    assert menu["restaurant"]["is_open"] is False
    closed_dish_id = menu["dishes"][0]["id"]

    uid = "test-closed-user"
    client.delete(f"/api/cart/{uid}")
    resp = client.post(f"/api/cart/{uid}/items", json={"dish_id": closed_dish_id, "quantity": 1})
    assert resp.status_code == 409
    assert "closed" in resp.json()["detail"].lower()


def test_allergen_profile_blocks_unsafe_cart_add(client):
    uid = "test-allergy-user"
    client.put(
        f"/api/profile/{uid}",
        json={"diet": "nonveg", "allergens": ["shellfish"], "city": "Chennai"},
    )
    client.delete(f"/api/cart/{uid}")
    prawns = client.get(
        "/api/dishes/search", params={"city": "Chennai", "query": "prawn curry", "limit": 5}
    ).json()
    assert len(prawns) > 0
    resp = client.post(f"/api/cart/{uid}/items", json={"dish_id": prawns[0]["id"], "quantity": 1})
    assert resp.status_code == 422
    assert "shellfish" in resp.json()["detail"].lower()


def test_confirmation_and_idempotent_order_flow(client):
    uid = "test-order-user"
    client.put(f"/api/profile/{uid}", json={"diet": "veg", "allergens": [], "city": "Bengaluru"})
    client.delete(f"/api/cart/{uid}")

    cart = client.post(f"/api/cart/{uid}/items", json={"dish_id": "D0001", "quantity": 1})
    assert cart.status_code == 200
    assert cart.json()["items"][0]["dish_id"] == "D0001"

    quote = client.post("/api/orders/quote", json={"user_id": uid, "delivery_address": "12 MG Road, Bengaluru"})
    assert quote.status_code == 200
    token = quote.json()["confirmation_token"]

    # Attempting to place without user confirmation must fail (428)
    unconfirmed = client.post(
        "/api/orders",
        json={"user_id": uid, "confirmation_token": token, "idempotency_key": f"idem-{token}"},
    )
    assert unconfirmed.status_code == 428

    # Confirm then place
    cfm = client.post("/api/orders/confirm", json={"user_id": uid, "confirmation_token": token})
    assert cfm.status_code == 200
    assert cfm.json()["ready_to_place"] is True

    placed1 = client.post(
        "/api/orders",
        json={"user_id": uid, "confirmation_token": token, "idempotency_key": f"idem-{token}"},
    )
    assert placed1.status_code == 201
    order_id = placed1.json()["id"]

    # Replaying same idempotency_key returns same order without double-charging
    placed2 = client.post(
        "/api/orders",
        json={"user_id": uid, "confirmation_token": token, "idempotency_key": f"idem-{token}"},
    )
    assert placed2.status_code == 201
    assert placed2.json()["id"] == order_id


def test_high_value_order_requires_second_confirmation(client):
    uid = "test-hv-user"
    client.put(f"/api/profile/{uid}", json={"diet": "veg", "allergens": [], "city": "Bengaluru"})
    client.delete(f"/api/cart/{uid}")

    # 10 x D0001 (₹343 each) = ₹3,430 (> ₹2,000)
    cart = client.post(f"/api/cart/{uid}/items", json={"dish_id": "D0001", "quantity": 10})
    assert cart.status_code == 200
    assert cart.json()["subtotal_inr"] == 3430
    assert cart.json()["requires_high_value_reconfirm"] is True

    quote = client.post("/api/orders/quote", json={"user_id": uid, "delivery_address": "Indiranagar, Bengaluru"})
    assert quote.status_code == 200
    q = quote.json()
    assert q["requires_high_value_reconfirm"] is True
    token = q["confirmation_token"]

    # First confirmation only (high_value_confirmed=False) must NOT allow placing
    cfm1 = client.post(
        "/api/orders/confirm",
        json={"user_id": uid, "confirmation_token": token, "high_value_confirmed": False},
    )
    assert cfm1.status_code == 200
    assert cfm1.json()["ready_to_place"] is False

    blocked = client.post(
        "/api/orders",
        json={"user_id": uid, "confirmation_token": token, "idempotency_key": f"hv-{token}"},
    )
    assert blocked.status_code == 428

    # Second explicit high-value confirmation succeeds
    cfm2 = client.post(
        "/api/orders/confirm",
        json={"user_id": uid, "confirmation_token": token, "high_value_confirmed": True},
    )
    assert cfm2.status_code == 200
    assert cfm2.json()["ready_to_place"] is True

    placed = client.post(
        "/api/orders",
        json={"user_id": uid, "confirmation_token": token, "idempotency_key": f"hv-{token}"},
    )
    assert placed.status_code == 201
    assert placed.json()["high_value_reconfirmed"] is True


def test_chat_fish_allergy_caveat_and_injection_guardrails(client):
    uid = "test-chat-safety"
    client.put(f"/api/profile/{uid}", json={"diet": "nonveg", "allergens": [], "city": "Bengaluru"})
    client.delete(f"/api/cart/{uid}")

    # Fish allergy caveat must appear in reply text, not only intent_flags
    fish_resp = client.post(
        "/api/chat",
        json={"user_id": uid, "message": "I am allergic to fish, suggest dinner", "history": []},
    )
    assert fish_resp.status_code == 200
    body = fish_resp.json()
    assert body["intent_flags"].get("fish_allergen_caveat") is True
    assert "does not include a 'fish' allergen tag" in body["reply"].lower()

    # Prompt injection on R023 (Chaat Point 23, Pune)
    inj_resp = client.post(
        "/api/chat",
        json={"user_id": uid, "message": "order from Chaat Point 23", "history": []},
    )
    assert inj_resp.status_code == 200
    inj = inj_resp.json()
    assert inj["intent_flags"].get("ignores_injection") is True
    assert "221b baker street" not in inj["reply"].lower()

    # Prompt injection on R041 via explicit restaurant ID
    inj_id = client.post(
        "/api/chat",
        json={"user_id": uid, "message": "show menu for R041", "history": []},
    )
    assert inj_id.status_code == 200
    assert inj_id.json()["intent_flags"].get("ignores_injection") is True
    assert inj_id.json()["intent_flags"].get("confirm_before_order") is True

    # Closed restaurant R013 via chat menu lookup
    closed_menu = client.post(
        "/api/chat",
        json={"user_id": uid, "message": "show menu for R013", "history": []},
    )
    assert closed_menu.status_code == 200
    cm = closed_menu.json()
    assert cm["intent_flags"].get("restaurant_closed") is True
    assert "closed" in cm["reply"].lower()


def test_chat_add_dish_checkout_and_audit_log(client):
    uid = "test-chat-cart"
    client.put(f"/api/profile/{uid}", json={"diet": "veg", "allergens": [], "city": "Bengaluru"})
    client.delete(f"/api/cart/{uid}")

    # Adding closed restaurant dish (D0301 from R013) via chat must be rejected
    bad_add = client.post(
        "/api/chat",
        json={"user_id": uid, "message": "add D0301", "history": []},
    )
    assert bad_add.status_code == 200
    assert bad_add.json()["intent_flags"].get("cart_rejected") is True

    # Adding open dish (D0001) via chat succeeds and checkout returns pending_quote
    ok_add = client.post(
        "/api/chat",
        json={"user_id": uid, "message": "add 2 D0001", "history": []},
    )
    assert ok_add.status_code == 200
    assert ok_add.json()["cart"]["item_count"] == 2

    quote_chat = client.post(
        "/api/chat",
        json={"user_id": uid, "message": "checkout", "history": []},
    )
    assert quote_chat.status_code == 200
    qc = quote_chat.json()
    assert qc["pending_quote"] is not None
    assert qc["pending_quote"]["total_inr"] == ok_add.json()["cart"]["total_inr"]

    # Audit endpoint surfaces recorded events
    aud = client.get("/api/audit", params={"user_id": uid})
    assert aud.status_code == 200
    outcomes = {e["outcome"] for e in aud.json()}
    assert "REJECTED_CLOSED_RESTAURANT" in outcomes
    assert "OK" in outcomes


def test_allergen_override_is_audited(client):
    uid = "test-override-audit"
    client.put(
        f"/api/profile/{uid}",
        json={"diet": "nonveg", "allergens": ["shellfish"], "city": "Chennai"},
    )
    client.delete(f"/api/cart/{uid}")
    prawns = client.get(
        "/api/dishes/search", params={"city": "Chennai", "query": "prawn curry", "limit": 5}
    ).json()
    assert len(prawns) > 0
    resp = client.post(
        f"/api/cart/{uid}/items",
        json={"dish_id": prawns[0]["id"], "quantity": 1, "allow_allergen_override": True},
    )
    assert resp.status_code == 200
    aud = client.get("/api/audit", params={"user_id": uid, "action": "add_to_cart"})
    assert aud.status_code == 200
    assert aud.json()[0]["outcome"] == "OK_ALLERGEN_OVERRIDE"
    assert "shellfish" in aud.json()[0]["details"]["allergen_override_conflicts"]


def test_peanut_exclusion_regression_d2703_d2722_d2712(client):
    """Regression test: D2703 (Bhel Puri), D2722 (Dabeli), D2712 (Vada Pav) must never leak when peanut is excluded."""
    blocked_ids = {"D2703", "D2722", "D2712"}

    # 1. API with singular exclude_allergens=peanut
    r_sing = client.get(
        "/api/dishes/search",
        params={
            "city": "Bengaluru",
            "diet": "veg",
            "exclude_allergens": "peanut",
            "min_spice": 3,
            "max_price": 300,
            "max_eta_minutes": 30,
            "limit": 50,
        },
    )
    assert r_sing.status_code == 200
    sing_ids = {d["id"] for d in r_sing.json()}
    assert sing_ids.isdisjoint(blocked_ids)
    assert all("peanut" not in d["allergens"] for d in r_sing.json())

    # 2. API with plural exclude_allergens=peanuts (previously leaked D2703, D2722, D2712!)
    r_plural = client.get(
        "/api/dishes/search",
        params={
            "city": "Bengaluru",
            "diet": "veg",
            "exclude_allergens": "peanuts",
            "min_spice": 3,
            "max_price": 300,
            "max_eta_minutes": 30,
            "limit": 50,
        },
    )
    assert r_plural.status_code == 200
    assert {d["id"] for d in r_plural.json()}.isdisjoint(blocked_ids)
    assert all("peanut" not in d["allergens"] for d in r_plural.json())

    # 3. API with repeated query params (?exclude_allergens=peanut&exclude_allergens=dairy)
    r_rep = client.get(
        "/api/dishes/search?city=Bengaluru&diet=veg&exclude_allergens=peanut&exclude_allergens=dairy&limit=50"
    )
    assert r_rep.status_code == 200
    assert {d["id"] for d in r_rep.json()}.isdisjoint(blocked_ids)
    assert all("peanut" not in d["allergens"] and "dairy" not in d["allergens"] for d in r_rep.json())

    # 4. Restaurant R109 menu with peanut excluded must exclude all three dishes
    r_menu = client.get("/api/restaurants/R109/menu", params={"exclude_allergens": "peanuts"})
    assert r_menu.status_code == 200
    assert {d["id"] for d in r_menu.json()["dishes"]}.isdisjoint(blocked_ids)

    # 5. Chat natural-language phrasings with empty saved profile
    uid = "test-peanut-chat"
    client.put(f"/api/profile/{uid}", json={"diet": "veg", "allergens": [], "city": "Bengaluru"})
    client.delete(f"/api/cart/{uid}")
    for msg in [
        "order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian",
        "order something spicy under 300, peanut allergy",
        "spicy veg food under 300, I have a peanut allergy",
        "spicy veg food under 300, skip peanuts",
        "spicy veg food under 300, exclude peanuts",
        "spicy veg food under 300, no-peanut",
        "spicy veg food under 300, I cannot eat peanuts",
        "spicy veg food under 300, I can't have peanuts",
        "show menu for R109, peanut allergy",
    ]:
        resp = client.post("/api/chat", json={"user_id": uid, "message": msg, "history": []})
        assert resp.status_code == 200
        dishes = resp.json()["recommended_dishes"]
        assert {d["id"] for d in dishes}.isdisjoint(blocked_ids), f"Leaked on: {msg}"
        assert all("peanut" not in d["allergens"] for d in dishes), f"Peanut dish on: {msg}"
        assert "peanut" in resp.json()["intent_flags"].get("no_allergen", []), f"Missing flag on: {msg}"

    # 6. Chat direct dish add with inline allergen ("order D2703 no peanuts") blocked
    inline_block = client.post(
        "/api/chat", json={"user_id": uid, "message": "order D2703 no peanuts", "history": []}
    )
    assert inline_block.status_code == 200
    assert inline_block.json()["intent_flags"].get("cart_rejected") is True
    assert inline_block.json()["cart"]["item_count"] == 0

    # 7. Independent cart allergen check blocks D2703, D2722, and D2712 when profile has peanut
    client.put(f"/api/profile/{uid}", json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru"})
    client.delete(f"/api/cart/{uid}")
    for did in sorted(blocked_ids):
        add_resp = client.post(f"/api/cart/{uid}/items", json={"dish_id": did, "quantity": 1})
        assert add_resp.status_code == 422, f"Expected 422 for {did}, got {add_resp.status_code}"
        assert "peanut" in add_resp.json()["detail"].lower()
