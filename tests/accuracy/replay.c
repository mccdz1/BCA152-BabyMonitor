// Use the actual firmware functions with a successful mock of the RainMaker publish.
#include "cry_score.h"
#include "alerts.h"
int replay(const float *rows, float *scores)
{
    alerts_t s = {0};
    step(&s, ARM, 0);
    int sent = 0;
    for (int i=0; i<5; ++i) {
        const float *features = rows + i * (FEATURE_COUNT + 1);
        scores[i] = cry_score(features);
        int64_t now = 1000 * (i + 1);
        bool hit = cry_candidate(scores[i], features[FEATURE_COUNT]);
        if (step(&s, hit ? HIT : MISS, now) == DETECTED) {
            ++sent;
            live_alert_published(&s, now);
        }
    }
    return sent;
}
