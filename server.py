"""
FindIt High-Performance Web & API Server
Serves the FindIt REST API, Static Web Assets, and Real-time Visual Matching Engine.
"""

import os
import sys
import json
import base64
import time
import mimetypes
import urllib.parse
from http.server import HTTPServer, SimpleHTTPRequestHandler
from socketserver import ThreadingMixIn
from pathlib import Path

# Local modules
import db
from matcher import matcher
import seed_data

PORT = 8080
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
UPLOAD_DIR = os.path.join(STATIC_DIR, "uploads")
DEMO_DIR = os.path.join(STATIC_DIR, "demo_presets")

os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(DEMO_DIR, exist_ok=True)

class ThreadedHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True

class FindItRequestHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=STATIC_DIR, **kwargs)

    def _send_json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS, PUT, DELETE")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
        self.end_headers()
        self.wfile.write(body)

    def _send_error_json(self, message, status=400):
        self._send_json({"error": message}, status=status)

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS, PUT, DELETE")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        query = urllib.parse.parse_qs(parsed.query)

        # 1. API: Health Check
        if path == "/api/health":
            return self._send_json({
                "status": "online",
                "app": "FindIt - Campus Lost & Found System",
                "hackathon": "CODE FLUX - Lovely Professional University",
                "version": "1.0.0",
                "timestamp": int(time.time())
            })

        # 2. API: List Items
        if path == "/api/items":
            item_type = query.get("type", [None])[0]
            category = query.get("category", [None])[0]
            location = query.get("location", [None])[0]
            status = query.get("status", [None])[0]
            search = query.get("q", [None])[0]
            limit = int(query.get("limit", [100])[0])

            items = db.list_items(
                item_type=item_type,
                category=category,
                location=location,
                status=status,
                search=search,
                limit=limit
            )
            return self._send_json({"items": items, "count": len(items)})

        # 3. API: Item Detail + Candidate Matches
        if path.startswith("/api/items/"):
            parts = path.strip("/").split("/")
            if len(parts) == 3 and parts[2].isdigit():
                item_id = int(parts[2])
                item = db.get_item_by_id(item_id, include_embedding=True)
                if not item:
                    return self._send_error_json("Item not found", 404)

                matches = db.find_candidate_matches(item, threshold=0.35, top_k=5)
                # Remove embedding from response
                del item['embedding']
                return self._send_json({
                    "item": item,
                    "matches": matches,
                    "match_count": len(matches)
                })

        # 4. API: Analytics & Hotspots
        if path == "/api/analytics":
            analytics = db.get_analytics()
            return self._send_json(analytics)

        # 5. API: Demo Presets for Judges
        if path == "/api/demo/presets":
            presets_path = os.path.join(DEMO_DIR, "presets.json")
            if os.path.exists(presets_path):
                with open(presets_path, "r", encoding="utf-8") as f:
                    presets = json.load(f)
                return self._send_json({"presets": presets})
            return self._send_json({"presets": []})

        # Fallback to serving static files from /static/
        return super().do_GET()

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        # Read JSON body
        content_length = int(self.headers.get("Content-Length", 0))
        post_data = self.rfile.read(content_length) if content_length > 0 else b"{}"
        try:
            body = json.loads(post_data.decode("utf-8")) if post_data else {}
        except Exception as e:
            return self._send_error_json(f"Invalid JSON payload: {str(e)}", 400)

        # 1. API: Re-seed Database
        if path == "/api/seed":
            try:
                seed_data.seed_database()
                return self._send_json({"success": True, "message": "Demo data reset & re-seeded successfully."})
            except Exception as e:
                return self._send_error_json(f"Seeding failed: {str(e)}", 500)

        # 2. API: Check Matches On-the-fly (Before submitting)
        if path == "/api/match/check":
            image_data = body.get("image")
            if not image_data:
                return self._send_error_json("Image is required for match checking", 400)

            try:
                embedding = matcher.extract_embedding(image_data)
                query_item = {
                    "item_type": body.get("item_type", "lost"),
                    "title": body.get("title", ""),
                    "description": body.get("description", ""),
                    "category": body.get("category", ""),
                    "location": body.get("location", ""),
                    "embedding": embedding
                }
                matches = db.find_candidate_matches(query_item, threshold=0.35, top_k=4)
                return self._send_json({
                    "matches": matches,
                    "top_match": matches[0] if matches else None,
                    "count": len(matches)
                })
            except Exception as e:
                return self._send_error_json(f"Error checking matches: {str(e)}", 500)

        # 3. API: Create New Post (Report Lost or Found)
        if path == "/api/items":
            required_fields = ["item_type", "title", "category", "location"]
            for f in required_fields:
                if not body.get(f):
                    return self._send_error_json(f"Field '{f}' is required", 400)

            image_data = body.get("image")
            image_path = "/uploads/placeholder.png"

            if image_data:
                if image_data.startswith("data:image"):
                    # Extract extension & base64
                    try:
                        header, encoded = image_data.split(",", 1)
                        ext = "png"
                        if "jpeg" in header or "jpg" in header:
                            ext = "jpg"
                        elif "webp" in header:
                            ext = "webp"
                        filename = f"user_item_{int(time.time()*1000)}.{ext}"
                        abs_save_path = os.path.join(UPLOAD_DIR, filename)
                        with open(abs_save_path, "wb") as fh:
                            fh.write(base64.b64decode(encoded))
                        image_path = f"/uploads/{filename}"
                    except Exception as e:
                        return self._send_error_json(f"Failed to process image: {str(e)}", 400)
                elif image_data.startswith("/"):
                    # Reusing existing uploaded / preset image
                    image_path = image_data

            # Compute visual embedding
            full_img_path = os.path.join(STATIC_DIR, image_path.lstrip("/"))
            if os.path.exists(full_img_path):
                embedding = matcher.extract_embedding(full_img_path)
            else:
                embedding = matcher.extract_embedding(image_data if image_data else "")

            new_item_data = {
                "item_type": body.get("item_type"),
                "title": body.get("title"),
                "description": body.get("description", ""),
                "category": body.get("category"),
                "location": body.get("location"),
                "specific_spot": body.get("specific_spot", ""),
                "date_reported": body.get("date_reported") or time.strftime("%Y-%m-%d %H:%M"),
                "reporter_name": body.get("reporter_name", "LPU Student"),
                "reporter_contact": body.get("reporter_contact", ""),
                "reporter_email": body.get("reporter_email", ""),
                "reporter_reg_no": body.get("reporter_reg_no", ""),
                "image_path": image_path,
                "embedding": embedding,
                "status": "open"
            }

            created_item = db.insert_item(new_item_data)

            # Auto-run matching against opposite type items
            query_record = dict(new_item_data)
            query_record['id'] = created_item['id']
            matches = db.find_candidate_matches(query_record, threshold=0.35, top_k=5)

            return self._send_json({
                "item": created_item,
                "matches": matches,
                "match_count": len(matches),
                "message": f"Successfully posted {created_item['item_type']} item report."
            }, status=201)

        # 4. API: Confirm Match
        if path == "/api/match/confirm":
            lost_id = body.get("lost_item_id")
            found_id = body.get("found_item_id")
            notes = body.get("notes", "Confirmed by student on FindIt")
            if not lost_id or not found_id:
                return self._send_error_json("lost_item_id and found_item_id are required", 400)

            try:
                result = db.confirm_match(int(lost_id), int(found_id), notes=notes)
                return self._send_json({
                    "success": True,
                    "message": "Match verified and confirmed! Contact info unlocked.",
                    "data": result
                })
            except Exception as e:
                return self._send_error_json(f"Failed to confirm match: {str(e)}", 500)

        # 5. API: Resolve Item
        if path.startswith("/api/items/") and path.endswith("/resolve"):
            parts = path.strip("/").split("/")
            if len(parts) == 4 and parts[2].isdigit():
                item_id = int(parts[2])
                resolved = db.resolve_item(item_id)
                return self._send_json({"success": True, "item": resolved})

        return self._send_error_json("Not found", 404)

def run_server(port=PORT):
    server_address = ('0.0.0.0', port)
    httpd = ThreadedHTTPServer(server_address, FindItRequestHandler)
    print(f"\n=======================================================")
    print(f" [FindIt] Server running at http://localhost:{port}")
    print(f" [FindIt] Demo Pitch URL: http://localhost:{port}/index.html")
    print(f"=======================================================\n")
    httpd.serve_forever()

if __name__ == "__main__":
    port = PORT
    if len(sys.argv) > 1 and sys.argv[1].isdigit():
        port = int(sys.argv[1])
    run_server(port)
