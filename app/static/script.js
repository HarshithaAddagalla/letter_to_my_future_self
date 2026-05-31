/* =====================================================================
   script.js — screen switching + form submission
   ---------------------------------------------------------------------
   No framework, no router. We just toggle an `is-active` class to show one
   of three <section class="screen"> elements at a time, and POST the form
   to the Flask backend with fetch().
   ===================================================================== */

// Grab the elements we'll touch repeatedly. Doing this once is tidier + faster.
const screens = {
  write: document.getElementById("screen-write"),
  sending: document.getElementById("screen-sending"),
  done: document.getElementById("screen-done"),
};

const form = document.getElementById("letter-form");
const nameInput = document.getElementById("name");
const emailInput = document.getElementById("email");
const letterInput = document.getElementById("letter");
const dateInput = document.getElementById("deliver-date");
const timeInput = document.getElementById("deliver-time");
const errorEl = document.getElementById("form-error");

const deliveryNoteDate = document.getElementById("delivery-note-date");
const confirmEmail = document.getElementById("confirm-email");
const confirmDate = document.getElementById("confirm-date");
const againBtn = document.getElementById("again-btn");

/* ---------------------------------------------------------------------
   Helpers
   --------------------------------------------------------------------- */

// Show exactly one screen by name; hide the others.
function showScreen(name) {
  Object.entries(screens).forEach(([key, el]) => {
    el.classList.toggle("is-active", key === name);
  });
}

// Format a date (+ optional time) into a friendly string.
// prettyDate("2027-05-31")          -> "May 31, 2027"
// prettyDate("2027-05-31", "09:30") -> "May 31, 2027 at 9:30 AM"
function prettyDate(isoString, timeString) {
  if (!isoString) return "—";
  // Combine date + time so it parses in local time (avoids UTC off-by-one).
  const time = timeString || "00:00";
  const d = new Date(isoString + "T" + time + ":00");

  const datePart = d.toLocaleDateString(undefined, {
    year: "numeric",
    month: "long",
    day: "numeric",
  });
  if (!timeString) return datePart;

  const timePart = d.toLocaleTimeString(undefined, {
    hour: "numeric",
    minute: "2-digit",
  });
  return `${datePart} at ${timePart}`;
}

// Return an ISO date string for "today + n years", used as the default.
function isoDatePlusYears(years) {
  const d = new Date();
  d.setFullYear(d.getFullYear() + years);
  // toISOString() is UTC; slice off the time. Good enough for a default value.
  return d.toISOString().slice(0, 10);
}

/* ---------------------------------------------------------------------
   Initial setup
   --------------------------------------------------------------------- */

// Default the delivery date to one year from today and prevent past dates.
const defaultDate = isoDatePlusYears(1);
dateInput.value = defaultDate;
dateInput.min = new Date().toISOString().slice(0, 10);

// Default the delivery time to 09:00 (a gentle morning arrival).
const defaultTime = "09:00";
timeInput.value = defaultTime;

// Keep the "will be delivered on …" hint in sync with the date + time pickers.
function updateDeliveryNote() {
  deliveryNoteDate.textContent = prettyDate(dateInput.value, timeInput.value);
}
updateDeliveryNote();
dateInput.addEventListener("change", updateDeliveryNote);
timeInput.addEventListener("change", updateDeliveryNote);

/* ---------------------------------------------------------------------
   Form submission
   --------------------------------------------------------------------- */
form.addEventListener("submit", async (event) => {
  // Stop the browser from doing a full-page reload; we handle it with fetch.
  event.preventDefault();
  errorEl.textContent = "";

  // Collect + trim values.
  const payload = {
    name: nameInput.value.trim(),
    email: emailInput.value.trim(),
    letter: letterInput.value.trim(),
    deliver_date: dateInput.value,
    deliver_time: timeInput.value,
  };

  // Lightweight client-side validation (the server validates again, for safety).
  if (
    !payload.name ||
    !payload.email ||
    !payload.letter ||
    !payload.deliver_date ||
    !payload.deliver_time
  ) {
    errorEl.textContent = "Please fill in every field before sealing your letter.";
    return;
  }

  try {
    const res = await fetch("/send-letter", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();

    if (!res.ok || !data.ok) {
      // Surface the server's validation message to the user.
      errorEl.textContent = data.error || "Something went wrong. Please try again.";
      return;
    }

    // Success! Fill in the confirmation details now so they're ready.
    confirmEmail.textContent = payload.email;
    confirmDate.textContent = prettyDate(payload.deliver_date, payload.deliver_time);

    // Play the sending animation for ~2 seconds, then reveal confirmation.
    showScreen("sending");
    setTimeout(() => showScreen("done"), 2000);
  } catch (err) {
    // Network error / server down.
    errorEl.textContent = "Could not reach the server. Is the app running?";
  }
});

/* ---------------------------------------------------------------------
   "Write another letter" — reset the form and go back to screen 1.
   --------------------------------------------------------------------- */
againBtn.addEventListener("click", () => {
  form.reset();
  // form.reset() wipes the date/time too, so restore the sensible defaults.
  dateInput.value = defaultDate;
  timeInput.value = defaultTime;
  updateDeliveryNote();
  errorEl.textContent = "";
  showScreen("write");
});
