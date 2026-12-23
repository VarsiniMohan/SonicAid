// Arduino Audio Signal Serial Plotter
const int AUDIO_PIN = A0;

void setup() {
  // High speed baud rate to handle rapid audio plotting
  Serial.begin(115200);

  // Set ADC prescaler to 32 for faster analog reading
  ADCSRA = (ADCSRA & 0xF8) | 0x05;
}

void loop() {
  int rawValue = analogRead(AUDIO_PIN); // Reads 0 to 1023

  // Print static boundary lines and audio signal separated by commas.
  // The Serial Plotter parses labels (e.g., "Audio:") to plot separate traces.
  Serial.print("Min:0,");
  Serial.print("Max:1023,");
  Serial.print("Center:512,");
  Serial.print("Audio:");
  Serial.println(rawValue);

  // Short delay to keep the plotter readable (~2.5 kHz display rate)
  delayMicroseconds(400);      
}