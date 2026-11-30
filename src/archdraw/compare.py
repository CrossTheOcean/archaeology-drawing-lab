"""Visual comparison aids; image similarity is not archaeological approval."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageChops


def compare_images(reference_path: str | Path, rendered_path: str | Path,
                   overlay_path: str | Path, side_by_side_path: str | Path,
                   allow_resample: bool = True) -> dict[str, object]:
    with Image.open(reference_path) as source:
        reference = source.convert("RGB")
    with Image.open(rendered_path) as source:
        rendered = source.convert("RGB")
    original_sizes = {"reference": list(reference.size), "rendered": list(rendered.size)}
    resampled = False
    if reference.size != rendered.size:
        if not allow_resample:
            raise ValueError(f"image sizes differ: {reference.size} versus {rendered.size}")
        reference = reference.resize(rendered.size, Image.Resampling.LANCZOS)
        resampled = True
    overlay = Image.blend(reference, rendered, 0.5)
    overlay_path = Path(overlay_path)
    overlay_path.parent.mkdir(parents=True, exist_ok=True)
    overlay.save(overlay_path)
    comparison = Image.new("RGB", (reference.width * 2, reference.height), "white")
    comparison.paste(reference, (0, 0))
    comparison.paste(rendered, (reference.width, 0))
    side_by_side_path = Path(side_by_side_path)
    side_by_side_path.parent.mkdir(parents=True, exist_ok=True)
    comparison.save(side_by_side_path)
    a = np.asarray(reference, dtype=np.float32) / 255.0
    b = np.asarray(rendered, dtype=np.float32) / 255.0
    difference = np.abs(a - b)
    mse = float(np.mean((a - b) ** 2))
    changed = float(np.mean(np.max(difference, axis=2) > 0.04))
    return {
        "original_sizes": original_sizes, "compared_size": list(rendered.size),
        "reference_resampled": resampled, "mse_0_1": mse,
        "changed_pixel_fraction_threshold_0_04": changed,
        "overlay": str(overlay_path), "side_by_side": str(side_by_side_path),
        "interpretation": "Auxiliary image difference only; not a measure of archaeological correctness.",
    }
