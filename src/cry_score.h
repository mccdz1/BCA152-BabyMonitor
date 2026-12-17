#pragma once
#include <stdbool.h>
#include "acoustic.h"

enum { PAIR_FEATURES = FEATURE_COUNT + 3 * SOUND_BANDS + 3 };

typedef struct {
    float prev[PAIR_FEATURES];
    float prev_score;
    float spectrum[SPECTRUM_SIZE];
} cry_history_t;

typedef struct {
    float window, combined, voice_margin, local_margin;
    bool eligible, confirmed, filtered;
} cry_result_t;

float cry_threshold(void);
// CNN scratch aliases the consumed PCM buffer on the S3.
typedef struct {
    float big[15*16*8], small[7*8*12], normalized[SPECTRUM_SIZE];
} cry_workspace_t;
// One caller only. Clear history on an invalid or missing window.
cry_result_t cry_evaluate(cry_history_t *history, const float *features,
                          const float *spectrum, float rms, cry_workspace_t *work);
