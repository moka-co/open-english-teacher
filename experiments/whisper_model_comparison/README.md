# Whisper `base` or `small` for the transcript preview?

The chat shows the student's words while the tutor is still thinking. That preview is made on this computer by Whisper (`voice/transcription.py`). Which model is fast enough without misleading the student?

## Reproduce

With `.venv` active and `requirements-phonetic.txt` installed, from the project root:

```bash
python experiments/whisper_model_comparison/compare_whisper_models.py
```

It uses your latest 6 recordings in `data/audio/`. Recordings are not in git, so your numbers and texts will differ. You can also pass WAV files, or other models with `--models`.

## Result (2026-12-21)

CPU only, `int8`, AMD processor with 12 logical cores. 6 recordings of 4.6 to 11 seconds from one Italian speaker: 5 in English, 1 in Italian.

| Model | Download | Average time, run 1 | Average time, run 2 | English clips with wrong words |
| --- | --- | --- | --- | --- |
| `base` | about 145 MB | 2.5 s | 2.0 s | 3 of 5 |
| `small` | about 480 MB | 7.6 s | 6.8 s | 0 of 5 |

What `base` got wrong:

| `small` wrote | `base` wrote |
| --- | --- |
| I really enjoy reading books | I read you enjoy reading books |
| reading books | reading books, reading (and labelled the clip as Latin) |
| I live in a lively town | I lived in a lively town |

## Decision

Keep `small`. A wrong word in the preview looks like a pronunciation mistake to the student.

## Limits

- Very small sample: one speaker, one computer.
- "Wrong" means different from the practice sentence being read. Nobody checked the audio by ear, so some differences may be what was really said.
- Times vary between runs, and do not include loading the model.
- `small` is above the 3 second latency target.
