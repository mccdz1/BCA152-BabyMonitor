#include "cry_score.h"
#include "cry_weights.h"
#include <math.h>

float cry_score(const float features[FEATURE_COUNT])
{
    // Preorder trees. Leaves store the learning-rate-scaled log odds increment.
    float sum = intercept;
    for (unsigned t = 0; t < sizeof(roots)/sizeof(roots[0]); ++t) {
        unsigned i = roots[t];
        while (nodes[i].feature != 255) {
            i = features[nodes[i].feature] <= nodes[i].value ? i + 1 : nodes[i].right;
        }
        sum += nodes[i].value;
    }
    return 1.0f / (1.0f + expf(-sum));
}

float cry_threshold(void) { return CRY_THRESHOLD; }

bool cry_candidate(float score, float rms)
{
    return rms > 0 && isfinite(score) && score >= CRY_THRESHOLD;
}
