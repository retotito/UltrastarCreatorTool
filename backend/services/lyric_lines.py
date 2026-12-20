"""Song lines from a transcription's timed words: Whisper and Google give long passages, not the lines of a song."""

from typing import List

LINE_PAUSE_SEC = 0.7           # a pause this long starts a new line
SENTENCE_PAUSE_SEC = 0.25      # after . , ! ? ; : a shorter one does
MAX_LINE_WORDS = 10            # longer lines are split, see _split_long
MIN_PART_WORDS = 3


def _split_long(words: List[dict]) -> List[List[dict]]:
    if len(words) <= MAX_LINE_WORDS:
        return [words]
    # At a pause or after punctuation, else near the middle: Google often times a phrase's words without any gaps
    middle = len(words) / 2

    def fits(i):
        pause = words[i]["start"] - words[i - 1]["end"]
        return pause + (0.3 if words[i - 1]["word"][-1] in ".,!?;:" else 0) - 0.3 * abs(i - middle) / middle

    cut = max(range(MIN_PART_WORDS, len(words) - MIN_PART_WORDS + 1), key=fits)
    return _split_long(words[:cut]) + _split_long(words[cut:])


def words_to_lines(words: List[dict]) -> List[str]:
    """Song lines from timed words ({word, start, end}): a new line at each pause."""
    lines: List[List[dict]] = []
    for word in words:
        if lines:
            before = lines[-1][-1]
            pause = word["start"] - before["end"]
            if pause < LINE_PAUSE_SEC and not (before["word"][-1] in ".,!?;:" and pause >= SENTENCE_PAUSE_SEC):
                lines[-1].append(word)
                continue
        lines.append([word])
    return [" ".join(w["word"] for w in part) for line in lines for part in _split_long(line)]


def assign_words(segments: List[dict], aligned_words: List[dict]) -> None:
    """Give each Whisper segment its aligned words as `timed_words`. Nothing is given when the words aren't the
    segments' own (e.g. Japanese and Chinese are aligned per character)."""
    tokens = [(seg.get("text") or "").split() for seg in segments]
    if [t for part in tokens for t in part] != [(w.get("word") or "").strip() for w in aligned_words]:
        return
    position = 0
    for seg, part in zip(segments, tokens):
        before = seg.get("start") or 0.0
        timed = []
        for w in aligned_words[position:position + len(part)]:
            # A word the aligner couldn't time (numbers, signs) follows right after the one before
            start = w["start"] if w.get("start") is not None else before
            before = w["end"] if w.get("end") is not None else start
            timed.append({"word": w["word"].strip(), "start": start, "end": before})
        seg["timed_words"] = timed
        position += len(part)


def segment_lines(segments: List[dict]) -> List[str]:
    """The lines of Whisper's segments: split at the pauses where the words have times, else a line per segment."""
    lines: List[str] = []
    words: List[dict] = []
    for seg in segments:
        if seg.get("timed_words"):
            words += seg["timed_words"]
            continue
        lines += words_to_lines(words)
        words = []
        text = (seg.get("text") or "").strip()
        if text:
            lines.append(text)
    return lines + words_to_lines(words)
