# The API

For the patient, caregiver and doctor apps. Everything is JSON under `/api/v1/`. The full list of calls and fields is
an OpenAPI file at `/api/v1/schema`. `static/web/try.js` is a small working client.

## Signing in

1. `POST account/register`, then `POST account/verify` with the code that was sent. It answers with tokens.
2. Later: `POST account/sign-in`. The answer `otp_required` means: send again with `otp`.
3. Send `Authorization: Bearer <access>`. It lasts 30 minutes.
4. `POST account/refresh` gives a new pair of tokens. **Each refresh token works once.** Run only one refresh at a time:
   using an old one again ends the session, because it may have been stolen.

Administrators and operators cannot sign in here. They use the web console.

## Sending readings

1. `GET fields` lists every field with its labels, unit, type and limits. Build the forms from it.
2. `POST submissions` with a `client_id` that the app makes up (a UUID) and a `kind`: `capd`, `apd` or `measurement`.
   Sending the same `client_id` again gives the same submission, so an app may retry after a lost connection.
3. `POST submissions/{id}/photos` for each photo (multipart: `category`, `number`, `photo`). Sending one twice is harmless.
4. `POST submissions/{id}/read`. Without photos this opens the form for typing at once.
5. Ask `GET submissions/{id}` until `status` is `awaiting_confirmation`, or wait for the push message.
6. Show every value beside the photo. `problems.missing` lists what must be answered. A value with a `flag` must be
   looked at: send it back with `checked: true`, or with a corrected `value`. "I do not know" is an empty `value`
   with `checked: true`.
7. `PATCH submissions/{id}/values` saves values. All of them or none are saved.
8. `POST submissions/{id}/confirm`. The answer `look_again` (409) lists values that deserve a second look. Show them,
   then send `warnings_seen: true`. Nothing is ever blocked for being unusual.

The app must never confirm for the person, and never fill in a value that the reader left empty.

## States of a submission

`pending` → `processing` → `awaiting_confirmation` → `submitted` → `reviewed`, with `clarification` while a doctor's
question is open. To answer: change values if needed, `confirm` again, then `POST submissions/{id}/answer`.

## Access

The patient makes a code (`POST invitations`), the doctor or caregiver enters it (`POST invitations/use`), and the
patient approves (`POST relationships/{id}/approve`). `DELETE relationships/{id}` ends access from the next request on.
A record that someone may not see answers 404, as if it did not exist.

## Errors

`{"code": "...", "detail": "..."}`. Act on `code`; show `detail`, which comes in the language of `Accept-Language`.
Mistakes in single fields come back under the field's name.
