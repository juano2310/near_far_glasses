// Near Far: one protocol on two wires, USB Serial/JTAG and BLE, plus UART0 when the image runs in QEMU.
// Device to host: nf_proto frames. Host to device: one text command per line. docs/protocol.md has the grammar.
#pragma once
#include <cstddef>
#include <cstdint>
#include "esp_err.h"
#include "nf_proto.h"

namespace nf::link {

enum Port : uint8_t { kUsb = 1, kBle = 2, kUart = 4, kAll = 7 };

struct Config {
  const char* name;                                   // BLE name
  void (*on_line)(char* line, Port from);             // runs in the command task, may take its time
  bool ble = true;
  bool uart = false;                                  // the emulator's console
};

esp_err_t init(const Config& c);
void serve();                                          // start answering. Lines that come earlier wait

// Fills in version, type, sequence and time, then queues the frame. Never blocks: a port that cannot keep up loses
// frames, and dropped() says how many.
void send(proto::MsgType type, void* msg, size_t n, const void* tail = nullptr, size_t tail_n = 0, uint8_t ports = kAll);
void reply(Port to, bool ok, const char* text);       // one command, one reply. Text may hold several lines
void log(uint8_t level, const char* text);

bool listening(uint8_t ports = kAll);                 // is anybody there to read a frame
bool attached();                                      // a USB host or a bonded phone is there, talking or not
uint32_t dropped(Port p);
void setText(Port p, bool on);                        // plain text for a person at a terminal, instead of frames
bool isText(Port p);

struct BleStatus { bool up, connected, bonded, pairing_open; uint16_t mtu; uint8_t bonds; int16_t itvl_us10; };
BleStatus ble();
void blePairing(int seconds);                         // opens the pairing window. 0 closes it
void bleForget();                                     // drops every bond
void bleSlow(bool on);                                // long advertising interval while idle

void tend();                                          // now and then: hangs up on strangers
void shutdown();                                      // radio off, before deep sleep
void flush(uint32_t ms);                              // before sleep or restart

}  // namespace nf::link
