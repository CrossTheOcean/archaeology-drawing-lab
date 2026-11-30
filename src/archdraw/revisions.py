"""Whitelisted, structured scene revisions with immutable parent versions."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from .geometry import translate_geometry
from .io import scene_hash, sha256_file
from .models import Revision, Scene


def apply_revision(scene: Scene, revision: Revision) -> Scene:
    if revision.target_scene_revision != scene.scene_revision:
        raise ValueError(f"revision targets {revision.target_scene_revision}, but scene is {scene.scene_revision}")
    result = scene.model_copy(deep=True)
    for operation in revision.operations:
        if operation.op == "add_element":
            if any(element.id == operation.element.id for element in result.elements):
                raise ValueError(f"cannot add duplicate ID: {operation.element.id}")
            result.elements.append(operation.element.model_copy(deep=True))
            continue
        matches = [element for element in result.elements if element.id == operation.element_id]
        if not matches:
            raise ValueError(f"unknown element ID: {operation.element_id}")
        element = matches[0]
        if operation.op == "translate":
            element.geometry = translate_geometry(element.geometry, operation.dx, operation.dy)
        elif operation.op == "update_geometry":
            element.geometry = operation.geometry.model_copy(deep=True)
        elif operation.op == "set_visibility":
            element.visible = operation.visible
        elif operation.op == "update_style":
            element.style = operation.style.model_copy(deep=True)
        else:
            raise ValueError(f"unsupported operation: {operation.op}")
        element.review_status = "approved" if revision.human_approved else "pending"
        if revision.author == "model":
            element.evidence = "model_suggested"
    result.parent_revision = scene.scene_revision
    result.scene_revision = scene.scene_revision + 1
    return Scene.model_validate(result.model_dump(mode="json"))


def run_manifest(scene: Scene, revision: Revision | None, input_scene_path: str | Path,
                 output_scene_path: str | Path, svg_path: str | Path, png_path: str | Path,
                 qa_status: str, parameters: dict[str, str], revision_path: str | Path | None = None) -> dict:
    import cairosvg
    import PIL
    import pydantic
    return {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "scene_id": scene.scene_id, "scene_revision": scene.scene_revision,
        "parent_revision": scene.parent_revision, "scene_hash": scene_hash(scene),
        "input_scene": str(input_scene_path), "input_scene_sha256": sha256_file(input_scene_path),
        "output_scene": str(output_scene_path), "output_scene_sha256": sha256_file(output_scene_path),
        "svg": str(svg_path), "svg_sha256": sha256_file(svg_path),
        "png": str(png_path), "png_sha256": sha256_file(png_path),
        "revision_file": str(revision_path) if revision_path else None,
        "revision_file_sha256": sha256_file(revision_path) if revision_path else None,
        "revision_id": revision.revision_id if revision else None,
        "revision_author": revision.author if revision else "none",
        "human_approved": revision.human_approved if revision else False,
        "qa_status": qa_status, "parameters": parameters,
        "software": {"archdraw": "0.1.0", "cairosvg": cairosvg.__version__,
                     "Pillow": PIL.__version__, "pydantic": pydantic.__version__},
        "approval_boundary": "Automatic checks do not replace archaeological or measurement review.",
    }
