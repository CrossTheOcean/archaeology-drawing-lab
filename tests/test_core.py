from pathlib import Path
import json
import xml.etree.ElementTree as ET

import pytest
from PIL import Image
from pydantic import ValidationError

from archdraw.compare import compare_images
from archdraw.geometry import mirror_geometry
from archdraw.io import load_revision, load_scene
from archdraw.models import Canvas, Layer, Scene, Source
from archdraw.qa import check_scene
from archdraw.render import render_scene, scene_to_svg
from archdraw.revisions import apply_revision

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "samples" / "synthetic"


def test_scene_and_svg_are_deterministic():
    scene = load_scene(SAMPLE / "scene_r1.json")
    assert len(scene.elements) == 6
    assert scene_to_svg(scene) == scene_to_svg(scene)
    root = ET.fromstring(scene_to_svg(scene))
    groups = root.findall(".//{http://www.w3.org/2000/svg}g")
    assert len(groups) == 12
    assert groups[0].attrib["id"] == "layer_Symmetry_Line"


def test_mirror_is_exact_and_does_not_mutate_source():
    scene = load_scene(SAMPLE / "scene_r1.json")
    left = next(e for e in scene.elements if e.id == "profile_left")
    right = next(e for e in scene.elements if e.id == "profile_right")
    mirrored = mirror_geometry(left.geometry, 300)
    assert mirrored.model_dump() == right.geometry.model_dump()
    assert left.geometry.start.x == 220
    assert right.evidence == "derived"
    assert right.derived_from == "profile_left"


def test_revision_and_manifest_parentage():
    scene = load_scene(SAMPLE / "scene_r1.json")
    revision = load_revision(SAMPLE / "revision_r1_to_r2.json")
    revised = apply_revision(scene, revision)
    assert revised.scene_revision == 2
    assert revised.parent_revision == 1
    assert scene.scene_revision == 1
    neck = next(e for e in revised.elements if e.id == "neck_left")
    assert neck.geometry.points[0].y == 160
    with pytest.raises(ValueError, match="unknown element"):
        bad = revision.model_copy(deep=True)
        bad.operations[0].element_id = "not_present"
        apply_revision(scene, bad)
    with pytest.raises(ValueError, match="targets"):
        apply_revision(revised, revision)


def test_invalid_categories_and_duplicate_ids_are_rejected():
    data = json.loads((SAMPLE / "scene_r1.json").read_text())
    data["elements"][0]["category"] = "Invented"
    with pytest.raises(ValidationError):
        Scene.model_validate(data)
    data = json.loads((SAMPLE / "scene_r1.json").read_text())
    data["elements"][1]["id"] = data["elements"][0]["id"]
    with pytest.raises(ValidationError, match="unique"):
        Scene.model_validate(data)


def test_render_and_qa(tmp_path):
    scene = load_scene(SAMPLE / "scene_r1.json")
    svg = tmp_path / "drawing.svg"
    png = tmp_path / "drawing.png"
    info = render_scene(scene, svg, png, scale=1)
    assert info["nonempty"] is True
    with Image.open(png) as image:
        assert image.size == (600, 600)
        assert image.convert("RGB").getpixel((0, 0)) == (255, 255, 255)
    report = check_scene(scene, svg, png)
    assert report.overall_status == "manual_review"
    assert any(c.check_id == "mirror_geometry" and c.status == "pass" for c in report.checks)


def test_blank_scene_fails_render(tmp_path):
    blank = Scene(scene_id="blank", canvas=Canvas(width=100, height=100),
                  source=Source(evidence_type="synthetic"), layers=[Layer(category="Detail", z_order=0)])
    with pytest.raises(ValueError, match="blank"):
        render_scene(blank, tmp_path / "blank.svg", tmp_path / "blank.png")


def test_comparison_outputs(tmp_path):
    scene = load_scene(SAMPLE / "scene_r1.json")
    png = tmp_path / "drawing.png"
    render_scene(scene, tmp_path / "drawing.svg", png)
    metrics = compare_images(SAMPLE / "reference.png", png, tmp_path / "overlay.png",
                             tmp_path / "side.png")
    assert 0 <= metrics["mse_0_1"] < 0.1
    assert metrics["reference_resampled"] is False
    assert (tmp_path / "overlay.png").exists()
    assert (tmp_path / "side.png").exists()
