// Replay a saved LAB6 score log as if armed. No network access, no audio.
// A timestamp gap in the ordinary ESP-IDF log breaks the consecutive streak.
#include <inttypes.h>
#include <stdio.h>
#include <string.h>
#include "../../src/alerts.h"

int main(void)
{
    alerts_t state = {0};
    int windows = 0, candidates = 0, alerts = 0, streak = 0, longest = 0;
    int64_t now = 0, last = -1;
    char line[1024];
    step(&state, ARM, now);
    while (fgets(line, sizeof line, stdin)) {
        if (strstr(line, "LAB6: Online") || strstr(line, "LAB6: INMP441")) {
            if (windows > 0) {
                fprintf(stderr, "Split the log at each reboot before replay.\n");
                return 1;
            }
            continue;
        }
        bool support = strstr(line, "| support |") != NULL || strstr(line, "| speech filtered |") != NULL;
        bool candidate = strstr(line, "| candidate |") != NULL || strstr(line, "| matched pair |") != NULL;
        if (!candidate && !support && !strstr(line, "| below threshold |") &&
            !strstr(line, "Flat signal") && !strstr(line, "Inference failed") &&
            !strstr(line, "Microphone read interrupted")) continue;
        int64_t stamp;
        char *prefix = strchr(line, '(');
        if (prefix && sscanf(prefix, "(%" SCNd64 ")", &stamp) == 1) {
            if (stamp <= last) {
                fprintf(stderr, "Timestamps must increase. Use a single boot.\n");
                return 1;
            }
            now = stamp;
        } else {
            // Score-only exports omit the ESP-IDF timestamp. Assume no dropped rows.
            now += 1000;
        }
        if (now - last > CRY_MAX_GAP_MS) streak = 0;
        last = now;
        ++windows;
        candidates += candidate;
        streak = candidate ? streak + 1 : 0;
        if (streak > longest) longest = streak;
        if (step(&state, candidate ? HIT : (support ? SUPPORT : MISS), now) == DETECTED) {
            ++alerts;
            printf("Would submit at window %d\n", windows);
            live_alert_published(&state, now);
        }
    }
    printf("%d windows, %d candidates, longest streak %d, %d simulated submissions\n",
           windows, candidates, longest, alerts);
    return windows ? 0 : 1;
}
