import serial
import numpy as np
import sounddevice as sd
import time
from scipy.signal import butter, sosfilt, sosfilt_zi

# ==============================================================================
# CONFIGURATION SETTINGS
# ==============================================================================
PORT        = 'COM3'      # Update to match your Arduino COM port
BAUD_RATE   = 115200     
SAMPLE_RATE = 8000        # Nyquist limit = 4000 Hz
BLOCK_SIZE  = 256         # 32 ms buffer per processing frame[cite: 13]

# ==============================================================================
# DSP NOISE-REDUCTION & HEARING AID PARAMETERS
# ==============================================================================
# 1. Equalizer Band Gains (Tuned for your 3.2 kHz hardware filter)
GAIN_LOW  = 1.0   # 100 Hz - 800 Hz   (Bass / Fundamentals) [0 dB]
GAIN_MID  = 1.1   # 800 Hz - 2200 Hz  (Vowels / Voice Body) [+0.8 dB]
GAIN_HIGH = 1.3   # 2200 Hz - 3100 Hz (Consonants / Clarity) [+2.3 dB]

# 2. Digital Noise Gate & AGC Compressor Controls
NOISE_GATE_THRESHOLD = 0.025  # Mutes output during pauses to stop static hiss
TARGET_RMS           = 0.20   # Desired voice output volume level
MAX_GAIN             = 4.0    # Caps gain boost to keep background silence quiet
PEAK_LIMIT           = 0.95   # Hard ceiling to prevent speaker clipping/distortion

# ==============================================================================
# IIR BANDPASS FILTER DESIGN (Bilinear Transformation in SOS Form)[cite: 13]
# ==============================================================================
def create_iir_bandpass(low_freq, high_freq, fs=8000, order=2):
    nyquist = 0.5 * fs
    low = low_freq / nyquist
    high = min(high_freq / nyquist, 0.95)
    return butter(order, [low, high], btype='bandpass', output='sos')

# Pre-calculate Second-Order Section (SOS) filter matrices[cite: 13]
sos_low  = create_iir_bandpass(100, 800, SAMPLE_RATE)
sos_mid  = create_iir_bandpass(800, 2200, SAMPLE_RATE)
sos_high = create_iir_bandpass(2200, 3100, SAMPLE_RATE)

# Initialize filter state buffers to eliminate popping across frame boundaries[cite: 13]
zi_low  = sosfilt_zi(sos_low)
zi_mid  = sosfilt_zi(sos_mid)
zi_high = sosfilt_zi(sos_high)

print(f"Connecting to Arduino on {PORT} at {BAUD_RATE} baud...")
ser = serial.Serial(PORT, BAUD_RATE, timeout=1)
time.sleep(2)
ser.reset_input_buffer()

print("Digital Hearing Aid Active: Noise Gate ON, AGC ON, 3-Band EQ ON")

# ==============================================================================
# SOUNDDEVICE LIVE AUDIO CALLBACK LOOP
# ==============================================================================
def audio_callback(outdata, frames, time_info, status):
    global zi_low, zi_mid, zi_high
    
    # --- 1. Serial Data Acquisition ---
    available = ser.in_waiting
    bytes_to_read = min(available, frames)
    
    if bytes_to_read > 0:
        raw_bytes = ser.read(bytes_to_read)
    else:
        raw_bytes = b''
        
    # Pad underflow bytes with baseline DC midpoint (110) to avoid clicking noises
    if len(raw_bytes) < frames:
        raw_bytes += bytes([110]) * (frames - len(raw_bytes))
        
    # Convert byte buffer to float32 array
    samples = np.frombuffer(raw_bytes, dtype=np.uint8).astype(np.float32)
    
    # --- 2. Adaptive DC Offset Cancellation & Normalization ---
    ac_signal = samples - np.mean(samples)
    normalized = ac_signal / 128.0
    
    # --- 3. DSP Stage 1: 3-Band Equalizer (IIR Filter Bank)[cite: 13, 14] ---
    band_low, zi_low   = sosfilt(sos_low, normalized, zi=zi_low)
    band_mid, zi_mid   = sosfilt(sos_mid, normalized, zi=zi_mid)
    band_high, zi_high = sosfilt(sos_high, normalized, zi=zi_high)
    
    # Sum weighted frequency bands back together[cite: 13]
    eq_signal = (band_low * GAIN_LOW) + (band_mid * GAIN_MID) + (band_high * GAIN_HIGH)
    
    # --- 4. DSP Stage 2: Short-Time Frame Energy (RMS) Calculation[cite: 13] ---
    rms = np.sqrt(np.mean(eq_signal**2)) + 1e-6
    
    # --- 5. DSP Stage 3: Noise Gate & AGC Compressor Pipeline ---
    if rms < NOISE_GATE_THRESHOLD:
        # Silence frame: output zeroes to keep headphones silent during pauses
        boosted = np.zeros_like(eq_signal)
    else:
        # Active speech frame: calculate dynamic AGC amplification
        desired_gain = TARGET_RMS / rms
        applied_gain = np.clip(desired_gain, 1.0, MAX_GAIN)
        compressed = eq_signal * applied_gain
        
        # Soft peak limiter to prevent digital clipping distortion
        boosted = np.clip(compressed, -PEAK_LIMIT, PEAK_LIMIT)
        
    # Assign processed samples to audio driver output channel
    outdata[:] = boosted.reshape(-1, 1)

# ==============================================================================
# MAIN EXECUTION THREAD
# ==============================================================================
try:
    with sd.OutputStream(samplerate=SAMPLE_RATE, channels=1, blocksize=BLOCK_SIZE, callback=audio_callback):
        while True:
            time.sleep(0.1)
except KeyboardInterrupt:
    print("\nStopping audio stream...")
finally:
    ser.close()
    print("Serial port safely closed.")