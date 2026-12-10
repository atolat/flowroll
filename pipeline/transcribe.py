#!/usr/bin/env python3
"""M3 transcript pipeline: learnable videos -> word-timestamped transcript.

Downloads each learnable video's audio (yt-dlp CLI), decodes it to mono
16 kHz float32 with PyAV (av.AudioResampler + ravel — the PyAV 19 path;
`av.open` no longer takes `metadata_errors`), and transcribes it with
faster-whisper (CPU int8, word timestamps). Writes data/transcripts.jsonl,
one row per video_id; a word carries its start/end so the notes layer can
anchor every claim to a tap-to-seek timestamp (dual coding).

Resume-safe: rows already in transcripts.jsonl are skipped; --only re-
transcribes specific IDs and replaces their rows in place. Dead / private /
age-restricted videos (a failed yt-dlp download) are written to
transcripts.skipped.private.jsonl (0o600) and treated as done, so a crash
never re-fetches them forever.

Model: large-v3-turbo int8 by default (RTF ~0.23 CPU per the 2026-12-07
spike); --model large-v3 for the rerun queue of flagged transcripts. Audio
is deleted after transcription unless --keep-audio.
"""
import argparse
import fcntl
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from pipeline.label_taxonomy import read_json, read_rows

PUBLIC = 'transcripts.jsonl'
PRIVATE = 'transcripts.skipped.private.jsonl'
DEFAULT_MODEL = 'large-v3-turbo'
MODELS = ('large-v3-turbo', 'large-v3')
SAMPLE_RATE = 16000
# yt-dlp bestaudio (native container; av decodes aac/m4a and opus/webm).
AUDIO_FMT = 'bestaudio'
# Stop a run after this many back-to-back *transient* download failures:
# a bot-wall / rate-limit would otherwise make every remaining video fail
# and spin the batch; the rest resume on the next run once the block lifts.
MAX_CONSECUTIVE_TRANSIENT = 5
# A download/decode failure matching one of these is permanent for this
# video (dead, private, age-restricted, removed, or no audio) and is marked
# done in the skip file. Anything else (403/429/timeouts) is transient and
# retried on the next run.
PERMANENT_MARKERS = (
    'video unavailable',
    'this video is unavailable',
    'private video',
    'age-restriction',
    'age restriction',
    'has been removed',
    'members-only',
    'membership',
    'no decodable audio',
    'decoded audio is empty',
)


def is_permanent(reason):
    """True when a failure means this video will never transcribe here."""
    low = (reason or '').lower()
    return any(marker in low for marker in PERMANENT_MARKERS)


def learnable_pool(data):
    """Ordered [(video_id, duration_s)] for every learnable, live video.

    Learnable = curation verdict usefulness == 'learnable'; live = not
    marked dead in videos_meta. Ordered by ranked.json so the canary and
    full runs both start from the top of the community ranking.
    """
    ranked = read_json(data / 'ranked.json')['videos']
    curation = {row['video_id']: row
                for row in read_rows(data / 'curation.jsonl')}
    meta = read_json(data / 'videos_meta.json')
    yt = read_json(data / 'yt_stats.json').get('by_id', {})
    order = {row['video_id']: i for i, row in enumerate(ranked)}
    pool = []
    for row in ranked:
        vid = row['video_id']
        verdict = curation.get(vid)
        if verdict is None or verdict.get('usefulness') != 'learnable':
            continue
        if meta.get(vid, {}).get('dead'):
            continue
        duration = yt.get(vid, {}).get('duration_s')
        if duration is None:
            continue
        pool.append((vid, int(duration)))
    pool.sort(key=lambda item: order.get(item[0], len(ranked)))
    return pool


def pending(pool, existing, skipped, *, only=None, limit=None):
    """Which pool rows still need a transcript, in run order.

    `existing` = ids already transcribed (in transcripts.jsonl); `skipped`
    = ids marked permanently un-fetchable (in the private skip file). Both
    are excluded so a crash or a dead link is never re-fetched forever; a
    transient failure is NOT skipped, so it is retried on the next run.
    """
    if only is not None:
        if only - {vid for vid, _ in pool}:
            raise ValueError('--only contains an ID not in the learnable pool')
        selected = [item for item in pool if item[0] in only]
    else:
        selected = [item for item in pool
                    if item[0] not in existing and item[0] not in skipped]
    return selected[:limit] if limit else selected


def fmt_ts(seconds):
    """Compact MM:SS (or H:MM:SS past an hour) timestamp chip."""
    total = int(round(seconds))
    sign = '-' if total < 0 else ''
    total = abs(total)
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f'{sign}{hours}:{minutes:02d}:{secs:02d}'
    return f'{sign}{minutes:02d}:{secs:02d}'


def transcript_row(vid, model, duration_s, words, text, language, elapsed):
    """Build + validate one public transcript row (schema contract)."""
    if any(not isinstance(w, dict) or set(w) != {'start', 'end', 'text'}
           for w in words):
        raise ValueError('each word must be {start, end, text}')
    if any(not isinstance(w['start'], (int, float))
           or not isinstance(w['end'], (int, float))
           or not isinstance(w['text'], str) for w in words):
        raise ValueError('word start/end must be numbers, text a string')
    row = {
        'video_id': vid,
        'model': model,
        'source': 'whisper',
        'language': language,
        'duration_s': int(duration_s),
        'n_words': len(words),
        'rt': round(elapsed / duration_s, 3) if duration_s else 0.0,
        'created_utc': datetime.now(timezone.utc).isoformat(),
        'text': text,
        'words': [{'start': round(w['start'], 2), 'end': round(w['end'], 2),
                   'text': w['text']} for w in words],
    }
    if row['n_words'] != len(row['words']):
        raise ValueError('n_words must match words length')
    return row


def decode_audio(path):
    """Audio file -> mono 16 kHz float32 numpy array (PyAV 19 path).

    `av.open` no longer accepts metadata_errors, so we open plain, resample
    the first audio stream, and ravel each frame (channel, sample) to 1-D
    before concatenating. Raises if no decodable audio is produced.
    """
    import av
    import numpy as np
    container = av.open(str(path))
    resampler = av.AudioResampler(format='s16', layout='mono',
                                  rate=SAMPLE_RATE)
    chunks = []
    for frame in container.decode(audio=0):
        for out in resampler.resample(frame):
            chunks.append(out.to_ndarray().ravel())
    flush = resampler.resample(None)
    for out in flush:
        chunks.append(out.to_ndarray().ravel())
    container.close()
    if not chunks:
        raise RuntimeError('no decodable audio stream')
    audio = np.concatenate(chunks).astype('float32') / 32768.0
    if audio.size == 0:
        raise RuntimeError('decoded audio is empty')
    return audio


def download_audio(vid, dest):
    """Fetch the bestaudio stream for vid to dest via the yt-dlp CLI.

    Returns (ok, reason). ok is True when a non-empty file was written;
    otherwise reason carries the yt-dlp failure (dead / private /
    age-restricted / geo-blocked).
    """
    yt_dlp = shutil.which('yt-dlp')
    if yt_dlp is None:
        return False, 'yt-dlp not found on PATH'
    dest.parent.mkdir(parents=True, exist_ok=True)
    url = f'https://www.youtube.com/watch?v={vid}'
    proc = subprocess.run(
        [yt_dlp, '--no-playlist', '--no-check-certificates',
         '-f', AUDIO_FMT, '--max-filesize', '2G',
         '-o', str(dest), url],
        capture_output=True, text=True)
    if proc.returncode != 0 or not dest.exists() or dest.stat().st_size == 0:
        tail = (proc.stderr or proc.stdout or '').strip().splitlines()
        reason = tail[-1] if tail else f'yt-dlp exit {proc.returncode}'
        return False, reason[:300]
    return True, ''


def run(data, *, limit=None, only=None, model=DEFAULT_MODEL,
        keep_audio=False):
    if model not in MODELS:
        raise ValueError(f'model must be one of {"|".join(MODELS)}')
    pool = learnable_pool(data)
    audio_dir = data / 'audio'

    from faster_whisper import WhisperModel
    whisper = WhisperModel(model, device='cpu', compute_type='int8')

    public = data / PUBLIC
    private = data / PRIVATE
    with (data / '.transcripts.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        existing = {row['video_id']: row
                    for row in read_rows(public)}
        skipped = {row['video_id'] for row in read_rows(private)}
        todo = pending(pool, existing, skipped, only=only, limit=limit)
        consecutive_transient = 0
        for count, (vid, duration) in enumerate(todo, 1):
            started = time.monotonic()
            dest = audio_dir / f'{vid}.audio'
            ok, reason = download_audio(vid, dest)
            if not ok:
                if is_permanent(reason):
                    append_private(private, {'video_id': vid, 'reason': reason,
                                             'at_utc': datetime.now(timezone.utc).isoformat()})
                    print(f'[{count}/{len(todo)}] {vid} skipped (permanent): '
                          f'{reason[:60]}', flush=True)
                else:
                    consecutive_transient += 1
                    print(f'[{count}/{len(todo)}] {vid} transient download '
                          f'failure (retry next run): {reason[:60]}', flush=True)
                    if consecutive_transient >= MAX_CONSECUTIVE_TRANSIENT:
                        print(f'stopping after {MAX_CONSECUTIVE_TRANSIENT} '
                              f'consecutive transient failures '
                              f'(likely rate-limited); resume on next run',
                              flush=True)
                        break
                continue
            try:
                audio = decode_audio(dest)
                segments, info = whisper.transcribe(
                    audio, word_timestamps=True, vad_filter=True)
                words, pieces = [], []
                for segment in segments:
                    if segment.words:
                        for word in segment.words:
                            words.append({'start': word.start,
                                          'end': word.end,
                                          'text': word.word})
                    pieces.append(segment.text.strip())
                text = ' '.join(p for p in pieces if p)
                elapsed = time.monotonic() - started
                row = transcript_row(vid, model, duration, words, text,
                                     info.language, elapsed)
            except Exception as error:
                dest.unlink(missing_ok=True)
                reason = f'{type(error).__name__}: {error}'
                if is_permanent(reason):
                    append_private(private, {'video_id': vid, 'reason': reason,
                                             'at_utc': datetime.now(timezone.utc).isoformat()})
                    print(f'[{count}/{len(todo)}] {vid} skipped (permanent): '
                          f'{reason[:60]}', flush=True)
                else:
                    consecutive_transient += 1
                    print(f'[{count}/{len(todo)}] {vid} transient '
                          f'transcribe failure (retry next run): '
                          f'{reason[:60]}', flush=True)
                    if consecutive_transient >= MAX_CONSECUTIVE_TRANSIENT:
                        print(f'stopping after {MAX_CONSECUTIVE_TRANSIENT} '
                              f'consecutive transient failures; resume on '
                              f'next run', flush=True)
                        break
                continue
            consecutive_transient = 0
            if not keep_audio:
                dest.unlink(missing_ok=True)
            if vid in existing:
                existing[vid] = row
                replace(public, existing.values())
            else:
                append(public, row)
                existing[vid] = row
            print(f'[{count}/{len(todo)}] {vid} {row["n_words"]} words '
                  f'rt={row["rt"]} ({len(existing)} saved)', flush=True)
        if not todo:
            print(f'No new videos ({len(existing)} saved total)', flush=True)
    return len(todo)


def append(path, row):
    payload = json.dumps(row, ensure_ascii=True) + '\n'
    with path.open('a', encoding='utf-8') as stream:
        stream.write(payload)


def append_private(path, row):
    payload = json.dumps(row, ensure_ascii=True) + '\n'
    # Skip reasons quote scraped yt-dlp stderr; keep them out of any
    # default-readable copy of the data dir.
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW,
                 0o600)
    with os.fdopen(fd, 'a', encoding='utf-8') as stream:
        os.fchmod(stream.fileno(), 0o600)
        stream.write(payload)


def replace(path, rows):
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8',
                                     dir=path.parent, delete=False) as stream:
        scratch = Path(stream.name)
        try:
            for row in rows:
                stream.write(json.dumps(row, ensure_ascii=True) + '\n')
            stream.close()
            scratch.chmod(0o644)
            scratch.replace(path)
        finally:
            scratch.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--limit', type=int,
                        help='transcribe only the first N pending videos')
    parser.add_argument('--only',
                        help='comma-separated video IDs to (re)transcribe')
    parser.add_argument('--model', default=DEFAULT_MODEL, choices=MODELS,
                        help='whisper model (default: turbo)')
    parser.add_argument('--keep-audio', action='store_true',
                        help='keep downloaded audio instead of deleting it')
    args = parser.parse_args()
    only = set(args.only.split(',')) if args.only is not None else None
    if only is not None:
        import re
        if any(not re.fullmatch(r'[A-Za-z0-9_-]{11}', v) for v in only):
            parser.error('--only requires comma-separated 11-character IDs')
    if args.limit is not None and args.limit < 1:
        parser.error('--limit must be positive')
    data = Path(os.environ.get('FLOWROLL_DATA', ROOT / 'data'))
    try:
        run(data, limit=args.limit, only=only, model=args.model,
            keep_audio=args.keep_audio)
    except (OSError, RuntimeError, ValueError) as error:
        sys.exit(str(error))


if __name__ == '__main__':
    main()
