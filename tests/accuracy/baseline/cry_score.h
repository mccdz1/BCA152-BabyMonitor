#pragma once
#include <stdbool.h>
#include "acoustic.h"
float cry_score(const float features[FEATURE_COUNT]);
float cry_threshold(void);
bool cry_candidate(float score, float rms);
