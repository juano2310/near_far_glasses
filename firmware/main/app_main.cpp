// Near Far: start-up. Order matters: loads off, settings, link, then one device after the other, light last.
// Every device may be missing. The firmware then says so and carries on with the rest.
#include "app.h"
#include "board.h"
#include "board_pins.h"
#include "driver/gpio.h"
#include "esp_app_desc.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_psram.h"
#include "esp_system.h"
#include "esp_task_wdt.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include "freertos/task.h"
#include "nf_cam.h"
#include "nf_ir.h"
#include "nf_link.h"
#include "nf_motor.h"
#include "nf_tof.h"
#include "sdkconfig.h"
#include "settings.h"
#if CONFIG_NF_FAKE_SENSORS
#include "nf_fake.h"
#endif

using namespace app;
namespace cam = nf::cam;
namespace motor = nf::motor;
namespace tof = nf::tof;

namespace {
const char* TAG = "main";

void report(const char* what, esp_err_t e) { if (e != ESP_OK) ESP_LOGE(TAG, "%s did not start: %s", what, esp_err_to_name(e)); }

void onExpose(int lines, void*) { nf::ir::burst(uint32_t(lines) * uint32_t(cam::lineNs())); }

void motorTask(void*) {                                    // hall switches, homing, coil release, driver faults
  esp_task_wdt_add(nullptr);
  TickType_t t = xTaskGetTickCount();
  for (;;) { vTaskDelayUntil(&t, pdMS_TO_TICKS(10)); motor::poll(); esp_task_wdt_reset(); }
}

void gpioIsrOnCore1(void* done) {
  gpio_install_isr_service(ESP_INTR_FLAG_IRAM);            // the camera's frame edges, next to the camera task
  xSemaphoreGive(static_cast<SemaphoreHandle_t>(done));
  vTaskDelete(nullptr);
}

esp_err_t startCameras() {
  cam::Config c = {};
  c.right = {{PIN_CAMR_D0, PIN_CAMR_D1, PIN_CAMR_D2, PIN_CAMR_D3}, PIN_CAMR_PCLK, PIN_CAMR_FVLD, PIN_CAMR_LVLD, PIN_CAMR_TRIG};
  c.left = {{PIN_CAML_D0, PIN_CAML_D1, PIN_CAML_D2, PIN_CAML_D3}, PIN_CAML_PCLK, PIN_CAML_FVLD, PIN_CAML_LVLD, PIN_CAML_TRIG};
  c.mclk = PIN_CAM_MCLK; c.trig_one_write = PIN_TRIG_ONE_WRITE;
  c.bus_right = board::bus0(); c.bus_left = board::bus1();
  c.expose = onExpose;
  cam::Tune& t = c.tune;
  t.mclk_mhz = uint8_t(cfg.cam_mclk); t.low_nibble_first = cfg.cam_nib; t.pclk_inv = cfg.cam_pinv;
  t.sync = cam::Sync(cfg.cam_sync); t.ae = cam::Ae(cfg.cam_ae);
  t.exp_lines = uint16_t(cfg.cam_exp); t.exp_max = uint16_t(cfg.cam_expmax); t.again = uint8_t(cfg.cam_gain); t.ae_target = uint8_t(cfg.cam_target);
  return cam::init(c);
}

esp_err_t startMotors() {
  motor::Config c = {};
  c.stck[0] = PIN_STCK_R; c.stck[1] = PIN_STCK_L; c.dir[0] = PIN_DIR_R; c.dir[1] = PIN_DIR_L;
  c.hall[0] = PIN_HALL_R; c.hall[1] = PIN_HALL_L; c.stby = PIN_STBY; c.en_flt = PIN_EN_FLT;
  c.axis[0] = axisConfig(false); c.axis[1] = axisConfig(true); c.release_ms = uint32_t(cfg.mot_rel);
#if CONFIG_NF_FRAME_REVB
  c.wave_hz = uint32_t(cfg.lc_hz);
#endif
  return motor::init(c);
}

esp_err_t startDepth() {
  tof::Config c = {};
  c.bus = board::bus0(); c.lpn = PIN_TOF_LPN; c.intr = PIN_TOF_INT;
  c.khz = uint16_t(cfg.tof_khz); c.hz = uint8_t(cfg.tof_hz); c.sharpener = uint8_t(cfg.tof_sharp); c.orient = uint8_t(cfg.tof_orient);
  return tof::init(c);
}

void lightsOut() { nf::ir::enable(false); motor::stop(); }  // esp_restart()
}  // namespace

extern "C" void app_main() {
  esp_log_level_set("gpio", ESP_LOG_WARN);
  board::early();
  esp_log_level_set("i2c.master", ESP_LOG_NONE);           // a missing chip is reported once, by its own driver
  const esp_app_desc_t* d = esp_app_get_description();
  ESP_LOGI(TAG, "NEAR FAR %s, %s", d->version, CONFIG_IDF_TARGET);
  ESP_LOGI(TAG, "last reset: %s%s", board::resetCause(), board::emulated() ? ". This is an emulator: radio, ADC and I2C are not there" : "");
#if CONFIG_NF_FAKE_SENSORS
  ESP_LOGW(TAG, "FAKE SENSORS BUILD. The wearer is a simulation");
#endif
  report("settings", settingsInit());
#if CONFIG_NF_FAKE_SENSORS
  board::fakeRestore();
#endif
  esp_register_shutdown_handler(lightsOut);

  nf::link::Config lc = {};
  lc.name = "Near Far"; lc.on_line = onLine; lc.ble = cfg.ble_on && !board::emulated(); lc.uart = board::emulated();
  // BLE first: its controller wants the largest unbroken piece of internal memory
  report("link", nf::link::init(lc));
  board::printPins();

  SemaphoreHandle_t done = xSemaphoreCreateBinary();
  xTaskCreatePinnedToCore(gpioIsrOnCore1, "isr_init", 2560, done, 10, nullptr, 1);
  xSemaphoreTake(done, portMAX_DELAY);
  vSemaphoreDelete(done);

  const bool safe = board::crashStreak() >= 3;
  report("i2c", board::buses());
  report("light driver", nf::ir::init(PIN_IR_PWM));
  report("motor drivers", startMotors());
#if CONFIG_NF_FAKE_SENSORS
  report("pretend wearer", nf::fake::init() ? ESP_OK : ESP_FAIL);
#endif
  if (!safe) {
    board::cameraPower(true);
    report("cameras", startCameras());
    report("depth sensor", startDepth());
  }
  report("eye tracking", pipelineStart());
  xTaskCreatePinnedToCore(motorTask, "nf_motor", 3072, nullptr, 18, nullptr, 0);
  report("power control", powerStart());
  nf::link::serve();
  if (!safe) selftestAtBoot();

  ESP_LOGI(TAG, "up. %u kB internal and %u kB PSRAM free. `help` lists the commands",
           unsigned(heap_caps_get_free_size(MALLOC_CAP_INTERNAL) / 1024), unsigned(heap_caps_get_free_size(MALLOC_CAP_SPIRAM) / 1024));
}
