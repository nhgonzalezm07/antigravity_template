#!/usr/bin/env python3
"""Reusable DaVinci Resolve FCP7 XML (xmeml v5) timeline builder.

Keeps RAW/ clips completely untouched and places:
  - V1: Main video clip retimed to match the clean voice duration
  - V2: Transparent PNG overlay graphics on separate track
  - A1: Ordered voice clips sliced to remove approved silence intervals
  - A2: Background music bed trimmed with volume gain and fade keyframes
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any
from xml.dom import minidom


def sec_to_frames(sec: float, fps: int) -> int:
    return int(round(sec * fps))


def file_url(path: Path) -> str:
    return "file://localhost" + urllib.parse.quote(str(path.resolve()))


def db_to_linear(db: float) -> float:
    return round(math.pow(10.0, db / 20.0), 6)


def probe_duration(path: Path) -> float:
    res = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return float(res.stdout.strip())


def keep_intervals_from_cuts(duration: float, cuts: list[dict[str, Any]]) -> list[tuple[float, float]]:
    if not cuts:
        return [(0.0, duration)]
    sorted_cuts = sorted(cuts, key=lambda c: c["cut_start"])
    keeps: list[tuple[float, float]] = []
    cursor = 0.0
    for c in sorted_cuts:
        cs = max(0.0, float(c["cut_start"]))
        ce = min(duration, float(c["cut_end"]))
        if cs > cursor + 0.02:
            keeps.append((round(cursor, 3), round(cs, 3)))
        cursor = max(cursor, ce)
    if duration > cursor + 0.02:
        keeps.append((round(cursor, 3), round(duration, 3)))
    return keeps


def add_rate(parent: ET.Element, timebase: int) -> None:
    rate = ET.SubElement(parent, "rate")
    ET.SubElement(rate, "timebase").text = str(timebase)
    ET.SubElement(rate, "ntsc").text = "FALSE"


def add_video_file_def(
    parent: ET.Element,
    file_id: str,
    path: Path,
    duration_frames: int,
    timebase: int,
    width: int,
    height: int,
    defined_ids: set[str],
) -> None:
    f = ET.SubElement(parent, "file", id=file_id)
    if file_id in defined_ids:
        return
    defined_ids.add(file_id)
    ET.SubElement(f, "name").text = path.name
    ET.SubElement(f, "pathurl").text = file_url(path)
    add_rate(f, timebase)
    ET.SubElement(f, "duration").text = str(duration_frames)
    media = ET.SubElement(f, "media")
    v = ET.SubElement(media, "video")
    sc = ET.SubElement(v, "samplecharacteristics")
    add_rate(sc, timebase)
    ET.SubElement(sc, "width").text = str(width)
    ET.SubElement(sc, "height").text = str(height)
    ET.SubElement(sc, "pixelaspectratio").text = "square"
    ET.SubElement(sc, "fielddominance").text = "none"


def add_audio_file_def(
    parent: ET.Element,
    file_id: str,
    path: Path,
    duration_frames: int,
    timebase: int,
    sample_rate: int,
    channels: int,
    defined_ids: set[str],
) -> None:
    f = ET.SubElement(parent, "file", id=file_id)
    if file_id in defined_ids:
        return
    defined_ids.add(file_id)
    ET.SubElement(f, "name").text = path.name
    ET.SubElement(f, "pathurl").text = file_url(path)
    add_rate(f, timebase)
    ET.SubElement(f, "duration").text = str(duration_frames)
    media = ET.SubElement(f, "media")
    a = ET.SubElement(media, "audio")
    sc = ET.SubElement(a, "samplecharacteristics")
    ET.SubElement(sc, "depth").text = "16"
    ET.SubElement(sc, "samplerate").text = str(sample_rate)
    ET.SubElement(a, "channelcount").text = str(channels)


def add_speed_filter(clipitem: ET.Element, speed_pct: float, total_src_frames: int) -> None:
    flt = ET.SubElement(clipitem, "filter")
    eff = ET.SubElement(flt, "effect")
    ET.SubElement(eff, "name").text = "Time Remap"
    ET.SubElement(eff, "effectid").text = "timeremap"
    ET.SubElement(eff, "effectcategory").text = "motion"
    ET.SubElement(eff, "effecttype").text = "motion"
    ET.SubElement(eff, "mediatype").text = "video"

    p_speed = ET.SubElement(eff, "parameter")
    ET.SubElement(p_speed, "parameterid").text = "speed"
    ET.SubElement(p_speed, "name").text = "speed"
    ET.SubElement(p_speed, "valuemin").text = "-100000"
    ET.SubElement(p_speed, "valuemax").text = "100000"
    ET.SubElement(p_speed, "value").text = f"{speed_pct:.4f}"

    p_rev = ET.SubElement(eff, "parameter")
    ET.SubElement(p_rev, "parameterid").text = "reverse"
    ET.SubElement(p_rev, "name").text = "reverse"
    ET.SubElement(p_rev, "value").text = "FALSE"

    p_blend = ET.SubElement(eff, "parameter")
    ET.SubElement(p_blend, "parameterid").text = "frameblending"
    ET.SubElement(p_blend, "name").text = "frameblending"
    ET.SubElement(p_blend, "value").text = "FALSE"

    p_graph = ET.SubElement(eff, "parameter")
    ET.SubElement(p_graph, "parameterid").text = "graphdict"
    ET.SubElement(p_graph, "name").text = "graphdict"
    ET.SubElement(p_graph, "valuemin").text = "0"
    ET.SubElement(p_graph, "valuemax").text = str(total_src_frames)


def add_audio_levels_filter(
    clipitem: ET.Element,
    base_gain: float,
    total_frames: int,
    fade_in_frames: int = 0,
    fade_out_frames: int = 0,
) -> None:
    flt = ET.SubElement(clipitem, "filter")
    eff = ET.SubElement(flt, "effect")
    ET.SubElement(eff, "name").text = "Audio Levels"
    ET.SubElement(eff, "effectid").text = "audiolevels"
    ET.SubElement(eff, "effectcategory").text = "audiolevels"
    ET.SubElement(eff, "effecttype").text = "audiolevels"
    ET.SubElement(eff, "mediatype").text = "audio"

    param = ET.SubElement(eff, "parameter")
    ET.SubElement(param, "parameterid").text = "level"
    ET.SubElement(param, "name").text = "Level"
    ET.SubElement(param, "valuemin").text = "0"
    ET.SubElement(param, "valuemax").text = "3.98109"
    ET.SubElement(param, "value").text = f"{base_gain:.6f}"

    if fade_in_frames > 0 or fade_out_frames > 0:
        points: list[tuple[int, float]] = []
        if fade_in_frames > 0:
            points.append((0, 0.0))
            points.append((fade_in_frames, base_gain))
        else:
            points.append((0, base_gain))
        if fade_out_frames > 0:
            fade_start = max(fade_in_frames, total_frames - fade_out_frames)
            points.append((fade_start, base_gain))
            points.append((total_frames, 0.0))
        else:
            points.append((total_frames, base_gain))
        for when, val in points:
            kf = ET.SubElement(param, "keyframe")
            ET.SubElement(kf, "when").text = str(when)
            ET.SubElement(kf, "value").text = f"{val:.6f}"


def main() -> int:
    parser = argparse.ArgumentParser(description="Build DaVinci Resolve FCP7 XML")
    parser.add_argument("--analysis", default="transcript/stage1_analysis.json")
    parser.add_argument("--overlays", default="assets/overlays/overlays_spec.json")
    parser.add_argument("--music", default="raw/Fondo.mp3")
    parser.add_argument("--music-db", type=float, default=-21.0)
    parser.add_argument("--fade-in", type=float, default=0.5)
    parser.add_argument("--fade-out", type=float, default=2.0)
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--name", default="Blue_BBVA_Edit")
    parser.add_argument("--out", default="xml/blue_bbva_edit.xml")
    args = parser.parse_args()

    analysis = json.loads(Path(args.analysis).read_text(encoding="utf-8"))
    overlays_spec = json.loads(Path(args.overlays).read_text(encoding="utf-8")) if Path(args.overlays).exists() else {"overlays": []}

    fps = args.fps
    vid_meta = analysis["video_metadata"]
    vid_path = Path(vid_meta["file"])
    width = int(vid_meta["video"]["width"])
    height = int(vid_meta["video"]["height"])
    vid_raw_dur = float(vid_meta["duration"])
    vid_raw_frames = sec_to_frames(vid_raw_dur, fps)

    # Calculate exact clean timeline duration from kept voice intervals
    voice_clips: list[dict[str, Any]] = []
    tl_cursor = 0
    for idx, part in enumerate(analysis["parts"], start=1):
        p_path = Path(part["file"])
        p_dur = float(part["metadata"]["duration"])
        p_sr = int(part["metadata"]["audio"]["sample_rate"])
        p_ch = int(part["metadata"]["audio"]["channels"])
        p_dur_frames = sec_to_frames(p_dur, fps)
        keeps = keep_intervals_from_cuts(p_dur, part["refined_silence_cuts"])
        for seg_idx, (ks, ke) in enumerate(keeps, start=1):
            in_f = sec_to_frames(ks, fps)
            out_f = sec_to_frames(ke, fps)
            dur_f = out_f - in_f
            if dur_f <= 0:
                continue
            voice_clips.append(
                {
                    "file_id": f"file-voice-{idx}",
                    "clip_id": f"clip-voice-{idx}-{seg_idx}",
                    "path": p_path,
                    "file_dur_frames": p_dur_frames,
                    "sample_rate": p_sr,
                    "channels": p_ch,
                    "in_f": in_f,
                    "out_f": out_f,
                    "start_f": tl_cursor,
                    "end_f": tl_cursor + dur_f,
                }
            )
            tl_cursor += dur_f

    total_frames = tl_cursor
    total_sec = total_frames / fps
    speed_factor = vid_raw_dur / total_sec
    speed_pct = speed_factor * 100.0

    music_path = Path(args.music)
    music_dur = probe_duration(music_path)
    music_dur_frames = sec_to_frames(music_dur, fps)

    root = ET.Element("xmeml", version="5")
    seq = ET.SubElement(root, "sequence", id="sequence-1")
    ET.SubElement(seq, "name").text = args.name
    ET.SubElement(seq, "duration").text = str(total_frames)
    add_rate(seq, fps)

    tc = ET.SubElement(seq, "timecode")
    add_rate(tc, fps)
    ET.SubElement(tc, "string").text = "01:00:00:00"
    ET.SubElement(tc, "frame").text = str(3600 * fps)
    ET.SubElement(tc, "displayformat").text = "NDF"

    media = ET.SubElement(seq, "media")
    defined_ids: set[str] = set()

    # VIDEO SECTION
    video = ET.SubElement(media, "video")
    vfmt = ET.SubElement(video, "format")
    vsc = ET.SubElement(vfmt, "samplecharacteristics")
    add_rate(vsc, fps)
    ET.SubElement(vsc, "width").text = str(width)
    ET.SubElement(vsc, "height").text = str(height)
    ET.SubElement(vsc, "pixelaspectratio").text = "square"
    ET.SubElement(vsc, "fielddominance").text = "none"

    # Track V1: Raw video retimed to clean audio duration
    v1 = ET.SubElement(video, "track")
    ET.SubElement(v1, "enabled").text = "TRUE"
    ET.SubElement(v1, "locked").text = "FALSE"
    v_clip = ET.SubElement(v1, "clipitem", id="clip-video-main")
    ET.SubElement(v_clip, "name").text = f"{vid_path.name} ({speed_pct:.2f}%)"
    ET.SubElement(v_clip, "enabled").text = "TRUE"
    ET.SubElement(v_clip, "duration").text = str(vid_raw_frames)
    add_rate(v_clip, fps)
    ET.SubElement(v_clip, "start").text = "0"
    ET.SubElement(v_clip, "end").text = str(total_frames)
    ET.SubElement(v_clip, "in").text = "0"
    ET.SubElement(v_clip, "out").text = str(vid_raw_frames)
    add_video_file_def(v_clip, "file-video-main", vid_path, vid_raw_frames, fps, width, height, defined_ids)
    add_speed_filter(v_clip, speed_pct, vid_raw_frames)

    # Track V2: Transparent PNG overlays
    v2 = ET.SubElement(video, "track")
    ET.SubElement(v2, "enabled").text = "TRUE"
    ET.SubElement(v2, "locked").text = "FALSE"
    for i, ov in enumerate(overlays_spec.get("overlays", []), start=1):
        ov_path = Path(ov["file"])
        start_f = sec_to_frames(float(ov["start_sec"]), fps)
        end_f = min(total_frames, sec_to_frames(float(ov["end_sec"]), fps))
        dur_f = end_f - start_f
        if dur_f <= 0 or not ov_path.exists():
            continue
        ov_clip = ET.SubElement(v2, "clipitem", id=f"clip-overlay-{i}")
        ET.SubElement(ov_clip, "name").text = ov["id"]
        ET.SubElement(ov_clip, "enabled").text = "TRUE"
        ET.SubElement(ov_clip, "duration").text = str(dur_f)
        add_rate(ov_clip, fps)
        ET.SubElement(ov_clip, "start").text = str(start_f)
        ET.SubElement(ov_clip, "end").text = str(end_f)
        ET.SubElement(ov_clip, "in").text = "0"
        ET.SubElement(ov_clip, "out").text = str(dur_f)
        ET.SubElement(ov_clip, "stillframe").text = "TRUE"
        ET.SubElement(ov_clip, "alphatype").text = "straight"
        add_video_file_def(ov_clip, f"file-overlay-{i}", ov_path, 1, fps, width, height, defined_ids)

    # AUDIO SECTION
    audio = ET.SubElement(media, "audio")
    afmt = ET.SubElement(audio, "format")
    asc = ET.SubElement(afmt, "samplecharacteristics")
    ET.SubElement(asc, "depth").text = "16"
    ET.SubElement(asc, "samplerate").text = "48000"

    # Track A1: Clean voice clips (Parte 1, Parte 2, Parte 3)
    a1 = ET.SubElement(audio, "track")
    ET.SubElement(a1, "enabled").text = "TRUE"
    ET.SubElement(a1, "locked").text = "FALSE"
    for vc in voice_clips:
        ac = ET.SubElement(a1, "clipitem", id=vc["clip_id"])
        ET.SubElement(ac, "name").text = vc["path"].name
        ET.SubElement(ac, "enabled").text = "TRUE"
        ET.SubElement(ac, "duration").text = str(vc["file_dur_frames"])
        add_rate(ac, fps)
        ET.SubElement(ac, "start").text = str(vc["start_f"])
        ET.SubElement(ac, "end").text = str(vc["end_f"])
        ET.SubElement(ac, "in").text = str(vc["in_f"])
        ET.SubElement(ac, "out").text = str(vc["out_f"])
        add_audio_file_def(
            ac,
            vc["file_id"],
            vc["path"],
            vc["file_dur_frames"],
            fps,
            vc["sample_rate"],
            vc["channels"],
            defined_ids,
        )
        st = ET.SubElement(ac, "sourcetrack")
        ET.SubElement(st, "mediatype").text = "audio"
        ET.SubElement(st, "trackindex").text = "1"

    # Track A2 (stereo L) & A3 (stereo R): Background music bed raw/Fondo.mp3
    music_gain = db_to_linear(args.music_db)
    fade_in_f = sec_to_frames(args.fade_in, fps)
    fade_out_f = sec_to_frames(args.fade_out, fps)

    for ch_idx in (1, 2):
        at = ET.SubElement(audio, "track")
        ET.SubElement(at, "enabled").text = "TRUE"
        ET.SubElement(at, "locked").text = "FALSE"
        mc = ET.SubElement(at, "clipitem", id=f"clip-music-ch{ch_idx}")
        ET.SubElement(mc, "name").text = f"{music_path.name} ({args.music_db:.0f} dB)"
        ET.SubElement(mc, "enabled").text = "TRUE"
        ET.SubElement(mc, "duration").text = str(music_dur_frames)
        add_rate(mc, fps)
        ET.SubElement(mc, "start").text = "0"
        ET.SubElement(mc, "end").text = str(total_frames)
        ET.SubElement(mc, "in").text = "0"
        ET.SubElement(mc, "out").text = str(total_frames)
        add_audio_file_def(mc, "file-music-bg", music_path, music_dur_frames, fps, 48000, 2, defined_ids)
        st = ET.SubElement(mc, "sourcetrack")
        ET.SubElement(st, "mediatype").text = "audio"
        ET.SubElement(st, "trackindex").text = str(ch_idx)
        add_audio_levels_filter(mc, music_gain, total_frames, fade_in_frames=fade_in_f, fade_out_frames=fade_out_f)

    # Pretty print XML
    raw_xml = ET.tostring(root, encoding="utf-8")
    pretty = minidom.parseString(raw_xml).toprettyxml(indent="  ", encoding="utf-8")
    # Insert DOCTYPE xmeml for maximum DaVinci Resolve / Premiere compatibility
    text = pretty.decode("utf-8")
    lines = text.splitlines()
    if lines and lines[0].startswith("<?xml"):
        lines.insert(1, "<!DOCTYPE xmeml>")
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"XML generated: {out_path}")
    print(f"  Sequence: {width}x{height} @ {fps} fps | {total_frames} frames ({total_sec:.3f}s)")
    print(f"  V1 Video: {vid_path} retimed to {speed_pct:.4f}% ({speed_factor:.4f}x)")
    print(f"  V2 Overlays: {len(overlays_spec.get('overlays', []))} clips")
    print(f"  A1 Voice: {len(voice_clips)} clean sub-clips")
    print(f"  A2/A3 Music: {music_path} @ {args.music_db} dB (gain {music_gain})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
