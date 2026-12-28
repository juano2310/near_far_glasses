// BLE side of the link: one NimBLE peripheral service with three characteristics.
//
// Security. Nothing here is health data, but a stranger must not move somebody's lenses or watch their eyes. The
// glasses have no display and no keys, so passkey entry and numeric comparison are out: whatever number we showed
// could not be shown. What they do have is a button on the wearer's head. So:
//   * LE Secure Connections with bonding, "just works" association. ECDH, so a passive listener learns nothing.
//   * Bonds are only made while the pairing window is open: 60 s after a 3 s press of the button (or `ble pair` over
//     USB). Outside it, a new device may connect and encrypt but does not get a bond.
//   * There is one connection. Outside the window an unbonded device is sent away as soon as its attempt is over, after 35 s
//     at the latest, or it would keep the wearer's phone out.
//   * Command writes and all notifications need an encrypted link to a bonded peer. Everybody else gets
//     "insufficient authentication".
// What is left: an active man in the middle during those 60 s, standing next to the wearer. Accepted for this device.
#include "nf_ble.h"
#include <atomic>
#include <cstring>
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "host/ble_hs.h"
#include "host/ble_store.h"
#include "host/util/util.h"
#include "nimble/nimble_port.h"
#include "nimble/nimble_port_freertos.h"
#include "nf_rules.h"
#include "services/gap/ble_svc_gap.h"
#include "services/gatt/ble_svc_gatt.h"

extern "C" void ble_store_config_init(void);

namespace nf::link {
namespace {

const char* TAG = "ble";

// 4e460001-4e65-6172-2046-617200000000 : "NF", number, "Near Far"
#define NF_UUID(n) BLE_UUID128_INIT(0x00, 0x00, 0x00, 0x00, 0x72, 0x61, 0x46, 0x20, 0x72, 0x61, 0x65, 0x4e, n, 0x00, 0x46, 0x4e)
const ble_uuid128_t kSvc = NF_UUID(0x01), kCmd = NF_UUID(0x02), kTele = NF_UUID(0x03), kStream = NF_UUID(0x04);

struct State {
  const char* name = "Near Far";
  void (*on_bytes)(const uint8_t*, size_t) = nullptr;
  uint8_t addr_type = 0;
  std::atomic<uint16_t> conn{BLE_HS_CONN_HANDLE_NONE};
  std::atomic<bool> up{false}, trusted{false}, sub_tele{false}, sub_stream{false}, slow{false};
  std::atomic<uint16_t> mtu{23};
  std::atomic<int64_t> window_end{0}, since{0};
  uint16_t h_cmd = 0, h_tele = 0, h_stream = 0;
  int16_t itvl = 0;
};
State b;

int onAccess(uint16_t conn, uint16_t, ble_gatt_access_ctxt* c, void*) {
  if (c->op != BLE_GATT_ACCESS_OP_WRITE_CHR) return BLE_ATT_ERR_UNLIKELY;
  ble_gap_conn_desc d;
  if (ble_gap_conn_find(conn, &d) != 0 || !d.sec_state.encrypted || !d.sec_state.bonded) return BLE_ATT_ERR_INSUFFICIENT_AUTHEN;
  uint8_t buf[260];
  uint16_t n = 0;
  if (ble_hs_mbuf_to_flat(c->om, buf, sizeof buf, &n) != 0) return BLE_ATT_ERR_INVALID_ATTR_VALUE_LEN;
  if (b.on_bytes) b.on_bytes(buf, n);
  return 0;
}

const ble_gatt_chr_def kChars[] = {
    {.uuid = &kCmd.u, .access_cb = onAccess, .arg = nullptr, .descriptors = nullptr,
     .flags = BLE_GATT_CHR_F_WRITE | BLE_GATT_CHR_F_WRITE_NO_RSP | BLE_GATT_CHR_F_WRITE_ENC, .min_key_size = 16, .val_handle = &b.h_cmd, .cpfd = nullptr},
    {.uuid = &kTele.u, .access_cb = onAccess, .arg = nullptr, .descriptors = nullptr,
     .flags = BLE_GATT_CHR_F_NOTIFY, .min_key_size = 0, .val_handle = &b.h_tele, .cpfd = nullptr},
    {.uuid = &kStream.u, .access_cb = onAccess, .arg = nullptr, .descriptors = nullptr,
     .flags = BLE_GATT_CHR_F_NOTIFY, .min_key_size = 0, .val_handle = &b.h_stream, .cpfd = nullptr},
    {},
};
const ble_gatt_svc_def kSvcs[] = {
    {.type = BLE_GATT_SVC_TYPE_PRIMARY, .uuid = &kSvc.u, .includes = nullptr, .characteristics = kChars},
    {},
};

int onGap(ble_gap_event* e, void*);

bool windowOpen() { return b.window_end > esp_timer_get_time(); }
void sendAway(bool attempt_over) {
  const uint16_t c = b.conn;
  if (c == BLE_HS_CONN_HANDLE_NONE || !hangUp(b.trusted, windowOpen(), attempt_over, esp_timer_get_time() - b.since)) return;
  ESP_LOGI(TAG, "no bond: hanging up (hold the button 3 s to pair)");
  b.since = esp_timer_get_time();                              // once, not every 50 ms until the link is down
  ble_gap_terminate(c, BLE_ERR_AUTH_FAIL);
}

void applyWindow() { ble_hs_cfg.sm_bonding = b.window_end > esp_timer_get_time(); }

void advertise() {
  ble_hs_adv_fields f = {};
  f.flags = BLE_HS_ADV_F_DISC_GEN | BLE_HS_ADV_F_BREDR_UNSUP;
  f.name = reinterpret_cast<const uint8_t*>(b.name);
  f.name_len = uint8_t(strlen(b.name));
  f.name_is_complete = 1;
  if (ble_gap_adv_set_fields(&f) != 0) return;
  ble_hs_adv_fields r = {};
  r.uuids128 = &kSvc; r.num_uuids128 = 1; r.uuids128_is_complete = 1;
  ble_gap_adv_rsp_set_fields(&r);
  ble_gap_adv_params p = {};
  p.conn_mode = BLE_GAP_CONN_MODE_UND;
  p.disc_mode = BLE_GAP_DISC_MODE_GEN;
  const bool quick = !b.slow || b.window_end > esp_timer_get_time();
  p.itvl_min = BLE_GAP_ADV_ITVL_MS(quick ? 150 : 1000);
  p.itvl_max = BLE_GAP_ADV_ITVL_MS(quick ? 200 : 1200);
  const int rc = ble_gap_adv_start(b.addr_type, nullptr, BLE_HS_FOREVER, &p, onGap, nullptr);
  if (rc != 0 && rc != BLE_HS_EALREADY) ESP_LOGW(TAG, "advertising: %d", rc);
}

int onGap(ble_gap_event* e, void*) {
  ble_gap_conn_desc d;
  switch (e->type) {
    case BLE_GAP_EVENT_CONNECT:
      if (e->connect.status != 0) { advertise(); break; }
      b.since = esp_timer_get_time();
      b.conn = e->connect.conn_handle;
      b.trusted = false; b.sub_tele = false; b.sub_stream = false; b.mtu = 23;
      applyWindow();
      ble_gap_security_initiate(b.conn);
      {
        ble_gap_upd_params u = {};                       // 15..30 ms: telemetry at 60 Hz fits, two frames to a slot
        u.itvl_min = 12; u.itvl_max = 24; u.latency = 0; u.supervision_timeout = 400;
        ble_gap_update_params(b.conn, &u);
      }
      break;
    case BLE_GAP_EVENT_DISCONNECT:
      b.conn = BLE_HS_CONN_HANDLE_NONE; b.trusted = false; b.sub_tele = false; b.sub_stream = false;
      ESP_LOGI(TAG, "disconnected, reason %d", e->disconnect.reason);
      advertise();
      break;
    case BLE_GAP_EVENT_ENC_CHANGE:
      if (ble_gap_conn_find(e->enc_change.conn_handle, &d) == 0) {
        b.trusted = e->enc_change.status == 0 && d.sec_state.encrypted && d.sec_state.bonded;
        if (b.trusted) ESP_LOGI(TAG, "bonded peer"); else sendAway(true);
      }
      break;
    case BLE_GAP_EVENT_REPEAT_PAIRING:                   // the phone forgot us. Only a wearer with the button may fix that
      if (b.window_end <= esp_timer_get_time()) return BLE_GAP_REPEAT_PAIRING_IGNORE;
      if (ble_gap_conn_find(e->repeat_pairing.conn_handle, &d) == 0) ble_store_util_delete_peer(&d.peer_id_addr);
      return BLE_GAP_REPEAT_PAIRING_RETRY;
    case BLE_GAP_EVENT_SUBSCRIBE:
      if (e->subscribe.attr_handle == b.h_tele) b.sub_tele = e->subscribe.cur_notify;
      if (e->subscribe.attr_handle == b.h_stream) b.sub_stream = e->subscribe.cur_notify;
      break;
    case BLE_GAP_EVENT_MTU: b.mtu = e->mtu.value; break;
    case BLE_GAP_EVENT_CONN_UPDATE:
      if (ble_gap_conn_find(e->conn_update.conn_handle, &d) == 0) b.itvl = int16_t(d.conn_itvl * 125);
      break;
    case BLE_GAP_EVENT_ADV_COMPLETE: advertise(); break;
    default: break;
  }
  return 0;
}

void onSync() {
  ble_hs_util_ensure_addr(0);
  if (ble_hs_id_infer_auto(0, &b.addr_type) != 0) { ESP_LOGE(TAG, "no address"); return; }
  b.up = true;
  advertise();
}
void onReset(int reason) { b.up = false; ESP_LOGW(TAG, "host reset, reason %d", reason); }

void hostTask(void*) { nimble_port_run(); nimble_port_freertos_deinit(); }

}  // namespace

esp_err_t bleInit(const char* name, void (*on_bytes)(const uint8_t*, size_t)) {
  b.name = name; b.on_bytes = on_bytes;
  const esp_err_t e = nimble_port_init();
  if (e != ESP_OK) return e;
  ble_hs_cfg.reset_cb = onReset;
  ble_hs_cfg.sync_cb = onSync;
  ble_hs_cfg.store_status_cb = ble_store_util_status_rr;       // full? the oldest bond goes
  ble_hs_cfg.sm_io_cap = BLE_SM_IO_CAP_NO_IO;
  ble_hs_cfg.sm_sc = 1;
  ble_hs_cfg.sm_mitm = 0;
  ble_hs_cfg.sm_bonding = 0;                                   // the window sets it
  ble_hs_cfg.sm_our_key_dist = BLE_SM_PAIR_KEY_DIST_ENC | BLE_SM_PAIR_KEY_DIST_ID;
  ble_hs_cfg.sm_their_key_dist = BLE_SM_PAIR_KEY_DIST_ENC | BLE_SM_PAIR_KEY_DIST_ID;
  ble_svc_gap_init();
  ble_svc_gatt_init();
  if (ble_gatts_count_cfg(kSvcs) != 0 || ble_gatts_add_svcs(kSvcs) != 0) return ESP_FAIL;
  ble_svc_gap_device_name_set(name);
  ble_att_set_preferred_mtu(247);
  ble_store_config_init();
  nimble_port_freertos_init(hostTask);
  return ESP_OK;
}

void bleStop() {
  if (!b.up) return;
  b.up = false; b.trusted = false;
  if (nimble_port_stop() == 0) nimble_port_deinit();       // switches the controller off as well
}

void bleTend() { if (b.up) sendAway(false); }

bool bleReady() { return b.trusted && (b.sub_tele || b.sub_stream); }

bool bleSend(const uint8_t* p, size_t n, bool stream) {
  const uint16_t h = stream ? b.h_stream : b.h_tele;
  while (n) {
    const uint16_t c = b.conn;
    if (c == BLE_HS_CONN_HANDLE_NONE || !b.trusted || !(stream ? b.sub_stream : b.sub_tele)) return false;
    const size_t k = n < size_t(b.mtu - 3) ? n : size_t(b.mtu - 3);
    int rc = BLE_HS_ENOMEM;
    for (int i = 0; i < 40 && rc == BLE_HS_ENOMEM; ++i) {          // the pool refills once per connection event
      if (os_mbuf* m = ble_hs_mbuf_from_flat(p, uint16_t(k))) rc = ble_gatts_notify_custom(c, h, m);
      if (rc == BLE_HS_ENOMEM) vTaskDelay(pdMS_TO_TICKS(5));
    }
    if (rc != 0) return false;
    p += k; n -= k;
  }
  return true;
}

BleStatus ble() {
  BleStatus r = {};
  r.up = b.up; r.connected = b.conn != BLE_HS_CONN_HANDLE_NONE; r.bonded = b.trusted; r.mtu = b.mtu; r.itvl_us10 = b.itvl;
  r.pairing_open = b.window_end > esp_timer_get_time();
  if (b.up) {
    ble_addr_t a[CONFIG_BT_NIMBLE_MAX_BONDS];
    int n = 0;
    if (ble_store_util_bonded_peers(a, &n, CONFIG_BT_NIMBLE_MAX_BONDS) == 0) r.bonds = uint8_t(n);
  }
  return r;
}

void blePairing(int seconds) {
  b.window_end = seconds > 0 ? esp_timer_get_time() + int64_t(seconds) * 1000000 : 0;
  applyWindow();
  if (!b.up) return;
  if (b.conn != BLE_HS_CONN_HANDLE_NONE && !b.trusted) ble_gap_terminate(b.conn, BLE_ERR_REM_USER_CONN_TERM);   // it may come back and bond
  else if (b.conn == BLE_HS_CONN_HANDLE_NONE) { ble_gap_adv_stop(); advertise(); }
}

void bleForget() {
  if (!b.up) return;
  ble_store_clear();
  if (b.conn != BLE_HS_CONN_HANDLE_NONE) ble_gap_terminate(b.conn, BLE_ERR_REM_USER_CONN_TERM);
}

void bleSlow(bool on) {
  if (b.slow.exchange(on) == on || !b.up || b.conn != BLE_HS_CONN_HANDLE_NONE) return;
  ble_gap_adv_stop();
  advertise();
}

}  // namespace nf::link
