#include <assert.h>
#include "../src/alerts.h"

static void test_controls_and_hold(void) {
    alerts_t s = {0};
    assert(step(&s, HIT, 1000) == NONE);
    assert(step(&s, HIT, 2000) == NONE && !s.crying);
    assert(step(&s, TEST_ON, 3000) == SIMULATED && s.crying);
    assert(step(&s, TEST_ON, 8000) == NONE);
    assert(step(&s, TICK, 12999) == NONE && s.crying);
    assert(step(&s, TICK, 13000) == NONE && !s.crying);
    assert(step(&s, TEST_ON, 14000) == SIMULATED);
    assert(step(&s, TEST_OFF, 14500) == NONE && !s.crying);
    step(&s, ARM, 15000);
    step(&s, HIT, 16000);
    step(&s, MISS, 17000);
    assert(step(&s, HIT, 18000) == NONE);
    assert(step(&s, HIT, 19000) == DETECTED && s.crying);
    live_alert_published(&s, 19000);
    assert(step(&s, HIT, 20000) == NONE);
    step(&s, MISS, 21000);
    step(&s, TICK, 25000);
    assert(!s.crying);
    step(&s, HIT, 26000);
    assert(step(&s, HIT, 27000) == NONE && s.crying);
    step(&s, DISARM, 28000);
    assert(!s.crying && !s.live);
    step(&s, ARM, 78000);
    step(&s, HIT, 79000);
    assert(step(&s, HIT, 80000) == DETECTED);
}

static void test_isolated_hits_and_invalid_windows(void) {
    alerts_t s = {0};
    step(&s, ARM, 0);
    assert(step(&s, HIT, 1000) == NONE);
    assert(step(&s, HIT, 1000) == NONE && !s.crying); // duplicate timestamp
    assert(step(&s, HIT, 2501) == NONE && !s.crying); // missing window
    step(&s, MISS, 3500);
    assert(step(&s, HIT, 4500) == NONE && !s.crying);
    step(&s, DISARM, 4600);
    step(&s, ARM, 4700);
    assert(step(&s, HIT, 5500) == NONE && !s.crying);
    assert(step(&s, TEST_ON, 5600) == SIMULATED);
    for (int t = 6500; t <= 15500; t += 1000)
        assert(step(&s, HIT, t) == NONE && s.crying && !s.live_until);
    assert(step(&s, HIT, 16500) == NONE && !s.crying);
    assert(step(&s, HIT, 18000) == DETECTED); // exact gap limit
}

static void test_successful_publish_deduplicates_until_quiet(void) {
    alerts_t s = {0};
    step(&s, ARM, 0);
    step(&s, HIT, 1000);
    assert(step(&s, HIT, 2000) == DETECTED);
    live_alert_published(&s, 2000);
    for (int t = 3000; t <= 70000; t += 1000)
        assert(step(&s, HIT, t) == NONE && s.crying);
    assert(step(&s, TICK, 74999) == NONE && s.crying);
    assert(step(&s, TICK, 75000) == NONE && !s.crying);
    assert(step(&s, HIT, 76000) == NONE);
    assert(step(&s, HIT, 77000) == DETECTED);
}

static void test_new_event_during_cooldown(void) {
    alerts_t s = {0};
    step(&s, ARM, 0);
    step(&s, HIT, 1000);
    assert(step(&s, HIT, 2000) == DETECTED);
    live_alert_published(&s, 2000);
    assert(step(&s, HIT, 10000) == NONE);
    assert(step(&s, HIT, 11000) == NONE && s.crying);
    assert(step(&s, TICK, 16000) == NONE && !s.crying);
    assert(step(&s, HIT, 59000) == NONE);
    assert(step(&s, HIT, 60000) == NONE && s.crying);
    assert(step(&s, HIT, 61000) == NONE);
    assert(step(&s, TICK, 62000) == NONE);
    assert(step(&s, HIT, 62000) == DETECTED && s.crying);
}

static void test_failed_publish_retries_only_with_evidence(void) {
    alerts_t s = {0};
    step(&s, ARM, 0);
    for (int t = 1000; t <= 24000; t += 1000) {
        bool attempt = t == 2000 || t == 4000 || t == 8000 || t == 16000 || t == 24000;
        assert(step(&s, TICK, t) == NONE);
        assert(step(&s, HIT, t) == (attempt ? DETECTED : NONE));
        assert(s.next_alert == 0);
    }
    step(&s, MISS, 25000);
    assert(step(&s, TICK, 29000) == NONE && !s.crying);
    // No successful publish, so a new cry need not wait for the previous retry.
    assert(step(&s, HIT, 30000) == NONE);
    assert(step(&s, HIT, 31000) == DETECTED);
    assert(step(&s, MISS, 32000) == NONE);
    assert(step(&s, HIT, 33000) == NONE);
    assert(step(&s, HIT, 34000) == DETECTED);
    live_alert_published(&s, 34000);
    assert(step(&s, HIT, 35000) == NONE && s.next_alert == 94000);
}

static void test_paired_evidence(void) {
    alerts_t s = {0};
    step(&s, ARM, 0);
    for (int i = 1; i <= 10; ++i)
        assert(step(&s, SUPPORT, i * 1000) == NONE && !s.crying);
    assert(step(&s, HIT, 11000) == DETECTED);
    live_alert_published(&s, 11000);
    for (int i = 12; i <= 16; ++i)
        assert(step(&s, SUPPORT, i * 1000) == NONE);
    assert(!s.crying);
    step(&s, DISARM, 72000);
    step(&s, SUPPORT, 73000);
    step(&s, ARM, 73100);
    assert(step(&s, HIT, 74000) == NONE);
    assert(step(&s, HIT, 76000) == NONE); // gap
    assert(step(&s, MISS, 77000) == NONE);
    assert(step(&s, HIT, 78000) == NONE);
    assert(step(&s, HIT, 79000) == DETECTED);
}

static void test_queued_audio(void) {
    alerts_t s = {0};
    step_timed(&s, ARM, 0, 5000);
    // Old audio must never create a new notification after the queue unblocks.
    assert(step_timed(&s, SUPPORT, 6000, 10000) == NONE);
    assert(step_timed(&s, HIT, 7000, 10001) == NONE && !s.hits);
    // A gap between samples matters even if the queue delivers them close together.
    assert(step_timed(&s, SUPPORT, 11000, 12200) == NONE);
    assert(step_timed(&s, HIT, 13000, 13050) == NONE && !s.crying);
    assert(step_timed(&s, HIT, 14000, 15000) == DETECTED && s.crying);
    assert(s.live_until == 19000);
    assert(step_timed(&s, DISARM, 0, 16000) == NONE && !s.live && !s.crying);

    step(&s, ARM, 17000);
    assert(step(&s, TEST_ON, 18000) == SIMULATED);
    assert(step_timed(&s, SUPPORT, 27900, 28100) == NONE && !s.hits);
    assert(step_timed(&s, HIT, 28900, 29000) == NONE && !s.crying);
    assert(step_timed(&s, HIT, 29900, 30000) == DETECTED);
}

int main(void) {
    test_queued_audio();
    test_paired_evidence();
    test_controls_and_hold();
    test_isolated_hits_and_invalid_windows();
    test_successful_publish_deduplicates_until_quiet();
    test_new_event_during_cooldown();
    test_failed_publish_retries_only_with_evidence();
    return 0;
}
