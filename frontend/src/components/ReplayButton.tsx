import { useEffect, useRef, useState } from "react";

interface ReplayButtonProps {
  audioPath: string;
}

// Only one recording plays at a time.
let stopCurrent: (() => void) | null = null;

function recordingUrl(audioPath: string) {
  return `/api/voice/recordings/${encodeURIComponent(audioPath.replace(/^audio\//, ""))}`;
}

export function ReplayButton({ audioPath }: ReplayButtonProps) {
  const [isPlaying, setIsPlaying] = useState(false);
  const [failed, setFailed] = useState(false);
  const player = useRef<HTMLAudioElement | null>(null);

  function stop() {
    player.current?.pause();
    player.current = null;
    setIsPlaying(false);
  }

  // Stop the sound if the message leaves the screen, e.g. on switching chats.
  useEffect(() => () => player.current?.pause(), []);

  function play() {
    stopCurrent?.();
    const audio = new Audio(recordingUrl(audioPath));
    const fail = () => {
      if (player.current === audio) {
        player.current = null;
        setIsPlaying(false);
        setFailed(true);
      }
    };
    audio.onended = () => setIsPlaying(false);
    audio.onerror = fail;
    player.current = audio;
    stopCurrent = stop;
    setFailed(false);
    setIsPlaying(true);
    void audio.play().catch(fail);
  }

  return (
    <div className="mt-1 flex items-center gap-2 text-xs">
      <button
        type="button"
        onClick={isPlaying ? stop : play}
        aria-label={isPlaying ? "Stop replay" : "Replay recording"}
        className="rounded-full border border-blue-200 bg-blue-50 px-3 py-1 font-medium text-blue-700 hover:bg-blue-100"
      >
        {isPlaying ? "■ Stop" : "▶ Replay"}
      </button>
      {failed && (
        <span role="status" className="text-slate-500">
          Recording unavailable
        </span>
      )}
    </div>
  );
}
