import { useExclusivePlayer } from "../audio/playbackCoordinator";
import { PlayIcon, StopIcon } from "./icons";

export function ReplayButton({ audioPath }: { audioPath: string }) {
  const { activeKey, failed, toggle } = useExclusivePlayer();
  const isPlaying = activeKey !== null;
  const label = isPlaying ? "Stop replay" : "Replay recording";
  const fileName = encodeURIComponent(audioPath.replace(/^audio\//, ""));

  return (
    <div className="flex flex-row-reverse items-center gap-2 text-xs">
      <button
        type="button"
        onClick={() => toggle(`/api/voice/recordings/${fileName}`, "recording")}
        aria-label={label}
        title={label}
        className={`inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-full transition hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-slate-300 ${
          isPlaying
            ? "text-slate-600 hover:text-slate-800"
            : "text-slate-400 hover:text-slate-600"
        }`}
      >
        {isPlaying ? <StopIcon /> : <PlayIcon className="h-4 w-4" />}
      </button>
      {failed && (
        <span role="status" className="text-slate-500">
          Recording unavailable
        </span>
      )}
    </div>
  );
}
