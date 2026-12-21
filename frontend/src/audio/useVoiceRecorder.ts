import { useCallback, useEffect, useRef, useState } from "react";

import {
  arrayBufferToBase64,
  computeRms,
  encodeMonoWav,
  trimPcmSilence,
} from "./wavEncoder";

export interface VoiceRecorderError {
  message: string;
  tip?: string;
}

export interface UseVoiceRecorderOptions {
  onRecorded: (wavBase64: string) => void | Promise<void>;
  onError?: (error: VoiceRecorderError) => void;
  silenceTimeoutMs?: number;
  silenceThreshold?: number;
}

export interface UseVoiceRecorderResult {
  isRecording: boolean;
  startRecording: () => Promise<void>;
  stopRecording: () => void;
  toggleRecording: () => void;
}

const DEFAULT_SILENCE_TIMEOUT_MS = 30_000;
const DEFAULT_SILENCE_THRESHOLD = 0.015;

function mapMicrophoneError(err: unknown): VoiceRecorderError {
  if (err instanceof DOMException || (err && typeof err === "object" && "name" in err)) {
    const name = (err as { name: string }).name;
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
  silenceTimeoutMs = DEFAULT_SILENCE_TIMEOUT_MS,
  silenceThreshold = DEFAULT_SILENCE_THRESHOLD,
}: UseVoiceRecorderOptions): UseVoiceRecorderResult {
  const [isRecording, setIsRecording] = useState(false);

  const isRecordingRef = useRef(false);
  const streamRef = useRef<MediaStream | null>(null);
  const audioContextRef = useRef<AudioContext | null>(null);
  const sourceRef = useRef<MediaStreamAudioSourceNode | null>(null);
  const processorRef = useRef<ScriptProcessorNode | null>(null);
  const chunksRef = useRef<Float32Array[]>([]);
  const sampleRateRef = useRef(16000);
  const silenceTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const onRecordedRef = useRef(onRecorded);
  const onErrorRef = useRef(onError);
  onRecordedRef.current = onRecorded;
  onErrorRef.current = onError;

  const clearSilenceTimer = useCallback(() => {
    if (silenceTimerRef.current !== null) {
      clearTimeout(silenceTimerRef.current);
      silenceTimerRef.current = null;
    }
  }, []);

  const teardownAudioGraph = useCallback(() => {
    clearSilenceTimer();

    if (processorRef.current) {
      processorRef.current.onaudioprocess = null;
      processorRef.current.disconnect();
      processorRef.current = null;
    }
    if (sourceRef.current) {
      sourceRef.current.disconnect();
      sourceRef.current = null;
    }
    if (streamRef.current) {
      for (const track of streamRef.current.getTracks()) {
        track.stop();
      }
      streamRef.current = null;
    }
    if (audioContextRef.current) {
      void audioContextRef.current.close();
      audioContextRef.current = null;
    }
  }, [clearSilenceTimer]);

  const stopRecording = useCallback(() => {
    if (!isRecordingRef.current) {
      return;
    }
    isRecordingRef.current = false;
    setIsRecording(false);

    const capturedChunks = chunksRef.current;
    const sampleRate = sampleRateRef.current;
    chunksRef.current = [];
    teardownAudioGraph();

    const merged = mergeChunks(capturedChunks);
    const trimmed = trimPcmSilence(merged, sampleRate, silenceThreshold);
    if (trimmed.length === 0) {
      onErrorRef.current?.({
        message: "No speech was detected in your recording.",
        tip: "Speak clearly into your microphone and try recording again.",
      });
      return;
    }

    const wavBuffer = encodeMonoWav(trimmed, sampleRate);
    const wavBase64 = arrayBufferToBase64(wavBuffer);
    void onRecordedRef.current(wavBase64);
  }, [silenceThreshold, teardownAudioGraph]);

  const resetSilenceTimer = useCallback(() => {
    clearSilenceTimer();
    silenceTimerRef.current = setTimeout(() => {
      stopRecording();
    }, silenceTimeoutMs);
  }, [clearSilenceTimer, silenceTimeoutMs, stopRecording]);

  const startRecording = useCallback(async () => {
    if (isRecordingRef.current) {
      return;
    }

    if (
      typeof navigator === "undefined" ||
      !navigator.mediaDevices ||
      typeof navigator.mediaDevices.getUserMedia !== "function"
    ) {
      onErrorRef.current?.({
        message: "Audio recording is not supported in this browser.",
        tip: "Use a modern browser with microphone access enabled.",
      });
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const AudioCtx =
        window.AudioContext ||
        (window as unknown as { webkitAudioContext: typeof AudioContext })
          .webkitAudioContext;
      const audioContext = new AudioCtx();
      const source = audioContext.createMediaStreamSource(stream);
      const processor = audioContext.createScriptProcessor(4096, 1, 1);

      streamRef.current = stream;
      audioContextRef.current = audioContext;
      sourceRef.current = source;
      processorRef.current = processor;
      chunksRef.current = [];
      sampleRateRef.current = audioContext.sampleRate || 16000;

      processor.onaudioprocess = (event: AudioProcessingEvent) => {
        if (!isRecordingRef.current) {
          return;
        }
        const channelData = event.inputBuffer.getChannelData(0);
        const copy = new Float32Array(channelData);
        chunksRef.current.push(copy);

        if (computeRms(copy) >= silenceThreshold) {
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
      onErrorRef.current?.(mapMicrophoneError(err));
    }
  }, [resetSilenceTimer, silenceThreshold, teardownAudioGraph]);

  const toggleRecording = useCallback(() => {
    if (isRecordingRef.current) {
      stopRecording();
    } else {
      void startRecording();
    }
  }, [startRecording, stopRecording]);

  useEffect(() => {
    return () => {
      isRecordingRef.current = false;
      teardownAudioGraph();
    };
  }, [teardownAudioGraph]);

  return {
    isRecording,
    startRecording,
    stopRecording,
    toggleRecording,
  };
}
