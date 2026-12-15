import { useCallback, useEffect, useRef, useState } from 'react';

import { speechApi } from '../api/endpoints';
import { audioBufferToWav, MAX_RECORD_SECONDS } from '../utils/pcm';
import {
  extractTranscript,
  getSpeechRecognition,
  normalizeSpeechText,
  speechErrorMessage,
} from '../utils/speech';

function hasLocalRecordingSupport() {
  return Boolean(
    globalThis.navigator?.mediaDevices?.getUserMedia &&
      typeof globalThis.MediaRecorder !== 'undefined' &&
      (globalThis.AudioContext || globalThis.webkitAudioContext),
  );
}

async function decodeRecording(blob) {
  const Context = globalThis.AudioContext || globalThis.webkitAudioContext;
  if (!Context) throw new Error('当前浏览器不支持音频解码。');
  const context = new Context();
  try {
    const buffer = await blob.arrayBuffer();
    return await new Promise((resolve, reject) => {
      context.decodeAudioData(buffer, resolve, reject);
    });
  } finally {
    try {
      await context.close();
    } catch {
      /* already closed */
    }
  }
}

/**
 * Speech input hook.
 *
 * Two engines:
 * - browser: Web Speech API (Chrome/Edge), requires network access to Google.
 * - local: records with MediaRecorder, converts to 16 kHz mono WAV and posts
 *   to the backend Vosk model (`/api/speech/transcribe`); works fully offline.
 *
 * `preferLocal` switches to the local engine when the backend reports Vosk is
 * available, so a network failure of Web Speech no longer breaks dictation.
 */
export default function useSpeechRecognition({
  lang = 'zh-CN',
  onFinal,
  preferLocal = false,
} = {}) {
  const [browserSupported, setBrowserSupported] = useState(false);
  const [localSupported, setLocalSupported] = useState(false);
  const [listening, setListening] = useState(false);
  const [interim, setInterim] = useState('');
  const [error, setError] = useState('');

  const recognitionRef = useRef(null);
  const recorderRef = useRef(null);
  const streamRef = useRef(null);
  const timerRef = useRef(null);
  const sessionRef = useRef(0);
  const onFinalRef = useRef(onFinal);

  useEffect(() => {
    onFinalRef.current = onFinal;
  }, [onFinal]);

  useEffect(() => {
    setBrowserSupported(Boolean(getSpeechRecognition()));
    setLocalSupported(hasLocalRecordingSupport());
    return () => {
      sessionRef.current += 1;
      clearTimeout(timerRef.current);
      const recognition = recognitionRef.current;
      if (recognition) {
        recognition.onresult = null;
        recognition.onerror = null;
        recognition.onend = null;
        recognition.onstart = null;
        try {
          recognition.abort();
        } catch {
          /* already stopped */
        }
      }
      recognitionRef.current = null;
      const recorder = recorderRef.current;
      if (recorder && recorder.state !== 'inactive') {
        recorder.onstop = null;
        try {
          recorder.stop();
        } catch {
          /* already stopped */
        }
      }
      recorderRef.current = null;
      streamRef.current?.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    };
  }, []);

  const engine = preferLocal && localSupported ? 'local' : 'browser';
  const supported = engine === 'local' ? localSupported : browserSupported;

  const stop = useCallback(() => {
    sessionRef.current += 1;
    const recognition = recognitionRef.current;
    if (recognition) {
      try {
        recognition.stop();
      } catch {
        /* not started */
      }
    }
    const recorder = recorderRef.current;
    if (recorder && recorder.state !== 'inactive') {
      try {
        recorder.stop();
      } catch {
        /* already stopped */
      }
    } else {
      setListening(false);
    }
  }, []);

  const startLocal = useCallback(async () => {
    const session = ++sessionRef.current;
    setError('');
    setInterim('');
    let stream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch {
      if (session === sessionRef.current) {
        setError('无法访问麦克风，请检查浏览器麦克风权限。');
      }
      return;
    }
    if (session !== sessionRef.current) {
      stream.getTracks().forEach((track) => track.stop());
      return;
    }
    streamRef.current = stream;

    let recorder;
    try {
      recorder = new MediaRecorder(stream);
    } catch {
      stream.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
      setError('当前浏览器不支持录音。');
      return;
    }

    const chunks = [];
    recorder.ondataavailable = (event) => {
      if (event.data && event.data.size) chunks.push(event.data);
    };
    recorder.onerror = () => {
      setListening(false);
      setInterim('');
      setError('录音失败，请重试。');
    };
    recorder.onstop = async () => {
      clearTimeout(timerRef.current);
      streamRef.current?.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
      recorderRef.current = null;
      setListening(false);
      setInterim('正在识别音频');
      try {
        const blob = new Blob(chunks, { type: recorder.mimeType || 'audio/webm' });
        const audioBuffer = await decodeRecording(blob);
        const wav = audioBufferToWav(audioBuffer);
        const result = await speechApi.transcribe(new Blob([wav], { type: 'audio/wav' }));
        const text = normalizeSpeechText(result?.text || '');
        setInterim('');
        if (!text) {
          setError('没有识别到语音，请靠近麦克风重试。');
          return;
        }
        onFinalRef.current?.(text);
      } catch (err) {
        setInterim('');
        setError(err?.detail || '离线语音识别失败，请重试。');
      }
    };

    recorderRef.current = recorder;
    recorder.start();
    setListening(true);
    timerRef.current = setTimeout(() => {
      try {
        if (recorder.state !== 'inactive') recorder.stop();
      } catch {
        /* already stopped */
      }
    }, MAX_RECORD_SECONDS * 1000);
  }, []);

  const start = useCallback(() => {
    if (recorderRef.current || recognitionRef.current) return;
    if (engine === 'local') {
      startLocal();
      return;
    }
    const Recognition = getSpeechRecognition();
    if (!Recognition) {
      setError('当前浏览器不支持语音识别，请使用文字输入。');
      setBrowserSupported(false);
      return;
    }

    setError('');
    setInterim('');

    const recognition = new Recognition();
    recognition.lang = lang;
    recognition.continuous = false;
    recognition.interimResults = true;
    recognition.maxAlternatives = 1;

    recognition.onstart = () => setListening(true);
    recognition.onresult = (event) => {
      const next = extractTranscript(event.results);
      setInterim(next.interim || next.final);
      if (next.final) {
        setInterim('');
        onFinalRef.current?.(next.final);
      }
    };
    recognition.onerror = (event) => {
      const message = speechErrorMessage(event?.error);
      if (message) setError(message);
      setListening(false);
      setInterim('');
    };
    recognition.onend = () => {
      setListening(false);
      setInterim('');
      recognitionRef.current = null;
    };

    recognitionRef.current = recognition;
    try {
      recognition.start();
    } catch {
      recognitionRef.current = null;
      setListening(false);
      setError('语音识别启动失败，请稍后重试。');
    }
  }, [engine, lang, startLocal]);

  return {
    supported,
    engine,
    listening,
    interim,
    error,
    start,
    stop,
    clearError: () => setError(''),
  };
}
