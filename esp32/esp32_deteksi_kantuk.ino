/*
 * esp32_deteksi_kantuk.ino
 * Proyek UAS Pengolahan Citra Digital - Deteksi Kantuk Pengemudi
 *
 * Menerima status dari Python via Serial (115200 baud), diakhiri newline:
 *   "SAFE"   -> LCD: "STATUS: AMAN", backlight menyala stabil
 *   "DROWSY" -> LCD: "!! MENGANTUK !!", backlight berkedip (non-blocking, millis())
 *   "NONE"   -> LCD: "Wajah tidak ada", backlight menyala stabil
 *
 * Hardware : ESP32 Dev Module + LCD 16x2 I2C (0x27), SDA=GPIO21, SCL=GPIO22
 * Library  : "LiquidCrystal I2C" (Frank de Brabander) via Library Manager
 *            (LCD biasanya butuh catu 5V dari pin VIN/5V ESP32)
 * Tanpa LED dan tanpa buzzer.
 */

#include <Wire.h>
#include <LiquidCrystal_I2C.h>

const uint8_t LCD_ADDRESS = 0x27;
const uint8_t LCD_COLUMNS = 16;
const uint8_t LCD_ROWS = 2;
const uint8_t PIN_SDA = 21;
const uint8_t PIN_SCL = 22;

const unsigned long BLINK_INTERVAL_MS = 300;    // periode kedip backlight saat DROWSY
const unsigned long SERIAL_TIMEOUT_MS = 5000;   // tanpa data sekian ms -> anggap Python berhenti

LiquidCrystal_I2C lcd(LCD_ADDRESS, LCD_COLUMNS, LCD_ROWS);

enum DriverState { STATE_NONE, STATE_SAFE, STATE_DROWSY };
DriverState currentState = STATE_NONE;
DriverState displayedState = (DriverState)-1;   // paksa update LCD pertama kali

String serialBuffer = "";
unsigned long lastBlinkTime = 0;
unsigned long lastSerialTime = 0;
bool backlightOn = true;

void showScreen(const char* line1, const char* line2) {
  lcd.clear();
  lcd.setCursor(0, 0);
  lcd.print(line1);
  lcd.setCursor(0, 1);
  lcd.print(line2);
}

void setBacklight(bool turnOn) {
  backlightOn = turnOn;
  if (turnOn) lcd.backlight(); else lcd.noBacklight();
}

// Menulis ke LCD hanya saat status berubah (hindari flicker & beban I2C)
void updateDisplayIfNeeded() {
  if (currentState == displayedState) return;
  displayedState = currentState;

  switch (currentState) {
    case STATE_SAFE:
      showScreen("STATUS: AMAN", "Pengemudi Siaga");
      setBacklight(true);
      break;
    case STATE_DROWSY:
      showScreen("!! MENGANTUK !!", "BANGUN / ISTIRAHAT");
      lastBlinkTime = millis();
      break;
    default:
      showScreen("Wajah tidak ada", "Menunggu...");
      setBacklight(true);
      break;
  }
}

// Kedipan backlight tanpa delay(): serial tetap terbaca saat berkedip
void handleBacklightBlink() {
  if (currentState != STATE_DROWSY) return;
  unsigned long now = millis();
  if (now - lastBlinkTime >= BLINK_INTERVAL_MS) {
    lastBlinkTime = now;
    setBacklight(!backlightOn);
  }
}

void processCommand(String command) {
  command.trim();
  command.toUpperCase();
  if (command == "SAFE")        currentState = STATE_SAFE;
  else if (command == "DROWSY") currentState = STATE_DROWSY;
  else if (command == "NONE")   currentState = STATE_NONE;
  else return;                  // perintah tidak dikenal diabaikan
  lastSerialTime = millis();
}

void readSerialNonBlocking() {
  while (Serial.available() > 0) {
    char incoming = (char)Serial.read();
    if (incoming == '\n') {
      processCommand(serialBuffer);
      serialBuffer = "";
    } else if (incoming != '\r') {
      if (serialBuffer.length() < 16) serialBuffer += incoming;
      else serialBuffer = "";   // buffer terlalu panjang -> data sampah, buang
    }
  }
}

void setup() {
  Serial.begin(115200);
  Wire.begin(PIN_SDA, PIN_SCL);
  lcd.init();
  lcd.backlight();
  showScreen("Deteksi Kantuk", "Menunggu PC...");
  lastSerialTime = millis();
  delay(1500);                  // hanya di setup, tidak memengaruhi loop
}

void loop() {
  readSerialNonBlocking();

  // Jika PC berhenti mengirim terlalu lama, kembali ke status netral
  if (currentState != STATE_NONE && millis() - lastSerialTime > SERIAL_TIMEOUT_MS) {
    currentState = STATE_NONE;
  }

  updateDisplayIfNeeded();
  handleBacklightBlink();
}
