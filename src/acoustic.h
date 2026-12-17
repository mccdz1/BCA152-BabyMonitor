#pragma once
#include <stdint.h>
#define FEATURE_COUNT 65
// Single owner (audio task). One 16 kHz mono second, including the EI score.
void acoustic_features(const int16_t *pcm, float edge_score, float *features);

enum { SOUND_FRAMES = 31, SOUND_BANDS = 32, SPECTRUM_SIZE = SOUND_FRAMES * SOUND_BANDS };
// In addition to the base features, return 31 log-energy spectra in time order.
void sound_features(const int16_t *pcm, float edge_score, float *features, float *bands);
