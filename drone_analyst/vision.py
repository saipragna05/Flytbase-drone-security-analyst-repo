"""Caption a few frames of a real clip with a pretrained vision-language model.

Heavy packages (OpenCV, Pillow, transformers, torch) are imported only inside
the functions that need them, so the rest of the project runs without them.
Install them with:  pip install -r requirements-vision.txt
"""

from dataclasses import dataclass
from pathlib import Path

from . import vision_store

# BLIP "base" captioning model: ~1 GB download, runs on an ordinary CPU.
DEFAULT_MODEL = "Salesforce/blip-image-captioning-base"


class VisionError(RuntimeError):
    """Raised for problems the user can act on (missing package, bad clip, no model)."""


@dataclass
class SampledFrame:
    frame_id: str
    frame_index: int
    time_s: float
    image: object   # a PIL image


def sample_frames(clip_path, n):
    """Pick n evenly spaced frames from the clip (middle of each of n equal slices)."""
    try:
        import cv2
        from PIL import Image
    except ImportError as e:
        raise VisionError(f"Vision packages missing ({e.name}). "
                          "Run: pip install -r requirements-vision.txt") from e

    clip = Path(clip_path)
    cap = cv2.VideoCapture(str(clip))
    if not cap.isOpened():
        raise VisionError(f"Could not open clip: {clip}")
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS)
    if total <= 0 or fps <= 0:
        raise VisionError(f"Clip reports no frames or no frame rate: {clip}")

    frames = []
    for i in range(n):
        index = int(total * (i + 0.5) / n)
        cap.set(cv2.CAP_PROP_POS_FRAMES, index)
        ok, bgr = cap.read()
        if not ok:
            raise VisionError(f"Could not read frame {index} of {clip}")
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)   # OpenCV uses BGR, models want RGB
        frames.append(SampledFrame(f"{clip.stem}-f{index:05d}", index,
                                   round(index / fps, 3), Image.fromarray(rgb)))
    cap.release()
    return frames


def load_captioner(model_name=DEFAULT_MODEL):
    """Return a function image -> caption text, running on the CPU."""
    # Preflight: fetch one small file first. It succeeds from the local cache or
    # the network, and fails fast and clearly if the model can't be obtained.
    try:
        from huggingface_hub import hf_hub_download
        hf_hub_download(model_name, "config.json")
    except ImportError as e:
        raise VisionError("Vision packages missing (huggingface_hub). "
                          "Run: pip install -r requirements-vision.txt") from e
    except Exception as e:
        raise VisionError(f"Could not get model '{model_name}' from Hugging Face: "
                          f"{type(e).__name__}: {e}") from e

    try:
        import torch
        from transformers import BlipForConditionalGeneration, BlipProcessor
    except ImportError as e:
        raise VisionError(f"Vision packages missing ({e.name}). "
                          "Run: pip install -r requirements-vision.txt") from e

    processor = BlipProcessor.from_pretrained(model_name)
    model = BlipForConditionalGeneration.from_pretrained(model_name).eval()

    def caption(image):
        inputs = processor(images=image, return_tensors="pt")
        with torch.no_grad():                       # inference only, no training
            out = model.generate(**inputs, max_new_tokens=30)
        return processor.decode(out[0], skip_special_tokens=True).strip()

    return caption


def run_vision(conn, clip_path, credit, n=4, model_name=DEFAULT_MODEL,
               captioner=None, log=print):
    """Sample frames, caption them, save to SQLite. Returns the saved records.

    `captioner` can be passed in (tests do this); normally it is loaded here.
    """
    vision_store.ensure_schema(conn)
    frames = sample_frames(clip_path, n)
    log(f"Sampled {len(frames)} frames from {clip_path}:")
    for f in frames:
        log(f"  {f.frame_id}  t={f.time_s:.3f}s")

    caption_fn = captioner or load_captioner(model_name)
    saved = []
    for f in frames:
        text = caption_fn(f.image)
        vision_store.save_caption(conn, f.frame_id, model_name, Path(clip_path).name,
                                  f.frame_index, f.time_s, text, credit)
        saved.append((f.frame_id, f.time_s, text))
    return saved
