"""
app.py — Flask backend for "Letter to My Future Self"

Responsibilities:
  - Serve the single-page frontend (templates/index.html).
  - Expose POST /send-letter to accept and persist a letter.
  - Start the APScheduler background job that delivers due letters daily.

We deliberately keep everything file-based (letters.json) so there is no
database to set up — just run the app and go.
"""

import os
import json
import re
from datetime import date, datetime, timedelta

from flask import Flask, request, jsonify, render_template, send_from_directory
from dotenv import load_dotenv

# scheduler.py holds the email-sending + daily-check logic so this file stays small.
from scheduler import start_scheduler, LETTERS_FILE, load_letters, save_letters

# Load GMAIL_USER, GMAIL_APP_PASSWORD and SECRET_KEY from the .env file
# that sits next to this script. load_dotenv() is a no-op if the file is missing.
load_dotenv()

app = Flask(__name__)
# SECRET_KEY is used by Flask for signing/session safety. We read it from .env
# and fall back to a dev value so the app still boots without configuration.
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "dev-secret-change-me")

# A very small, permissive email sanity-check. Real delivery still depends on
# the address actually existing — this just blocks obvious typos.
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@app.route("/")
def index():
    """Serve the single page that contains all three screens."""
    return render_template("index.html")


@app.route("/favicon.ico")
def favicon():
    """
    Browsers auto-request /favicon.ico. We don't have a .ico file, so serve the
    gold flourish SVG instead — this stops the harmless 404 in the console.
    """
    return send_from_directory(
        app.static_folder, "flourish.svg", mimetype="image/svg+xml"
    )


@app.route("/send-letter", methods=["POST"])
def send_letter():
    """
    Accept a new letter and append it to letters.json.

    Expected JSON body:
        {
          "name":         "Ada",
          "email":        "ada@example.com",
          "letter":       "Dear future me ...",
          "deliver_date": "2027-05-31",  # ISO format YYYY-MM-DD
          "deliver_time": "09:00"        # 24-hour HH:MM, local time
        }
    """
    # request.get_json() parses the JSON body. silent=True returns None instead
    # of raising if the body is missing/malformed, so we can give a clean error.
    data = request.get_json(silent=True) or {}

    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip()
    letter = (data.get("letter") or "").strip()
    deliver_date = (data.get("deliver_date") or "").strip()
    deliver_time = (data.get("deliver_time") or "").strip()

    # ---- Validation -------------------------------------------------------
    errors = []
    if not name:
        errors.append("Name is required.")
    if not EMAIL_RE.match(email):
        errors.append("A valid email is required.")
    if not letter:
        errors.append("The letter cannot be empty.")

    # Validate the date + time formats, then make sure the combined moment is
    # not in the past (so you can't schedule a letter for a time already gone).
    parsed_date = None
    parsed_time = None

    if not deliver_date:
        errors.append("A delivery date is required.")
    else:
        try:
            parsed_date = datetime.strptime(deliver_date, "%Y-%m-%d").date()
        except ValueError:
            errors.append("Delivery date must look like YYYY-MM-DD.")

    if not deliver_time:
        errors.append("A delivery time is required.")
    else:
        try:
            # Accept "HH:MM" (browsers may send "HH:MM:SS" too, so allow both).
            fmt = "%H:%M:%S" if deliver_time.count(":") == 2 else "%H:%M"
            parsed_time = datetime.strptime(deliver_time, fmt).time()
        except ValueError:
            errors.append("Delivery time must look like HH:MM (24-hour).")

    # Only compare against "now" if both parts parsed cleanly.
    if parsed_date and parsed_time:
        deliver_dt = datetime.combine(parsed_date, parsed_time)
        if deliver_dt < datetime.now():
            errors.append("The delivery date and time must be in the future.")

    if errors:
        # 400 = Bad Request. The frontend reads `error` to show a message.
        return jsonify({"ok": False, "error": " ".join(errors)}), 400

    # ---- Persist ----------------------------------------------------------
    letters = load_letters()
    letters.append(
        {
            "name": name,
            "email": email,
            "letter": letter,
            "deliver_date": parsed_date.isoformat(),
            "deliver_time": parsed_time.strftime("%H:%M"),
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "sent": False,  # flipped to True by the scheduler once delivered
        }
    )
    save_letters(letters)

    return jsonify({"ok": True, "message": "Letter sealed."}), 201


if __name__ == "__main__":
    # Make sure letters.json exists before the first request so reads never fail.
    if not os.path.exists(LETTERS_FILE):
        save_letters([])

    # Kick off the background scheduler that checks for due letters every day.
    start_scheduler()

    # debug=True gives auto-reload + helpful errors while you are learning.
    # use_reloader=False prevents the scheduler from starting twice (the reloader
    # spawns a second process), which would otherwise send duplicate emails.
    app.run(host="127.0.0.1", port=5000, debug=True, use_reloader=False)
