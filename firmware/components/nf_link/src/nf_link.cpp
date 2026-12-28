#include "nf_link.h"
#include <atomic>
#include <cstdio>
#include <cstring>
#include <initializer_list>
#include "driver/uart.h"
#include "driver/usb_serial_jtag.h"
#include "esp_attr.h"
#include "esp_check.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/idf_additions.h"
#include "freertos/message_buffer.h"
#include "freertos/queue.h"
#include "freertos/semphr.h"
#include "freertos/task.h"
#include "nf_ble.h"
#include "nf_rules.h"

namespace nf::link {
namespace {

const char* TAG = "link";

constexpr size_t kLine = 200;                    // longest command line
constexpr int kPorts = 3;
constexpr int idx(Port p) { return p == kUsb ? 0 : p == kBle ? 1 : 2; }

struct Line { char text[kLine]; Port from; };

struct PortState {
  MessageBufferHandle_t q = nullptr;             // first byte: stream or not. Then the bytes for the wire
  SemaphoreHandle_t lock = nullptr;
  std::atomic<uint32_t> dropped{0};
  std::atomic<bool> text{false}, pending{false};
  char line[kLine]; size_t len = 0; bool too_long = false;
};

struct Link {
  Config c;
  PortState p[kPorts];
  QueueHandle_t lines = nullptr;
  SemaphoreHandle_t enc = nullptr;
  std::atomic<uint16_t> seq{0};
  uint8_t* scratch = nullptr;                    // one frame being encoded, under enc
  bool up = false;
  TaskHandle_t cmd = nullptr;
};
Link k;

// ---------------------------------------------------------------- out

bool present(Port p) {
  switch (p) {
    case kUsb: return usb_serial_jtag_is_connected();
    case kBle: return bleReady();
    default: return true;
  }
}

void queueBytes(Port p, const uint8_t* d, size_t n, bool stream, uint32_t wait_ms = 0) {
  PortState& s = k.p[idx(p)];
  if (!s.q) return;
  xSemaphoreTake(s.lock, portMAX_DELAY);
  if (stream && !pictureFits(xMessageBufferSpacesAvailable(s.q), n + 1 + sizeof(size_t))) {
    s.dropped.fetch_add(1);                      // a picture may be missing a piece, a reply may not
    xSemaphoreGive(s.lock);
    return;
  }
  // The scratch has a spare byte in front for the tag, so there is one copy, not two
  uint8_t* m = const_cast<uint8_t*>(d) - 1;
  const uint8_t keep = *m;
  *m = stream;
  s.pending = true;
  if (xMessageBufferSend(s.q, m, n + 1, pdMS_TO_TICKS(wait_ms)) == 0) s.dropped.fetch_add(1);
  *m = keep;
  xSemaphoreGive(s.lock);
}

void queueText(Port p, const char* text, uint32_t wait_ms = 0) {
  // Terminals want CR LF. Long texts go out in pieces so that a small queue is enough
  uint8_t b[260];
  size_t n = 1;
  for (;; ++text) {
    if (n > 250 || !*text) { if (n > 1) queueBytes(p, b + 1, n - 1, false, wait_ms); n = 1; }
    if (!*text) break;
    if (*text == '\n') b[n++] = '\r';
    b[n++] = uint8_t(*text);
  }
}

void outTask(void* arg) {
  const Port p = Port(intptr_t(arg));
  PortState& s = k.p[idx(p)];
  const size_t cap = proto::kMaxFrame + 1;
  uint8_t* b = static_cast<uint8_t*>(heap_caps_malloc(cap, MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT));
  if (!b) { vTaskDelete(nullptr); return; }
  for (;;) {
    if (xMessageBufferIsEmpty(s.q)) s.pending = false;
    const size_t n = xMessageBufferReceive(s.q, b, cap, portMAX_DELAY);
    if (n < 2) continue;
    if (p == kUsb) {
      // Without a reader the FIFO never drains. Give up on the frame after 50 ms instead of holding the queue
      size_t at = 1;
      while (at < n) {
        const int w = usb_serial_jtag_write_bytes(b + at, n - at, pdMS_TO_TICKS(50));
        if (w <= 0) { s.dropped.fetch_add(1); break; }
        at += size_t(w);
      }
    } else if (p == kBle) {
      if (!bleSend(b + 1, n - 1, b[0])) s.dropped.fetch_add(1);
    } else {
      uart_write_bytes(UART_NUM_0, b + 1, n - 1);
    }
  }
}

// Frames after text start with a zero byte: it ends whatever a decoder took the text for, or the first frame is lost.
void toText(Port p, bool on) {
  PortState& s = k.p[idx(p)];
  if (s.text.exchange(on) && !on) { uint8_t z[2] = {0, 0}; queueBytes(p, z + 1, 1, false); }
}

// ---------------------------------------------------------------- in

void onByte(Port p, char ch) {
  PortState& s = k.p[idx(p)];
  if (ch == '\n' || ch == '\r') {
    // A terminal ends lines with CR, a program with LF. So whoever sends CR is a person, and gets text back
    if (p != kBle && (s.len || s.too_long)) toText(p, ch == '\r');
    if (s.too_long) reply(p, false, "line too long");
    else if (s.len) {
      Line l;
      memcpy(l.text, s.line, s.len); l.text[s.len] = 0; l.from = p;
      if (xQueueSend(k.lines, &l, 0) != pdTRUE) reply(p, false, "busy");
    }
    s.len = 0; s.too_long = false;
    return;
  }
  if (ch == '\b' || ch == 127) { if (s.len) --s.len; return; }
  if (uint8_t(ch) < 32) return;
  if (s.len < kLine - 1) s.line[s.len++] = ch; else s.too_long = true;
}

void inTask(void* arg) {
  const Port p = Port(intptr_t(arg));
  char b[64];
  for (;;) {
    int n = 0;
    if (p == kUsb) n = usb_serial_jtag_read_bytes(b, sizeof b, portMAX_DELAY);
    else {
      n = uart_read_bytes(UART_NUM_0, b, 1, portMAX_DELAY);
      if (n > 0) { const int m = uart_read_bytes(UART_NUM_0, b + 1, sizeof b - 1, 0); if (m > 0) n += m; }
    }
    if (n <= 0) { vTaskDelay(pdMS_TO_TICKS(20)); continue; }
    for (int i = 0; i < n; ++i) {
      if (k.p[idx(p)].text) {                              // echo for the person
        if (b[i] == '\r') queueText(p, "\n");
        else if (uint8_t(b[i]) >= 32) queueText(p, (const char[]){b[i], 0});
        else if (b[i] == '\b' || b[i] == 127) queueText(p, "\b \b");
      }
      onByte(p, b[i]);
    }
  }
}

void onBleBytes(const uint8_t* d, size_t n) {
  for (size_t i = 0; i < n; ++i) onByte(kBle, char(d[i]));
  if (n && d[n - 1] != '\n' && d[n - 1] != '\r') onByte(kBle, '\n');       // one write is one line, terminator or not
}

void lineTask(void*) {
  Line l;
  ulTaskNotifyTake(pdTRUE, portMAX_DELAY);
  for (;;) if (xQueueReceive(k.lines, &l, portMAX_DELAY) == pdTRUE && k.c.on_line) k.c.on_line(l.text, l.from);
}

// ---------------------------------------------------------------- log

// ESP_LOGx from every task ends here. Lines keep their colour-free text and travel as log frames, or as plain text.
int logHook(const char* fmt, va_list ap) {
  char b[220];
  const int n = vsnprintf(b, sizeof b, fmt, ap);
  if (n <= 0) return n;
  size_t len = strnlen(b, sizeof b);
  while (len && (b[len - 1] == '\n' || b[len - 1] == '\r')) b[--len] = 0;
  if (!len) return n;
  const uint8_t level = b[0] == 'E' ? 0 : b[0] == 'W' ? 1 : b[0] == 'I' ? 2 : 3;
  log(level, b);
  return n;
}

bool startPort(Port p, size_t queue, int prio) {
  PortState& s = k.p[idx(p)];
  s.lock = xSemaphoreCreateMutex();
  s.q = xMessageBufferCreateWithCaps(queue, MALLOC_CAP_SPIRAM);
  if (!s.q) s.q = xMessageBufferCreate(queue / 2);
  if (!s.lock || !s.q) return false;
  const char* n[] = {"nf_usb_tx", "nf_ble_tx", "nf_uart_tx"};
  return xTaskCreatePinnedToCore(outTask, n[idx(p)], 3072, reinterpret_cast<void*>(intptr_t(p)), prio, nullptr, 0) == pdPASS;
}

}  // namespace

esp_err_t init(const Config& c) {
  if (k.up) return ESP_ERR_INVALID_STATE;
  k.c = c;
  k.lines = xQueueCreate(6, sizeof(Line));
  k.enc = xSemaphoreCreateMutex();
  k.scratch = static_cast<uint8_t*>(heap_caps_malloc(proto::kMaxFrame + 8, MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT));
  if (!k.lines || !k.enc || !k.scratch) return ESP_ERR_NO_MEM;

  usb_serial_jtag_driver_config_t u = {.tx_buffer_size = 4096, .rx_buffer_size = 512};
  ESP_RETURN_ON_ERROR(usb_serial_jtag_driver_install(&u), TAG, "usb");
  if (!startPort(kUsb, 16384, 8)) return ESP_ERR_NO_MEM;
  { uint8_t z[2] = {0, 0}; queueBytes(kUsb, z + 1, 1, false); }          // the boot ROM has been talking on this port
  if (c.uart) {
    // QEMU has a UART and no USB, so the very image that goes into the glasses can be run and typed at on a PC. In the
    // glasses UART0 has no pads and this costs nothing.
    ESP_RETURN_ON_ERROR(uart_driver_install(UART_NUM_0, 512, 2048, 0, nullptr, 0), TAG, "uart");
    k.p[idx(kUart)].text = true;
    if (!startPort(kUart, 12288, 5)) return ESP_ERR_NO_MEM;
  }
  if (c.ble) {
    if (!startPort(kBle, 12288, 7)) return ESP_ERR_NO_MEM;
    const esp_err_t e = bleInit(c.name, onBleBytes);
    if (e != ESP_OK) ESP_LOGE(TAG, "BLE did not start: %s", esp_err_to_name(e));
  }
  xTaskCreatePinnedToCore(inTask, "nf_usb_rx", 2560, reinterpret_cast<void*>(intptr_t(kUsb)), 9, nullptr, 0);
  if (c.uart) xTaskCreatePinnedToCore(inTask, "nf_uart_rx", 2560, reinterpret_cast<void*>(intptr_t(kUart)), 4, nullptr, 0);
  if (xTaskCreatePinnedToCore(lineTask, "nf_cmd", 6144, nullptr, 6, &k.cmd, 0) != pdPASS) return ESP_ERR_NO_MEM;
  k.up = true;
  esp_log_set_vprintf(logHook);
  return ESP_OK;
}

void serve() { if (k.cmd) xTaskNotifyGive(k.cmd); }

void send(proto::MsgType type, void* msg, size_t n, const void* tail, size_t tail_n, uint8_t ports) {
  if (!k.up) return;
  uint8_t to = 0;
  for (Port p : {kUsb, kBle, kUart}) if ((ports & p) && !k.p[idx(p)].text && k.p[idx(p)].q && present(p)) to |= p;
  if (!to) return;
  proto::Header* h = static_cast<proto::Header*>(msg);
  h->version = proto::kVersion; h->type = type; h->seq = k.seq.fetch_add(1);
  h->t_ms = uint32_t(esp_timer_get_time() / 1000);
  xSemaphoreTake(k.enc, portMAX_DELAY);
  const size_t len = proto::encode(msg, n, tail, tail_n, k.scratch + 4, proto::kMaxFrame);
  const bool stream = type == proto::kMsgEyeImage || type == proto::kMsgDepth;
  if (len) for (Port p : {kUsb, kBle, kUart}) if (to & p) queueBytes(p, k.scratch + 4, len, stream);
  xSemaphoreGive(k.enc);
}

void reply(Port to, bool ok, const char* text) {
  if (!k.up) return;
  if (k.p[idx(to)].text) {
    // The person at the terminal waits for this, so it may wait for the queue
    if (!ok && !strchr(text, '\n')) queueText(to, "error: ", 200);
    queueText(to, text, 200);
    queueText(to, "\n", 200);
    return;
  }
  proto::Reply r = {};
  r.ok = ok;
  const size_t room = proto::kMaxPayload - sizeof r, len = strlen(text);
  size_t at = 0, m;
  do {                                          // a completely full frame means "more follows", so the last one never is
    m = len - at < room ? len - at : room;
    send(proto::kMsgReply, &r, sizeof r, text + at, m, to);
    at += m;
  } while (m == room);
}

void log(uint8_t level, const char* text) {
  if (!k.up) return;
  for (Port p : {kUsb, kUart}) if (k.p[idx(p)].text && present(p)) { queueText(p, text); queueText(p, "\n"); }
  if (level > 2) return;                        // debug stays at the terminal
  proto::Log l = {};
  l.level = level;
  const size_t n = strlen(text);
  send(proto::kMsgLog, &l, sizeof l, text, n < 240 ? n : 240, kUsb | kBle);
}

bool listening(uint8_t ports) {
  for (Port p : {kUsb, kBle, kUart}) if ((ports & p) && k.p[idx(p)].q && !k.p[idx(p)].text && present(p)) return true;
  return false;
}
bool attached() { return k.up && (usb_serial_jtag_is_connected() || bleReady()); }
uint32_t dropped(Port p) { return k.p[idx(p)].dropped; }
void setText(Port p, bool on) { toText(p, on); }
bool isText(Port p) { return k.p[idx(p)].text; }

void tend() { if (k.c.ble) bleTend(); }
void shutdown() { if (k.c.ble) bleStop(); }

void flush(uint32_t ms) {
  for (uint32_t t = 0; t < ms; t += 10) {
    bool busy = false;
    for (PortState& s : k.p) if (s.q && s.pending) busy = true;
    if (!busy) break;
    vTaskDelay(pdMS_TO_TICKS(10));
  }
  if (k.c.uart) uart_wait_tx_done(UART_NUM_0, pdMS_TO_TICKS(ms));
  usb_serial_jtag_wait_tx_done(pdMS_TO_TICKS(50));
}

}  // namespace nf::link
