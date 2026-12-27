# The app for Android and iPhone

One app for patients, caregivers and doctors, in English and Arabic; the account decides what it shows. The pages and
everything behind them are shared Kotlin code; Android and iOS each add a thin shell. Administrators use the web pages,
and the app shows them the address.

**For made-up readings only**, like the rest of this repository.

| Folder | What it holds |
|---|---|
| `core` | Talking to the server, the readings that wait on the phone, checking of values |
| `screens` | Every page, and what differs per phone: photos, safe storage |
| `androidApp` | The Android app: background sending, messages |
| `iosApp` | The iPhone app: the Xcode project |

## What it does

- Sign in, make an account, new password, two-step code when the account has one.
- Send CAPD days, APD treatments and home measurements, from photos or typed. The fields come from the server.
- Check every value against the photo. The app never confirms anything by itself.
- Keep readings that cannot be sent, encrypted on the phone, and send them when there is a connection.
- Answer the doctor's questions, correct readings, see earlier ones.
- Invite doctors and caregivers, allow and stop access, read messages.

For doctors:

- Make an account, send documents for verification as photos, see the answer.
- Ask for access with a patient's code, search the patients, see details, plans, notes and trend charts.
- Compare readings with the photo as it was sent, mark them as reviewed, ask the patient a question.
- Nothing about a patient is kept on a doctor's phone, so these pages need a connection.

Not in it yet: setting up two-step sign-in, documents as PDF, the CSV export, trend charts for patients, scanning
an invitation's QR code, changing the email or number, and push messages. Android looks for new messages about once an hour; the iPhone app
shows them only while it is open. Nobody has checked the Arabic as a native speaker.

## Build it

Android needs JDK 21 and the Android SDK:

```sh
./gradlew :androidApp:assembleDebug      # androidApp/build/outputs/apk/debug
```

The iPhone app needs a Mac with Xcode 26.4: open `iosApp/PDMonitor.xcodeproj`, choose your team and run. The
workflow "Patient app" builds and tests both on GitHub, so nobody needs a Mac for that.

| Setting | Meaning |
|---|---|
| `PD_APP_SERVER` | The only server the app uses. Without it the app starts with the trial server and the sign-in page lets you change it. Set it for anything but tests. |
| `PD_KEYSTORE`, `PD_KEYSTORE_PASSWORD` | The file with the Android signing key (alias `pd-monitor`) and its password. Keep both outside this repository. |

For Android these are environment variables or Gradle properties, for iOS `PD_APP_SERVER` is a build setting.

The id of both apps is `app.pdmonitor.patient`. It cannot change once the app is in a store.

## Test it

Start the server with made-up people first (`python manage.py demo`, see the main README).

```sh
PD_SERVER=http://localhost:8000 ./gradlew :core:jvmTest :screens:jvmTest   # without a phone
sh androidApp/test-on-phone.sh                                             # on an Android emulator
```

For the emulator start the server with `DJANGO_ALLOWED_HOSTS=localhost,10.0.2.2`. `PD_PICTURES=<folder>` keeps pictures of the pages. The question in the made-up data can be answered once, so make
the data again before the next run. `iosApp/Tests` does the same in an iPhone simulator.

## Good to know

- Readings that wait and the sign-in are encrypted with a key in the Android key store. On the iPhone the sign-in is
  in the key chain and iOS encrypts the files. Neither goes into a backup.
- The versions in `gradle/libs.versions.toml` belong together, and with the Xcode version. Raise them together.
