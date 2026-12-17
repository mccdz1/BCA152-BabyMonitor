#include "cry_score.h"
#include "cry_weights.h"
#include "speech.h"
#include <math.h>
#include <string.h>

#define COUNT(a) (sizeof(a)/sizeof((a)[0]))
_Static_assert(PAIR_FEATURES == COUNT(pair_mean), "feature layout mismatch");
_Static_assert(COUNT(pair_dual)*PAIR_FEATURES == COUNT(pair_vectors), "model size mismatch");

float cry_threshold(void) { return pair_cutoff; }

static float sigmoid(float x)
{
    return 1.0f / (1.0f + expf(-x));
}

static float dot(const float *x, const float *w, int count)
{
    float sum = 0;
    for (int i = 0; i < count; ++i) sum += x[i] * w[i];
    return sum;
}

typedef struct { const float *w, *b; } layer_t;
#define LAYER(name) { name##_w, name##_b }
static const layer_t nets[][5] = {
    { LAYER(n0_conv0), LAYER(n0_conv1), LAYER(n0_conv2), LAYER(n0_fc0), LAYER(n0_fc1) },
    { LAYER(n1_conv0), LAYER(n1_conv1), LAYER(n1_conv2), LAYER(n1_fc0), LAYER(n1_fc1) }
};

// Channels last. Fuse the 3x3 convolution, ReLU and optional 2x2 max pool.
// Skip incomplete pooling tiles at the last time step.
static void conv(const float *x, float *out, int rows, int cols, int in, int n,
                 layer_t layer, bool pool)
{
    int stride = pool ? 2 : 1;
    int height = rows / stride, width = cols / stride;
    memset(out, 0, sizeof(float)*height*width*n);
    for (int y = 0; y < height*stride; ++y) {
        for (int x0 = 0; x0 < width*stride; ++x0) {
            float *dst = out + (y/stride * width + x0/stride)*n;
            int start = x0 == 0 ? 1 : 0;
            int end = x0 == cols-1 ? 2 : 3;
            for (int k = 0; k < n; ++k) {
                float v = layer.b[k];
                for (int r = 0; r < 3; ++r) {
                    int yy = y + r - 1;
                    if (yy < 0 || yy >= rows) continue;
                    const float *p = x + (yy*cols+x0+start-1)*in;
                    const float *w = layer.w + (k*9+r*3+start)*in;
                    v += dot(p, w, (end-start)*in);
                }
                if (v > dst[k]) dst[k] = v;
            }
        }
    }
}

static float network(const float *input, const layer_t *layers, cry_workspace_t *work)
{
    // Reuse buffers across layers and both networks on the microphone task.
    float *big=work->big, *small=work->small;
    conv(input,big,31,32,1,8,layers[0],true);
    conv(big,small,15,16,8,12,layers[1],true);
    conv(small,big,7,8,12,16,layers[2],false);
    float stats[256] = {0}, hidden[32];
    for (int i=0; i<7; ++i) {
        for (int j=0; j<8; ++j) {
            for (int c=0; c<16; ++c) {
                int k = c*8+j;
                float z = big[(i*8+j)*16+c];
                stats[k] += z/7;
                if (z > stats[128+k]) stats[128+k] = z;
            }
        }
    }
    for (int i=0; i<32; ++i) {
        float v = layers[3].b[i] + dot(stats, layers[3].w+i*256, 256);
        hidden[i] = v > 0 ? v : 0;
    }
    return sigmoid(layers[4].b[0] + dot(hidden,layers[4].w,32));
}

// The neural networks analyze frequency patterns within a second. The support
// vector model checks two seconds of acoustic features, including the EI score.
static void describe(const float *s, float *normalized, float *out)
{
    enum { B = SOUND_BANDS, T = SOUND_FRAMES };
    float peak[T], sum=0, max_level=-INFINITY, change=0;
    for (int t=0; t<T; ++t) {
        float avg=0, high=s[t*B];
        for (int i=0; i<B; ++i) {
            float z=s[t*B+i];
            avg+=z;
            if (z>high) high=z;
        }
        for (int i=0; i<B; ++i) normalized[t*B+i]=(s[t*B+i]-avg/B)*0.25f;
        peak[t]=high;
        sum+=high;
        if (high>max_level) max_level=high;
        if (t) change+=fabsf(high-peak[t-1]);
    }
    float var=0;
    for (int t=0; t<T; ++t) {
        float d=peak[t]-sum/T;
        var+=d*d;
    }
    out[3*B]=sqrtf(var/T);
    out[3*B+1]=max_level-sum/T;
    out[3*B+2]=change/(T-1);
    for (int i=0; i<B; ++i) {
        float a=0, v=0, delta=0;
        for (int t=0; t<T; ++t) {
            a+=normalized[t*B+i];
            if (t) delta+=fabsf(normalized[t*B+i]-normalized[(t-1)*B+i]);
        }
        a/=T;
        for (int t=0; t<T; ++t) {
            float d=normalized[t*B+i]-a;
            v+=d*d;
        }
        out[i]=4*a;
        out[B+i]=4*sqrtf(v/T);
        out[2*B+i]=4*delta/(T-1);
    }
}

static float pair_score(const float *a, const float *b)
{
    int16_t query[PAIR_FEATURES];
    for (int i=0; i<PAIR_FEATURES; ++i) {
        float q = (0.5f*(a[i]+b[i])-pair_mean[i])*pair_scale[i]*16;
        query[i]=(int16_t)nearbyintf(fminf(127,fmaxf(-127,q)));
    }
    float value=pair_intercept;
    const int8_t *v=pair_vectors;
    for (unsigned k=0; k<COUNT(pair_dual); ++k) {
        int dist=0;
        for (int i=0; i<PAIR_FEATURES; ++i) {
            int d=query[i]-*v++;
            dist+=d*d;
        }
        value+=pair_dual[k]*expf(-pair_gamma*dist);
    }
    return sigmoid(value);
}

cry_result_t cry_evaluate(cry_history_t *h, const float *features, const float *s, float rms, cry_workspace_t *work)
{
    float *normalized=work->normalized;
    float current[PAIR_FEATURES];
    cry_result_t result={0};
    if (rms>0 && isfinite(rms) && isfinite(features[0])) {
        memcpy(current, features, FEATURE_COUNT*sizeof(float));
        describe(s, normalized, current+FEATURE_COUNT);
        for (unsigned i=0; i<COUNT(nets); ++i)
            result.window += network(normalized, nets[i], work)/COUNT(nets);
        result.eligible = result.window >= 0.10f;
    }
    if (result.eligible && h->prev_score>=0.10f) {
        float avg=0.5f*(h->prev_score+result.window);
        result.combined=pair_weight*pair_score(h->prev,current)+(1-pair_weight)*avg;
        if (result.combined>=pair_cutoff) {
            // Reuse the finished CNN scratch. Only verify would-be alerts.
            result.voice_margin=speech_margin(h, current, s, work->big);
            result.local_margin=room_margin(work->big);
            result.filtered=result.voice_margin < speech_threshold()
                         || result.local_margin < room_threshold();
            result.confirmed=!result.filtered;
        }
    }
    if (result.eligible) {
        memcpy(h->prev,current,sizeof current);
        memcpy(h->spectrum,s,sizeof h->spectrum);
    }
    h->prev_score=result.window;
    return result;
}
