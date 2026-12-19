# Lab 6 · Baby Monitor

An ESP32-S3 listens through one INMP441 microphone. It checks for a baby cry on the board and sends a notification through ESP RainMaker when **Live Alerts** is on. The firmware keeps the audio on the board and saves no recordings.

This is a classroom prototype. It can miss cries or respond to other sounds.

## Hardware

The Baby Monitor handout uses the two microphones on an ESP32-S3-BOX-Lite. Our ESP32-S3-DevKitC-1 uses one external I²S microphone. The firmware reads the left channel at 16 kHz. It does not need a speaker or an amplifier.

![Wiring for one INMP441 and an ESP32-S3](one-mic.png)

Disconnect USB before wiring. Use the pin labels on your board and keep the microphone opening clear.

| INMP441 | ESP32-S3 | Breadboard row in the diagram |
| --- | --- | --- |
| VDD | 3V3 | 1 |
| GND | GND | 4 |
| L/R | GND for the left channel | 4 |
| SD | GPIO14 | 7 |
| WS | GPIO17 | 10 |
| SCK | GPIO18 | 13 |

Use the one-mic diagram for this build. [Two microphones](two-mics.png) shows an alternative layout only. The current firmware reads a single channel.

## Build and check in VS Code

Open [Lab 6 - Baby Monitor.code-workspace](Lab%206%20-%20Baby%20Monitor.code-workspace) with PlatformIO installed. Choose **Terminal → Run Task**.

| Task | What it does |
| --- | --- |
| Lab 6 - Build ESP32-S3 | Compiles the ESP-IDF project for `lab6_s3_mic` |
| Lab 6 - Check alert timing | Checks the switches, paired readings, gaps, cooldown and retries with a local C compiler |
| Lab 6 - Summarize saved results | Reads the saved test results with Python 3 |
| Lab 6 - List USB ports | Lists the connected serial ports |
| Lab 6 - Monitor | Opens the selected port at 115200 baud |
| Lab 6 - Upload and monitor | Replaces the firmware on the selected board, then opens its monitor |

For a local build and checks on macOS or Linux, run these commands from the project folder. No board is required.

```sh
pio run -e lab6_s3_mic
sh tests/run.sh
python3 tests/accuracy/report.py
```

## Demo with ESP RainMaker

1. **Pair the board.** Open the monitor at 115200 baud. For a new device, allow Bluetooth and notifications, select **Add Device** in ESP RainMaker and scan the QR code shown at boot. Use a 2.4 GHz Wi-Fi network. Keep the pairing code private. If pairing expires, press EN and try again.
2. **Wait for the microphone.** On each boot, the board connects to RainMaker before starting audio to leave memory available for pairing. Look for `Online` and the `INMP441` line. Both switches start off.
3. **Check the notification path.** With **Live Alerts** off, turn on **Cry Test**. The read-only **Cry Sensor** should turn on and the phone should receive a message marked TEST. The switch resets after ten seconds. This simulates a cry without using the microphone.
4. **Check a real recording.** Leave **Cry Test** off. Compare a quiet room and speech, then turn on **Live Alerts**. Play a recorded baby cry from a phone at moderate volume. Watch for `matched pair`, `Cry Sensor ON` and `Lab 6 - baby cry detected | publish ESP_OK`. Check the phone notification and **Settings → Notifications** in RainMaker. The serial result confirms submission to RainMaker. Only the phone can confirm receipt.
5. **Let the room go quiet.** The sensor clears five seconds after the last confirmed pair. Look for `Cry Sensor OFF`. Wait at least 60 seconds after a successful live alert before demonstrating another notification. Turn **Live Alerts** off after the demo.

### Alexa

Our group tested both Alexa voice commands and an automatic routine. A detected cry triggered the routine without a voice command.

1. **Voice control.** Link the ESP RainMaker skill to the same account and discover the devices. Say “Alexa, turn on Cry Test” and check the switch in RainMaker. Wait for it to reset.
2. **Automatic routine.** Leave **Cry Test** off and enable **Live Alerts**. Start with **Cry Sensor** off. Play a recorded cry and watch for `Cry Sensor ON` in the serial monitor. Check that Alexa runs the configured action automatically.

## Reading the serial monitor

| Output | Meaning |
| --- | --- |
| `Heap free/total (bytes)` | Free and total heap every five seconds, including during connection. This build uses internal RAM. |
| `RMS` and `peak` | Signal level. Peaks near 32768 can indicate clipping. |
| `EI` and `combined` | Edge Impulse and paired-window scores. A score is not an accuracy percentage. |
| `support` | One second of evidence, insufficient on its own for an alert. |
| `speech filtered` | A speech or background check blocked the match. |
| `matched pair` | Two adjacent windows passed the classifier checks. The switches and cooldown still govern notifications. |
| `Microphone read interrupted` | The incomplete window is discarded. The next window begins a new pair. |

The [alert logic](src/alerts.h) accepts at most one successful notification per continuous episode. During the 60-second cooldown the sensor can still change. A failed live submission can retry after 2, 4 and then 8 seconds with fresh evidence. Audio events queued for more than 1.5 seconds are discarded. [Cry Test and Live Alerts](src/cloud.c) are separate controls.

## Detection and evaluation

The [Edge Impulse v2 export](https://studio.edgeimpulse.com/studio/1195781/impulse/1/deployment) processes one second of audio at a time. The [classifier](src/cry_score.c) combines two adjacent windows using two small convolutional networks, a support vector machine and the original Edge Impulse score. The combined score must reach 0.62 and pass the [speech and room checks](src/speech.c). The room calibration comes from the group's microphone.

The [saved evaluation](tests/accuracy/SPEECH.md) reports **1,019 correct out of 1,085 original clips (93.92%)**. It detected 372 of 400 cries and produced 38 false alarms among 685 other clips. The test sets include known recordings. Results can change with the room, distance and microphone. See [data sources and credits](tests/accuracy/README.md#data-and-credits) for the noncommercial material.

### Firmware notes

- [Audio capture](src/main.c) uses the left I²S slot and reuses the audio buffer for inference. The 4 MB single-app partition layout uses USB updates and does not require external RAM.
- The project uses ESP-IDF C and C++. When updating the Edge Impulse export, keep the ESP-IDF build file, `detector.cpp` and `detector.h`. Include the Espressif port and keep `sdkconfig.h` first in `dsps_pwroftwo.cpp` for S3 FFT support.
- The additional classifiers were trained with this export. Regenerate features and validate the model before switching exports.
