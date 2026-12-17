#include "detector.h"
#include "edge-impulse-sdk/classifier/ei_run_classifier.h"
#include <cstring>

static_assert(EI_CLASSIFIER_FREQUENCY == AUDIO_RATE);
static_assert(EI_CLASSIFIER_DSP_INPUT_FRAME_SIZE == AUDIO_WINDOW);
static_assert(EI_CLASSIFIER_LABEL_COUNT == 2);

// run_classifier consumes this window synchronously on the microphone task.
static const int16_t *samples;
static int get_audio(size_t offset, size_t count, float *out) {
    if (offset > AUDIO_WINDOW || count > AUDIO_WINDOW - offset) return -1;
    return numpy::int16_to_float(samples + offset, out, count);
}

int classify_audio(const int16_t *pcm, float *cry, float *noise) {
    samples = pcm;
    signal_t signal{};
    signal.total_length = AUDIO_WINDOW;
    signal.get_data = get_audio;
    ei_impulse_result_t result{};
    auto status = run_classifier(&signal, &result, false);
    if (status != EI_IMPULSE_OK) return status;
    *cry = *noise = -1;
    for (int i = 0; i < EI_CLASSIFIER_LABEL_COUNT; ++i) {
        const auto &c = result.classification[i];
        if (!strcmp(c.label, "crying")) *cry = c.value;
        if (!strcmp(c.label, "noise")) *noise = c.value;
    }
    return (*cry >= 0 && *noise >= 0) ? 0 : -1000;
}
