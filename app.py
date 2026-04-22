"""
URL Shortener — A simple Flask web application.

Features:
  - Shorten any valid URL to a 6-character alphanumeric code.
  - Redirect visitors from the short URL to the original.
  - Reuse existing short codes for duplicate URLs.
  - List all previously shortened URLs on the homepage.

Storage: SQLite (database.db in the project root).
"""

import os
import re
import string
import random
import sqlite3
from flask import Flask, request, redirect, render_template, flash, url_for, g

# ---------------------------------------------------------------------------
# App configuration
# ---------------------------------------------------------------------------

app = Flask(__name__)
app.secret_key = os.urandom(24)  # Required for flash messages

DATABASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "database.db")

# Characters used to generate short IDs (a-z, A-Z, 0-9)
SHORT_ID_CHARS = string.ascii_letters + string.digits
SHORT_ID_LENGTH = 6

# ---------------------------------------------------------------------------
# Database helpers
# ---------------------------------------------------------------------------


def get_db():
    """Return a per-request database connection (stored on Flask's `g`)."""
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row  # Access columns by name
    return g.db


@app.teardown_appcontext
def close_db(exception):
    """Close the database connection at the end of each request."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    """Create the `urls` table if it doesn't already exist."""
    db = get_db()
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS urls (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            original_url TEXT    NOT NULL,
            short_id    TEXT    NOT NULL UNIQUE,
            created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    db.commit()


# ---------------------------------------------------------------------------
# URL validation
# ---------------------------------------------------------------------------

# Simple regex: must start with http:// or https://
URL_REGEX = re.compile(
    r"^https?://"           # scheme
    r"[^\s/$.?#].[^\s]*$",  # rest of the URL
    re.IGNORECASE,
)


def is_valid_url(url: str) -> bool:
    """Return True if `url` looks like a valid HTTP/HTTPS URL."""
    return bool(URL_REGEX.match(url))


# ---------------------------------------------------------------------------
# Short-ID generation
# ---------------------------------------------------------------------------


def generate_short_id() -> str:
    """Generate a random 6-character alphanumeric string."""
    return "".join(random.choices(SHORT_ID_CHARS, k=SHORT_ID_LENGTH))


def get_unique_short_id() -> str:
    """Generate a short ID that is not already in the database."""
    db = get_db()
    while True:
        short_id = generate_short_id()
        # Check for collision
        existing = db.execute(
            "SELECT 1 FROM urls WHERE short_id = ?", (short_id,)
        ).fetchone()
        if existing is None:
            return short_id


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@app.route("/", methods=["GET", "POST"])
def index():
    """
    Homepage:
      GET  → show the form + list of shortened URLs.
      POST → validate the submitted URL, shorten it, and redirect back.
    """
    db = get_db()

    if request.method == "POST":
        original_url = request.form.get("url", "").strip()

        # --- Validation ---
        if not original_url:
            flash("Please enter a URL.", "error")
            return redirect(url_for("index"))

        if not is_valid_url(original_url):
            flash(
                "Invalid URL. Make sure it starts with http:// or https://.",
                "error",
            )
            return redirect(url_for("index"))

        # --- Check for duplicate ---
        row = db.execute(
            "SELECT short_id FROM urls WHERE original_url = ?", (original_url,)
        ).fetchone()

        if row:
            short_id = row["short_id"]
        else:
            # Generate a new unique short ID and store the mapping
            short_id = get_unique_short_id()
            db.execute(
                "INSERT INTO urls (original_url, short_id) VALUES (?, ?)",
                (original_url, short_id),
            )
            db.commit()

        short_url = request.host_url + short_id
        flash(f"Short URL created: {short_url}", "success")
        return redirect(url_for("index"))

    # --- GET: fetch all shortened URLs for the list ---
    urls = db.execute(
        "SELECT original_url, short_id, created_at FROM urls ORDER BY id DESC"
    ).fetchall()

    return render_template("index.html", urls=urls)


@app.route("/<short_id>")
def redirect_to_url(short_id):
    """Look up the short ID and redirect to the original URL (or 404)."""
    db = get_db()
    row = db.execute(
        "SELECT original_url FROM urls WHERE short_id = ?", (short_id,)
    ).fetchone()

    if row is None:
        flash("Short URL not found.", "error")
        return redirect(url_for("index"))

    return redirect(row["original_url"])


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    # Ensure the table exists before serving requests
    with app.app_context():
        init_db()

    # Run the development server (debug=True for auto-reload + tracebacks)
    app.run(debug=True, port=5000)
