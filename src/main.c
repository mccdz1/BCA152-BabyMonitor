#include "cloud.h"
#include "cry_score.h"
#include "esp_heap_caps.h"
#include "esp_timer.h"
#include <stdint.h>
#include <math.h>
#include "driver/i2s_std.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"

#include "detector.h"
#include "freertos/task.h"
#define RATE AUDIO_RATE
static cry_history_t history;
static float bands[SPECTRUM_SIZE];
// The audio and CNN phases are sequential. Never read PCM after cry_evaluate.
static union {
    int16_t pcm[AUDIO_WINDOW];
    cry_workspace_t work;
} audio;
_Static_assert(sizeof(cry_workspace_t) <= AUDIO_WINDOW*sizeof(int16_t), "scratch exceeds PCM");
#define FRAMES 256
static int32_t mono[FRAMES];

// Keep the five-second clock independent of network setup and audio inference.
static void memory_monitor(void *arg)
{
    TickType_t next = xTaskGetTickCount();
    for (;;) {
        size_t internal_free = heap_caps_get_free_size(MALLOC_CAP_INTERNAL);
        size_t internal_total = heap_caps_get_total_size(MALLOC_CAP_INTERNAL);
        size_t external_total = heap_caps_get_total_size(MALLOC_CAP_SPIRAM);
        if (external_total) {
            ESP_LOGI("LAB6", "Heap free/total (bytes) | internal %zu/%zu | PSRAM %zu/%zu",
                     internal_free, internal_total,
                     heap_caps_get_free_size(MALLOC_CAP_SPIRAM), external_total);
        } else {
            ESP_LOGI("LAB6", "Heap free/total (bytes) | internal %zu/%zu | PSRAM heap disabled",
                     internal_free, internal_total);
        }
        xTaskDelayUntil(&next, pdMS_TO_TICKS(5000));
    }
}

static void monitor(void *arg)
{
    i2s_chan_handle_t rx;
    i2s_chan_config_t channel = I2S_CHANNEL_DEFAULT_CONFIG(I2S_NUM_0, I2S_ROLE_MASTER);
    channel.dma_desc_num = 27;
    channel.dma_frame_num = FRAMES;
    ESP_ERROR_CHECK(i2s_new_channel(&channel, NULL, &rx));
    // Two 32-bit slots keep 64 bit clocks per frame. L/R grounded selects left.
    i2s_std_config_t cfg = {
        .clk_cfg = I2S_STD_CLK_DEFAULT_CONFIG(RATE),
        .slot_cfg = I2S_STD_PHILIPS_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_32BIT, I2S_SLOT_MODE_MONO),
        .gpio_cfg = {
            .mclk = I2S_GPIO_UNUSED, .bclk = GPIO_NUM_18, .ws = GPIO_NUM_17,
            .dout = I2S_GPIO_UNUSED, .din = GPIO_NUM_14,
        },
    };
    cfg.slot_cfg.slot_mask = I2S_STD_SLOT_LEFT;
    ESP_ERROR_CHECK(i2s_channel_init_std_mode(rx, &cfg));
    ESP_ERROR_CHECK(i2s_channel_enable(rx));
    ESP_LOGI("LAB6", "INMP441 16 kHz + EI v2 + two-second model + speech check | cut %.2f", cry_threshold());
    int n = 0, peak = 0;
    int64_t sum = 0, squares = 0;
    for (;;) {
        size_t bytes = 0;
        esp_err_t err = i2s_channel_read(rx, mono, sizeof mono, &bytes, 1000);
        if (err != ESP_OK || !bytes || bytes % sizeof(mono[0])) {
            // Never pair audio from opposite sides of a gap.
            ESP_LOGW("LAB6", "Microphone read interrupted (%s, %zu bytes)", esp_err_to_name(err), bytes);
            n = peak = 0;
            sum = squares = 0;
            history.prev_score = 0;
            cloud_sample(false, false);
            vTaskDelay(pdMS_TO_TICKS(100));
            continue;
        }
        for (size_t i = 0; i < bytes / sizeof(int32_t); ++i) {
            // Keep the most significant 16 bits of each left-channel sample.
            int x = mono[i] >> 16;
            int magnitude = x < 0 ? -x : x;
            if (magnitude > peak) peak = magnitude;
            sum += x;
            squares += (int64_t)x * x;
            audio.pcm[n] = (int16_t)x;
            if (++n == AUDIO_WINDOW) {
                double mean = (double)sum / n;
                double rms = sqrt(fmax(0, (double)squares / n - mean * mean));
                int64_t start = esp_timer_get_time();
                float cry, noise;
                int status = classify_audio(audio.pcm, &cry, &noise);
                cry_result_t result = {0};
                if (status == 0 && rms > 0) {
                    float features[FEATURE_COUNT];
                    sound_features(audio.pcm, cry, features, bands);
                    result = cry_evaluate(&history, features, bands, rms, &audio.work);
                } else {
                    history.prev_score = 0;
                }
                cloud_sample(result.eligible, result.confirmed);
                if (status != 0) {
                    ESP_LOGE("LAB6", "Inference failed (%d)", status);
                } else if (rms == 0) {
                    ESP_LOGW("LAB6", "Flat signal, check wiring and L/R");
                } else {
                    ESP_LOGI("LAB6", "RMS %.1f | peak %d | EI %.3f | combined %.3f | %s | %lld ms",
                             rms, peak, cry, result.combined,
                             result.confirmed ? "matched pair" :
                             result.filtered ? "speech filtered" :
                             result.eligible ? "support" : "below threshold",
                             (long long)((esp_timer_get_time() - start) / 1000));
                }
                n = peak = 0;
                sum = squares = 0;
            }
        }
    }
}

void app_main(void)
{
    if (xTaskCreate(memory_monitor, "heap_monitor", 3072, NULL, 1, NULL) != pdPASS) {
        ESP_LOGE("LAB6", "Could not start memory monitor");
    }
    cloud_init();
    if (xTaskCreate(monitor, "mic_inference", 16384, NULL, 5, NULL) != pdPASS) {
        ESP_LOGE("LAB6", "Could not start microphone task");
    }
    cloud_loop();
}
