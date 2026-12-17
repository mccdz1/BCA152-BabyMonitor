#pragma once
#include <stdbool.h>
#include <stdint.h>

enum {
    CRY_MAX_GAP_MS = 1500, // One-second windows, with scheduling margin.
    CRY_HOLD_MS = 5000,
    CRY_TEST_MS = 10000,
    CRY_COOLDOWN_MS = 60000,
    CRY_RETRY_START_MS = 2000,
    CRY_RETRY_MAX_MS = 8000
};

typedef struct {
    int64_t test_until, live_until, next_alert;
    int64_t last_hit, retry_after;
    unsigned hits, retry_delay_ms;
    bool live, crying, published;
} alerts_t;

typedef enum { TICK, HIT, SUPPORT, MISS, TEST_ON, TEST_OFF, ARM, DISARM } event_t;
typedef enum { NONE, SIMULATED, DETECTED } alert_t;

// Call on the same task immediately after a DETECTED publish returns ESP_OK.
// This acknowledges a successful submission to RainMaker, not phone delivery.
static inline void live_alert_published(alerts_t *s, int64_t now)
{
    s->published = true;
    s->next_alert = now + CRY_COOLDOWN_MS;
}

// Called by a single task, with monotonic milliseconds. Each HIT, SUPPORT or MISS
// represents one audio window. DETECTED asks the caller to attempt a publish.
static inline alert_t step(alerts_t *s, event_t event, int64_t now)
{
    alert_t alert = NONE;
    if (event == ARM) s->live = true;
    if (event == DISARM) {
        s->live = false;
        s->live_until = 0;
        s->hits = 0;
    }
    if (event == TEST_ON && now >= s->test_until) {
        s->test_until = now + CRY_TEST_MS;
        alert = SIMULATED;
    }
    if (event == TEST_OFF) s->test_until = 0;
    if (now >= s->live_until) {
        s->published = false;
        s->retry_after = 0;
        s->retry_delay_ms = CRY_RETRY_START_MS;
    }
    if (event == MISS || now < s->test_until || now - s->last_hit > CRY_MAX_GAP_MS)
        s->hits = 0;
    // A plausible single window can start a pair but never confirm a cry.
    if (event == SUPPORT && s->live && now >= s->test_until) {
        s->last_hit = now;
        s->hits = 1;
    }
    if (event == HIT && s->live && now >= s->test_until &&
        (!s->hits || now > s->last_hit)) {
        if (s->hits < 2) ++s->hits;
        s->last_hit = now;
        if (s->hits == 2) {
            s->live_until = now + CRY_HOLD_MS;
            // A failed submission can retry on fresh evidence only. A new
            // event still active at the end of the cooldown remains eligible.
            if (!s->published && now >= s->next_alert && now >= s->retry_after) {
                alert = DETECTED;
                s->retry_after = now + s->retry_delay_ms;
                if (s->retry_delay_ms < CRY_RETRY_MAX_MS) s->retry_delay_ms *= 2;
            }
        }
    }
    s->crying = now < s->test_until || now < s->live_until;
    return alert;
}
