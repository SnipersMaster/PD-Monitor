# Running it on a server

One server runs everything with Docker Compose (`compose.yml`). `deploy/ansible/server.yml` does steps 1 and 4 for you.

## First start

1. Ubuntu 24.04 with Docker, Compose and `age`. Encrypt the disk (LUKS): photos and the database are not encrypted
   by the application itself.
2. Copy `.env.example` to `.env` and fill in the server part. In `deploy/secrets/` put:
   - `fullchain.pem` and `privkey.pem`, the certificate;
   - `metrics_token`, the same text as `METRICS_TOKEN`, without a line break, readable by all;
   - `alertmanager.yml`, from `deploy/alertmanager/alertmanager.example.yml`.
3. `CONSOLE_NETWORK` is the address range of your VPN. The console answers nobody else.
4. `docker compose --profile monitoring up -d --build`. The database is brought up to date before the application starts.
5. `docker compose exec web python manage.py create_admin admin@example.org "Full Name"`. Add `--operator` for
   someone who should see only the health of the system.

Set up a mail server or SMS service in `.env` before anyone registers. Until then no code can be delivered: the
platform refuses to write codes into its log.

## What talks to what

Only Nginx is reachable from outside. The photo reader reaches the queue and the internal address of the web
application, not the database and not the internet. The console, the internal address and the measurements are refused
at Nginx. Grafana listens on the server itself, port 3000: use SSH forwarding.

## Backup and restore

`deploy/backup.sh` makes an encrypted copy of the database and the photos. Make the key pair on another computer with
`age-keygen`, and keep the private key there. Copy the backups to a second place in the same country.
`deploy/restore.sh` puts one back. Practise it: a backup that was never restored is only a hope.

The console and an alert say so when no backup has finished for 26 hours.

## Changing things

- **A new version:** `git pull`, then step 4 again. Make a backup first.
- **Fields, limits, retention, reading profiles:** in the console. Every change is in the audit log.
- **A reading profile:** first compare it with labelled photos: `manage.py evaluate_reading --help`.
- **Deleting old data:** set the period in the console, look at `manage.py apply_retention`, then run it with
  `--delete`, for example from cron. Copies in backups go when the backups expire.
- **Texts:** `manage.py makemessages -l ar --no-location`, translate `locale/ar/LC_MESSAGES/django.po`, then
  `manage.py compilemessages`.
- **SMS and push:** `notifications/providers.py` has one small class for each provider.

## Limits of this setup

One server means that the platform is down while that server is. The audit log cannot be changed through the
application, but whoever owns the database could remove the protection; send the log to another place if that matters.
