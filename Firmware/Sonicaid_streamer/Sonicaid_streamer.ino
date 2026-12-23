// Arduino Live Audio Streaming Code (8 kHz Sampling Rate)
const int AUDIO_PIN = A0;

void setup() {
  // Initialize Serial communication at 115200 baud
  Serial.begin(115200);
  
  // Speed up internal ADC clock (Prescaler = 32 -> ~26 microseconds per reading)
  ADCSRA = (ADCSRA & 0xF8) | 0x05;
}

void loop() {
  // Read 10-bit value (0 - 1023) and shift down to 8-bit unsigned byte (0 - 255)
  byte sample = analogRead(AUDIO_PIN) >> 2;
  
  // Send raw binary byte over USB
  Serial.write(sample);
  
  // Delay to maintain an ~8,000 Hz sampling rate (125 us per loop iteration)
  delayMicroseconds(95);
}