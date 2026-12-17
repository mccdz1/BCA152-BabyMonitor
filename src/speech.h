#pragma once
#include "cry_score.h"

// Positive margins favor crying. A small negative margin also passes to
// avoid suppressing a quieter cry when someone is speaking.
float speech_margin(const cry_history_t *prev, const float *current,
                    const float *bands, float *scratch);
float speech_threshold(void);
// Consume the same 285 pair measurements, after speech_margin fills scratch.
float room_margin(const float *scratch);
float room_threshold(void);
