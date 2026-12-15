/**
 * Audio helpers for the offline ASR fallback.
 *
 * MediaRecorder produces webm/opus (or mp4/aac); the backend Vosk model needs
 * 16 kHz mono 16-bit PCM WAV. These pure helpers decode-independent steps —
 * mix down, resample and encode — run in the browser and in Node unit tests.
 */

export const TARGET_SAMPLE_RATE = 16000;
export const MAX_RECORD_SECONDS = 30;

/** Average-window resample to 16 kHz; no-op when rates already match. */
export function downsampleTo16k(samples, inputSampleRate, targetRate = TARGET_SAMPLE_RATE) {
  if (!samples || !samples.length) return new Float32Array(0);
  if (!inputSampleRate || inputSampleRate === targetRate) return samples;
  const ratio = inputSampleRate / targetRate;
  const outLength = Math.max(1, Math.floor(samples.length / ratio));
  const output = new Float32Array(outLength);
  for (let i = 0; i < outLength; i += 1) {
    const start = Math.floor(i * ratio);
    const end = Math.min(samples.length, Math.floor((i + 1) * ratio));
    let sum = 0;
    let count = 0;
    for (let j = start; j < end; j += 1) {
      sum += samples[j];
      count += 1;
    }
    output[i] = count ? sum / count : 0;
  }
  return output;
}

/** Mix N channel buffers into one mono Float32Array. */
export function mixDownToMono(channels) {
  const list = Array.from(channels || []);
  if (!list.length) return new Float32Array(0);
  const mono = new Float32Array(list[0].length);
  for (const channel of list) {
    for (let i = 0; i < mono.length; i += 1) mono[i] += channel[i] / list.length;
  }
  return mono;
}

/** Encode mono Float32 samples as a 16-bit PCM WAV ArrayBuffer. */
export function encodeWav16(samples, sampleRate = TARGET_SAMPLE_RATE) {
  const dataLength = samples.length * 2;
  const buffer = new ArrayBuffer(44 + dataLength);
  const view = new DataView(buffer);
  const writeString = (offset, text) => {
    for (let i = 0; i < text.length; i += 1) view.setUint8(offset + i, text.charCodeAt(i));
  };
  writeString(0, 'RIFF');
  view.setUint32(4, 36 + dataLength, true);
  writeString(8, 'WAVE');
  writeString(12, 'fmt ');
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  writeString(36, 'data');
  view.setUint32(40, dataLength, true);
  let offset = 44;
  for (let i = 0; i < samples.length; i += 1, offset += 2) {
    const sample = Math.max(-1, Math.min(1, samples[i]));
    view.setInt16(offset, sample < 0 ? sample * 0x8000 : sample * 0x7fff, true);
  }
  return buffer;
}

/**
 * Convert a decoded AudioBuffer (from decodeAudioData) into a 16 kHz mono WAV
 * ArrayBuffer, truncating recordings longer than MAX_RECORD_SECONDS.
 */
export function audioBufferToWav(audioBuffer, targetRate = TARGET_SAMPLE_RATE) {
  const channels = [];
  for (let c = 0; c < audioBuffer.numberOfChannels; c += 1) {
    channels.push(audioBuffer.getChannelData(c));
  }
  let mono = mixDownToMono(channels);
  const maxSamples = Math.floor(audioBuffer.sampleRate * MAX_RECORD_SECONDS);
  if (mono.length > maxSamples) mono = mono.subarray(0, maxSamples);
  const resampled = downsampleTo16k(mono, audioBuffer.sampleRate, targetRate);
  return encodeWav16(resampled, targetRate);
}
