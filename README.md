# Lab 6 · Baby Monitor

## Local cry detection with one INMP441 on an ESP32-S3

This ESP-IDF project classifies one-second windows of 16 kHz mono audio locally. It saves no recordings. RainMaker receives switch states, cry events and alert text. Audio stays on the ESP32-S3. The original laboratory handout uses a two-microphone Box Lite. This adaptation takes mono audio directly from one external microphone.

![One microphone wiring](one-mic.png)

Disconnect power before wiring. Follow the printed pin names. Keep the microphone opening clear.

| INMP441 | ESP32-S3 | Diagram row |
|---|---|---|
| VDD | 3V3 | 1 |
| GND | GND | 4 |
| L/R | GND | 4 |
| SD | GPIO14 | 7 |
| WS | GPIO17 | 10 |
| SCK | GPIO18 | 13 |

GPIO17 (WS) is beside GPIO18 (SCK) on the ESP32-S3-DevKitC-1. When updating an existing build, disconnect power, move only the board end of the WS wire to the pin labeled 17, then reconnect USB and upload the updated firmware.

Open this folder in VS Code. Build with PlatformIO. Uploading replaces the firmware currently on the selected board. Use the S3's UART port if available and monitor at 115200 baud.

## Testing in PlatformIO

Choose lab6_s3_mic → Monitor at 115200 baud. Compare a quiet room, speech, then a few seconds of recorded crying played from a phone at moderate volume. Keep Live Alerts off for the first pass. Each `RMS` line shows the original Edge Impulse (EI) score and the combined score. Look for `matched pair`. The detector checks two adjacent one-second windows together. Both need some evidence and their combined score must reach 0.62. A `speech filtered` line means the speech, room or background check blocked a potential match. A `support` line alone cannot trigger an alert. A combined score of zero means the two-window check was skipped. Neither score is an accuracy percentage. Check for false positives on speech and music before enabling Live Alerts. A peak near 32768 can indicate clipping. Reduce playback volume or move the phone farther away.

### Memory monitor

Open **lab6_s3_mic → Monitor** at **115200 baud** and look for `Heap free/total (bytes)`. The first reading appears at startup. Subsequent readings appear every five seconds, including while RainMaker is connecting. Compare the first number (free bytes) with the second (total heap bytes) before and after the microphone starts. The difference is the memory currently in use.

This build uses internal RAM. `PSRAM heap disabled` means the firmware has no external heap enabled. If a build registers a PSRAM heap, the same line shows its free and total bytes separately.

## Accuracy check

The [speech evaluation](tests/accuracy/SPEECH.md) shows how to reproduce the results. On 1,085 original clips the detector got 1,019 correct (93.92%). The latest change reduced false alarms on speech from 12 to 7 out of 273 clips. Both versions detected the same 372 of 400 cries. On a separate replay of 591 clips with added background noise, false alarms dropped from 29 to 25 and misses stayed at 44. These comparisons reuse known test clips. Check the mic in the actual room before a demo.

## Implementation

[Edge Impulse project 1195781](https://studio.edgeimpulse.com/studio/1195781/impulse/1/deployment) uses the v2 quantized EON C++ export under components/ei. Keep the ESP-IDF CMakeLists.txt and detector.cpp/h when updating the exported SDK, model-parameters and tflite-model folders. The firmware uses a 4 MB single-app partition layout and internal RAM on the 16 MB flash / 8 MB PSRAM S3. USB updates only. src/main.c collects the left I²S slot and prints relative RMS, peak and classification scores.

Two small convolutional networks analyze how the sound spectrum changes. A support vector machine combines the original EI score with acoustic measurements from the two latest seconds. Their output is combined using the settings in src/cry_weights.h. The local speech and room checks in src/speech.c use the two most recent spectra with the speech, room, ambient and noise weights in src/. The room weights were calibrated on this Lab 6 mic. Retest after moving it. The microphone reads just the left slot with 64 bit clocks per frame and reuses its audio buffer for network calculations. No Arduino libraries or external RAM are needed.

The classifier was trained with this exact EI export. Regenerate features and revalidate the combined model whenever the base model changes. The training data include material for noncommercial use. See the [sources and credits](tests/accuracy/README.md#data-and-credits) before sharing.

This classroom prototype can miss cries and trigger on unrelated sounds. Keep it for demonstration only.

The bundled ESP-DSP helper dsps_pwroftwo.cpp includes sdkconfig.h first so the S3 FFT helpers are enabled. Preserve this include when refreshing the SDK.

## RainMaker and Alexa

For the demo, use Alexa to control Live Alerts and ESP RainMaker for the phone notification. In our test, Alexa's Smart Home routine trigger list showed no Lab 6 devices. No automatic Alexa announcement is configured.

1. Enable Bluetooth and notification permissions for ESP RainMaker. In Devices, tap + and scan the private QR displayed at boot. Pair with a 2.4 GHz network with internet access. If the provisioning window expires, restart the unpaired board with EN. The QR contains a pairing secret. Keep it out of screenshots and reports.
The mic starts after the first RainMaker cloud connection on each boot to leave memory free during pairing.
2. Leave Live Alerts off. Turn on Cry Test. Look for a TEST notification and the read-only Cry Sensor changing to true. The test resets after 10 seconds. Repeat commands during the same test do not extend it. Turn it off manually to end it early.
3. Use the ESP RainMaker skill with the same account as Lab 5. Ask Alexa to discover devices. Say “Alexa, turn on Cry Test.” This simulates a cry and requests a phone alert. It does not play audio. If the device is absent, check the account linked to the skill. Alexa may only list the switches. Automatic spoken announcements require separate Alexa routine support.
4. When ready to test real audio, turn on Live Alerts. One matched two-second pair after arming starts an event. The sensor stays active for five seconds after the most recent confirmed pair. A successful live submission starts a 60-second cooldown. One continuous event produces at most one successful submission. A new episode ending during cooldown can be visible on Cry Sensor without a notification. Both switches start off on reboot. A simulated event suppresses live classification alerts while active.
5. A successful publish in the serial monitor does not confirm phone delivery. Test while the app is in the background. A failed live submission can retry after 2, 4, then 8 seconds while fresh crying evidence continues. Expired events are never replayed.

Run the local timing checks from this folder with `cc tests/alerts_test.c -o /tmp/lab6-alerts && /tmp/lab6-alerts`.
