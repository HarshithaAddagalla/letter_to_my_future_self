"""
scheduler.py — storage helpers + the daily email-delivery job.

Two jobs live here:
  1. Tiny read/write helpers for letters.json (shared with app.py).
  2. A background scheduler (APScheduler) that runs once a day, finds any
     letter whose deliver_date is today, emails it, and marks it as sent.

Keeping the email + scheduling logic separate from the web routes makes both
halves easier to read and to test on their own.
"""

import os
import json
import html
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime

from dotenv import load_dotenv
from apscheduler.schedulers.background import BackgroundScheduler

# Reload env here too, so this module works even if imported on its own.
load_dotenv()

# Absolute path to letters.json (sits next to this file). Using an absolute path
# means the storage works no matter which directory you launch the app from.
LETTERS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "letters.json")

# Gmail SMTP credentials, pulled from .env. The password must be a Google
# "App Password" (16 chars), NOT your normal account password.
GMAIL_USER = os.getenv("GMAIL_USER")
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD")


# ---------------------------------------------------------------------------
# Storage helpers
# ---------------------------------------------------------------------------
def load_letters():
    """Return the list of letters, or an empty list if the file is missing/empty."""
    if not os.path.exists(LETTERS_FILE):
        return []
    try:
        with open(LETTERS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, ValueError):
        # If the file got corrupted, fail safe with an empty list rather than crash.
        return []


def save_letters(letters):
    """Write the full list back to disk (pretty-printed so it's human-readable)."""
    with open(LETTERS_FILE, "w", encoding="utf-8") as f:
        json.dump(letters, f, indent=2, ensure_ascii=False)


# ---------------------------------------------------------------------------
# Email delivery
# ---------------------------------------------------------------------------
def _pretty_written_on(letter):
    """Return a friendly 'written on' date string from the created_at timestamp."""
    created_at = letter.get("created_at", "")
    return created_at.split("T")[0] if created_at else "some time ago"


def build_email_text(letter):
    """
    Plain-text version of the letter.

    This is the fallback shown by email clients that can't (or won't) render
    HTML, so the recipient always sees their words even without the design.
    """
    name = letter.get("name", "Friend")
    written_on = _pretty_written_on(letter)

    return (
        f"Dear {name},\n\n"
        f"On {written_on}, you wrote a letter to your future self.\n"
        f"That day has arrived. Here is what you said:\n\n"
        f"----------------------------------------\n\n"
        f"{letter.get('letter', '')}\n\n"
        f"----------------------------------------\n\n"
        f"With warmth,\n"
        f"Your past self\n"
    )


def build_email_html(letter):
    """
    HTML version of the letter, styled to look like the app's cream + gold
    envelope.

    Email-client notes (why it's built this way):
      - Uses a TABLE layout with INLINE styles — the only reliable approach
        across Gmail, Outlook, Apple Mail, etc.
      - NO external images and NO <svg>: Gmail strips SVG and often blocks
        remote images, which is exactly the "images not loading" problem.
        The envelope flap, corner flourishes and wax seal are all drawn with
        CSS (border tricks, border-radius) and Unicode glyphs instead.
      - Fonts gracefully fall back to Georgia/Arial if the Google fonts the
        web page uses aren't available in the mail client.
    """
    name = letter.get("name", "Friend")
    written_on = _pretty_written_on(letter)

    # Escape the user's text so it can't break our HTML, then turn the
    # newlines they typed into <br> so paragraphs are preserved.
    safe_letter = html.escape(letter.get("letter", "")).replace("\n", "<br>")

    # A friendly "delivered on …" line using the stored date + time.
    deliver_date = letter.get("deliver_date", "")
    deliver_time = letter.get("deliver_time", "")
    when = deliver_date
    if deliver_time:
        when = f"{deliver_date} at {deliver_time}"

    # Palette mirrors static/style.css.
    cream = "#FAF7F0"
    gold = "#C9A84C"
    card = "#FFFDF8"
    ink = "#4A4032"
    flap_tint = "#F3EAC9"

    serif = "'Cormorant Garamond', Georgia, 'Times New Roman', serif"
    sans = "'Inter', Arial, Helvetica, sans-serif"

    # A reusable gold corner flourish glyph (floral bullet).
    corner = (
        f'<span style="font-size:22px;color:{gold};line-height:1;">&#10087;</span>'
    )

    return f"""\
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <!-- Mail clients that support it will pull the real fonts; others fall back. -->
  <style>
    @import url('https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,500;1,500&family=Inter:wght@400;500&display=swap');
  </style>
</head>
<body style="margin:0;padding:0;background-color:{cream};">
  <!-- Outer wrapper: full-width cream background -->
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0"
         style="background-color:{cream};">
    <tr>
      <td align="center" style="padding:32px 16px;">

        <!-- The envelope card -->
        <table role="presentation" width="600" cellpadding="0" cellspacing="0"
               style="width:600px;max-width:600px;background-color:{card};
                      border:1px solid {gold};border-radius:4px;">

          <!-- Triangular fold-flap (border trick: a downward-pointing triangle) -->
          <tr>
            <td style="padding:0;line-height:0;font-size:0;">
              <div style="width:0;height:0;margin:0 auto;
                          border-left:300px solid transparent;
                          border-right:300px solid transparent;
                          border-top:70px solid {flap_tint};"></div>
            </td>
          </tr>

          <!-- Top corner flourishes -->
          <tr>
            <td style="padding:10px 24px 0 24px;">
              <table role="presentation" width="100%" cellpadding="0" cellspacing="0">
                <tr>
                  <td align="left">{corner}</td>
                  <td align="right">{corner}</td>
                </tr>
              </table>
            </td>
          </tr>

          <!-- Heading + the letter itself -->
          <tr>
            <td style="padding:6px 48px 8px 48px;">
              <h1 style="margin:0 0 20px 0;font-family:{serif};font-style:italic;
                         font-weight:500;font-size:28px;color:{ink};text-align:center;">
                Dear {html.escape(name)},
              </h1>
              <p style="margin:0 0 16px 0;font-family:{sans};font-size:13px;
                        color:{gold};text-align:center;">
                You wrote this on {written_on}. That day has arrived.
              </p>
              <div style="font-family:{serif};font-size:19px;line-height:1.7;
                          color:{ink};">
                {safe_letter}
              </div>
              <p style="margin:24px 0 0 0;font-family:{serif};font-style:italic;
                        font-size:18px;color:{ink};text-align:right;">
                — Your past self
              </p>
            </td>
          </tr>

          <!-- Wax seal + delivery note -->
          <tr>
            <td align="center" style="padding:18px 0 6px 0;">
              <div style="display:inline-block;width:64px;height:64px;line-height:64px;
                          border-radius:50%;background-color:{cream};
                          border:2px solid {gold};color:{gold};font-size:30px;
                          text-align:center;font-family:{serif};">
                &#10022;
              </div>
              <p style="margin:12px 0 0 0;font-family:{sans};font-size:12px;
                        color:{ink};opacity:0.75;">
                Delivered on {when}
              </p>
            </td>
          </tr>

          <!-- Bottom corner flourishes -->
          <tr>
            <td style="padding:0 24px 16px 24px;">
              <table role="presentation" width="100%" cellpadding="0" cellspacing="0">
                <tr>
                  <td align="left">{corner}</td>
                  <td align="right">{corner}</td>
                </tr>
              </table>
            </td>
          </tr>

        </table>
      </td>
    </tr>
  </table>
</body>
</html>
"""


def send_email(to_address, text_body, html_body):
    """
    Send one multipart email (plain text + HTML envelope) through Gmail SMTP.

    A 'multipart/alternative' message bundles both versions; the mail client
    picks the richest one it can show (HTML), but always has the text fallback.

    Raises if credentials are missing so the caller can log the problem instead
    of silently dropping the letter.
    """
    if not GMAIL_USER or not GMAIL_APP_PASSWORD:
        raise RuntimeError(
            "GMAIL_USER / GMAIL_APP_PASSWORD are not set in .env — cannot send email."
        )

    msg = MIMEMultipart("alternative")
    msg["Subject"] = "A letter from your past self"
    msg["From"] = GMAIL_USER
    msg["To"] = to_address

    # Order matters: attach plain text FIRST, HTML LAST. Clients render the
    # last part they understand, so HTML wins where it's supported.
    msg.attach(MIMEText(text_body, "plain", "utf-8"))
    msg.attach(MIMEText(html_body, "html", "utf-8"))

    # SMTP_SSL connects over an encrypted channel (port 465) from the start.
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(GMAIL_USER, GMAIL_APP_PASSWORD)
        server.send_message(msg)


# ---------------------------------------------------------------------------
# The daily job
# ---------------------------------------------------------------------------
def is_due(letter, now):
    """
    True if this unsent letter's scheduled moment (deliver_date + deliver_time)
    has arrived. Letters saved before times existed default to 09:00.
    """
    if letter.get("sent"):
        return False

    deliver_date = letter.get("deliver_date")
    if not deliver_date:
        return False

    deliver_time = letter.get("deliver_time", "09:00")
    try:
        scheduled = datetime.strptime(
            f"{deliver_date} {deliver_time}", "%Y-%m-%d %H:%M"
        )
    except ValueError:
        return False

    return now >= scheduled


def deliver_due_letters():
    """
    Find every unsent letter whose scheduled date+time has arrived, email it,
    and mark it as sent. Runs every minute (and once at startup), so letters go
    out at the exact time you chose.
    """
    now = datetime.now()
    letters = load_letters()
    changed = False

    for letter in letters:
        if is_due(letter, now):
            try:
                text_body = build_email_text(letter)
                html_body = build_email_html(letter)
                send_email(letter["email"], text_body, html_body)
                letter["sent"] = True
                changed = True
                print(f"[scheduler] Delivered letter to {letter['email']}.")
            except Exception as exc:  # noqa: BLE001 — log and keep going
                # Don't let one failed send stop the rest; we'll retry tomorrow.
                print(f"[scheduler] Failed to send to {letter.get('email')}: {exc}")

    if changed:
        save_letters(letters)


def start_scheduler():
    """
    Start the background scheduler.

    - Runs deliver_due_letters() every minute so letters are sent at the exact
      date + time you picked (resolution is one minute).
    - Also runs it once right now, so anything already due goes out immediately
      on startup instead of waiting for the next tick.
    """
    scheduler = BackgroundScheduler(daemon=True)
    # interval trigger: check every minute for letters whose moment has arrived.
    scheduler.add_job(deliver_due_letters, "interval", minutes=1, id="delivery_check")
    scheduler.start()
    print("[scheduler] Started — checking every minute for letters that are due.")

    # Catch up immediately on anything already due.
    deliver_due_letters()

    return scheduler
