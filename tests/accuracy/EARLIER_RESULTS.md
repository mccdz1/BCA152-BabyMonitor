# Lab 6 · Earlier results for the 82.91% model

**The updated firmware detected 181 of 240 labeled cry clips and ignored 309 of 351 other clips.** The previous firmware detected 131 cries and ignored 243 other clips. This is a classroom prototype. It can miss cries and give false alarms.

## Same test clips, three decision rules

Each five-second clip starts with Live Alerts enabled, Cry Test off and no prior cooldown. A successful alert submission is simulated on the computer. The result counts at most one alert per clip. A false alarm is an alert on a non-cry clip. A missed cry is a cry clip without an alert. The scores in [trials.csv](baseline/trials.csv) are rounded for display after computing decisions.

| Original clips | Correct / 591 | Accuracy | Detected / 240 | Missed / 240 | False alarms / 351 | Precision | Recall |
|---|---:|---:|---:|---:|---:|---:|---:|
| Earlier EI rule at 0.80 | 374 | 63.28% | 131 | 109 | 108 | 54.81% | 54.58% |
| EI rule at 0.90 | 377 | 63.79% | 120 | 120 | 94 | 56.07% | 50.00% |
| Updated classifier | 490 | **82.91%** | 181 | 59 | 42 | 81.17% | 75.42% |

Raising the EI cutoff to 0.90 would have lost 11 additional cries. The new classifier reduced the false alarm rate from 30.77% to 11.97% and the miss rate from 45.42% to 24.58%. Its balanced accuracy was 81.73%.

| Same clips with added background | Correct / 591 | Accuracy | Detected / 240 | Missed / 240 | False alarms / 351 | Precision | Recall |
|---|---:|---:|---:|---:|---:|---:|---:|
| Earlier EI rule at 0.80 | 378 | 63.96% | 110 | 130 | 83 | 56.99% | 45.83% |
| EI rule at 0.90 | 374 | 63.28% | 96 | 144 | 73 | 56.80% | 40.00% |
| Updated classifier | 476 | **80.54%** | 162 | 78 | 37 | 81.41% | 67.50% |

The second table repeats the first set with one early reflection, varying levels and added rain, vacuum cleaner, engine or breathing sounds at a nominal 10 dB signal-to-noise ratio. The two tables share their source clips. The mixed version measures robustness and does not double the sample size.

## ESP32-S3 microphone check · 18 December 2026

The application upload passed the flash hash check, RainMaker reconnected and the one-mic detector ran at about 214 ms of processing per one-second window. Live Alerts remained off. I ran the firmware's notification logic on the logged window decisions with simulated successful submissions.

| Observation period | Complete windows | Candidates | Longest run | Simulated alerts |
|---|---:|---:|---:|---:|
| Initial observation | 140 | 0 | 0 | 0 |
| User test with talking or clapping, a pause and recorded crying | 86 | 29 | 8 | 1 |
| Separate room check after playback | 60 | 2 | 1 | 0 |

The two isolated sounds in the room check did not meet the two-window rule. There were no exact start and stop markers for the sounds during the combined test. This is a functional check of the microphone and the alert logic. It is excluded from the labeled accuracy results. No live notification was requested during these observations.

## What still goes wrong

- The largest remaining source of false alarms in the original set was laughter, with 11 triggers in 16 clips. Dogs, cats and sirens each triggered 6 times in 16 clips. Music triggered 5 times in 29 clips. Cats and sneezes each caused one more false alarm than with the original rule.
- Clapping fell from 13 to 0 triggers in 16 clips. Original speech produced 0 triggers in 66 clips with either detector. Added noise led to 4 speech triggers with the new detector.
- The new version missed 1 of 16 ESC-50 cry clips and 58 of 224 Donate-a-Cry clips. Some five-second excerpts contain quiet stretches. The labels describe whole clips and were not independently verified for each second.
- The test measures classification and the decision to submit an alert. It cannot establish alerts per hour, accuracy in a specific room or receipt of a phone notification. Speaker and recording sources repeat within a split. The original EI export's training history might overlap these sources. Host FFT and ESP32 numerical results may differ.
- For the next revision, collect separately labeled examples of laughter, pets, recorded cries and normal activity through the actual microphone at several distances. Keep complete new sessions aside for final testing. Compare false alerts per hour, missed episodes and time to first alert.

## What changed

The firmware keeps the original Edge Impulse v2 classifier. A second model combines the EI score with the means and variations of 32 spectral measurements over one second. These cover energy in 20 frequency bands, dominant frequencies, changes over time and harmonic structure. It uses 90 depth-two boosted trees generated as C data. The combined decision point of 0.50 was chosen on development data. It is on a new score scale. Neither score estimates the overall accuracy of the device.

All three methods require two adjacent qualifying one-second windows. Flat signals cannot trigger. The updated firmware also clears a streak on missing samples exceeding 1.5 seconds. Live events remain active for five seconds after their most recent confirmed pair. The first successful submission suppresses duplicates throughout that event and starts a 60-second cooldown. A separate cry entirely inside cooldown can go unannounced. A failed submission can retry after 2, 4, then 8 seconds with continuing evidence.

The timing tests cover arm and disarm, simulated cries, isolated hits, gaps, continued crying past cooldown, new events during cooldown, failed submissions and retries. The exported C predictions matched the Python model on all 7,370 development windows within 0.000002. Another 22 synthetic controls covering silence, a flat offset, white noise and steady tones produced zero alert decisions. These controls are separate from the clip metrics.

## Training and test split

The evaluator runs the bundled EI export and the firmware C functions on 16 kHz mono PCM. Each clip yields five non-overlapping windows. The new model learned from 737 development clips and one background variant per clip. The data have 408 ESC-50 clips, 233 Donate-a-Cry excerpts and 96 groups of spoken digits. Folds 1 and 2 were used for fitting and fold 3 for selecting tree depth and cutoff. Selection weighted false alarms by 50% and the two cry sources' miss rates by 25% each. The selected model was then refitted on all three development folds.

Folds 4 and 5 were reserved for the final comparison, with 591 clips across 335 source groups. They contain 272 ESC-50 clips, 224 Donate-a-Cry excerpts, 59 YESNO speech clips and 36 music or speech excerpts. Original ESC recording groups and hashed app-installation IDs stay within one fold. All 59 YESNO clips use the same speaker. Each background comes from the same fold as its foreground and a different source group. No microphone recordings from the user's room were included.

## Data and credits

These materials are for a noncommercial classroom experiment. Original audio files remain in the local build cache.

- Karol J. Piczak, [ESC-50](https://github.com/karolpiczak/ESC-50/tree/33c8ce9eb2cf0b1c2f8bcf322eb349b6be34dbb6), [CC BY-NC 3.0](https://creativecommons.org/licenses/by-nc/3.0/). See [individual credits, original licenses and hashes](esc_credits.csv). The lab resamples five-second clips to 16 kHz.
- [Donate-a-Cry](https://github.com/gveres/donateacry-corpus/tree/6baf5aca0460964ad072653585837f968a87c2af), [ODbL](https://opendatacommons.org/licenses/odbl/1-0/) and [DbCL](https://opendatacommons.org/licenses/dbcl/1-0/). Cleaned WAV collection by Arra’di Nur Rizal, Jonathan Jan, Luise Dürlich and Shifei Chen. The lab uses the middle five seconds and treats all selected cry types as one class.
- Zohar Jackson and contributors, [Free Spoken Digit Dataset v1.0.10](https://github.com/Jakobovski/free-spoken-digit-dataset/tree/v1.0.10), [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Groups of digits with short gaps provide development speech samples.
- [OpenSLR YESNO](https://openslr.org/1/) and [librosa examples](https://librosa.org/doc/latest/generated/librosa.util.example.html) provide five-second speech and music excerpts for evaluation. See the [example credits](example_credits.txt) for individual licenses.
- The [Edge Impulse project](https://studio.edgeimpulse.com/studio/1195781/impulse/1/deployment) retains the original cloud model. The second model runs locally in this project.

## Reproduce from the Lab 6 project root

Use Python 3.11, FFmpeg, curl, CMake, Ninja and a C/C++ compiler. The following commands use the installed PlatformIO tools on macOS. Audio downloads and cached features go under .pio. Training overwrites tests/accuracy/baseline/cry_weights.h, and evaluation regenerates trials.csv. To check the existing model, skip the training step.

```sh
python3.11 -m venv .pio/evalenv
source .pio/evalenv/bin/activate
python -m pip install -r tests/accuracy/requirements.txt
python tests/accuracy/prepare_esc.py .pio/eval-corpus --all
export PATH="$HOME/.platformio/packages/tool-cmake/bin:$HOME/.platformio/packages/tool-ninja:$PATH"
cmake -S tests/accuracy -B .pio/host -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build .pio/host -j6
python tests/accuracy/features.py
python tests/accuracy/train.py
cmake --build .pio/host -j6
python tests/accuracy/features.py --holdout
python tests/accuracy/evaluate.py
python tests/accuracy/checks.py
cc -Wall -Wextra -Werror -std=c11 -fsanitize=undefined tests/alerts_test.c -o .pio/test_alerts
.pio/test_alerts
```
