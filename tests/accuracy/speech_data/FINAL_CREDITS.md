# Second speech and cry evaluation

This holdout contains **96 spoken excerpts by 46 readers** and **48 cry excerpts from 48 newborns**. Each file is a five-second mono WAV of 80,000 signed 16-bit samples at 16 kHz. Selection used source identity, recording length, archive order and fixed hash ordering. Model scores played no role.

## Rebuild

From the Lab 6 project root, use Python 3.11 with curl and FFmpeg on the command path. The reference run used FFmpeg 9.1. Keep [prepare_final.py](prepare_final.py) alongside [prepare_test.py](prepare_test.py) and [prepare_ujm.py](prepare_ujm.py).

```sh
python3 tests/accuracy/speech_data/prepare_final.py .pio/final_speech
shasum -a 256 .pio/final_speech/manifest.csv
```

The expected manifest SHA-256 is `9911be6759fa809c7ebf68da13cafb07a5c15e74f9cdf7d2c8aea3664bdeeced`. The script requests archive ranges totaling about 660 MB on a fresh run. It reuses local downloads on subsequent runs. Keep the cache and recordings local.

## Sources and changes

- [LibriSpeech ASR on OpenSLR](https://www.openslr.org/12), Vassil Panayotov, Guoguo Chen, Daniel Povey and Sanjeev Khudanpur (2015), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Each of the dev-clean, dev-other, test-clean and test-other archives contributes 24 utterances. The script verifies the first 150,000,000 bytes of each archive and uses only complete recordings at least five seconds long. It excludes all 23 readers from the [first speech evaluation](CREDITS.md) and the three librosa example readers. The same deterministic round-robin selection yields 42 readers with two utterances each and four with three. The script decodes the central five seconds at the original sample rate.
- [BABYCRY-UJM-AXA on Zenodo](https://doi.org/10.5281/zenodo.19205929), Guillem Bonafos, Lény Lego, David Cognée, Jessica Audouard, Aurélie De Vito, Jérémy Rouch, Rémi Emonet, Hugues Patural and Nicolas Mathevon (2026), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). After skipping the first 112 distinct eligible source groups in archive order, the script uses one 5.1–6.5 second recording from each of the next 48 groups. It takes a centered five-second crop and converts 44.1 kHz float32 audio to 16 kHz PCM16 without gain normalization. The script excludes clinical metadata and assigns local group numbers 113–160.

## Scope

The script checks source groups and PCM hashes against earlier manifests when available alongside the output directory. In the reference run, all 144 clips were distinct and none matched the 1,453 unique PCM hashes across nine other manifests. The 46 readers were also distinct from all 30 LibriSpeech development readers and the 23 readers in the earlier evaluation. The original Edge Impulse training history remains uncertain.

These recordings use new speakers and infants from the same two collections as the first speech evaluation. Utterances by the same reader are related. Read English speech and automatically extracted sustained newborn cries cover only part of what the microphone might encounter in a room.
