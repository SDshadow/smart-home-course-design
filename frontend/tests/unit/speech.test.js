import assert from 'node:assert/strict';
import test from 'node:test';

import {
  extractTranscript,
  getSpeechRecognition,
  isSpeechSupported,
  normalizeSpeechText,
  speechErrorMessage,
} from '../../src/utils/speech.js';

test('detects the vendor-prefixed speech recognition constructor', () => {
  const Standard = class {};
  const Prefixed = class {};
  assert.equal(getSpeechRecognition({ SpeechRecognition: Standard }), Standard);
  assert.equal(getSpeechRecognition({ webkitSpeechRecognition: Prefixed }), Prefixed);
  assert.equal(getSpeechRecognition({}), null);
  assert.equal(isSpeechSupported({ webkitSpeechRecognition: Prefixed }), true);
  assert.equal(isSpeechSupported({}), false);
});

test('merges final and interim recognition results', () => {
  const finalResult = [{ transcript: '把客厅空调调到26度。' }];
  finalResult.isFinal = true;
  const interimResult = [{ transcript: '帮我把主卧' }];
  interimResult.isFinal = false;

  assert.deepEqual(extractTranscript([finalResult, interimResult]), {
    final: '把客厅空调调到26度。',
    interim: '帮我把主卧',
  });
  assert.deepEqual(extractTranscript(null), { final: '', interim: '' });
  assert.deepEqual(extractTranscript([]), { final: '', interim: '' });
});

test('normalizes ASR punctuation and spacing', () => {
  assert.equal(normalizeSpeechText('  打开  客厅主灯。 '), '打开 客厅主灯');
  assert.equal(normalizeSpeechText('关闭所有灯！'), '关闭所有灯');
  assert.equal(normalizeSpeechText('空调26.5度'), '空调26.5度');
  assert.equal(normalizeSpeechText(null), '');
});

test('maps speech error codes to readable copy', () => {
  assert.match(speechErrorMessage('not-allowed'), /麦克风权限/);
  assert.match(speechErrorMessage('no-speech'), /没有识别到语音/);
  assert.equal(speechErrorMessage('aborted'), '');
  assert.match(speechErrorMessage('unknown-code'), /unknown-code/);
  assert.equal(speechErrorMessage(), '语音识别失败');
});
