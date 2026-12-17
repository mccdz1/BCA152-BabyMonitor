# Lab 6 · Speech and cry check

## Overall accuracy on original clips

**1,014 correct out of 1,085 five-second clips = 93.46%** in offline tests.

| Actual sound | Alert | No alert | Clips |
|---|---:|---:|---:|
| Baby crying | 372 detected | 28 missed | 400 |
| Other sounds | 43 false alarms | 642 correctly ignored | 685 |

Accuracy = (372 + 642) ÷ (400 + 685) × 100 = **93.46%**.
The 685 other sounds include 273 speech clips. The detector correctly ignored 261 of them (95.60%).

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

| Test file | Correct | Original clips |
|---|---:|---:|
| [Reference](speech_reference.csv) | 547 | 591 |
| [Vocal challenge](speech_external.csv) | 96 | 110 |
| [Confirmation](speech_confirmation.csv) | 94 | 96 |
| [First speech and cry set](speech_speechtest.csv) | 138 | 144 |
| [Final speech and cry set](speech_final_speech.csv) | 139 | 144 |
| **Total** | **1,014** | **1,085** |

Count only rows where `variant` is `original`. The `category` column gives the expected label. In `after`, 1 means the updated detector would send an alert and 0 means it would stay silent. A correct result is 1 for `crying_baby` or 0 for any other label. The `mixed` and `overlap` rows reuse clips with added noise or speech, so they are excluded here.

The [offline evaluator](evaluate_speech.py) simulates alert delivery. Some earlier results informed detector tuning. This pooled score describes these clips only. The live microphone and phone tests are separate.

## Speech filter results

The new check filters likely speech after the original two-second detector fires. On the **final, previously unused clips** it reduced false alarms from 5 to 4 in 96 speech clips. Both versions caught 47 of 48 cries alone and 44 of 48 when mixed with a speaking voice. The difference is small. Room noise, speaker distance, singing, and voice pitch can affect results. This classroom project cannot establish a real-world safety or reliability guarantee.

## Replaying the same input through both versions

Each five-second clip starts with a clear state, Live Alerts enabled, and no simulated cry. The test uses the production C classifier and the alert state machine with a simulated successful publish. A false alarm means at least one submission for a non-cry clip. A miss means no submission for a labeled cry. Every row below preserves all the previously detected cry clips, checked by identity. Across all 655 positive detections, two triggered one second later. Counts include variants of the same recordings.

| Clip set | False alarms before → after | Misses before → after | Updated accuracy |
|---|---:|---:|---:|
| [Original](speech_reference.csv), 591 clips | 19 → 18 of 351 | 26 → 26 of 240 | 92.55% |
| [Background noise](speech_reference.csv), same 591 clips | 29 → 29 of 351 | 44 → 44 of 240 | 87.65% |
| [Vocal challenge](speech_external.csv), 110 clips | 16 → 14 of 78 | 0 → 0 of 32 | 87.27% |
| [Prior confirmation](speech_confirmation.csv), 96 clips | 2 → 2 of 64 | 0 → 0 of 32 | 97.92% |
| [First speech and cry set](speech_speechtest.csv), 144 clips | 6 → 5 of 96 | 1 → 1 of 48 | 95.83% |
| First set, cries mixed with speech | No negative clips | 5 → 5 of 48 | 89.58% recall |
| [Final speech and cry set](speech_final_speech.csv), 144 clips | 5 → 4 of 96 | 1 → 1 of 48 | 96.53% |
| Final set, cries mixed with speech | No negative clips | 4 → 4 of 48 | 91.67% recall |

The first speech set used 23 readers. It showed no improvement on the first attempted filter, which prompted additional training. The final set uses another 46 readers and 48 new cry sources. Both collections share the LibriSpeech recording corpus with some training clips, with disjoint speaker IDs. Within each set, the overlap test reuses the 48 cry clips with speech at equal nominal RMS plus an early reflection. These are related observations. The number of rooms, speakers and source groups limits how widely the results apply.

## What changed

The [original detector](README.md) still needs two consecutive eligible seconds and a combined score of at least 0.62. For these candidates only, the firmware also looks at changes between loud frames, spectral peaks, energy contrasts, frequency distribution, and the original 164 measurements. A linear classifier combines 285 features. It vetoes the pair only if the margin falls below −1.10. A veto still allows the latest second to pair with the next one. The margin and original score are model outputs, not accuracy percentages.

The check was trained on speech, cry clips and equal-fold mixtures. It uses 201 speakers from VCTK and CREMA-D, 150 excerpts from 30 additional LibriSpeech readers, and the prior development recordings. Each training cry was mixed with voices from each collection at −3, +1 and +6 dB nominal signal-to-noise ratios. The mixture examples each carry half weight. No personal microphone recording was collected.

Three development folds group original recordings and speakers. With the base detector held fixed on additional inputs, the development check removed 24 of 66 speech flags and retained all 684 previously detected cry examples including mixtures. Some of those mixtures contain cry sources known to the base detector. Development results informed model selection. The older evaluations and first speech set also informed the choice, including comparisons of different model types and settings. The final set stayed separate until the general speech filter was fixed. It was reused as a regression check for the room adjustment. No evaluation recordings were used to fit the weights. The training history of the pretrained Edge Impulse export is only partly known.

### Calibration on the Lab 6 microphone

During the first live test with the general speech filter, the speech and room interval had 24 overlapping matches in 107 seconds. The alert timer would have submitted twice. The exact 15-second speech boundaries were not logged. All 24 windows of the clap interval stayed clear. The cry playback interval included matches. Live Alerts remained off.

The local check uses 50 two-second summaries from a second speech and background interval with no cry playing. The temporary calibration build returned numeric statistics over USB. It did not record waveforms. Each statistic was standardized with the public development collections, scaled by 16 and rounded to the nearest signed integer within ±127. A logistic classifier used these summaries as negatives and the previously detected development cry pairs as positives, with equal total class weights and C = 0.2. Only the fitted coefficients in src/room_weights.h are needed at run time. Rebuilding the general filter leaves them unchanged.

A room margin below −3.5 suppresses a candidate. The `speech filtered` log entry covers either veto. Replaying the calibration summaries suppressed all 15 candidate pairs in the speech sample. Eight of 13 potential matches remained in the 20 seconds preceding the playback completion marker. These counts describe overlapping windows and timing around the user cues. They do not establish accuracy or the precise playback boundaries. The speech sample was used in fitting and the playback helped choose the margin, so both need fresh checks. The room filter also suppressed one sneeze in the earlier vocal challenge. Different rooms, mics and playback devices may perform differently.

### Final ESP32-S3 check on December 18, 2026

The app-only upload passed its flash hash check. The board reconnected to RainMaker and started the INMP441. The final firmware has no calibration stream. The temporary feature samples were removed from the Mac after fitting. No audio was recorded.

| Period between user cues | One-second scores | Blocked pairs | Confirmed pairs | Simulated submissions |
|---|---:|---:|---:|---:|
| Talking, clapping and room sound | 75 | 2 | 0 | 0 |
| Cry playback and surrounding room sound | 108 | 17 | 5 | 1 |
| After playback | 32 | 0 | 0 | 0 |

The intervals include time spent reading and responding to prompts. The playback interval included one approximately 15-second recording. Its five accepted pairs span about 22 seconds, so some may be nearby room sounds. The filter also blocked several high-scoring pairs in that interval. Shorter, quieter or different cries may still be missed. These are observations from one live run. They cannot give a reliable percentage for this room. Live Alerts was off. A local replay with the 60-second cooldown simulated one successful submission. No push notification was attempted.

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
