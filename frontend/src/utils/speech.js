/**
 * Browser Web Speech helpers.
 *
 * The recognition API is intentionally accessed through small pure functions so
 * the behaviour (support detection, result merging, error copy) can be unit
 * tested in Node without a real microphone or Chromium build.
 */

export function getSpeechRecognition(scope = globalThis) {
  if (!scope) return null;
  return scope.SpeechRecognition || scope.webkitSpeechRecognition || null;
}

export function isSpeechSupported(scope = globalThis) {
  return Boolean(getSpeechRecognition(scope));
}

/**
 * Merge a SpeechRecognitionResultList (or a plain array in tests) into the
 * final + interim transcript. Empty alternatives are ignored.
 */
export function extractTranscript(results) {
  if (!results) return { final: '', interim: '' };
  const list = Array.isArray(results) ? results : Array.from(results);
  let final = '';
  let interim = '';
  for (const result of list) {
    if (!result) continue;
    const alternative = result[0];
    const text = alternative?.transcript || '';
    if (!text) continue;
    if (result.isFinal) final += text;
    else interim += text;
  }
  return { final: final.trim(), interim: interim.trim() };
}

/**
 * Chinese ASR adds trailing punctuation such as “。” and stray spaces; the
 * keyword parser works better without them.
 */
export function normalizeSpeechText(text) {
  return String(text || '')
    .replace(/\s+/g, ' ')
    .trim()
    .replace(/[，。！？、；：]+$/u, '')
    .trim();
}

export const SPEECH_ERROR_MESSAGES = {
  'not-allowed': '麦克风权限被拒绝，请在浏览器中允许麦克风访问。',
  'service-not-allowed': '浏览器禁用了语音识别服务，请检查系统或企业策略设置。',
  'audio-capture': '没有检测到麦克风，请确认设备已连接。',
  'no-speech': '没有识别到语音，请靠近麦克风重试。',
  network: '语音识别网络异常，请稍后重试。',
  aborted: '',
};

export function speechErrorMessage(code) {
  if (code in SPEECH_ERROR_MESSAGES) return SPEECH_ERROR_MESSAGES[code];
  return code ? `语音识别失败（${code}）` : '语音识别失败';
}
