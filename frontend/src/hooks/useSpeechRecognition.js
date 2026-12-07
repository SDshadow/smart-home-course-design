import { useCallback, useEffect, useRef, useState } from 'react';

import {
  extractTranscript,
  getSpeechRecognition,
  speechErrorMessage,
} from '../utils/speech';

/**
 * Thin React wrapper around the browser SpeechRecognition API.
 *
 * `onFinal` is kept in a ref so callers can pass inline handlers without
 * restarting recognition on every render. Tests inject a fake constructor on
 * `window` before the page loads.
 */
export default function useSpeechRecognition({ lang = 'zh-CN', onFinal } = {}) {
  const [supported, setSupported] = useState(false);
  const [listening, setListening] = useState(false);
  const [interim, setInterim] = useState('');
  const [error, setError] = useState('');

  const recognitionRef = useRef(null);
  const onFinalRef = useRef(onFinal);

  useEffect(() => {
    onFinalRef.current = onFinal;
  }, [onFinal]);

  useEffect(() => {
    setSupported(Boolean(getSpeechRecognition()));
    return () => {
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
    };
  }, []);

  const stop = useCallback(() => {
    const recognition = recognitionRef.current;
    if (recognition) {
      try {
        recognition.stop();
      } catch {
        /* not started */
      }
    }
  }, []);

  const start = useCallback(() => {
    if (recognitionRef.current) return;
    const Recognition = getSpeechRecognition();
    if (!Recognition) {
      setError('当前浏览器不支持语音识别，请使用文字输入。');
      setSupported(false);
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
  }, [lang]);

  return { supported, listening, interim, error, start, stop, clearError: () => setError('') };
}
