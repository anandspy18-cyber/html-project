"""
FindIt End-to-End API and Integration Test Suite
Starts the FindIt server in a background thread and runs comprehensive tests
against all endpoints, matching algorithms, static assets, and claim flows.
"""

import sys
sys.stdout.reconfigure(encoding='utf-8')
import os
import time
import json
import urllib.request
import urllib.error
import threading

import server
import db
import seed_data

TEST_PORT = 8089

def run_test_server():
    server_address = ('127.0.0.1', TEST_PORT)
    httpd = server.ThreadedHTTPServer(server_address, server.FindItRequestHandler)
    httpd.serve_forever()

def request_json(path, method="GET", data=None):
    url = f"http://127.0.0.1:{TEST_PORT}{path}"
    headers = {"Content-Type": "application/json"}
    body = json.dumps(data).encode("utf-8") if data else None
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    with urllib.request.urlopen(req) as res:
        return json.loads(res.read().decode("utf-8")), res.status

def request_raw(path):
    url = f"http://127.0.0.1:{TEST_PORT}{path}"
    req = urllib.request.Request(url, method="GET")
    with urllib.request.urlopen(req) as res:
        return res.read(), res.status, res.headers.get("Content-Type")

def main():
    print("==================================================")
    print("      FINDIT E2E INTEGRATION & REGRESSION SUITE   ")
    print("==================================================")

    # 1. Reset DB
    seed_data.seed_database()

    # 2. Start server in thread
    t = threading.Thread(target=run_test_server, daemon=True)
    t.start()
    time.sleep(1.0)
    print(f"[TEST] Test server started on port {TEST_PORT}")

    # Test 1: Health Check
    health, status = request_json("/api/health")
    assert status == 200, f"Expected 200, got {status}"
    assert health.get("status") == "online"
    print("[PASS] Test 1: GET /api/health -> online")

    # Test 2: List Items
    items_data, status = request_json("/api/items")
    assert status == 200
    assert len(items_data.get("items", [])) >= 10
    print(f"[PASS] Test 2: GET /api/items -> {len(items_data['items'])} items returned")

    # Test 3: Filters (Filter by location 'Central Library')
    lib_items, status = request_json("/api/items?location=Central%20Library")
    assert status == 200
    assert len(lib_items["items"]) >= 2
    for it in lib_items["items"]:
        assert "Central Library" in it["location"]
    print(f"[PASS] Test 3: Location filter works ({len(lib_items['items'])} items in Library)")

    # Test 4: Demo Presets
    presets_data, status = request_json("/api/demo/presets")
    assert status == 200
    assert len(presets_data.get("presets", [])) == 4
    print("[PASS] Test 4: GET /api/demo/presets -> 4 judge presets returned")

    # Test 5: On-the-fly Match Pre-scan (POST /api/match/check)
    # Using the demo ID Card photo
    with open("static/uploads/found_lpu_id.png", "rb") as fh:
        import base64
        b64 = "data:image/png;base64," + base64.b64encode(fh.read()).decode("utf-8")

    check_res, status = request_json("/api/match/check", method="POST", data={
        "image": b64,
        "item_type": "lost",
        "category": "ID Cards & Documents",
        "location": "Central Library"
    })
    assert status == 200
    assert check_res["count"] > 0
    top = check_res["top_match"]
    assert top["percentage"] >= 75
    print(f"[PASS] Test 5: POST /api/match/check -> instant pre-scan matched with {top['percentage']}% confidence!")

    # Test 6: Report New Lost Item (POST /api/items)
    new_post_res, status = request_json("/api/items", method="POST", data={
        "item_type": "lost",
        "title": "Lost Dell 65W Power Cord in Lab",
        "description": "Black power brick left under computer table 12.",
        "category": "Electronics & Chargers",
        "location": "Block 34 (School of CS)",
        "specific_spot": "Lab 304",
        "reporter_name": "Karan Malhotra",
        "reporter_contact": "+91 98888 77665",
        "image": "/uploads/found_dell_charger.png"
    })
    assert status == 201
    created_item = new_post_res["item"]
    matches = new_post_res["matches"]
    assert len(matches) > 0
    assert matches[0]["percentage"] >= 80
    assert "Dell" in matches[0]["candidate"]["title"]
    print(f"[PASS] Test 6: POST /api/items -> created item #{created_item['id']} and returned top auto-match #{matches[0]['candidate']['id']} ({matches[0]['percentage']}%)")

    # Test 7: Confirm Match (POST /api/match/confirm)
    lost_id = created_item["id"]
    found_id = matches[0]["candidate"]["id"]
    confirm_res, status = request_json("/api/match/confirm", method="POST", data={
        "lost_item_id": lost_id,
        "found_item_id": found_id,
        "notes": "Verified serial label during demo pitch"
    })
    assert status == 200
    assert confirm_res["success"] is True
    claim_token = confirm_res["data"]["claim_token"]
    assert claim_token.startswith("FINDIT-LPU-")
    print(f"[PASS] Test 7: POST /api/match/confirm -> Match confirmed! Claim Token: {claim_token}")

    # Test 8: Analytics
    analytics, status = request_json("/api/analytics")
    assert status == 200
    assert analytics["total_items"] >= 15
    assert analytics["confirmed_matches"] >= 1
    assert len(analytics["locations"]) >= 4
    print(f"[PASS] Test 8: GET /api/analytics -> recovery rate: {analytics['recovery_rate_percent']}%, {len(analytics['locations'])} campus locations tracked")

    # Test 9: Resolve Item (POST /api/items/<id>/resolve)
    resolve_res, status = request_json(f"/api/items/{lost_id}/resolve", method="POST")
    assert status == 200
    assert resolve_res["item"]["status"] == "resolved"
    print(f"[PASS] Test 9: POST /api/items/{lost_id}/resolve -> item #{lost_id} resolved!")

    # Test 10: Static Assets Serving
    html, s_html, c_html = request_raw("/index.html")
    assert s_html == 200
    assert b"FindIt" in html
    assert b"CODE FLUX" in html
    print("[PASS] Test 10a: GET /index.html -> 200 OK")

    css, s_css, c_css = request_raw("/styles.css")
    assert s_css == 200
    assert b"font-family" in css
    print("[PASS] Test 10b: GET /styles.css -> 200 OK")

    js, s_js, c_js = request_raw("/app.js")
    assert s_js == 200
    assert b"executeStageDemo" in js
    print("[PASS] Test 10c: GET /app.js -> 200 OK")

    img_data, s_img, c_img = request_raw("/uploads/found_lpu_id.png")
    assert s_img == 200
    assert len(img_data) > 500
    print("[PASS] Test 10d: GET /uploads/found_lpu_id.png -> 200 OK")

    print("\n==================================================")
    print("   ALL 10/10 E2E INTEGRATION TESTS PASSED!        ")
    print("==================================================")

if __name__ == "__main__":
    main()
