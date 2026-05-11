import re
from youtube_transcript_api import YouTubeTranscriptApi


def extract_video_id(url: str) -> str | None:
    patterns = [
        r"(?:v=|\/)([0-9A-Za-z_-]{11}).*",
        r"(?:youtu\.be\/)([0-9A-Za-z_-]{11})",
    ]
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    return None


def get_youtube_transcript(url: str) -> dict:
    video_id = extract_video_id(url)
    if not video_id:
        return {"error": "Could not extract video ID from URL"}

    try:
        api = YouTubeTranscriptApi()
        # Try to list all available transcripts and pick the best one
        available = api.list(video_id)
        transcript_obj = None
        # Prefer English, then any other language
        for lang in ["en", "en-US", "en-GB"]:
            try:
                transcript_obj = available.find_transcript([lang])
                break
            except Exception:
                continue
        if transcript_obj is None:
            # Fall back to first available transcript
            transcript_obj = next(iter(available))
        fetched = transcript_obj.fetch()
        full_transcript = " ".join(entry.text for entry in fetched)
        return {
            "transcript": full_transcript[:6000],
            "video_id": video_id,
            "language": transcript_obj.language,
        }
    except Exception as e:
        return {"error": str(e)}
