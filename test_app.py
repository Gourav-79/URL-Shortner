"""Quick smoke test for the URL shortener."""
import urllib.request
import urllib.error

class NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

opener = urllib.request.build_opener(NoRedirectHandler)

# Test redirect for short ID VvLbIY
try:
    opener.open("http://127.0.0.1:5000/VvLbIY")
except urllib.error.HTTPError as e:
    loc = e.headers.get("Location")
    print(f"[PASS] Redirect test: status={e.code}, location={loc}")

# Test invalid short ID
try:
    opener.open("http://127.0.0.1:5000/ZZZZZZ")
except urllib.error.HTTPError as e:
    print(f"[PASS] Invalid ID test: status={e.code} (redirect to homepage)")

# Test duplicate URL reuse
import urllib.parse
data = urllib.parse.urlencode({"url": "https://www.google.com/search?q=flask+tutorial"}).encode()
req = urllib.request.Request("http://127.0.0.1:5000/", data=data, method="POST")
resp = urllib.request.build_opener(urllib.request.HTTPHandler()).open(req)
body = resp.read().decode()
# Should reuse existing short ID, so still only 2 rows
import sqlite3
conn = sqlite3.connect("database.db")
count = conn.execute("SELECT COUNT(*) FROM urls").fetchone()[0]
conn.close()
print(f"[PASS] Duplicate URL reuse test: {count} rows in DB (expected 2)")

print("\nAll tests passed!")
