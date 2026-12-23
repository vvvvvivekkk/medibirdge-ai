# The Android app

The Android app is the same screens as the website, inside an app shell. The tool that does this is
called Capacitor: it puts the built website into an Android project (`web/android/`) and gives it
access to phone features. We use one phone feature so far: an alarm at medicine times.

## What is different from the website

| | Website | Android app |
|---|---|---|
| Where the screens come from | The server sends them | They are inside the app |
| How it stays logged in | A cookie | A token, sent as `Authorization: Bearer ...` |
| Which server it talks to | Its own | The address in `VITE_API_URL`, fixed when the app is built |
| Medicine alarms | A calendar file to download | A phone notification every day at each reminder time |

All of the difference is in one file, `web/src/platform.ts`. No screen knows which of the two it is running in.

The alarm says only "Medicine time". It never names a medicine, because anyone near the phone can read a lock screen.
Logging out removes every alarm. Phone backup of the app's data is switched off (`android:allowBackup="false"`).

## Build it

You need Node 22, Java 21 and the Android SDK (Android Studio installs both Java and the SDK).

```bash
cd web
npm install

# 1. A test build that talks to the server on your own computer.
#    The phone emulator reaches your computer at 10.0.2.2.
npm run android:apk
# The app is at web/android/app/build/outputs/apk/debug/app-debug.apk

# 2. A build for a real server (must be https):
VITE_API_URL=https://your-server.example npm run android:apk
```

Then start the server (`uvicorn app.main:app --port 8000` in `api/`), open an emulator in Android Studio
and drag the `.apk` file onto it. Or open `web/android` in Android Studio and press Run.

On a real phone, `10.0.2.2` does not work. Build with your computer's Wi-Fi address instead, for example
`VITE_API_URL=http://192.168.1.20:8000`, start the server with `--host 0.0.0.0`, and add nothing else:
the server already accepts the app's address (`MEDIBRIDGE_APP_ORIGINS` in `api/app/config.py`).

After any change to the screens, run `npm run android:sync` and build again.

## What has been checked, and what has not

| Check | Result (2026-12-23) |
|---|---|
| The Android project builds a debug app | Yes, 4.5 MB, package `ai.medibridge.app`, Android 7.0 and later |
| Token login from another address (the way the app logs in) | Yes, in a browser: token stored, no cookie, papers and export load, logout clears it |
| The app running on an emulator or a phone | **Not checked.** The build machine has no emulator |
| Medicine alarms ringing on a phone | **Not checked.** The code builds; nobody has seen it ring |
| A signed release build for the Play Store | Not done |

So the first job on a team laptop is: install the app on an emulator, log in as the demo patient,
set a reminder two minutes ahead, and see that the phone rings.

## Known limits

- The token is kept in the app's own web storage. A later version should keep it in the Android Keystore
  (the phone's protected store for secrets).
- PDF papers do not preview inside the app (Android's built-in web view cannot show PDFs). "Open full size" still works.
- The OTP appears only while the app is open. A closed app needs a push message or an SMS; neither exists yet.
- Android may delay an alarm by a few minutes when the phone is saving battery.
- The app icon is still Capacitor's default.
