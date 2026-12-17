#include "acoustic.h"
#include <math.h>
#include <stdbool.h>
#include <string.h>

// 32 ms Hann spectra, 31.25 Hz bins. Use only 94–3500 Hz so narrowband
// training recordings cannot be recognized just by a 4 kHz cutoff.
enum { N = 512, BINS = 113, FRAMES = 31, DESCRIPTORS = 32 };
_Static_assert(FEATURE_COUNT == 2 * DESCRIPTORS + 1, "feature count");
static float re[N], im[N], cs[N/2], sn[N/2];
static bool ready;

static void spectrum(const int16_t *x)
{
    if (!ready) {
        for (int j = 0; j < N/2; ++j) {
            cs[j] = cosf(6.28318530718f*j/N);
            sn[j] = -sinf(6.28318530718f*j/N);
        }
        ready = true;
    }
    int rev = 0;
    for (int j = 0; j < N; ++j) {
        float c = j < N/2 ? cs[j] : -cs[j-N/2];
        re[rev] = x[j] * (0.5f - 0.5f*c);
        im[rev] = 0;
        int bit = N/2;
        while (bit && (rev & bit)) { rev ^= bit; bit >>= 1; }
        rev |= bit;
    }
    for (int width = 2; width <= N; width *= 2) {
        int half = width/2;
        for (int i = 0; i < N; i += width) {
            for (int a = i, k = 0; a < i+half; ++a, k += N/width) {
                int b = a + half;
                float r = re[b]*cs[k] - im[b]*sn[k];
                float q = re[b]*sn[k] + im[b]*cs[k];
                re[b] = re[a]-r; im[b] = im[a]-q;
                re[a] += r; im[a] += q;
            }
        }
    }
}

void sound_features(const int16_t *pcm, float edge_score, float *out, float *bands)
{
    float last[BINS] = {0}, sums[DESCRIPTORS] = {0}, sq[DESCRIPTORS] = {0};
    // 20 band boundaries plus the exclusive upper edge, in FFT bins.
    static const int edge[] = {3,5,7,9,11,13,15,17,19,21,24,27,31,36,42,49,57,67,79,94,113};
    for (int t = 0; t < FRAMES; ++t) {
        spectrum(pcm + 16 + N*t);
        float d[DESCRIPTORS] = {0};
        float energy = 1e-9f;
        for (int k = 3; k < BINS; ++k) {
            re[k] = re[k]*re[k]+im[k]*im[k];
            energy += re[k];
        }
        if (bands) {
            static const uint8_t edge32[] = {3,5,7,9,11,13,15,17,19,21,23,25,27,29,32,35,38,
                                               41,44,47,51,55,59,63,67,71,76,81,86,92,99,106,113};
            for (int j = 0; j < SOUND_BANDS; ++j) {
                float e = 1.0f;
                for (int k = edge32[j]; k < edge32[j+1]; ++k) e += re[k];
                bands[t*SOUND_BANDS+j] = logf(e);
            }
        }
        int peak = 3, band = 0;
        float center = 0, moment = 0, change = 0, concentration = 0;
        for (int k = 3; k < BINS; ++k) {
            if (k == edge[band+1]) ++band;
            float p = re[k] /= energy;
            d[band] += p;
            center += k*p;
            moment += k*k*p;
            concentration += p*p;
            if (p > re[peak]) peak = k;
            change += fabsf(p-last[k]);
            last[k] = p;
        }
        for (int i = 0; i < 20; ++i) d[i] = sqrtf(d[i]);
        d[20]=center; d[21]=moment-center*center;
        d[22]=peak; d[23]=re[peak]; d[24]=concentration;
        d[25]=t ? change : 0;
        // Score harmonic support for a range of possible fundamentals.
        for (int lag = 4; lag <= 27; ++lag) {
            float h = 0;
            for (int j = lag; j+1 < BINS && j <= 5*lag; j += lag)
                h += re[j-1]+re[j]+re[j+1];
            int slot = 26+(lag-4)/4;
            if (h > d[slot]) d[slot] = h;
        }
        for (int i = 0; i < DESCRIPTORS; i++) {
            sums[i] += d[i]; sq[i] += d[i]*d[i];
        }
    }
    out[0] = edge_score;
    for (int i = 0; i < DESCRIPTORS; ++i) {
        float mean = sums[i]/FRAMES;
        out[i+1] = mean;
        out[i+1+DESCRIPTORS] = sqrtf(fmaxf(0, sq[i]/FRAMES - mean*mean));
    }
}

// Preserve the original feature interface for matched baseline tests.
void acoustic_features(const int16_t *pcm, float edge_score, float *out)
{
    sound_features(pcm, edge_score, out, NULL);
}
