# Lab 6 independent vocal challenge

These are preselected hard negative examples for an educational experiment. The challenge has 78 five-second non-cry excerpts from two collections. Its mix was chosen to stress vocal confusion, so results should be reported separately from day-to-day room tests. Adult speech and song are acted. Real-world source labels and room acoustics can vary.

- **VocalSound** by Yuan Gong, Jin Yu and James Glass, ICASSP 2022. [Source and download](https://github.com/YuanGongND/vocalsound), [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The independent set includes 24 laughs and 4 each of sighs, coughs, sneezes and throat clearing, with one recording per speaker. An additional 72 laughter recordings are separate development material with 72 different speakers. The two sets have no speaker IDs in common.
- **RAVDESS** by Steven R. Livingstone and Frank A. Russo, 2018. [Source and download](https://zenodo.org/records/1188976), [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). The independent set includes 15 speech and 23 song recordings from the audio-only collections. The same actor can appear in both categories. All are reserved for evaluation.

## Reproduction

From the Lab 6 project root run `python tests/accuracy/prepare_negatives.py .pio/negatives` with curl, Python 3.11, NumPy, soundfile and SciPy. The program reads only the required ZIP ranges, verifies central directory hashes and recording checksums, then writes a manifest and WAVs to .pio/negatives and .pio/laughtrain. It uses a deterministic file name hash order after a file size filter. VocalSound speaker IDs group all recording sessions for one speaker. All RAVDESS actors are assigned exclusively to evaluation. Samples were selected without using classifier predictions.

The script converts stereo to mono by averaging channels, centers the five-second interval on the source, adds equal or near-equal silence to both ends if the recording is short, and resamples 48 kHz input to 16 kHz with a polyphase filter. Each excerpt contains exactly 80,000 signed 16-bit mono samples without loudness normalization. Each modified excerpt retains its source license. The manifest records the original archive file name, sample rate, input frame count, start frame in the original sample rate (a negative number indicates left padding), audio hash and converted PCM hash.

## Independent vocal confirmation

[VocalSound](https://github.com/YuanGongND/vocalsound) by Yuan Gong, Jin Yu and James Glass, ICASSP 2022. [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). All modified excerpts retain that license.

This separate collection samples 64 speakers from the original 16 kHz archive. There are 32 laughter examples, 7 coughs, 7 sneezes, 6 sighs, 6 throat clearing sounds and 6 sniffs. No speaker ID is shared with the prior 72 development laughs or the 40 original VocalSound evaluation clips. Selection uses a fixed hash order of file names after a size filter and speaker exclusion. The middle five seconds are taken without padding or gain changes. No model predictions enter the selection.

Run `python tests/accuracy/confirm_noise.py .pio/confirm_noise` after preparing .pio/laughtrain and .pio/negatives. The manifests in those folders provide the speaker exclusions. The script requires curl, Python, NumPy and soundfile. Each row in the new manifest includes the source name, clip origin, frame counts and checksums.
