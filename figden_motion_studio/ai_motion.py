"""Client for an external generative motion inference service.

The service must implement the documented JSON protocol; no model is bundled.
"""
import json
import math
from urllib.request import Request, urlopen
from urllib.parse import urlsplit

MAX_RESPONSE = 16 * 1024 * 1024

def generate_motion(endpoint, prompt, duration, fps, bones, token=None):
    if not prompt.strip():
        raise ValueError("Enter a motion prompt")
    url = urlsplit(endpoint)
    if url.scheme != "https" and not (url.scheme == "http" and url.hostname in ("localhost", "127.0.0.1", "::1")):
        raise ValueError("Use HTTPS or a local HTTP inference server")
    if not 0 < duration <= 120 or not 1 <= fps <= 120:
        raise ValueError("Unsupported duration or FPS")
    payload = json.dumps(dict(prompt=prompt, duration=duration, fps=fps, bones=list(bones))).encode()
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    with urlopen(Request(endpoint, data=payload, headers=headers), timeout=120) as response:
        raw = response.read(MAX_RESPONSE + 1)
    if len(raw) > MAX_RESPONSE:
        raise ValueError("Motion response too large")
    return validate_motion(json.loads(raw), set(bones), math.ceil(duration * fps))

def validate_motion(data, bones, max_frame):
    """Validate frame offsets and bone-local WXYZ unit quaternions."""
    frames = data["frames"]
    if not isinstance(frames, list) or not frames or len(frames) > max_frame + 1:
        raise ValueError("Invalid frame count")
    previous = -1
    result = []
    for sample in frames:
        frame = sample["frame"]
        if type(frame) is not int or not previous < frame <= max_frame:
            raise ValueError("Invalid frame order or range")
        previous = frame
        rotations = {}
        for name, q in sample["rotations"].items():
            if name not in bones or len(q) != 4 or not all(type(v) in (int, float) and math.isfinite(v) for v in q):
                raise ValueError("Invalid bone rotation")
            norm = math.hypot(*q)
            if norm < 1e-8 or not math.isfinite(norm):
                raise ValueError("Invalid quaternion")
            rotations[name] = tuple(v / norm for v in q)
        if not rotations:
            raise ValueError("Empty pose")
        result.append((frame, rotations))
    return result
