// Host substitutes only for Android properties, controller state and transport.
#include <cassert>
#include <cstdint>
#include <cstring>
#include <string>
#include <vector>
#include <iostream>

using std::string;
using Bytes = std::vector<uint8_t>;
static string model = "SM-G9750", build = "G9750ZHU8HXE1";
namespace android::base {
string GetProperty(const string& key, const string& fallback) {
  if (key == "ro.product.vendor.model") return model;
  if (key == "ro.vendor.build.version.incremental") return build;
  return fallback;
}
}
#define FALSE 0
#define LOG(x) if (false) std::cerr
#define StringPrintf(...) ""
#define NFC_NFCC_MAX_NUM_VS_INTERFACE 5
#define NCI_INTERFACE_MAX 3
#define NCI_INTERFACE_MODE_POLL_N_LISTEN 3
#define NCI_INTERFACE_ISO_DEP 2
#define NCI_INTERFACE_NFC_DEP 3
#define NCI_PROTOCOL_ISO_DEP 4
#define NCI_PROTOCOL_NFC_DEP 5
#define NCI_VERSION_1_0 0x10
using tNFC_STATUS = uint8_t;
using tNFC_DISCOVER_CBACK = void();
struct tNCI_DISCOVER_MAPS { uint8_t protocol, mode, intf_type; };
using tNFC_DISCOVER_MAPS = tNCI_DISCOVER_MAPS;
uint8_t NFC_PROTOCOL_MIFARE = 0x80;
struct {
  tNFC_DISCOVER_CBACK* p_discv_cback;
  uint8_t nci_interfaces, vs_interface[5], nci_version;
} nfc_cb{nullptr, 0xf, {0x80,0x82,0x83,0x84,0}, 0x10};

static Bytes wire;
struct NFC_HDR { uint16_t event, offset, layer_specific, len; };
struct Packet { NFC_HDR hdr; uint8_t bytes[64]; } packet;
#define NCI_GET_CMD_BUF(n) (&packet.hdr)
#define BT_EVT_TO_NFC_NCI 1
#define NCI_MSG_OFFSET_SIZE 0
#define NCI_MSG_HDR_SIZE 3
#define NCI_MSG_BLD_HDR0(p,m,g) (*(p)++ = 0x21)
#define NCI_MSG_BLD_HDR1(p,o) (*(p)++ = 0)
#define UINT8_TO_STREAM(p,v) (*(p)++ = (v))
#define NCI_STATUS_FAILED 1
#define NCI_STATUS_OK 0
void nfc_ncif_send_cmd(NFC_HDR* p) {
  assert(p->len <= sizeof(packet.bytes));
  wire.assign(packet.bytes, packet.bytes + p->len);
}
#include "discovery.inc"

int main() {
  auto* maps = const_cast<tNCI_DISCOVER_MAPS*>(nfc_interface_mapping);
  Bytes original{0x21,0,7,2, 4,3,2, 5,3,3};
  if (NFC_RW_ONLY) original = {0x21,0,4,1, 4,3,2};
  Bytes fixed = original;
  fixed[2] += 3;
  fixed[3]++;
  fixed.insert(fixed.end(), {0x80,1,0x80});
  auto check = [&](const Bytes& want) {
    assert(NFC_DiscoveryMap(NFC_NUM_INTERFACE_MAP, maps, nullptr) == 0);
    assert(wire == want);
  };
  check(PATCHED ? fixed : original);
  check(PATCHED ? fixed : original);
  model = "SM-G975F"; check(original); model = "SM-G9750";
  build = "other"; check(original); build = "G9750ZHU8HXE1";
  nfc_cb.nci_version = 0x20; check(original); nfc_cb.nci_version = 0x10;
  NFC_PROTOCOL_MIFARE = 0xff; check(original); NFC_PROTOCOL_MIFARE = 0x80;
  nfc_cb.vs_interface[0] = 0; check(original);
  nfc_cb.vs_interface[4] = 0x80; check(PATCHED ? fixed : original);
  tNCI_DISCOVER_MAPS custom[] = {{0x80,1,0x80},{4,3,2}};
  NFC_DiscoveryMap(2, custom, nullptr);
  assert(wire == Bytes({0x21,0,7,2,0x80,1,0x80,4,3,2}));
  nfc_cb.nci_interfaces = 0;
  check(PATCHED ? Bytes{0x21,0,4,1,0x80,1,0x80} : Bytes{0x21,0,1,0});
}
