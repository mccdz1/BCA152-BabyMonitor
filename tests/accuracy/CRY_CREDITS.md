# Independent check on recorded newborn cries

Source: Guillem Bonafos, Lény Lego, David Cognée, Jessica Audouard, Aurélie De Vito, Jérémy Rouch, Rémi Emonet, Hugues Patural and Nicolas Mathevon (2026). [BABYCRY-UJM-AXA](https://doi.org/10.5281/zenodo.19205929), Zenodo, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

Rebuild with `python3 tests/accuracy/prepare_cries.py .pio/independent` from the project root. Python 3.8+, curl and FFmpeg are required. The script requests the public ZIP central directory and only the selected WAV members, using byte ranges. It validates the central directory digest and each WAV's CRC before decoding. No clinical metadata is downloaded. Keep recordings local. Publish only aggregate evaluation numbers and the regeneration script.

The script uses the first eligible entry for each of the first 32 distinct source groups in fixed ZIP order, using each group once. Eligibility requires 5.1 to 6.5 seconds of original mono 44.1 kHz float32 WAV, avoiding short clips that need padding and unusually long recordings. Archive order and duration were chosen before any model was run. The script center-crops each to five seconds, strips metadata, resamples to mono 16 kHz signed 16-bit PCM without gain normalization, and replaces the source identifiers with local sequential labels. Identical samples are rejected using SHA-256 over PCM.

These are automatically extracted cry segments, not manual labels for every second. This positive-only set supports a check on missed cry events. It cannot measure false positive rates, precision, real-world accuracy, or phone delivery. The selection favors sustained newborn crying in a maternity ward. Do not mix it with training or tuning data, or infer deployment reliability from these clips alone.

## Separate confirmation

Run `python tests/accuracy/confirm_cry.py .pio/confirm_cry` for groups 33–64. The same selection and conversion rules apply. All 64 source groups and all 64 PCM hashes are distinct.
