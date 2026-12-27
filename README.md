# PD Monitor

The server side of a remote monitoring platform for home peritoneal dialysis. Patients and caregivers send photos
of their readings; the platform reads them; a person checks and confirms every value; doctors whom the patient
approved review the records and trends.

This repository holds the whole server: the API for the apps, the doctors' web pages, the administrators' console,
the photo reader and the files to run it. The app for Android and iPhone, for patients, caregivers and
doctors, is in [mobile](mobile/README.md).

**Not ready for real patients.** It has been tried with invented data only. Before real data the platform needs the
approvals listed in [docs/decisions.md](docs/decisions.md). Never put patient data or passwords in this repository:
it is public.

## Try it on your own computer

You need Python 3.13.

```sh
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt -r requirements-reader.txt
export DJANGO_DEBUG=1
python manage.py migrate
python manage.py demo          # made-up people and readings; prints the accounts and their password
python manage.py runserver
```

- http://localhost:8000/ is for doctors and administrators. An administrator sets up two-step sign-in the first time.
- http://localhost:8000/try is a test page for the patient's and caregiver's side, in English and Arabic.
- Codes for new accounts are printed in the window where the server runs.

Without Redis a photo is read while the request waits, which takes a few seconds.

## Show it to people: a trial on DigitalOcean

[![Deploy to DO](https://www.deploytodo.com/do-btn-blue.svg)](https://cloud.digitalocean.com/apps/new?repo=https://github.com/SnipersMaster/PD-Monitor/tree/main)

The button starts one small server with the made-up people above. Choose a long `TRIAL_PASSWORD`: all of them share it.
Codes for new accounts appear in the app's Runtime Logs. **Everything entered is lost whenever the trial restarts,
and it must never hold real readings.** Running it properly is described in [docs/operations.md](docs/operations.md).

## Tests

```sh
python manage.py test tests --settings=config.settings_test     # add DATABASE_URL to use PostgreSQL
python -m unittest reader.tests                                 # the photo reader, on the sample photos
```

## Where things are

| Folder | What it holds |
|---|---|
| `accounts` | Accounts, sign-in, codes, two-step sign-in, doctor verification |
| `care` | Patients, invitations, approvals. `care/policy.py` alone decides who sees what |
| `records` | Submissions, photos, values, corrections, reviews, questions, notes, plans |
| `reading` | Photo-reading jobs, results and profiles |
| `reader` | The program that reads photos. Runs apart, without Django or a database password |
| `notifications` | Messages in the app, push, SMS, email |
| `reports` | Trends, exports, counts, health checks |
| `dashboard`, `console` | Web pages for doctors, and for administrators and operators |
| `audit` | The audit log, which the database refuses to change, and system events |
| `deploy` | Web server, monitoring, backup and server setup |

More: [the API](docs/api.md), [running it on a server](docs/operations.md),
[decisions and limits](docs/decisions.md).
