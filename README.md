# PD Monitor: backend

Django REST API for the proof of concept of a home peritoneal dialysis log. A patient photographs a CAPD log, an APD machine screen or a blood pressure monitor, checks the values and sends them. A doctor the patient has allowed sees the records and trends, reviews them and asks questions.

> **Made-up readings only.** This is a test version. Doctors are not verified, and nobody has approved it for real patient data.

## Run it

Needs Python 3.10 or newer.

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
export DJANGO_DEBUG=1
python manage.py migrate
python manage.py createsuperuser   # for /admin/, optional
python manage.py runserver
```

The API is at `http://127.0.0.1:8000/api/`. Without `DATABASE_URL` it uses a local SQLite file. Run the tests with `python manage.py test`.

On a server, leave `DJANGO_DEBUG` unset and set the variables listed in `.env.example`. Run `python manage.py collectstatic`, then `gunicorn config.wsgi`, behind a proxy that provides HTTPS and always sets `X-Forwarded-Proto` itself.

## API

Send `Authorization: Token <token>` with every request except `health`, `register` and `login`. Bodies are JSON, except the photo.

| Request | Who | What it does |
| --- | --- | --- |
| `GET health` | anyone | Checks the app and database |
| `POST register` | anyone | `username`, `password`, `name`, `role` (`patient` or `doctor`); returns a token |
| `POST login`, `POST logout` | anyone, signed in | Logout ends the session on every device |
| `GET me`, `DELETE me` | signed in | Own account, including the patient's code; delete removes a patient's records and photos |
| `POST me/code` | patient | Replaces the code |
| `GET me/access-log` | patient | Which doctors opened what, and when |
| `GET links` | signed in | Requests and permissions, with their history |
| `POST links` | doctor | Asks for access with a patient's `code` |
| `POST links/<id>/allow`, `decline`, `stop` | patient | Decides on a request, or ends access |
| `GET records` | signed in | Filters: `patient`, `kind`, `since`, `until`, `page` |
| `POST records` | patient | Sends a record (below) |
| `GET records/<id>` | signed in | Readings, mismatches and messages |
| `PUT records/<id>/photo` | patient | Multipart file `photo`: JPEG, PNG or WebP, up to 10 MB, once |
| `GET records/<id>/photo` | signed in | The original photo |
| `POST records/<id>/review` | doctor | Marks as reviewed, with an optional note in `text` |
| `POST records/<id>/question` | doctor | Asks the patient a question in `text` |
| `POST records/<id>/answer` | patient | Answers it in `text` |
| `POST records/<id>/ease` | patient | `ease`: 1 easy, 0 all right, -1 hard |
| `GET patients` | doctor | Patients who allow access, with the number of records to review |
| `GET patients/<id>/trends` | signed in | Ultrafiltration, blood pressure and weight over time |
| `GET results` | signed in | How often photo readings were right, for the records this person may see; totals for administrators |

### Sending a record

```json
{
  "kind": "vitals",
  "how": "live",
  "digits": "western",
  "client_id": "5f0c1c1e-6a53-4a55-9d0c-1f7f3d1f0a11",
  "seconds": 42,
  "comment": "",
  "readings": [
    {"key": "date", "raw": "2026-12-20", "state": "clear", "value": "2026-12-20"},
    {"key": "sys", "raw": "184", "state": "unsure", "value": "134", "checked": true}
  ]
}
```

- `kind` is `capd`, `apd` or `vitals`. The fields of each are in `monitor/readings.py`. CAPD exchanges also carry a `group`, from 0 to 7.
- `how` is `live` (read from a photo), `prepared` (practice photo) or `typed`.
- `raw` is what was read from the photo, `value` what the patient confirmed. Both are kept.
- `state` is `clear`, `unsure`, `unreadable` or `absent`. An `unsure` or `unreadable` value is refused unless `checked` says the patient looked at it.
- Send the same `client_id` again after a lost connection and no duplicate is made.

## Rules the backend enforces

- A doctor reads nothing until the patient allows it, and loses access at once when the patient stops it.
- Readings and photos cannot be changed after sending. Reviews, questions and answers are added beside them.
- Administrators manage accounts, not patient records.
- Unusual values are stored, not refused. No clinical ranges are set, because a clinician has to give them.

## Not included

- **Reading photos.** The app sending the record does that. The backend stores the result.
- Doctor verification, caregiver logins, notifications, password recovery and two-step sign-in.
- Token expiry. A token works until logout.
