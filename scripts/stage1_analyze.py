#!/usr/bin/env python3
"""Reusable Stage 1 analysis script for local video editing.

Read-only on RAW/ inputs. Writes transcripts, silence analysis,
repetition hints, and sync offset report into transcript/.

Usage example:
    uv run --python .venv/bin/python scripts/stage1_analyze.py \
        --audio "raw/Parte 1.mp3" "raw/Parte 2.mp3" "raw/Parte 3.mp3" \
        --video "raw/Video.mov" \
        --model small \
        --language es
"""

from __future__ import annotations

import argparse
import difflib
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np


def run_cmd(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, capture_output=True, text=True, check=False)


def probe_media(path: Path) -> dict[str, Any]:
    res = run_cmd(
        [
            "ffprobe",
            "-v",
            "quiet",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(path),
        ]
    )
    if res.returncode != 0:
        raise RuntimeError(f"ffprobe failed for {path}: {res.stderr}")
    data = json.loads(res.stdout)
    fmt = data.get("format", {})
    streams = data.get("streams", [])

    video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)

    def parse_fps(raw: str | None) -> float | None:
        if not raw or raw == "0/0":
            return None
        if "/" in raw:
            num, den = raw.split("/", 1)
            den_f = float(den)
            return float(num) / den_f if den_f else None
        return float(raw)

    return {
        "file": str(path),
        "duration": float(fmt.get("duration", 0.0)),
        "size_bytes": int(fmt.get("size", 0)),
        "bit_rate": int(fmt.get("bit_rate", 0)) if fmt.get("bit_rate") else None,
        "has_video": video_stream is not None,
        "has_audio": audio_stream is not None,
        "video": (
            {
                "codec": video_stream.get("codec_name"),
                "width": video_stream.get("width"),
                "height": video_stream.get("height"),
                "r_frame_rate": video_stream.get("r_frame_rate"),
                "avg_frame_rate": video_stream.get("avg_frame_rate"),
                "avg_fps": parse_fps(video_stream.get("avg_frame_rate")),
                "r_fps": parse_fps(video_stream.get("r_frame_rate")),
            }
            if video_stream
            else None
        ),
        "audio": (
            {
                "codec": audio_stream.get("codec_name"),
                "sample_rate": int(audio_stream.get("sample_rate", 0)),
                "channels": int(audio_stream.get("channels", 0)),
                "channel_layout": audio_stream.get("channel_layout"),
            }
            if audio_stream
            else None
        ),
    }


def detect_silences_ffmpeg(
    path: Path, noise_db: float = -35.0, min_duration: float = 0.4
) -> list[dict[str, float]]:
    res = run_cmd(
        [
            "ffmpeg",
            "-hide_banner",
            "-nostats",
            "-i",
            str(path),
            "-af",
            f"silencedetect=noise={noise_db}dB:d={min_duration}",
            "-f",
            "null",
            "-",
        ]
    )
    stderr = res.stderr
    starts: list[float] = []
    silences: list[dict[str, float]] = []
    duration = probe_media(path)["duration"]

    for line in stderr.splitlines():
        m_start = re.search(r"silence_start:\s*([0-9.]+)", line)
        if m_start:
            starts.append(float(m_start.group(1)))
        m_end = re.search(
            r"silence_end:\s*([0-9.]+)\s*\|\s*silence_duration:\s*([0-9.]+)", line
        )
        if m_end:
            end_t = float(m_end.group(1))
            dur = float(m_end.group(2))
            start_t = starts.pop(0) if starts else max(0.0, end_t - dur)
            silences.append(
                {
                    "start": round(start_t, 3),
                    "end": round(end_t, 3),
                    "duration": round(dur, 3),
                }
            )

    if starts:
        start_t = starts[0]
        if duration > start_t:
            silences.append(
                {
                    "start": round(start_t, 3),
                    "end": round(duration, 3),
                    "duration": round(duration - start_t, 3),
                }
            )
    return silences


def load_pcm_mono(path: Path, sample_rate: int = 16000) -> np.ndarray:
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(path),
        "-ac",
        "1",
        "-ar",
        str(sample_rate),
        "-f",
        "f32le",
        "-",
    ]
    res = subprocess.run(cmd, capture_output=True, check=False)
    if res.returncode != 0:
        raise RuntimeError(f"PCM decode failed for {path}: {res.stderr.decode(errors='ignore')}")
    return np.frombuffer(res.stdout, dtype=np.float32)


def refine_cut_points_with_waveform(
    samples: np.ndarray,
    sample_rate: int,
    silences: list[dict[str, float]],
    pad_sec: float = 0.08,
    min_keep_gap: float = 0.12,
    duration: float = 0.0,
) -> list[dict[str, Any]]:
    """Convert raw silence intervals into waveform-snapped discard intervals.

    Keeps `pad_sec` of natural margin on each side of speech so syllables
    are never clipped. Only discards a silence if the trimmed interior is
    >= `min_keep_gap` seconds.
    """
    refined: list[dict[str, Any]] = []
    win = max(1, int(sample_rate * 0.01))  # 10 ms RMS window

    for s in silences:
        raw_start = s["start"]
        raw_end = s["end"]
        is_leading = raw_start <= 0.05
        is_trailing = raw_end >= max(0.0, duration - 0.05)

        cut_start = raw_start if is_leading else raw_start + pad_sec
        cut_end = raw_end if is_trailing else raw_end - pad_sec

        if cut_end - cut_start < min_keep_gap:
            continue

        # Snap cut_start/cut_end slightly toward minimum RMS energy inside +/- 30ms
        def snap_low_energy(t_sec: float) -> float:
            center = int(t_sec * sample_rate)
            radius = int(0.03 * sample_rate)
            lo = max(0, center - radius)
            hi = min(len(samples), center + radius)
            if hi - lo <= win:
                return t_sec
            best_pos = center
            best_rms = float("inf")
            for pos in range(lo, hi - win, max(1, win // 2)):
                chunk = samples[pos : pos + win]
                rms = float(np.sqrt(np.mean(chunk * chunk) + 1e-12))
                if rms < best_rms:
                    best_rms = rms
                    best_pos = pos + win // 2
            return round(best_pos / sample_rate, 3)

        snapped_start = 0.0 if is_leading else snap_low_energy(cut_start)
        snapped_end = round(duration, 3) if is_trailing else snap_low_energy(cut_end)

        if snapped_end - snapped_start >= min_keep_gap:
            kind = "leading_silence" if is_leading else ("trailing_silence" if is_trailing else "internal_silence")
            refined.append(
                {
                    "type": kind,
                    "raw_start": raw_start,
                    "raw_end": raw_end,
                    "cut_start": snapped_start,
                    "cut_end": snapped_end,
                    "cut_duration": round(snapped_end - snapped_start, 3),
                }
            )
    return refined


def compute_sync_offset(
    ref_audio_path: Path, video_path: Path, sample_rate: int = 8000
) -> dict[str, Any]:
    vid_meta = probe_media(video_path)
    if not vid_meta["has_audio"]:
        return {
            "status": "manual_sync_required",
            "reason": f"{video_path} does not contain an audio stream.",
            "offset_seconds": None,
            "offset_ms": None,
        }

    ref = load_pcm_mono(ref_audio_path, sample_rate=sample_rate)
    vid = load_pcm_mono(video_path, sample_rate=sample_rate)
    if len(ref) == 0 or len(vid) == 0:
        return {
            "status": "manual_sync_required",
            "reason": "One of the audio tracks decoded to empty samples.",
            "offset_seconds": None,
            "offset_ms": None,
        }

    ref = ref - np.mean(ref)
    vid = vid - np.mean(vid)

    n = 1 << (len(ref) + len(vid) - 1).bit_length()
    corr = np.fft.irfft(np.fft.rfft(vid, n) * np.conj(np.fft.rfft(ref, n)), n)
    # Rearrange so lag=0 is at center
    max_idx = int(np.argmax(corr))
    lag_samples = max_idx if max_idx <= n // 2 else max_idx - n
    offset_sec = lag_samples / sample_rate
    denom = float(np.linalg.norm(ref) * np.linalg.norm(vid) + 1e-12)
    confidence = float(corr[max_idx] / denom)

    return {
        "status": "auto_detected",
        "offset_seconds": round(offset_sec, 4),
        "offset_ms": round(offset_sec * 1000.0, 1),
        "confidence": round(confidence, 4),
    }


def normalize_text(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^\wáéíóúüñ]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def detect_repetitions(
    all_segments: list[dict[str, Any]], similarity_threshold: float = 0.72
) -> list[dict[str, Any]]:
    hints: list[dict[str, Any]] = []
    # Check adjacent / nearby segments for repeated takes or restarted sentences
    for i in range(len(all_segments)):
        a_norm = normalize_text(all_segments[i]["text"])
        if len(a_norm.split()) < 3:
            continue
        for j in range(i + 1, min(len(all_segments), i + 5)):
            b_norm = normalize_text(all_segments[j]["text"])
            if len(b_norm.split()) < 3:
                continue
            ratio = difflib.SequenceMatcher(None, a_norm, b_norm).ratio()
            prefix_match = (
                len(a_norm.split()) >= 3
                and len(b_norm.split()) >= 3
                and a_norm.split()[:3] == b_norm.split()[:3]
            )
            if ratio >= similarity_threshold or prefix_match:
                hints.append(
                    {
                        "earlier": {
                            "file": all_segments[i]["file"],
                            "start": all_segments[i]["start"],
                            "end": all_segments[i]["end"],
                            "timeline_start": all_segments[i]["timeline_start"],
                            "timeline_end": all_segments[i]["timeline_end"],
                            "text": all_segments[i]["text"],
                        },
                        "later": {
                            "file": all_segments[j]["file"],
                            "start": all_segments[j]["start"],
                            "end": all_segments[j]["end"],
                            "timeline_start": all_segments[j]["timeline_start"],
                            "timeline_end": all_segments[j]["timeline_end"],
                            "text": all_segments[j]["text"],
                        },
                        "similarity": round(ratio, 3),
                        "prefix_match": prefix_match,
                    }
                )
    return hints


def format_ts(seconds: float) -> str:
    mins = int(seconds // 60)
    secs = seconds - mins * 60
    return f"{mins:02d}:{secs:06.3f}"


def main() -> int:
    parser = argparse.ArgumentParser(description="Stage 1 audio/video analyzer")
    parser.add_argument("--audio", nargs="+", required=True, help="Ordered voice audio files")
    parser.add_argument("--video", default=None, help="Optional main video file")
    parser.add_argument("--out-dir", default="transcript", help="Output directory")
    parser.add_argument("--model", default="small", help="faster-whisper model name")
    parser.add_argument("--language", default="es", help="Language code")
    parser.add_argument("--noise-db", type=float, default=-35.0, help="Silence threshold in dB")
    parser.add_argument("--min-silence", type=float, default=0.4, help="Min silence duration (s)")
    parser.add_argument("--pad", type=float, default=0.08, help="Waveform safety padding (s)")
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    audio_paths = [Path(p) for p in args.audio]
    for p in audio_paths:
        if not p.exists():
            print(f"ERROR: Audio file not found: {p}", file=sys.stderr)
            return 1

    video_path = Path(args.video) if args.video else None
    if video_path and not video_path.exists():
        print(f"ERROR: Video file not found: {video_path}", file=sys.stderr)
        return 1

    print("1/4 Probing metadata with ffprobe...", flush=True)
    audio_metas = [probe_media(p) for p in audio_paths]
    video_meta = probe_media(video_path) if video_path else None

    print(f"2/4 Loading faster-whisper model '{args.model}'...", flush=True)
    from faster_whisper import WhisperModel

    model = WhisperModel(args.model, device="cpu", compute_type="int8")

    timeline_cursor = 0.0
    parts: list[dict[str, Any]] = []
    all_segments: list[dict[str, Any]] = []
    total_raw_duration = 0.0
    total_cut_duration = 0.0

    print("3/4 Transcribing and analyzing waveform silences...", flush=True)
    for idx, (p, meta) in enumerate(zip(audio_paths, audio_metas), start=1):
        print(f"  - [{idx}/{len(audio_paths)}] {p} ({meta['duration']:.3f}s)", flush=True)
        samples = load_pcm_mono(p, sample_rate=16000)
        seg_iter, info = model.transcribe(
            samples,
            language=args.language,
            word_timestamps=True,
            vad_filter=False,
            beam_size=5,
        )
        segments: list[dict[str, Any]] = []
        for s in seg_iter:
            words = [
                {
                    "word": w.word,
                    "start": round(w.start, 3),
                    "end": round(w.end, 3),
                    "prob": round(w.probability, 3),
                }
                for w in (s.words or [])
            ]
            seg_obj = {
                "file": str(p),
                "start": round(s.start, 3),
                "end": round(s.end, 3),
                "timeline_start": round(timeline_cursor + s.start, 3),
                "timeline_end": round(timeline_cursor + s.end, 3),
                "text": s.text.strip(),
                "words": words,
            }
            segments.append(seg_obj)
            all_segments.append(seg_obj)

        raw_silences = detect_silences_ffmpeg(
            p, noise_db=args.noise_db, min_duration=args.min_silence
        )
        refined_cuts = refine_cut_points_with_waveform(
            samples,
            sample_rate=16000,
            silences=raw_silences,
            pad_sec=args.pad,
            min_keep_gap=0.12,
            duration=meta["duration"],
        )
        part_cut_total = round(sum(c["cut_duration"] for c in refined_cuts), 3)
        total_raw_duration += meta["duration"]
        total_cut_duration += part_cut_total

        parts.append(
            {
                "order": idx,
                "file": str(p),
                "metadata": meta,
                "timeline_offset": round(timeline_cursor, 3),
                "detected_language": info.language,
                "language_probability": round(info.language_probability, 4),
                "segments": segments,
                "raw_silences": raw_silences,
                "refined_silence_cuts": refined_cuts,
                "total_silence_cut_sec": part_cut_total,
                "estimated_clean_duration_sec": round(meta["duration"] - part_cut_total, 3),
            }
        )
        timeline_cursor += meta["duration"]

    repetition_hints = detect_repetitions(all_segments)

    print("4/4 Checking audio-video sync offset...", flush=True)
    sync_report = (
        compute_sync_offset(audio_paths[0], video_path)
        if video_path
        else {"status": "no_video_provided"}
    )

    result = {
        "model": args.model,
        "language": args.language,
        "noise_db": args.noise_db,
        "min_silence_sec": args.min_silence,
        "waveform_pad_sec": args.pad,
        "video_metadata": video_meta,
        "sync_offset": sync_report,
        "total_audio_raw_duration_sec": round(total_raw_duration, 3),
        "total_silence_cut_sec": round(total_cut_duration, 3),
        "estimated_audio_clean_duration_sec": round(total_raw_duration - total_cut_duration, 3),
        "parts": parts,
        "repetition_hints": repetition_hints,
    }

    json_path = out_dir / "stage1_analysis.json"
    json_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    # Compact markdown summary
    md_lines = [
        "# Transcripción compacta y análisis Etapa 1",
        "",
        f"- **Modelo:** `faster-whisper` (`{args.model}`, idioma `{args.language}`)",
        f"- **Duración original total de voz:** `{total_raw_duration:.3f}s` ({format_ts(total_raw_duration)})",
        f"- **Silencios recortables propuestos:** `{total_cut_duration:.3f}s`",
        f"- **Duración estimada tras quitar silencios:** `{total_raw_duration - total_cut_duration:.3f}s` ({format_ts(total_raw_duration - total_cut_duration)})",
    ]
    if video_meta:
        md_lines.append(
            f"- **Video principal:** `{video_meta['file']}` — `{video_meta['duration']:.3f}s` ({format_ts(video_meta['duration'])}), audio guía: `{'sí' if video_meta['has_audio'] else 'NO'}`"
        )
    md_lines.append(f"- **Sincronización:** `{sync_report['status']}`")
    if sync_report.get("offset_seconds") is not None:
        md_lines.append(
            f"  - Offset detectado: `{sync_report['offset_seconds']}s` (`{sync_report['offset_ms']} ms`, confianza `{sync_report.get('confidence')}`)"
        )
    elif sync_report.get("reason"):
        md_lines.append(f"  - Motivo: {sync_report['reason']}")

    md_lines.append("")
    for part in parts:
        md_lines.append(f"## {part['order']}. `{part['file']}` (offset secuencia: `{format_ts(part['timeline_offset'])}`)")
        md_lines.append(
            f"Duración: `{part['metadata']['duration']:.3f}s` → estimada sin silencios: `{part['estimated_clean_duration_sec']:.3f}s`"
        )
        md_lines.append("")
        for seg in part["segments"]:
            md_lines.append(
                f"- `[{format_ts(seg['timeline_start'])} → {format_ts(seg['timeline_end'])}]` "
                f"(clip `{seg['start']:.2f}s–{seg['end']:.2f}s`): {seg['text']}"
            )
        if part["refined_silence_cuts"]:
            md_lines.append("")
            md_lines.append("**Silencios recortables (ajustados a forma de onda):**")
            for c in part["refined_silence_cuts"]:
                md_lines.append(
                    f"- `{c['type']}`: clip `{c['cut_start']:.3f}s–{c['cut_end']:.3f}s` (`-{c['cut_duration']:.3f}s`, silencio bruto `{c['raw_start']:.3f}s–{c['raw_end']:.3f}s`)"
                )
        md_lines.append("")

    if repetition_hints:
        md_lines.append("## Posibles repeticiones / tomas duplicadas")
        for h in repetition_hints:
            md_lines.append(
                f"- Similitud `{h['similarity']}` (prefijo igual: `{h['prefix_match']}`):"
                f"\n  - Antes `[{format_ts(h['earlier']['timeline_start'])}]`: \"{h['earlier']['text']}\""
                f"\n  - Después `[{format_ts(h['later']['timeline_start'])}]`: \"{h['later']['text']}\""
            )

    md_path = out_dir / "stage1_compact.md"
    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    print(f"Done! Saved:\n  - {json_path}\n  - {md_path}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
