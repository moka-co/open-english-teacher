import { useEffect, useRef, useState } from "react";

import {
  clearPlaybackCoordinator,
  startExclusivePlayback,
} from "../audio/playbackCoordinator";

interface ReplayButtonProps {
  audioPath: string;
}

function recordingUrl(audioPath: string) {
  return `/api/voice/recordings/${encodeURIComponent(audioPath.replace(/^audio\//, ""))}`;
}

export function ReplayButton({ audioPath }: ReplayButtonProps) {
  const [isPlaying, setIsPlaying] = useState(false);
  const [failed, setFailed] = useState(false);
  const player = useRef<HTMLAudioElement | null>(null);
  const stopRef = useRef<() => void>(() => {});

  function stop() {
    player.current?.pause();
    player.current = null;
    setIsPlaying(false);
    clearPlaybackCoordinator(stopRef.current);
  }
  stopRef.current = stop;

  // Stop the sound if the message leaves the screen, e.g. on switching chats.
  useEffect(() => () => stopRef.current(), []);

  function play() {
    startExclusivePlayback(stopRef.current);
    const audio = new Audio(recordingUrl(audioPath));
    const fail = () => {
      if (player.current === audio) {
        player.current = null;
        setIsPlaying(false);
        setFailed(true);
        clearPlaybackCoordinator(stopRef.current);
      }
    };
    audio.onended = () => {
      if (player.current === audio) {
        player.current = null;
        setIsPlaying(false);
        clearPlaybackCoordinator(stopRef.current);
      }
    };
    audio.onerror = fail;
    player.current = audio;
    setFailed(false);
    setIsPlaying(true);
    void audio.play().catch(fail);
  }

  return (
    <div className="flex flex-row-reverse items-center gap-2 text-xs">
      <button
        type="button"
        onClick={isPlaying ? stop : play}
        aria-label={isPlaying ? "Stop replay" : "Replay recording"}
        title={isPlaying ? "Stop replay" : "Replay recording"}
        className={`inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-full transition hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-slate-300 ${
          isPlaying
            ? "text-slate-600 hover:text-slate-800"
            : "text-slate-400 hover:text-slate-600"
        }`}
      >
        {isPlaying ? (
          <svg
            aria-hidden="true"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
            className="h-3.5 w-3.5"
          >
            <rect x="6" y="6" width="12" height="12" rx="2" />
          </svg>
        ) : (
          <svg
            aria-hidden="true"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
            className="h-4 w-4"
          >
            <polygon points="6 4 20 12 6 20 6 4" />
          </svg>
        )}
      </button>
      {failed && (
        <span role="status" className="text-slate-500">
          Recording unavailable
        </span>
      )}
    </div>
  );
}
