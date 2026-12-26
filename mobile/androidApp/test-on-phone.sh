#!/bin/sh
# Runs PhoneTest on the connected phone or emulator, against the server on this computer.
set -e
adb shell settings put global hide_error_dialogs 1 # a slow emulator says that its own apps do not respond
adb reverse tcp:8000 tcp:8000
# The storage of an emulator comes a little after its start.
for try in $(seq 40); do adb push ../static/web/samples/capd-english.jpg /sdcard/Pictures/capd-english.jpg && break; sleep 3; done
adb shell am broadcast -a android.intent.action.MEDIA_SCANNER_SCAN_FILE -d file:///sdcard/Pictures/capd-english.jpg
PD_APP_SERVER=http://localhost:8000 ./gradlew :androidApp:connectedDebugAndroidTest || { adb logcat -d > logcat.txt; adb logcat -d -b crash; exit 1; }
