# Lab 6 · Speech and cry check

## Overall accuracy on original clips

**1,019 correct out of 1,085 five-second clips = 93.92%** in offline tests.

| Actual sound | Alert | No alert | Clips |
|---|---:|---:|---:|
| Baby crying | 372 detected | 28 missed | 400 |
| Other sounds | 38 false alarms | 647 correctly ignored | 685 |

Accuracy = (372 + 647) ÷ (400 + 685) × 100 = **93.92%**.
The 685 other sounds include 273 speech clips. The detector correctly ignored 266 of them (97.44%).

### Where the clips came from

| Public source | Cries | Other | Total | Examples |
|---|---:|---:|---:|---|
| [ESC-50](https://github.com/karolpiczak/ESC-50) | 16 | 256 | 272 | Cries, claps, pets, rain |
| [Donate-a-Cry](https://github.com/gveres/donateacry-corpus) | 224 | 0 | 224 | Infant cries |
| [LibriSpeech](https://www.openslr.org/12/) | 0 | 192 | 192 | Audiobook speech |
| [BABYCRY-UJM-AXA](https://zenodo.org/records/19205929) | 160 | 0 | 160 | Newborn cries |
| [VocalSound](https://github.com/YuanGongND/vocalsound) | 0 | 104 | 104 | Laughter, coughing, sneezing |
| [YESNO](https://www.openslr.org/1/) | 0 | 59 | 59 | Spoken words |
| [RAVDESS](https://zenodo.org/records/1188976) | 0 | 38 | 38 | Acted speech and singing |
| [librosa examples](example_credits.txt) | 0 | 36 | 36 | 29 music and 7 speech excerpts |
| **Total** | **400** | **685** | **1,085** | |

The table groups clips by how the project obtained them. The CSV names `UJM` and `BABYCRY-UJM-AXA` refer to the same collection. Some longer recordings supplied multiple excerpts. The seven speech excerpts bundled with librosa also originate from LibriSpeech and are counted once, under librosa.

### Check the calculation in the saved results

From the Lab 6 project root, run the following command in the VS Code terminal. It reads the saved CSV files with Python's standard library. No board, downloads or audio playback are needed.

```sh
python3 tests/accuracy/report.py
```

| Test file | Correct | Original clips |
|---|---:|---:|
| [Reference](speech_reference.csv) | 547 | 591 |
| [Vocal challenge](speech_external.csv) | 96 | 110 |
| [Confirmation](speech_confirmation.csv) | 94 | 96 |
| [First speech and cry set](speech_speechtest.csv) | 141 | 144 |
| [Final speech and cry set](speech_final_speech.csv) | 141 | 144 |
| **Total** | **1,019** | **1,085** |

Count only rows where `variant` is `original`. The `category` column gives the expected label. In `after`, 1 means the updated detector would send an alert and 0 means it would stay silent. A correct result is 1 for `crying_baby` or 0 for any other label. The `mixed` and `overlap` rows reuse clips with added noise or speech, so they are excluded here.

The [offline evaluator](evaluate_speech.py) simulates alert delivery. Some earlier results informed detector tuning. This pooled score describes these clips only. The live microphone and phone tests are separate.

## GPIO 17 firmware comparison

The [previous GPIO 17 build](https://github.com/mccdz1/BCA152-BabyMonitor/tree/10833646dd7dc30df0b1f047bfa191e7cb680d3a) scored 93.46% on the same 1,085 clips. The latest build removed five speech false alarms from four readers. We used these clips when choosing settings, so the difference measures performance on known recordings. It does not predict the false alarm rate in a new room.

| Five-second tests | Previous | Updated |
|---|---:|---:|
| False alarms on 273 original speech clips | 12 | 7 |
| False alarms on all 685 original non-cry clips | 43 | 38 |
| Missed cries out of 400 originals | 28 | 28 |
| False alarms on 351 non-cry clips mixed with noise | 29 | 25 |
| Missed cries out of 240 mixed with noise | 44 | 44 |
| Missed cries out of 96 mixed with speech | 9 | 9 |

The same 655 previously detected cry cases passed, including mixtures. One original cry and one noisy cry triggered one second later than before. The background check suppressed two dog clips, a sneeze and a siren in the noisy comparison.

An [extra check of 414 examples](noise_challenge.csv) used 138 different LibriSpeech excerpts from 69 previously tested readers, then mixed each excerpt with background noise at 6 dB and with a cry at 0 dB. False alarms dropped from 3 to 2 on clean speech and from 20 to 18 on noisy speech. Both builds caught the same 127 of 138 cry mixtures. These pairings reuse known speakers and cry recordings. We reviewed the extra results while refining the noise filter and excluded them from the 1,085-clip score.

In the extra CSV, 1 means a simulated alert and 0 means no alert. The first column identifies the public speech clip and any added ESC-50 noise or UJM cry. The comparisons use each clip’s central five seconds and the project’s `mixture` function with a NumPy generator seeded with 601802. The speech clips use previously untested utterances from readers in the two speech sets. The source and license notes for the [LibriSpeech and UJM recordings](speech_data/FINAL_CREDITS.md) and [ESC-50 sounds](esc_credits.csv) apply.

## Comparison with the original two-second detector

The table below compares the original detector before any speech filters (`before` in the CSV files) with the latest build (`after`). Each five-second replay starts with a clear state, Live Alerts enabled and Cry Test off. The C code simulates a successful alert submission. Any submission on a non-cry clip counts as a false alarm. No submission on a cry counts as a miss. Four of the 655 positive cases triggered later than the original detector.

| Clip set | False alarms before → after | Misses before → after | Updated accuracy |
|---|---:|---:|---:|
| [Original](speech_reference.csv), 591 clips | 19 → 18 of 351 | 26 → 26 of 240 | 92.55% |
| [Background noise](speech_reference.csv), same 591 clips | 29 → 25 of 351 | 44 → 44 of 240 | 88.32% |
| [Vocal challenge](speech_external.csv), 110 clips | 16 → 14 of 78 | 0 → 0 of 32 | 87.27% |
| [Prior confirmation](speech_confirmation.csv), 96 clips | 2 → 2 of 64 | 0 → 0 of 32 | 97.92% |
| [First speech and cry set](speech_speechtest.csv), 144 clips | 6 → 2 of 96 | 1 → 1 of 48 | 97.92% |
| First set, cries mixed with speech | No negative clips | 5 → 5 of 48 | 89.58% recall |
| [Final speech and cry set](speech_final_speech.csv), 144 clips | 5 → 2 of 96 | 1 → 1 of 48 | 97.92% |
| Final set, cries mixed with speech | No negative clips | 4 → 4 of 48 | 91.67% recall |

The first speech set used 23 readers. It showed no improvement on the first attempted filter, which prompted additional training. The final set uses another 46 readers and 48 new cry sources. Both collections share the LibriSpeech recording corpus with some training clips, with disjoint speaker IDs. Within each set, the overlap test reuses the 48 cry clips with speech at equal nominal RMS plus an early reflection. These are related observations. The number of rooms, speakers and source groups limits how widely the results apply.

## What changed

The [original detector](README.md) still needs two consecutive eligible seconds and a combined score of at least 0.62. For these candidates only, the firmware also looks at changes between loud frames, spectral peaks, energy contrasts, frequency distribution, and the original 164 measurements. A linear classifier combines 285 features. The speech cutoff starts at −1.10 and rises only if peak log energy fluctuates rapidly in both seconds. Each second contributes its mean absolute change between adjacent frames. With the smaller change denoted by d, the effective cutoff is max(−1.10, 4d − 5). This keeps one abrupt change at the start of a cry from raising the cutoff by itself.

The additional noise classifier uses the same features. It was fitted by balanced logistic regression (C = 2) on 6,094 detected development cry pairs and 1,824 pairs of non-speech background mixtures. It rejects margins below −4.5. The new ambient classifier uses those development cry pairs and 34 averaged summaries of local speech and room sounds (C = 0.2, balanced classes). The initial room and ambient checks use a cutoff of −3.5. An additional fit uses the same positive examples and 155 two-second summaries from a longer local session (C = 0.2, balanced classes, cutoff −2.5). No local audio was recorded. The firmware reports the lowest of the four margins after aligning their cutoffs to −3.5.

A blocked pair still allows the latest second to pair with the next one. Neither score measures accuracy.

The check was trained on speech, cry clips and equal-fold mixtures. It uses 201 speakers from VCTK and CREMA-D, 150 excerpts from 30 additional LibriSpeech readers, and the prior development recordings. Each training cry was mixed with voices from each collection at −3, +1 and +6 dB nominal signal-to-noise ratios. The mixture examples each carry half weight. No personal microphone recording was collected.

Three development folds group original recordings and speakers. With the base detector held fixed on additional inputs, the development check removed 24 of 66 speech flags and retained all 684 previously detected cry examples including mixtures. Some of those mixtures contain cry sources known to the base detector. Development results informed model selection. The older evaluations and first speech set also informed the choice, including comparisons of different model types and settings. The final set stayed separate until the general speech filter was fixed. It was reused as a regression check for the room adjustment. No evaluation recordings were used to fit the weights. The training history of the pretrained Edge Impulse export is only partly known.

### Earlier calibration on the Lab 6 microphone

During the first live test with the general speech filter, the speech and room interval had 24 overlapping matches in 107 seconds. The alert timer would have submitted twice. The exact 15-second speech boundaries were not logged. All 24 windows of the clap interval stayed clear. The cry playback interval included matches. Live Alerts remained off.

The local check uses 50 two-second summaries from a second speech and background interval with no cry playing. The temporary calibration build returned numeric statistics over USB. It did not record waveforms. Each statistic was standardized with the public development collections, scaled by 16 and rounded to the nearest signed integer within ±127. A logistic classifier used these summaries as negatives and the previously detected development cry pairs as positives, with equal total class weights and C = 0.2. Only the fitted coefficients in src/room_weights.h are needed at run time. Rebuilding the general filter leaves them unchanged.

A room margin below −3.5 suppresses a candidate. The `speech filtered` log entry covers either veto. Replaying the calibration summaries suppressed all 15 candidate pairs in the speech sample. Eight of 13 potential matches remained in the 20 seconds preceding the playback completion marker. These counts describe overlapping windows and timing around the user cues. They do not establish accuracy or the precise playback boundaries. The speech sample was used in fitting and the playback helped choose the margin, so both need fresh checks. The room filter also suppressed one sneeze in the earlier vocal challenge. Different rooms, mics and playback devices may perform differently.

### Earlier ESP32-S3 check on December 18, 2026

The app-only upload passed its flash hash check. The board reconnected to RainMaker and started the INMP441. The final firmware has no calibration stream. The temporary feature samples were removed from the Mac after fitting. No audio was recorded.

| Period between user cues | One-second scores | Blocked pairs | Confirmed pairs | Simulated submissions |
|---|---:|---:|---:|---:|
| Talking, clapping and room sound | 75 | 2 | 0 | 0 |
| Cry playback and surrounding room sound | 108 | 17 | 5 | 1 |
| After playback | 32 | 0 | 0 | 0 |

The intervals include time spent reading and responding to prompts. The playback interval included one approximately 15-second recording. Its five accepted pairs span about 22 seconds, so some may be nearby room sounds. The filter also blocked several high-scoring pairs in that interval. Shorter, quieter or different cries may still be missed. These are observations from one live run. They cannot give a reliable percentage for this room. Live Alerts was off. A local replay with the 60-second cooldown simulated one successful submission. No push notification was attempted.

### GPIO 17 live check

The first ambient fit suppressed all four false matches in its calibration sample and retained 14 consecutive matches during playback. A new room test still produced false matches. The longer fit used additional measurements taken with the cry clip paused, including speech playback from the Mac. Only averaged measurements were transferred over USB for room calibration. They were removed after fitting and checking the filters.

For a separate check, we replayed 54 eligible pairs from the next minute through the room and noise checks using rounded summaries. They blocked three of six potential false matches. The other three still passed these checks. Consecutive pairs overlap, so counts of matched pairs differ from counts of phone alerts. The short room tests cannot establish a real-world accuracy rate.

### GPIO 17 check after the longer room calibration

PlatformIO verified the flash write. The ESP32-S3 reconnected to RainMaker and started the INMP441. In the 40 one-second readings between the speech and clap prompts, one pair falsely matched just before the three clap peaks. All three clap peaks stayed below the decision threshold. Live Alerts was off, so the false match produced no push. Replaying that interval with alerts enabled produced one simulated alert.

After the cry prompt, the microphone reported 21 consecutive matches during a sustained loud sound. These readings overlap and the exact playback boundaries were not logged. Live Alerts was off during that run of matches. In this first check RainMaker accepted two simulated Cry Test alerts.

In a later PlatformIO check, the phone received a live alert during the recorded cry test. The tester reported a delay. The previous successful live alert appeared at 388.629 seconds of board uptime. When the Cry Sensor switched to true at 438.609 seconds, about 10 seconds remained in the [60-second cooldown](../../src/alerts.h). The next successful submission, `Lab 6 - baby cry detected | publish ESP_OK`, followed a fresh match at 470.609 seconds and appeared at 470.629 seconds. The log shows about 32 seconds between the earlier sensor change and this submission. It cannot measure the time from submission to phone delivery.

The cooldown limits repeated notifications. The sensor can still update during that time. A cry that ends before another eligible match can go unannounced.

To check delivery, keep Cry Test off, turn on Live Alerts and wait for `Live Alerts ON` in the monitor. Play a recorded cry for 15 seconds and look for `Lab 6 - baby cry detected | publish ESP_OK`. Verify the same message on the phone. Allow at least 60 seconds after a successful live alert before testing another cry. Turn Live Alerts off when finished.

## Reproduce locally

Follow the [host setup and earlier data preparation](README.md#reproduction-on-macos) first. The source notes cover [speech and cries](speech_data/CREDITS.md), [training readers](speech_data/READS.md) and the [final holdout](speech_data/FINAL_CREDITS.md). Use the project root and the same evaluation environment.

```sh
python tests/accuracy/speech_data/prepare_dev.py .pio/speechdev
python tests/accuracy/speech_data/prepare_test.py .pio/speechtest
python tests/accuracy/speech_data/prepare_reads.py .pio/readsdev
python tests/accuracy/speech_data/prepare_final.py .pio/final_speech
python tests/accuracy/speech_audio.py speechdev readsdev speechtest final_speech
python tests/accuracy/evaluate_speech.py
```

Optional retraining needs the base model's development predictions from train_pairs.py and overwrites src/speech_weights.h. The verification checks the Python and C margins and all clip decisions. Numeric differences can arise across platforms.

```sh
python tests/accuracy/speech_audio.py dev_augment alt_augment dev_overlap
python tests/accuracy/train_speech.py
cmake --build .pio/host -j6
python tests/accuracy/evaluate_speech.py --verify
```

## Live test

With the S3 on Wi-Fi and both switches off, wait for the mic to start. Allow the room to settle. Talk normally for 15 seconds, pause for five seconds, clap several times, then pause again. Play a 15-second recorded cry at moderate volume near the microphone. A `matched pair` during speech or claps is a false detection. A `speech filtered` line marks a pair blocked by the verifier. At least one `matched pair` during crying indicates a detection. Repeat at different distances. Phone delivery is a separate check with Live Alerts enabled.

For timed prompts on this Mac, close the other serial monitor and run the following from the Lab 6 folder with this board connected. The helper reads live scores without writing audio or logs. Keep both switches off throughout. It counts matching two-second windows, which can overlap within one cry event.

```sh
~/.platformio/penv/bin/python tests/accuracy/live_check.py
```
