#include "speech.h"
#include "speech_weights.h"
#include "room_weights.h"
#include "ambient_weights.h"
#include "voice_room_weights.h"
#include "noise_weights.h"
#include <math.h>
#include <string.h>

static float voice_max(const float *x, int n)
{
    float m = x[0];
    for (int i = 1; i < n; ++i) if (x[i] > m) m = x[i];
    return m;
}

/* Accumulate the mean and sum of squared deviations in the output slots. */
static void voice_add(float *pair, float x, int n)
{
    float d = x - pair[0];
    pair[0] += d / n;
    pair[1] += d * (x - pair[0]);
}

static void voice_finish(float *block, int stats, int flags)
{
    if (block[0] == 0) return;
    for (int i = 1; i <= stats; ++i)
        block[2*i] = sqrtf(fmaxf(0, block[2*i] / block[0]));
    for (int i = 1; i <= flags; ++i) block[2*stats+i] /= block[0];
}

/* Two consecutive 31 x 32 log-energy windows, oldest first. Output has
 * 23 frame features, 11 transition features, 23 louder-frame features,
 * then 32 centered bin means and 32 centered bin RMS values. */
static void voice_features(const float *first, const float *second, float *out)
{
    memset(out, 0, 121 * sizeof(*out));
    const float top = fmaxf(voice_max(first, 31*32), voice_max(second, 31*32));
    float prev[32], prev_peak = 0, prev_energy = 0;
    int adjacent = 0, bin_count = 0;
    for (int t = 0; t < 62; ++t) {
        const float *x = t < 31 ? first + 32*t : second + 32*(t-31);
        int peak = 0;
        for (int j = 1; j < 32; ++j) if (x[j] > x[peak]) peak = j;
        const float e = x[peak];
        if (e < top - 5.f) {
            adjacent = 0;
            continue;
        }
        /* Follow NumPy's float32 reduction order for contrast cutoffs. */
        float a[8];
        for (int j = 0; j < 8; ++j) a[j] = x[j]+x[j+8]+x[j+16]+x[j+24];
        float mean = (((a[0]+a[1])+(a[2]+a[3]))+((a[4]+a[5])+(a[6]+a[7]))) / 32;
        float freq[2] = {0}, delta[2] = {0}, change = 0;
        for (int j = 0; j < 32; ++j) {
            if (j) voice_add(freq, x[j] - x[j-1], j);
            float z = x[j] - mean;
            if (e > top - 5.f) {
                out[57+j] += z;
                out[89+j] += z*z;
            }
            if (adjacent) {
                float d = z - prev[j];
                change += fabsf(d);
                voice_add(delta, d, j+1);
            }
            prev[j] = z;
        }
        bin_count += e > top - 5.f;
        float contrast = e - mean;
        float u = voice_max(x, 3) - voice_max(x+3, 7);
        float v = voice_max(x+4, 6) - voice_max(x+10, 10);
        float r = voice_max(x+10, 13) - voice_max(x+23, 9);
        const float values[] = {(float)peak, contrast, u, v, r, sqrtf(fmaxf(0, freq[1]/31)), e};
        const int flags[] = {u>0, u>1.5f, u<-1, peak<3, peak>=3 && peak<=11,
                             peak>11, contrast>=6, contrast>=4};
        const int bands = e >= top - 2.5f ? 2 : 1;
        for (int k = 0; k < bands; ++k) {
            float *block = out + 34*k;
            int n = (int)++block[0];
            for (int i = 0; i < 7; ++i) voice_add(block+1+2*i, values[i], n);
            for (int i = 0; i < 8; ++i) block[15+i] += flags[i];
        }
        if (adjacent) {
            float dp = fabsf(peak - prev_peak);
            const float diffs[] = {dp, change/32, sqrtf(fmaxf(0, delta[1]/32)),
                                   fabsf(e - prev_energy), dp <= 1 ? 1.f : 0.f};
            int n = (int)++out[23];
            for (int i = 0; i < 5; ++i) voice_add(out+24+2*i, diffs[i], n);
        }
        adjacent = 1;
        prev_peak = peak;
        prev_energy = e;
    }
    voice_finish(out, 7, 8);
    voice_finish(out+23, 5, 0);
    voice_finish(out+34, 7, 8);
    for (int j = 0; j < 32; ++j) {
        out[57+j] /= bin_count;
        out[89+j] = sqrtf(out[89+j] / bin_count);
    }
}

_Static_assert(SOUND_FRAMES == 31 && SOUND_BANDS == 32, "speech model input mismatch");
_Static_assert(sizeof(voice_weights)/sizeof(float) == 121 + PAIR_FEATURES, "speech weights");
_Static_assert(sizeof(((cry_workspace_t *)0)->big) >= sizeof(voice_weights), "speech scratch");

float speech_threshold(void) { return voice_cutoff; }

float speech_margin(const cry_history_t *prev, const float *current,
                    const float *bands, float *scratch)
{
    voice_features(prev->spectrum, bands, scratch);
    for (int i = 0; i < PAIR_FEATURES; ++i)
        scratch[121+i] = 0.5f * (prev->prev[i] + current[i]);
    float margin = voice_bias;
    for (int i = 0; i < 121 + PAIR_FEATURES; ++i)
        margin += scratch[i] * voice_weights[i];
    // The last descriptor is the mean absolute change in peak log energy.
    // Require stronger cry evidence only when BOTH seconds fluctuate rapidly.
    // A single abrupt sound (e.g. a cry starting) cannot raise the threshold.
    float change = fminf(prev->prev[PAIR_FEATURES-1], current[PAIR_FEATURES-1]);
    float stricter_cutoff = 4.f * change - 5.f;
    return margin - fmaxf(0.f, stricter_cutoff - voice_cutoff);
}

_Static_assert(sizeof(room_weights) == sizeof(voice_weights), "room calibration layout");
_Static_assert(sizeof(ambient_weights) == sizeof(voice_weights), "ambient calibration layout");
_Static_assert(sizeof(voice_room_weights) == sizeof(voice_weights), "extended room calibration layout");
_Static_assert(sizeof(noise_weights) == sizeof(voice_weights), "noise calibration layout");
float room_threshold(void) { return room_cutoff; }

float room_margin(const float *scratch)
{
    // Keep the earlier calibrations and check the longer room sample separately.
    float extended = voice_room_bias;
    float score = room_bias, ambient = ambient_bias, noise = noise_bias;
    for (int i = 0; i < 121 + PAIR_FEATURES; ++i) {
        score += scratch[i] * room_weights[i];
        ambient += scratch[i] * ambient_weights[i];
        extended += scratch[i] * voice_room_weights[i];
        noise += scratch[i] * noise_weights[i];
    }
    // Align each margin with room_cutoff, keeping its own decision boundary.
    float adjusted = noise - noise_cutoff + room_cutoff;
    float longer_room = extended - voice_room_cutoff + room_cutoff;
    return fminf(fminf(score, ambient), fminf(adjusted, longer_room));
}
