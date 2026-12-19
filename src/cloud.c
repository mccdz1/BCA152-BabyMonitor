#include "cloud.h"
#include "alerts.h"
#include "esp_timer.h"
#include "esp_system.h"
#include "esp_log.h"
#include "esp_random.h"
#include "nvs_flash.h"
#include "app_network.h"
#include "esp_rmaker_core.h"
#include "esp_rmaker_mqtt.h"
#include "esp_rmaker_standard_params.h"
#include "esp_rmaker_standard_types.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"

typedef struct {
    event_t type;
    int64_t sample_ms;
} queued_event_t;

static QueueHandle_t events;
static esp_rmaker_param_t *test, *live, *cry;

void cloud_sample(bool eligible, bool confirmed)
{
    queued_event_t e = {
        .type = confirmed ? HIT : (eligible ? SUPPORT : MISS),
        .sample_ms = esp_timer_get_time() / 1000,
    };
    if (!xQueueSend(events, &e, 0)) ESP_LOGW("LAB6", "Sample queue full");
}

static esp_err_t write_cb(const esp_rmaker_device_t *dev, const esp_rmaker_param_t *p,
                          esp_rmaker_param_val_t v, void *data, esp_rmaker_write_ctx_t *ctx)
{
    if (p != test && p != live) return ESP_OK;
    if (v.type != RMAKER_VAL_TYPE_BOOLEAN) return ESP_ERR_INVALID_ARG;
    queued_event_t e = {.type = p == test ? (v.val.b ? TEST_ON : TEST_OFF) : (v.val.b ? ARM : DISARM)};
    return xQueueSend(events, &e, 0) ? ESP_OK : ESP_FAIL;
}

static esp_rmaker_param_t *add_switch(esp_rmaker_node_t *node, const char *name)
{
    esp_rmaker_device_t *d = esp_rmaker_device_create(name, ESP_RMAKER_DEVICE_SWITCH, NULL);
    ESP_ERROR_CHECK(esp_rmaker_device_add_param(d, esp_rmaker_name_param_create(ESP_RMAKER_DEF_NAME_PARAM, name)));
    // No persistence. A restart must never generate a test or arm live alerts.
    esp_rmaker_param_t *p = esp_rmaker_param_create(ESP_RMAKER_DEF_POWER_NAME,
        ESP_RMAKER_PARAM_POWER, esp_rmaker_bool(false), PROP_FLAG_READ | PROP_FLAG_WRITE);
    ESP_ERROR_CHECK(esp_rmaker_param_add_ui_type(p, ESP_RMAKER_UI_TOGGLE));
    ESP_ERROR_CHECK(esp_rmaker_device_add_param(d, p));
    ESP_ERROR_CHECK(esp_rmaker_device_assign_primary_param(d, p));
    ESP_ERROR_CHECK(esp_rmaker_device_add_cb(d, write_cb, NULL));
    ESP_ERROR_CHECK(esp_rmaker_node_add_device(node, d));
    return p;
}

void cloud_init(void)
{
    events = xQueueCreate(12, sizeof(queued_event_t));
    if (!events) abort();
    ESP_ERROR_CHECK(nvs_flash_init());
    app_network_init();
    esp_rmaker_config_t cfg = {.enable_time_sync = false};
    esp_rmaker_node_t *node = esp_rmaker_node_init(&cfg, "Lab 6 Baby Monitor", "Baby Monitor");
    if (!node) abort();
    esp_rmaker_device_t *sensor = esp_rmaker_device_create("Cry Sensor", "esp.device.sensor", NULL);
    ESP_ERROR_CHECK(esp_rmaker_device_add_param(sensor, esp_rmaker_name_param_create(ESP_RMAKER_DEF_NAME_PARAM, "Cry Sensor")));
    cry = esp_rmaker_param_create("Baby crying", ESP_RMAKER_PARAM_TOGGLE, esp_rmaker_bool(false), PROP_FLAG_READ);
    ESP_ERROR_CHECK(esp_rmaker_param_add_ui_type(cry, ESP_RMAKER_UI_TOGGLE));
    ESP_ERROR_CHECK(esp_rmaker_device_add_param(sensor, cry));
    ESP_ERROR_CHECK(esp_rmaker_device_assign_primary_param(sensor, cry));
    ESP_ERROR_CHECK(esp_rmaker_node_add_device(node, sensor));
    test = add_switch(node, "Cry Test");
    live = add_switch(node, "Live Alerts");

    nvs_handle_t nv;
    ESP_ERROR_CHECK(nvs_open("lab6", NVS_READWRITE, &nv));
    uint32_t key;
    esp_err_t err = nvs_get_u32(nv, "pop", &key);
    if (err == ESP_ERR_NVS_NOT_FOUND) {
        key = esp_random();
        ESP_ERROR_CHECK(nvs_set_u32(nv, "pop", key));
        ESP_ERROR_CHECK(nvs_commit(nv));
    } else ESP_ERROR_CHECK(err);
    nvs_close(nv);
    static char proof[9];
    snprintf(proof, sizeof proof, "%08lx", (unsigned long)key);
    ESP_ERROR_CHECK(app_network_set_custom_pop(proof));
    ESP_ERROR_CHECK(esp_rmaker_start());
    ESP_ERROR_CHECK(app_network_start(POP_TYPE_CUSTOM));
    // Keep the DMA buffers and model workspace free for BLE pairing and TLS.
    ESP_LOGI("LAB6", "Waiting for RainMaker before starting audio");
    while (!esp_rmaker_is_mqtt_connected()) vTaskDelay(pdMS_TO_TICKS(500));
    ESP_LOGI("LAB6", "Online, free heap %lu", (unsigned long)esp_get_free_heap_size());
}

static void report(esp_rmaker_param_t *p, bool value)
{
    ESP_ERROR_CHECK_WITHOUT_ABORT(esp_rmaker_param_update_and_report(p, esp_rmaker_bool(value)));
}

void cloud_loop(void)
{
    alerts_t state = {0};
    bool testing = false, online = false;
    for (;;) {
        queued_event_t item = {.type = TICK};
        if (!xQueueReceive(events, &item, pdMS_TO_TICKS(200))) item.type = TICK;
        event_t e = item.type;
        int64_t now = esp_timer_get_time() / 1000;
        bool was_crying = state.crying;
        alert_t alert = step_timed(&state, e, item.sample_ms, now);
        bool connected = esp_rmaker_is_mqtt_connected();
        bool sync = connected && !online;
        if (online != connected) ESP_LOGI("LAB6", "RainMaker %s", connected ? "connected" : "offline");
        online = connected;
        bool sim = now < state.test_until;
        if (online && (sync || sim != testing || e == TEST_ON || e == TEST_OFF)) report(test, sim);
        if (testing != sim) ESP_LOGI("LAB6", "Cry Test %s", sim ? "ON" : "OFF");
        testing = sim;
        if (sync || e == ARM || e == DISARM) {
            if (online) report(live, state.live);
            ESP_LOGI("LAB6", "Live Alerts %s", state.live ? "ON" : "OFF");
        }
        if (was_crying != state.crying) ESP_LOGI("LAB6", "Cry Sensor %s", state.crying ? "ON" : "OFF");
        if (online && (sync || was_crying != state.crying)) report(cry, state.crying);
        if (alert != NONE) {
            const char *msg = alert == SIMULATED ? "Lab 6 TEST - simulated baby cry" : "Lab 6 - baby cry detected";
            esp_err_t err = connected ? esp_rmaker_raise_alert(msg) : ESP_ERR_INVALID_STATE;
            if (alert == DETECTED && err == ESP_OK)
                live_alert_published(&state, esp_timer_get_time() / 1000);
            ESP_LOGI("LAB6", "%s | publish %s", msg, esp_err_to_name(err));
        }
    }
}
