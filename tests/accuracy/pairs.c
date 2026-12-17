// Score one five-second clip, with a successful mock publish and no prior cooldown.
#include "cry_score.h"
#include "alerts.h"
#include "speech.h"

int replay_speech(const float *x, const float *s, float *windows, float *pairs, float *margins, float *room)
{
    alerts_t state = {0};
    cry_history_t history = {0};
    cry_workspace_t work;
    int alerts = 0;
    step(&state, ARM, 0);
    for (int i = 0; i < 5; ++i) {
        const float *frame = x + i*(FEATURE_COUNT+1);
        cry_result_t r = cry_evaluate(&history, frame, s+i*SPECTRUM_SIZE, frame[FEATURE_COUNT], &work);
        windows[i] = r.window;
        pairs[i] = r.combined;
        int64_t now = (i+1)*1000;
        if (margins) margins[i] = r.voice_margin;
        if (room) room[i] = r.local_margin;
        bool hit = margins ? r.confirmed : r.combined >= cry_threshold();
        event_t e = hit ? HIT : (r.eligible ? SUPPORT : MISS);
        if (step(&state, e, now) == DETECTED) {
            ++alerts;
            live_alert_published(&state, now);
        }
    }
    return alerts;
}

// Keep the old detector as a control for identical replay inputs.
int replay_pairs(const float *x, const float *s, float *windows, float *pairs)
{
    return replay_speech(x, s, windows, pairs, 0, 0);
}
