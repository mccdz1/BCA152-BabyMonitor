# Speech and newborn cry recordings

These scripts rebuild two separate collections of five-second clips. Each WAV contains 80,000 mono samples at 16 kHz in signed 16-bit PCM. The scripts preserve the original levels without gain normalization or silence padding. The project contains the preparation instructions and code. Keep downloaded recordings in the local cache.

| Use | Source | Clips | Source groups |
|---|---|---:|---:|
| Development | VCTK | 110 | 110 speakers |
| Development | CREMA-D | 91 | 91 actors |
| Evaluation | LibriSpeech | 96 | 23 readers |
| Evaluation | BABYCRY-UJM-AXA | 48 | 48 newborns |

## Rebuild from the Lab 6 project root

Use Python 3.11 with the NumPy, SciPy and soundfile versions in [requirements.txt](../requirements.txt). The scripts also require curl, FFmpeg and access to the original data hosts on the first run. The reference files were generated with FFmpeg 9.1. If you have already installed the accuracy test requirements, skip the first command.

```sh
python3 -m pip install numpy==2.4.6 scipy==1.17.1 soundfile==0.14.0
python3 tests/accuracy/speech_data/prepare_dev.py .pio/speechdev
python3 tests/accuracy/speech_data/prepare_test.py .pio/speechtest
shasum -a 256 .pio/speechdev/manifest.csv .pio/speechtest/manifest.csv
```

Each script requires an output directory and reuses the downloaded sources there. The test script calls the adjacent `prepare_ujm.py` automatically. Both scripts regenerate a `manifest.csv` with relative WAV paths, source groups, crop offsets and SHA-256 hashes over decoded PCM. The expected manifest hashes are

```text
4b65070e2bf95a30b0f89f74781f3a9bd51542d33d43b70b952c3c54cac5b1aa  .pio/speechdev/manifest.csv
1f552261bd6cc9d3235081dc311f514ef003699a4fa0a06633d14d8d2cf0de55  .pio/speechtest/manifest.csv
```

## Development speech

The 201 clips each represent a separate speaker group. The script sorts speaker keys by a fixed SHA-256 ordering and assigns them round robin within each collection to three folds of 68, 67 and 66 clips.

- [CSTR VCTK Corpus 0.92](https://hdl.handle.net/10283/3443) by Junichi Yamagishi, Christophe Veaux and Kirsten MacDonald at the University of Edinburgh, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The script starts with the largest microphone 1 FLAC per speaker, resamples from 48 to 16 kHz and chooses a reproducible offset for each speaker. Some speakers read the same passage.
- [CREMA-D](https://github.com/CheyneyComputerScience/CREMA-D/tree/1658cd342dff90010aa843eaeebd53610a08b1dc) by Houwei Cao, David G. Cooper, Michael K. Keutmann, Ruben C. Gur, Ani Nenkova and Ragini Verma, [paper](https://doi.org/10.1109/TAFFC.2014.2336244), [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/) and [Database Contents License 1.0](https://opendatacommons.org/licenses/dbcl/1-0/). Each excerpt uses the center five seconds of three joined utterances by one actor with different sentences and emotions. The selection skips the problematic 1076_MTI_SAD recording.

## Evaluation

The 144 evaluation clips use different collections from the development speech. No model output affected selection. The test manifest uses category `speech` for negatives and `crying_baby` for positives.

- [LibriSpeech ASR on OpenSLR](https://www.openslr.org/12) by Vassil Panayotov, Guoguo Chen, Daniel Povey and Sanjeev Khudanpur (2015), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The script verifies the first 48,000,000 bytes of each of four archives by SHA-256. It selects 24 complete utterances per archive from dev-clean, dev-other, test-clean and test-other, excluding [librosa example](https://github.com/librosa/librosa/blob/main/librosa/util/example_data/index.json) reader IDs 198, 3436 and 5703. A fixed hash order rotates among readers. The script decodes the middle five seconds of each eligible 16 kHz excerpt. Multiple utterances per reader are correlated.
- [BABYCRY-UJM-AXA on Zenodo](https://doi.org/10.5281/zenodo.19205929) by Guillem Bonafos, Lény Lego, David Cognée, Jessica Audouard, Aurélie De Vito, Jérémy Rouch, Rémi Emonet, Hugues Patural and Nicolas Mathevon (2026), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The script selects distinct eligible groups 65–112 in ZIP order, skipping the [earlier 64 groups](../CRY_CREDITS.md). It requests the archive index and one 5.1–6.5 second WAV per group, excluding clinical metadata. It takes the center five seconds, resamples from 44.1 kHz float32 and uses local group numbers in the manifest.

The automatically extracted cry sequences favor sustained newborn cries. Audiobook speech and acted readings cover a limited range of speaking styles. Recording conditions differ between collections. These tests cannot establish performance in a particular room or confirm phone delivery. The training history of the original Edge Impulse model could not be checked for all possible overlaps.
