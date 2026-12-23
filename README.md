# SonicAid — Low-Cost Assistive Listening Device & Real-Time Audio DSP

An end-to-end mixed-signal audio pipeline that captures live speech with an electret microphone, amplifies and band-limits it in analog hardware (dual-stage LM358 preamplifier + passive RC anti-aliasing filter), streams **8 kHz** 8-bit audio over USB serial via an Arduino, and executes a real-time **3-band Butterworth EQ, Noise Gate, and AGC compressor** in Python.

---

## System Architecture

```text
[Electret Mic]
     │
     ▼
[2.5 V DC Bias + AC Coupling]
     │
     ▼
[LM358 Stage 1: Av = −100] ──► [LM358 Stage 2: Av = −2.2]  (Total: +220 / 46.8 dB)
     │
     ▼
[Passive RC Anti-Aliasing LPF (~3.2 kHz)]
     │
     ▼
[Arduino Uno/Nano ADC (A0) — 8 kHz, 8-bit PCM @ 115200 baud]
     │  (USB Serial)
     ▼
[Python Host DSP — DC Removal → 3-Band SOS IIR EQ → Noise Gate → AGC → Limiter]
     │
     ▼
[Real-Time Speaker / Headphone Output]
```

## Key Features

- **Single-Supply Analog Front-End:** A `2.5 V` virtual ground divider centers the AC voice signal safely inside the Arduino's `0 V–5 V` ADC window.
- **Cascaded Dual-Stage Amplification:** Splits gain across both LM358 op-amps (`-100 × -2.2 = +220`, ~`46.8 dB`) to preserve audio bandwidth rather than overdriving a single stage.
- **Hardware Anti-Aliasing Filter:** A passive RC low-pass filter ahead of `A0` attenuates high-frequency hiss and folding noise below the `4 kHz` Nyquist limit.
- **8 kHz Serial Audio Streaming:** Configures the ATmega328P ADC prescaler and streams raw unsigned 8-bit PCM bytes (`uint8`) at `115,200` baud (leaving comfortable headroom above the `80,000` bps occupied rate).
- **Real-Time Host DSP (`sounddevice` + `scipy`):**
  - Adaptive per-frame DC offset cancellation (`256`-sample blocks / `32 ms`)
  - 3-band 2nd-order Butterworth IIR bandpass filter bank in **Second-Order Sections (SOS)** form with persistent filter states (`sosfilt_zi`) to eliminate popping across frame boundaries
  - **RMS Noise Gate** (`0.025` threshold) to mute hiss during pauses
  - **Automatic Gain Control (AGC)** targeting `0.20` RMS (capped at `4.0×`) with a `±0.95` peak limiter

---

## Hardware & Bill of Materials

| Component | Value / Part | Purpose |
| :--- | :--- | :--- |
| Microcontroller | Arduino Uno / Nano (ATmega328P) | `8 kHz` ADC sampling & USB serial streaming |
| Op-Amp | LM358 (DIP-8) | Dual-stage inverting preamplifier |
| Microphone | 2-pin Electret Condenser | Voice pickup |
| Mic Bias Resistor | `2.2 kΩ` | DC pull-up from `+5 V` to Mic `+` |
| Virtual Ground Divider | 2 × `10 kΩ` + `10 µF` cap | Bypassed `2.5 V` bias (LM358 Pins 3 & 5) |
| Stage 1 Resistors | `1 kΩ` (`R_in`), `100 kΩ` (`R_f`) | Gain = `−100` (`40.0 dB`) |
| Stage 2 Resistors | `1 kΩ` (`R_in`), `2.2 kΩ` (`R_f`) | Gain = `−2.2` (`6.8 dB`) |
| Coupling / Decoupling Caps | `100 nF` (mic AC coupling), `0.1 µF` (`VCC–GND`) | DC blocking & supply noise suppression |
| Anti-Aliasing LPF | Passive RC network (~`3.2 kHz` cutoff) | Attenuates noise above speech band before `A0` |

### Pin Highlights
- **Electret Mic:** `−` (case-connected pin) → `GND`; `+` → `2.2 kΩ` to `+5 V` and `100 nF` → `1 kΩ` → LM358 Pin 2.
- **LM358 Power & Bias:** Pin 8 → `+5 V` (`0.1 µF` to Pin 4); Pin 4 → `GND`; Pins 3 & 5 → `2.5 V` bias node.
- **Output Path:** LM358 Pin 7 → RC LPF series resistor → filter node (`C` to `GND`) → Arduino `A0`.

### Circuit Schematic & Prototype

![Schematic Diagram](images/Sonicaid_schematic.png)

![Breadboard Prototype](images/Breadboard.jpeg)

---

## DSP Pipeline Parameters

| Band / Stage | Setting | Gain / Threshold |
| :--- | :--- | :--- |
| Low Band | `100 Hz – 800 Hz` | `1.0×` (`0 dB`) — fundamentals |
| Mid Band | `800 Hz – 2200 Hz` | `1.1×` (`+0.8 dB`) — vowels / voice body |
| High Band | `2200 Hz – 3100 Hz` | `1.3×` (`+2.3 dB`) — consonants / clarity |
| Noise Gate | Frame RMS | Mutes below `0.025` |
| AGC Target | Frame RMS | Targets `0.20` (max boost `4.0×`) |
| Peak Limiter | Hard clip | `±0.95` |

---

## Results & Verification

![Active Speech Waveform](images/waveform_while_speaking.png)

- **Verified ADC Swing:** The resting signal sits centered near `~512` (`2.5 V`) and swings cleanly from `~150` to `~760` during speech without clipping at `0` or `1023`.
- **Two Arduino Sketches Included:**
  - `Firmware/Sonicaid_plotting/` — Serial Plotter verification sketch
  - `Firmware/Sonicaid_streamer/` — Live `8 kHz` raw `uint8` PCM streamer for the Python DSP bridge

---

## How to Run Locally

### 1. Upload Arduino Firmware
1. Open `Firmware/Sonicaid_streamer/Sonicaid_streamer.ino` in the **Arduino IDE**.
2. Select your board (`Arduino Uno` or `Arduino Nano`) and COM port, then click **Upload**.
3. **Close the Serial Monitor / Serial Plotter** before starting Python (only one app can hold the COM port).

### 2. Install Python Dependencies
```bash
pip install pyserial numpy sounddevice scipy
```

### 3. Update COM Port & Start DSP Stream
Edit `PORT` inside `dsp/dsp_code.py` (default `'COM4'`), then run:
```bash
python dsp/dsp_code.py
```

---

## Engineering Notes & Lessons Learned

- **Electret Polarity Debugging:** Wiring the capsule backward shorted the AC signal to ground and flattened the waveform; verifying the case-linked `−` pin and DC bias voltage restored clean voice output.
- **Gain Staging & Rail Limits:** A non-rail-to-rail LM358 on `5 V` tops out near `~3.5 V` (`~720–760` ADC counts). Splitting gain across two stages (`−100 × −2.2`) kept the output stable without rail saturation.
- **Known Tradeoffs:**
  - A `100 nF` coupling capacitor into `1 kΩ` places the theoretical input high-pass corner near `1.59 kHz`; increasing it to `1 µF`–`10 µF` passes fuller lower vocal harmonics.
  - Because the Arduino clock and host sound card clock are independent, long runs may accumulate slight buffer lag; trimming stale serial bytes keeps playback near real time.

## Planned v2 Upgrades

- **On-Chip Embedded DSP:** Port fixed-point IIR filtering directly to MCU C++ to remove the laptop dependency.
- **Standalone Audio Output:** Add an LM386 amplifier stage (or SPI DAC) for portable headphone/speaker playback.
- **Low-Noise Analog Front-End:** Upgrade the LM358 to a rail-to-rail low-noise audio op-amp (e.g., OPA344 / TLV2372) powered by a dedicated LDO regulator.
- **Custom 2-Layer PCB:** Design in KiCad with a continuous ground plane to minimize breadboard parasitics.

---
