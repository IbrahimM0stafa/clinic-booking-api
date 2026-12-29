# Clinic Booking API

A backend for booking doctor appointments. Two patients can never book the same slot, even if they send the request at the same moment.

Built with FastAPI, SQLAlchemy and PostgreSQL.

**Try it live:** https://clinic-booking-api-hnix.onrender.com/docs

It runs on a free server that sleeps when nobody uses it, so the first request can take about a minute. Anyone can register as a patient, but please use made-up details.

## What it does

- Several clinics share one app. Staff see only their own clinic's data.
- Four roles: platform owner, clinic admin, doctor and patient.
- Patients book, move and cancel appointments. Every change is recorded.
- Two people can never book the same slot, and a doctor's slots can never overlap.
- Patients get a reminder email about 24 hours before the appointment.

## Run it

You need Python 3.11 or newer, and Docker.

```bash
docker compose up -d
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env             # then set JWT_SECRET, see the comment inside
alembic upgrade head
python -m app.auth.create_owner    # creates the first platform owner
uvicorn app.main:app --reload
```

Reminder emails are sent by a separate program. Run it in a second terminal:

```bash
python -m app.reminders.worker
```

No real emails are sent. Read them in Mailpit at http://localhost:8025.

Open http://localhost:8000/docs to try the endpoints.

The database is published on port 5433, so it doesn't clash with a PostgreSQL server already running on 5432.

### Or run everything in Docker

You only need Docker and a `.env` file with `JWT_SECRET` set. This builds the image, updates the database, and starts the API and the worker:

```bash
docker compose --profile app up --build -d
docker compose --profile app run --rm api python -m app.auth.create_owner
```

Stop your own `uvicorn` first, because both use port 8000.

## Deploy it

| Part | Runs on |
|---|---|
| API | Render, set up by `render.yaml` |
| Database | Neon (PostgreSQL) |
| Reminder worker | GitHub Actions, every hour, set up by `.github/workflows/reminders.yml` |
| Emails | Any SMTP provider that supports STARTTLS on port 587, such as Brevo |

1. Create a PostgreSQL database on Neon and copy its connection string.
2. On Render, create a Blueprint from this repository and paste the connection string as `DATABASE_URL`. Render updates the tables every time it deploys.
3. Create the platform owner from your own computer, with `DATABASE_URL` set to the live database: `python -m app.auth.create_owner`
4. If a website will use the API, set `CORS_ORIGINS` on Render to its address, such as `["https://example.com"]`. Browsers block every other website.
5. In the GitHub repository settings, add the Actions secrets `DATABASE_URL`, `SMTP_HOST`, `SMTP_USER`, `SMTP_PASSWORD` and `EMAIL_FROM`. Then add the variable `REMINDERS_ENABLED` with the value `true`.

A free Render service sleeps when nobody uses it, so the first request can take about a minute.

## Play the full story

This script creates a clinic, a doctor, a slot and a booking, then shows a second patient being refused. It asks for the platform owner's login:

```bash
python scripts/demo.py
```

Add an address to use a deployed API instead of the one on your computer. The data it creates stays in the database.

## Run the checks

```bash
python -m pytest
ruff check .
ruff format --check .
mypy
```

GitHub Actions runs the same checks on every pull request.

## Change the database

Edit the models, then create a migration, read it, and apply it:

```bash
alembic revision --autogenerate --rev-id 0010 -m "describe the change"
alembic upgrade head
```

## Structure

Code is grouped by feature. Each feature has a router (HTTP), a service (business rules), models (tables) and schemas (request and response shapes).

```
app/
  main.py      creates the app
  core/        config, database, security, errors
  auth/
  clinics/
  doctors/
  slots/
  bookings/
  reminders/   reminder emails and the worker that sends them
migrations/    database changes, in order
scripts/       the demo
tests/
```

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| POST | `/auth/register` | Create a patient account (409 if the email is taken) |
| POST | `/auth/login` | Get an access token (429 after 5 wrong passwords, for 15 minutes) |
| GET | `/auth/me` | See the logged-in user |
| POST | `/auth/change-password` | Change your own password, which logs you out everywhere |
| POST | `/clinics` | Create a clinic and its first admin, platform owner only |
| GET | `/clinics` | List clinics |
| GET | `/clinics/{id}/doctors` | List a clinic's doctors |
| POST | `/doctors` | Add a doctor and their login to your clinic, admins only |
| GET | `/doctors` | List doctors. Filter: `specialty` |
| GET | `/doctors/{id}/slots` | List free slots. Filters: `from_date`, `to_date` |
| POST | `/slots` | Add a slot to your own schedule, doctors only |
| DELETE | `/slots/{id}` | Remove your own slot, doctors only (409 if it was ever booked) |
| POST | `/bookings` | Book a slot, patients only (409 if it is taken) |
| GET | `/bookings/mine` | See your own bookings, patients only. Filters: `status`, `from_date`, `to_date` |
| GET | `/bookings` | See your clinic's bookings, admins only. Filters: `doctor_id`, `status`, `from_date`, `to_date` |
| GET | `/bookings/{id}/history` | See who booked, moved or cancelled, admins only |
| GET | `/schedule` | See your own slots and who booked them, doctors only. Filters: `from_date`, `to_date` |
| POST | `/bookings/{id}/reschedule` | Move your own booking to another slot with the same doctor |
| POST | `/bookings/{id}/cancel` | Cancel your own booking, which frees the slot |

Dates look like `2030-01-06`, include both days, and use the clinic's timezone.

The two booking lists arrive in pages: `?limit=20&offset=40` skips 40 bookings and returns the next 20. The limit can be up to 100. The response is `{"items": [...], "total": 57}`.

## How double-booking is prevented

Checking whether a slot is free and then saving is unsafe, because two requests can both see "free" before either one saves. Instead, a partial unique index in PostgreSQL allows only one active booking per slot. The second request fails in the database and the API returns 409.

`test_ten_people_booking_at_once_gives_one_booking` checks this with ten simultaneous attempts.

## How overlapping slots are prevented

An exclusion constraint in PostgreSQL refuses a slot if the same doctor already has one whose time range overlaps. Back-to-back slots are allowed. The service also locks the doctor's row while adding a slot, because simultaneous inserts could otherwise deadlock.

## How a failed reschedule keeps the booking

Rescheduling changes the slot on the existing booking in one update, instead of cancelling and booking again. If the new slot is taken, the unique index refuses the update and nothing changes.

## How reminders work

Booking, moving or cancelling also updates the reminder, in the same transaction. The worker looks for due reminders every minute, or every hour when deployed, and marks each one as sent. Several workers can run at once, because each reminder is locked while it is being sent.

If the worker crashes right after sending an email and before saving that, the email is sent again. A rare duplicate is better than a missed reminder. Bookings made less than 24 hours ahead get no reminder.

## How password guessing is limited

After 5 failed logins for the same email, the API refuses more for 15 minutes, even with the right password. Unknown emails are limited in the same way, so the answer doesn't reveal who has an account. The count is in PostgreSQL, so it survives a restart.

Each attempt is saved before its password is checked. That way, many guesses sent at the same moment can't all get through.

The limit is per email, not per IP address. Someone could therefore block another person's login for a short time, or try one common password on many emails.

## How old logins are cancelled

A login token is valid for 30 minutes, and the server doesn't store it. To cancel tokens early, each user has a version number, and every token carries a copy of it. Changing the password raises the number, so all older tokens stop working at once.

This costs no extra query, because the API already loads the user on every request.
