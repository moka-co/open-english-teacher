import { useEffect, useRef } from "react";

interface RecordingShortcutOptions {
  enabled: boolean;
  isRecording: boolean;
  toggle: () => void;
  cancel: () => void;
}

/** Alt+R starts or stops a recording, Escape discards it. */
export function useRecordingShortcut(options: RecordingShortcutOptions) {
  const optionsRef = useRef(options);
  optionsRef.current = options;

  useEffect(() => {
    function handleKeyDown(event: KeyboardEvent) {
      const { enabled, isRecording, toggle, cancel } = optionsRef.current;
      if (event.key === "Escape" && isRecording) {
        cancel();
        return;
      }
      // AltGr arrives as Ctrl+Alt on Windows and types characters, so leave it alone.
      const isShortcut = event.code === "KeyR" && event.altKey && !event.ctrlKey && !event.metaKey;
      if (isShortcut && enabled && !event.repeat) {
        event.preventDefault();
        toggle();
      }
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, []);
}
