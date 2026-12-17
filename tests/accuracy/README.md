# Lab 6 · Detecting cries over two seconds

See the [current speech filter results](SPEECH.md) for the latest firmware. This page documents the earlier two-second detector.

The updated ESP32-S3 detector scored **92.39% on the 591 original clips**. False alarms fell from 42 to 19 and missed cries fell from 59 to 26. The result depends on the sounds used. Added background noise and adult singing are still difficult. This prototype is for classroom demonstrations only.

## One decision per five-second clip

Each clip starts with a fresh state, Live Alerts enabled and Cry Test off. The test runs the firmware's C scoring and alert code on a computer and simulates a successful submission. A false alarm means at least one alert on a non-cry clip. A missed cry means no alert on a clip labeled crying. The rates use the number of non-cry or cry clips as their respective denominators.

| Test | Correct | Accuracy | False alarms | Missed cries |
|---|---:|---:|---:|---:|
| Original, previous | 490/591 | 82.91% | 42/351 (11.97%) | 59/240 (24.58%) |
| **Original, updated** | **546/591** | **92.39%** | **19/351 (5.41%)** | **26/240 (10.83%)** |
| Added noise, previous | 476/591 | 80.54% | 37/351 (10.54%) | 78/240 (32.50%) |
| Added noise, updated | 518/591 | 87.65% | 29/351 (8.26%) | 44/240 (18.33%) |
| Vocal challenge, previous | 83/110 | 75.45% | 26/78 | 1/32 |
| Vocal challenge, updated | 94/110 | 85.45% | 16/78 | 0/32 |
| Fresh confirmation, previous | 87/96 | 90.63% | 6/64 | 3/32 |
| Fresh confirmation, updated | 94/96 | 97.92% | 2/64 | 0/32 |

On the original clips, 214 of 240 cries were detected (89.17% recall). Of the 233 alerts, 214 identified a labeled cry (91.85% precision). These results do not measure alerts per hour, phone delivery, or reliability in a specific room. The update can still miss short or quiet cries.

### Why the results differ

- [Original and noisy comparison](reference_results.csv) uses the same 591 clips as the [earlier study](EARLIER_RESULTS.md), across 335 source groups. The noisy rows reuse the original clips with a reflection, varying gain and one of four backgrounds at nominal 10 dB signal-to-noise ratio. The two versions of a clip are related observations. All 26 original misses were in Donate-a-Cry. Cats and laughter each accounted for six original false alarms. One clapping clip triggered the new model. With added noise, music produced seven false alarms, up from five.
- [Vocal challenge](external_results.csv) includes 32 new cry excerpts, 40 nonverbal adult sounds and 38 acted speech or singing clips from 96 groups. Of the 16 false alarms, 11 were songs, four were speech and one was a sneeze. 23 short clips were padded with silence. All 24 laughter clips were rejected.
- [Fresh confirmation](confirmation_results.csv) uses another 32 cry excerpts and 64 non-cry examples from 96 different groups after the final decision settings were fixed. Both false alarms were laughter. This small test covers nonverbal sounds. It does not cover music, speech or pets.
- Clip-level labels can include quiet seconds. The additional newborn cries were automatically extracted and favor sustained crying. Identifiable groups were kept apart in the new training and evaluation data. Unknown overlap with the original Edge Impulse model's training history remains possible.

## Training and operating point

The firmware retains the original Edge Impulse export. For each second it measures energy in 32 frequency bands across 31 frames. Two compact convolutional networks analyze that pattern. Both seconds must individually reach a mean neural score of 0.10. A support vector machine checks the pair's average acoustic features, including the original EI score. Its score contributes 60% and the mean neural score contributes 40%. A pair at or above **0.62** qualifies. This score is a decision aid. It does not estimate accuracy or the probability that a baby is crying. Successive pairs overlap by one second. A flat window, invalid inference or timing gap breaks confirmation.

Training used the same 737 development clips as before plus 72 laughter clips from separate speakers. Every original had a background variant from within the same fold. Three rounds of validation each held out one whole development fold, grouped by source. Both networks and the support vector machine were then refitted on all 809 development clips and their mixes. The new models run locally. The cloud model was not retrained.

The first decision point of 0.57 reached 92.89% on the original comparison but produced 38 noisy false alarms, up from 37. That prompted a change in the selection rule. On the development folds, we minimized total errors subject to at most 15% missed cries in each condition. This selected 0.62 and kept the same blend. The development results were 94.81% on original clips and 90.73% on mixes. The first two evaluation collections had therefore been seen when refining the rule. The final confirmation set was reserved for the fixed detector. None of the test clips was used to fit weights.

### Additional check for uncertain sounds

After monitoring the physical board, I tried requiring either a strong pair, agreement from EI or sustained evidence for borderline sounds. On the original comparison set, false alarms decreased from 19 to 18 but misses increased from 26 to 42. That alternative scored 89.85%. The firmware retains the 0.62 pair rule. The additional tests have also been reviewed, so future changes should use a fresh test set.

## ESP32-S3 check on 18 December 2026

The final image matched the verified USB upload byte for byte. The S3 reconnected to RainMaker and processed 250 one-second microphone windows over two monitoring intervals with a median of 304 ms per inference. Live Alerts was off. Four pairs qualified in the first 155 windows and none in the next 95. Replaying the decisions with alerts enabled and a successful mock publish yields one simulated submission. The timing of any sounds played near the mic was unconfirmed. That submission could be a false alarm. It is excluded from the labeled results. Phone delivery was not tested in this run.

## Verification

- The C export agreed on all event decisions for 203 sampled development clips compared with the Python implementation. The maximum score difference was below 0.0003. The C evaluator reproduced all previous decisions for the 591 original and 591 noisy trials.
- The detector produced zero alerts on 22 synthetic checks covering silence, flat input, white noise and steady tones. Separate timing checks cover isolated evidence, holds, gaps, duplicate suppression, cooldown and retry after a failed publish.
- The ESP32-S3 build uses internal RAM. Reading only the left I²S slot and reusing the consumed audio buffer for the networks keeps space available for Edge Impulse and RainMaker. The board booted after a verified application upload and reconnected to RainMaker. Both switches start off. Five seconds of hold and 60 seconds of cooldown still apply. A separate cry that ends during cooldown can go unannounced.
- For further improvement, gather separate training and test sessions of playback through this microphone. Include music, adult singing, background conversations and varying distances. Use long, labeled sessions to measure false alerts per hour and how long a real episode takes to trigger.

## Data and credits

Keep this work for noncommercial classroom use. Audio stays in the local cache. The following files give the sources, transformations and licenses.

- [Original training and evaluation sources](EARLIER_RESULTS.md#data-and-credits), [ESC-50 recording credits](esc_credits.csv), and [music and speech credits](example_credits.txt).
- [VocalSound and RAVDESS credits](CREDITS.md), covering the extra 72 development speakers, vocal challenge and confirmation.
- [BABYCRY-UJM-AXA credits and sampling](CRY_CREDITS.md), covering 64 distinct groups in two separate checks.

## Reproduction on macOS

From the Lab 6 project root, use Python 3.11, FFmpeg, curl, CMake, Ninja and a C/C++ compiler. Training and downloads are only needed for reproducing this study. A normal PlatformIO build uses the exported weights already in src.

```sh
python3.11 -m venv .pio/evalenv
source .pio/evalenv/bin/activate
python -m pip install -r tests/accuracy/requirements.txt
export PATH="$HOME/.platformio/packages/tool-cmake/bin:$HOME/.platformio/packages/tool-ninja:$PATH"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 VECLIB_MAXIMUM_THREADS=1
cmake -S tests/accuracy -B .pio/host -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build .pio/host -j6
python tests/accuracy/prepare_esc.py .pio/eval-corpus --all
python tests/accuracy/prepare_cries.py .pio/independent
python tests/accuracy/prepare_negatives.py .pio/negatives
python tests/accuracy/confirm_cry.py .pio/confirm_cry
python tests/accuracy/confirm_noise.py .pio/confirm_noise
python tests/accuracy/features.py --holdout
python tests/accuracy/audio_pairs.py development reference external confirmation
python tests/accuracy/evaluate_pairs.py
cc -std=c11 -Wall -Wextra -Werror -fsanitize=undefined tests/alerts_test.c -o .pio/test_alerts
.pio/test_alerts
```

Optional retraining overwrites src/cry_weights.h. Numeric results can vary by platform. Only use the export verification option with the matching trained checkpoints.

```sh
python tests/accuracy/train_pairs.py
python tests/accuracy/export_pairs.py
cmake --build .pio/host -j6
python tests/accuracy/evaluate_pairs.py --verify
```

To replay the score lines for a single boot with simulated Live Alerts, save only the score lines to .pio/mic.log. Keep QR and pairing data private. Use ESP-IDF timestamps to detect missing windows.

```sh
cc -std=c11 -Wall -Wextra -Werror tests/accuracy/replay_log.c -o .pio/replay_log
.pio/replay_log < .pio/mic.log
```
