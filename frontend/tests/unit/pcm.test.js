import assert from 'node:assert/strict';
import test from 'node:test';

import {
  audioBufferToWav,
  downsampleTo16k,
  encodeWav16,
  mixDownToMono,
  MAX_RECORD_SECONDS,
} from '../../src/utils/pcm.js';

function ascii(view, offset, length) {
  let out = '';
  for (let i = 0; i < length; i += 1) out += String.fromCharCode(view.getUint8(offset + i));
  return out;
}

test('encodes a 16 kHz mono 16-bit PCM WAV header', () => {
  const samples = new Float32Array([0, 0.5, -0.5, 1, -1]);
  const wav = encodeWav16(samples);
  const view = new DataView(wav);

  assert.equal(ascii(view, 0, 4), 'RIFF');
  assert.equal(ascii(view, 8, 4), 'WAVE');
  assert.equal(ascii(view, 12, 4), 'fmt ');
  assert.equal(view.getUint16(20, true), 1, 'PCM format');
  assert.equal(view.getUint16(22, true), 1, 'mono');
  assert.equal(view.getUint32(24, true), 16000, 'sample rate');
  assert.equal(view.getUint32(28, true), 32000, 'byte rate');
  assert.equal(view.getUint16(34, true), 16, 'bits per sample');
  assert.equal(view.getUint32(40, true), samples.length * 2, 'data size');
  assert.equal(wav.byteLength, 44 + samples.length * 2);
  assert.equal(view.getInt16(44, true), 0);
  assert.equal(view.getInt16(46, true), Math.trunc(0.5 * 0x7fff));
  assert.equal(view.getInt16(48, true), Math.trunc(-0.5 * 0x8000));
});

test('downsamples 48 kHz input to 16 kHz with averaged windows', () => {
  const input = new Float32Array(48);
  for (let i = 0; i < input.length; i += 1) input[i] = i < 3 ? 1 : 0;
  const out = downsampleTo16k(input, 48000);
  assert.equal(out.length, 16);
  assert.ok(Math.abs(out[0] - 1) < 1e-6, 'first window averages 1,1,1');
  assert.equal(out[1], 0);
  assert.equal(downsampleTo16k(input, 16000), input, 'no-op when already 16 kHz');
});

test('mixes stereo channels into mono', () => {
  const left = new Float32Array([1, 0, -1]);
  const right = new Float32Array([0, 1, -1]);
  assert.deepEqual(Array.from(mixDownToMono([left, right])), [0.5, 0.5, -1]);
  assert.equal(mixDownToMono([]).length, 0);
});

test('converts a decoded audio buffer to a 16 kHz mono WAV', () => {
  const audioBuffer = {
    numberOfChannels: 2,
    sampleRate: 32000,
    getChannelData: (channel) => new Float32Array(32000).fill(channel === 0 ? 0.5 : -0.5),
  };
  const wav = audioBufferToWav(audioBuffer);
  const view = new DataView(wav);
  assert.equal(view.getUint32(24, true), 16000);
  assert.equal(view.getUint32(40, true), 16000 * 2);
});

test('truncates recordings longer than MAX_RECORD_SECONDS', () => {
  const audioBuffer = {
    numberOfChannels: 1,
    sampleRate: 16000,
    getChannelData: () => new Float32Array(16000 * (MAX_RECORD_SECONDS + 10)),
  };
  const wav = audioBufferToWav(audioBuffer);
  const view = new DataView(wav);
  assert.equal(view.getUint32(40, true) / 2, 16000 * MAX_RECORD_SECONDS);
});
