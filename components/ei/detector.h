#pragma once
#include <stdint.h>
#define AUDIO_RATE 16000
#define AUDIO_WINDOW 16000
#ifdef __cplusplus
extern "C" {
#endif
int classify_audio(const int16_t *pcm, float *cry, float *noise);
#ifdef __cplusplus
}
#endif
