# Letter to My Future Self ✉️

A small, beautiful web app where you write a letter to your future self, pick a
delivery date, and have it emailed to you on that day. Cream + gold envelope
aesthetic, vanilla front-end, Flask back-end. No database — letters are stored
in a simple JSON file.

## Features

- **Three screens, no router** — write → sending animation → confirmation, all
  toggled with a single CSS class in `script.js`.
- **Envelope-card design** — CSS fold-flap, SVG corner flourishes, a wax-seal
  send button, and a dotted-cream background.
- **File-based storage** — every letter is appended to `app/letters.json`.
- **Daily delivery job** — APScheduler checks once a day (09:00) and emails any
  letter whose `deliver_date` is today, via Gmail SMTP.

## Project structure

```
Letter_To_My_Future_Self/
├── requirements.txt
├── README.md
└── app/
    ├── app.py            # Flask server + /send-letter endpoint
    ├── scheduler.py      # storage helpers + APScheduler daily email job
    ├── letters.json      # auto-created store of letters (git-ignored)
    ├── .env              # GMAIL_USER, GMAIL_APP_PASSWORD, SECRET_KEY (git-ignored)
    ├── static/
    │   ├── style.css     # the cream + gold aesthetic
    │   ├── script.js     # screen switching + fetch() submit
    │   └── flourish.svg  # corner decoration (rotated into all 4 corners)
    └── templates/
        └── index.html    # single page holding all three screens
```

## Setup

1. **Create a virtual environment and install dependencies**

   ```bash
   python -m venv .venv
   # Windows (PowerShell):
   .venv\Scripts\Activate.ps1
   # macOS / Linux:
   source .venv/bin/activate

   pip install -r requirements.txt
   ```

2. **Configure your Gmail credentials** in `app/.env`:

   ```env
   GMAIL_USER=your-address@gmail.com
   GMAIL_APP_PASSWORD=your16charapppassword
   SECRET_KEY=some-long-random-string
   ```

   > `GMAIL_APP_PASSWORD` is a Google **App Password** (16 characters), not your
   > normal password. Turn on 2-Step Verification, then create one at
   > <https://myaccount.google.com/apppasswords>.

3. **Run the app**

   ```bash
   cd app
   python app.py
   ```

   Open <http://127.0.0.1:5000> and write your letter.

## How delivery works

- On submit, the front-end POSTs JSON to `/send-letter`, which validates the
  data and appends it to `letters.json`.
- `scheduler.py` starts a background job that runs every day at 09:00 (and once
  immediately at startup). It finds unsent letters dated *today*, emails them,
  and flips their `sent` flag to `true`.

### Testing delivery right now

Set a letter's `deliver_date` to **today** (the picker enforces a 1-year
default, but you can choose any future date). To verify email end-to-end,
temporarily edit a record in `letters.json` so its `deliver_date` equals today
and `sent` is `false`, then restart the app — the startup catch-up run will send
it immediately.

## Notes

- The app runs with `use_reloader=False` so the scheduler doesn't start twice
  and send duplicate emails.
- This is a learning project: the code is commented throughout. For production
  you'd want a real database, retries, time-zone handling, and HTTPS.
```
