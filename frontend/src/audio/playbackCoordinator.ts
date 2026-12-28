import { useCallback, useEffect, useRef, useState } from "react";

// Global audio playback coordination so only one clip (recording or TTS example) plays at once.
let activeStop: (() => void) | null = null;

export function resetPlaybackCoordinator(): void {
  activeStop = null;
}

/** Plays one clip at a time; `activeKey` identifies the active clip and `loadingKey` identifies buffering before playback starts. */
export function useExclusivePlayer() {
  const [activeKey, setActiveKey] = useState<string | null>(null);
  const [loadingKey, setLoadingKey] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);
  const player = useRef<HTMLAudioElement | null>(null);

  const stop = useCallback(() => {
    player.current?.pause();
    player.current = null;
    setActiveKey(null);
    setLoadingKey(null);
  }, []);

  // Stop the sound if the message leaves the screen, e.g. on switching chats.
  useEffect(() => stop, [stop]);

  function toggle(url: string, key: string) {
    if (activeKey === key) {
      stop();
      return;
    }
    activeStop?.();
    activeStop = stop;
    const audio = new Audio(url);
    const finish = (hasFailed: boolean) => {
      if (player.current === audio) {
        player.current = null;
        setActiveKey(null);
        setLoadingKey(null);
        setFailed(hasFailed);
      }
    };
    audio.onplaying = () => {
      if (player.current === audio) {
        setLoadingKey(null);
      }
    };
    audio.onended = () => finish(false);
    audio.onerror = () => finish(true);
    player.current = audio;
    setFailed(false);
    setActiveKey(key);
    setLoadingKey(key);
    void audio.play().catch(() => finish(true));
  }

  return { activeKey, loadingKey, failed, toggle };
}
