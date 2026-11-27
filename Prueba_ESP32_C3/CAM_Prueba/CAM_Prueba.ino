#include <WiFi.h>
#include <esp_now.h>
#include <esp_wifi.h>

// Pegar la MAC Wi-Fi que imprime la C3, no la MAC del cargador USB.
constexpr uint8_t MAC_C3[] = {0, 0, 0, 0, 0, 0};
constexpr uint8_t CANAL_WIFI = 6;
constexpr char PEDIDO[] = "SCARA:VASO:1";
bool enlaceListo = false;

bool iniciarEnlaceSCARA() {
  if (MAC_C3[0] + MAC_C3[1] + MAC_C3[2] + MAC_C3[3] + MAC_C3[4] + MAC_C3[5] == 0) return false;
  WiFi.mode(WIFI_STA);
  if (esp_wifi_set_channel(CANAL_WIFI, WIFI_SECOND_CHAN_NONE) != ESP_OK ||
      esp_now_init() != ESP_OK) return false;
  esp_now_peer_info_t destino{};
  memcpy(destino.peer_addr, MAC_C3, sizeof(MAC_C3));
  destino.channel = CANAL_WIFI;
  destino.ifidx = WIFI_IF_STA;
  return esp_now_add_peer(&destino) == ESP_OK;
}

// Desde el detector, llamar una vez al confirmar un vaso nuevo.
bool avisarVaso() {
  return enlaceListo && esp_now_send(MAC_C3, reinterpret_cast<const uint8_t *>(PEDIDO),
                                    sizeof(PEDIDO) - 1) == ESP_OK;
}

void setup() {
  Serial.begin(115200);
  enlaceListo = iniciarEnlaceSCARA();
  Serial.println(enlaceListo ? "V: simular deteccion de vaso" : "Configura MAC_C3 y revisa Wi-Fi");
}

void loop() {
  if (Serial.available() && toupper(Serial.read()) == 'V') {
    Serial.println(avisarVaso() ? "Envio solicitado" : "No se pudo enviar");
  }
  delay(1);
}
