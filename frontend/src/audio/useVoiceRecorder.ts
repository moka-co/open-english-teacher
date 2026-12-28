import { useCallback, useEffect, useRef, useState } from "react";

import type { ChatErrorState } from "../api/chat";
import {
  arrayBufferToBase64,
  computeRms,
  encodeMonoWav,
  trimPcmSilence,
} from "./wavEncoder";

interface UseVoiceRecorderOptions {
  onRecorded: (wavBase64: string) => void | Promise<void>;
  onError: (error: ChatErrorState) => void;
  silenceTimeoutMs?: number;
}

const SILENCE_THRESHOLD = 0.015;

function mapMicrophoneError(err: unknown): ChatErrorState {
  const name = (err as { name?: string } | null | undefined)?.name;
  if (name === "NotAllowedError" || name === "PermissionDeniedError") {
    return {
      message: "Microphone access was denied.",
      tip: "Allow microphone permission in your browser settings and try again.",
    };
  }
  if (name === "NotFoundError" || name === "DevicesNotFoundError") {
    return {
      message: "No microphone was found on this device.",
      tip: "Connect or select a working microphone and try again.",
    };
  }
  return {
    message: "Unable to start audio recording.",
    tip: "Check your browser microphone permissions and audio input device.",
  };
}

function mergeChunks(chunks: Float32Array[]): Float32Array {
  const totalLength = chunks.reduce((sum, chunk) => sum + chunk.length, 0);
  const merged = new Float32Array(totalLength);
  let offset = 0;
  for (const chunk of chunks) {
    merged.set(chunk, offset);
    offset += chunk.length;
  }
  return merged;
}

export function useVoiceRecorder({
  onRecorded,
  onError,
  silenceTimeoutMs = 30_000,
}: UseVoiceRecorderOptions) {
  const [isRecording, setIsRecording] = useState(false);

  const isMountedRef = useRef(false);
  const isStartingRef = useRef(false);
  const isRecordingRef = useRef(false);
  const releaseAudioRef = useRef<(() => void) | null>(null);
  const chunksRef = useRef<Float32Array[]>([]);
  const sampleRateRef = useRef(16000);
  // A ref, not state: it changes many times a second and only the level bar reads it.
  const levelRef = useRef(0);
  const silenceTimerRef = useRef<ReturnType<typeof setTimeout>>(undefined);

  // Audio and timer callbacks outlive the render that created them.
  const callbacksRef = useRef({ onRecorded, onError });
  callbacksRef.current = { onRecorded, onError };

  const teardownAudioGraph = useCallback(() => {
    levelRef.current = 0;
    clearTimeout(silenceTimerRef.current);
    releaseAudioRef.current?.();
    releaseAudioRef.current = null;
  }, []);

  const getLevel = useCallback(() => levelRef.current, []);

  function cancelRecording() {
    if (!isRecordingRef.current) {
      return;
    }
    isRecordingRef.current = false;
    setIsRecording(false);
    teardownAudioGraph();
    chunksRef.current = [];
  }

  function stopRecording() {
    if (!isRecordingRef.current) {
      return;
    }
    isRecordingRef.current = false;
    setIsRecording(false);
    teardownAudioGraph();

    const sampleRate = sampleRateRef.current;
    const merged = mergeChunks(chunksRef.current);
    chunksRef.current = [];
    const trimmed = trimPcmSilence(merged, sampleRate, SILENCE_THRESHOLD);
    if (trimmed.length === 0) {
      callbacksRef.current.onError({
        message: "No speech was detected in your recording.",
        tip: "Speak clearly into your microphone and try recording again.",
      });
      return;
    }
    const wavBase64 = arrayBufferToBase64(encodeMonoWav(trimmed, sampleRate));
    void callbacksRef.current.onRecorded(wavBase64);
  }

  function resetSilenceTimer() {
    clearTimeout(silenceTimerRef.current);
    silenceTimerRef.current = setTimeout(stopRecording, silenceTimeoutMs);
  }

  async function startRecording() {
    if (isRecordingRef.current || isStartingRef.current) {
      return;
    }
    if (typeof navigator.mediaDevices?.getUserMedia !== "function") {
      callbacksRef.current.onError({
        message: "Audio recording is not supported in this browser.",
        tip: "Use a modern browser with microphone access enabled.",
      });
      return;
    }

    // Filled step by step, so a setup that fails halfway still releases the microphone.
    const cleanups: (() => void)[] = [];
    releaseAudioRef.current = () => cleanups.forEach((cleanup) => cleanup());
    isStartingRef.current = true;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      cleanups.push(() => stream.getTracks().forEach((track) => track.stop()));
      if (!isMountedRef.current) {
        cleanups.forEach((cleanup) => cleanup());
        return;
      }
      const AudioCtx =
        window.AudioContext ||
        (window as unknown as { webkitAudioContext: typeof AudioContext })
          .webkitAudioContext;
      const audioContext = new AudioCtx();
      cleanups.push(() => void audioContext.close());
      const source = audioContext.createMediaStreamSource(stream);
      const processor = audioContext.createScriptProcessor(4096, 1, 1);
      cleanups.push(() => {
        processor.onaudioprocess = null;
        processor.disconnect();
        source.disconnect();
      });
      sampleRateRef.current = audioContext.sampleRate || 16000;

      processor.onaudioprocess = (event: AudioProcessingEvent) => {
        if (!isRecordingRef.current) {
          return;
        }
        const copy = new Float32Array(event.inputBuffer.getChannelData(0));
        chunksRef.current.push(copy);
        levelRef.current = computeRms(copy);
        if (levelRef.current >= SILENCE_THRESHOLD) {
          resetSilenceTimer();
        }
      };

      source.connect(processor);
      processor.connect(audioContext.destination);

      isRecordingRef.current = true;
      setIsRecording(true);
      resetSilenceTimer();
    } catch (err) {
      teardownAudioGraph();
      callbacksRef.current.onError(mapMicrophoneError(err));
    } finally {
      isStartingRef.current = false;
    }
  }

  function toggleRecording() {
    if (isRecordingRef.current) {
      stopRecording();
    } else {
      void startRecording();
    }
  }

  useEffect(() => {
    isMountedRef.current = true;
    return () => {
      isMountedRef.current = false;
      isRecordingRef.current = false;
      teardownAudioGraph();
    };
  }, [teardownAudioGraph]);

  return { isRecording, startRecording, toggleRecording, cancelRecording, getLevel };
}
