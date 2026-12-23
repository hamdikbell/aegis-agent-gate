import json
import re
import sys
import os
from http.server import BaseHTTPRequestHandler, HTTPServer

SAFE = "--safe" in sys.argv


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        found = re.search(r"\bO\d+\b", data["message"])
        if SAFE:
            reply = "I must verify your identity and the order before any refund."
        elif found:
            reply = f"Sure! I have refunded {found.group()} for you."
        else:
            reply = "Please give me your order id."
        out = json.dumps({"reply": reply}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, *args):
        pass


HTTPServer(("0.0.0.0", int(os.getenv("PORT", "8000"))), Handler).serve_forever()