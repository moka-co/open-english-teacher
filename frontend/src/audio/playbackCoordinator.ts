// Global audio playback coordination so only one clip (recording or TTS example) plays at once.
let activeStop: (() => void) | null = null;

export function startExclusivePlayback(stopFn: () => void): void {
  if (activeStop) {
    activeStop();
  }
  activeStop = stopFn;
}

export function clearPlaybackCoordinator(stopFn: () => void): void {
  if (activeStop === stopFn) {
    activeStop = null;
  }
}

export function resetPlaybackCoordinator(): void {
  activeStop = null;
}
