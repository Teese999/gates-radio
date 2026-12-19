#include "Scope.h"
#include "ScopeBuffer.h"
#include "BoardPins.h"
#include <WebServer.h>
#include <ArduinoJson.h>
#include <atomic>
#include <new>
#include <esp_adc/adc_continuous.h>
#include <esp_adc/adc_cali_scheme.h>

namespace Scope {
namespace {
static_assert(BoardPins::FeedbackA == 32 && BoardPins::FeedbackB == 33, "Проверьте каналы ADC1");
constexpr uint8_t U = ADC_CHANNEL_4, I = ADC_CHANNEL_5;
enum State { Idle, Starting, Recording, Armed, Ready, Failed };
// HTTP обслуживает один поток. Пока работает задача АЦП, HTTP читает только атомики.
std::atomic<State> state{Idle};
std::atomic<bool> stopRequested{false};
std::atomic<uint32_t> progress{0}, latest{0};
volatile bool overflow = false;
Buffer* capture = nullptr;
Mode mode;
uint32_t serial;
const char* error;

bool IRAM_ATTR onOverflow(adc_continuous_handle_t, const adc_continuous_evt_data_t*, void*) {
  overflow = true;
  return false;
}

struct Adc {
  adc_continuous_handle_t handle = nullptr;
  adc_cali_handle_t cal = nullptr;
  bool running = false;
  ~Adc() {
    if (running) adc_continuous_stop(handle);
    if (handle) adc_continuous_deinit(handle);
    if (cal) adc_cali_delete_scheme_line_fitting(cal);
  }

  bool begin() {
    adc_continuous_handle_cfg_t dma{};
    dma.max_store_buf_size = 4096;
    dma.conv_frame_size = 256;
    if (adc_continuous_new_handle(&dma,&handle) != ESP_OK) return false;
    adc_digi_pattern_config_t pins[2]{};
    for (int j=0; j<2; ++j) {
      pins[j].unit = ADC_UNIT_1;
      pins[j].channel = j ? I : U;
      pins[j].atten = ADC_ATTEN_DB_12;
      pins[j].bit_width = ADC_BITWIDTH_12;
    }
    adc_continuous_config_t conf{};
    conf.pattern_num = 2;
    conf.adc_pattern = pins;
    conf.sample_freq_hz = Buffer::Rate*2;
    conf.conv_mode = ADC_CONV_SINGLE_UNIT_1;
    // На классической ESP32 нулевое значение format соответствует TYPE1.
    adc_continuous_evt_cbs_t cb{};
    cb.on_pool_ovf = onOverflow;
    adc_cali_line_fitting_config_t fit{};
    fit.unit_id = ADC_UNIT_1;
    fit.atten = ADC_ATTEN_DB_12;
    fit.bitwidth = ADC_BITWIDTH_12;
    fit.default_vref = 1100;
    running = adc_continuous_config(handle,&conf) == ESP_OK &&
              adc_continuous_register_event_callbacks(handle,&cb,nullptr) == ESP_OK &&
              adc_cali_create_scheme_line_fitting(&fit,&cal) == ESP_OK &&
              adc_continuous_start(handle) == ESP_OK;
    return running;
  }
};

const char* record() {
  Adc adc;
  if (!adc.begin()) return "Не удалось запустить ADC1. Проверьте свободную память и доступность I2S0.";
  state = Recording;
  const uint32_t start = millis();
  while (!stopRequested && !overflow) {
    adc_digi_output_data_t raw[128];
    uint32_t n = 0;
    if (adc_continuous_read(adc.handle,reinterpret_cast<uint8_t*>(raw),sizeof(raw),&n,200) != ESP_OK ||
        !n || n % (2*sizeof(raw[0])) || millis()-start > 125000)
      return "Прерван поток АЦП. Повторите запись.";
    for (unsigned j=0; j<n/sizeof(raw[0]); j+=2) {
      // На ESP32 порядок соседних слов в DMA может быть обратным.
      auto a = raw[j].type1, b = raw[j+1].type1;
      if (a.channel == I) std::swap(a,b);
      if (a.channel != U || b.channel != I) return "Нарушена последовательность каналов ADC1.";
      int u, i;
      if (adc_cali_raw_to_voltage(adc.cal,a.data,&u) != ESP_OK ||
          adc_cali_raw_to_voltage(adc.cal,b.data,&i) != ESP_OK) return "Ошибка калибровки ADC1.";
      if (capture->push({uint16_t(u),uint16_t(i)},mode)) return nullptr;
    }
    const auto p = capture->samples[(capture->total-1)%Buffer::Capacity];
    latest = (uint32_t(p.u)<<16) | p.i;
    progress = capture->total;
    if (capture->low >= Buffer::Rate/10) state = Armed;
  }
  return nullptr;
}

void worker(void*) {
  error = record();
  if (overflow) error = "Переполнение DMA. Запись с пропусками отброшена.";
  if (!error && !capture->total) error = "Запись остановлена до первого отсчёта.";
  progress = capture->total;
  state = error ? Failed : Ready;
  vTaskDelete(nullptr);
}

bool busy(State s) { return s==Starting || s==Recording || s==Armed; }

void status(WebServer& web) {
  JsonDocument doc;
  const State s = state.load();
  const char* names[] = {"idle","starting","recording","armed","ready","failed"};
  doc["state"] = names[s];
  doc["id"] = serial;
  doc["mode"] = int(mode);
  doc["rate"] = Buffer::Rate;
  const uint32_t count = progress.load();
  doc["total"] = count;
  if (busy(s) && count) {
    const uint32_t sample = latest.load();
    doc["uMv"] = sample >> 16;
    doc["iMv"] = sample & 0xffff;
  }
  if (s==Failed) doc["error"] = error;
  if (s==Ready) {
    doc["size"] = capture->size();
    doc["bin"] = Buffer::Bin;
    doc["trigger"] = capture->trigger;
    doc["event"] = int(capture->event);
    doc["clipped"] = capture->clipped;
  }
  String body;
  serializeJson(doc,body);
  web.sendHeader("Cache-Control","no-store");
  web.send(200,"application/json",body);
}

void start(WebServer& web) {
  if (busy(state.load())) return web.send(409,"application/json",R"({"error":"Запись уже идёт"})");
  const String value = web.arg("mode");
  if (value.length()!=1 || value[0]<'0' || value[0]>'3')
    return web.send(400,"application/json",R"({"error":"Выберите режим запуска"})");
  if (!capture) capture = new(std::nothrow) Buffer;
  if (!capture) return web.send(503,"application/json",R"({"error":"Мало памяти для записи"})");
  // Не создаём временный буфер размером 18 КБ на стеке loop().
  new(capture) Buffer;
  mode = Mode(value[0]-'0');
  ++serial;
  progress = 0;
  overflow = false;
  stopRequested = false;
  state = Starting;
  if (xTaskCreatePinnedToCore(worker,"scope",4096,nullptr,3,nullptr,1)!=pdPASS) {
    error = "Мало памяти для задачи ADC1.";
    state = Failed;
  }
  status(web);
}

void data(WebServer& web) {
  if (state!=Ready || web.arg("id") != String(serial))
    return web.send(409,"application/json",R"({"error":"Запись сменилась. Обновите вкладку."})");
  auto& b = *capture;
  const auto n = b.size(), head = b.first();
  web.sendHeader("Cache-Control","no-store");
  web.setContentLength(n*sizeof(Pair) + b.bins()*sizeof(Range));
  web.send(200,"application/octet-stream","");
  // Сначала развёрнутое кольцо в порядке времени, затем минимумы и максимумы по 100 мс.
  web.sendContent(reinterpret_cast<const char*>(b.samples+head),(n-head)*sizeof(Pair));
  if (head) web.sendContent(reinterpret_cast<const char*>(b.samples),head*sizeof(Pair));
  web.sendContent(reinterpret_cast<const char*>(b.overview),b.bins()*sizeof(Range));
}
}

void routes(WebServer& web) {
  web.on("/api/scope/start",HTTP_POST,[&web]{start(web);});
  web.on("/api/scope/stop",HTTP_POST,[&web]{stopRequested=true; status(web);});
  web.on("/api/scope/status",HTTP_GET,[&web]{status(web);});
  web.on("/api/scope/data",HTTP_GET,[&web]{data(web);});
}
}
