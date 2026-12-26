# Decisions and limits

## Decided by the project owner

- Caregivers have their own login, invited by an adult patient.
- The first patients are in Oman.

## Working choices, to be decided

These follow the recommendations of the decision paper. Each can be changed without rebuilding the platform, or says so.

| Question | What the platform does now | Where to change it |
|---|---|---|
| Youngest patient | 18 | `MINIMUM_PATIENT_AGE`. Guardians for children need new work |
| What a doctor sees after approval | The whole record | Narrower scopes need new work; `scope` is already stored |
| Who may confirm values | The patient, or a caregiver if the patient allows it | When the patient approves the caregiver |
| How doctors are verified | By an administrator, who names the register checked and the license's end date | `accounts/services.py` |
| A doctor changes details after being verified | Access goes on; an administrator is told | `accounts/services.py` |
| Two-step sign-in for doctors | Offered. Required for administrators and operators | `DOCTOR_MFA_REQUIRED` |
| Time to review | 2 working days, weekend Friday and Saturday. A target only: nothing is escalated | `REVIEW_TARGET_WORKING_DAYS` |
| Urgent symptoms | The pages say that nobody watches in real time | `URGENT_CONTACT` |
| How long data is kept | For ever, until a period is approved | Console, Settings |
| Required fields and limits | A small set of required fields. **No limits are set: a clinician has to give them** | Console, Settings |
| Codes and alerts | Codes by SMS or email. Other alerts in the app, and by push only if the person agrees | `notifications/` |
| Reading confidence below which a value is flagged | 0.95, a first guess | Console, Photo reading |

## The photo reader

It uses the PP-OCR models through the `rapidocr` package instead of the `paddleocr` package: the same family of models,
packaged so that the reader needs no internet access.

- It was tried on four invented pictures only. Its accuracy on real photos, machines and handwriting is unknown.
- It does **not** read Arabic-Indic digits (٠١٢٣). Those values come out empty or flagged, and the person types them.
- The reading profiles are general ones. Each machine model and log form needs its own, tested on labelled photos.

## Before real patient data

- Legal advice on Omani health data rules, including the ministry's permit, hosting and how long records are kept.
- A named healthcare organization that is responsible for the records.
- A clinician's approval of the fields, units, limits and wording, and a native speaker's check of the Arabic.
- A security test by someone who did not build this, and a practised restore.

## Left out on purpose

- Emergency access without the patient's approval.
- Alarms, scores or advice. The platform shows what was sent; it never judges it.
- Direct connections to dialysis machines.
