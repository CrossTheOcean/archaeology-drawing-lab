"""Lightweight checks with explicit manual-review boundaries."""
from __future__ import annotations

import math
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image, ImageChops
from svgpathtools import parse_path

from .geometry import geometry_points
from .models import Check, QAReport, Scene


def _overall(checks: list[Check]) -> str:
    statuses = {check.status for check in checks}
    if "fail" in statuses:
        return "fail"
    if "manual_review" in statuses:
        return "manual_review"
    return "pass"


def check_scene(scene: Scene, svg_path: str | Path | None = None,
                png_path: str | Path | None = None, mirror_tolerance: float = 1e-6) -> QAReport:
    checks: list[Check] = []
    ordered = sorted(scene.layers, key=lambda layer: (layer.z_order, layer.category))
    checks.append(Check(check_id="layers", status="pass",
                        message=f"{len(ordered)} deterministic layers; {len(scene.elements)} elements",
                        evidence={"order": ",".join(layer.category for layer in ordered)}))
    outside = []
    for element in scene.elements:
        for point in geometry_points(element.geometry):
            if not (math.isfinite(point.x) and math.isfinite(point.y)):
                outside.append(element.id + ":nonfinite")
            elif point.x < 0 or point.y < 0 or point.x > scene.canvas.width or point.y > scene.canvas.height:
                outside.append(element.id)
    checks.append(Check(check_id="canvas_bounds", status="fail" if outside else "pass",
                        message="Elements extend outside the canvas" if outside else "All geometry coordinates are within canvas",
                        evidence={"elements": ",".join(sorted(set(outside)))}))
    closed = [e.id for e in scene.elements if e.geometry.kind == "polygon" or
              (e.geometry.kind == "bezier" and e.geometry.closed)]
    checks.append(Check(check_id="closure_inventory", status="pass",
                        message=f"{len(closed)} explicitly closed elements; open profiles are not auto-closed",
                        evidence={"closed": ",".join(closed)}))
    by_id = {element.id: element for element in scene.elements}
    mirror_errors = []
    missing_sources = []
    for element in scene.elements:
        if not element.transform or not element.transform.startswith("mirror_x:"):
            continue
        source = by_id.get(element.derived_from or "")
        if source is None:
            missing_sources.append(element.id)
            continue
        axis = float(element.transform.split(":", 1)[1])
        expected = geometry_points(source.geometry)
        observed = geometry_points(element.geometry)
        if len(expected) != len(observed):
            mirror_errors.append(math.inf)
            continue
        for p, q in zip(expected, observed):
            mirror_errors.append(max(abs((2 * axis - p.x) - q.x), abs(p.y - q.y)))
    if missing_sources:
        mirror_status = "fail"
    elif mirror_errors:
        mirror_status = "pass" if max(mirror_errors) <= mirror_tolerance else "fail"
    else:
        mirror_status = "not_applicable"
    checks.append(Check(check_id="mirror_geometry", status=mirror_status,
                        message="Mirrored geometry checked against source" if mirror_errors else "No mirrored geometry",
                        evidence={"max_error": str(max(mirror_errors)) if mirror_errors else "",
                                  "missing_sources": ",".join(missing_sources)}))
    if svg_path:
        try:
            tree = ET.parse(svg_path)
            paths = tree.findall(".//{http://www.w3.org/2000/svg}path")
            for path in paths:
                parse_path(path.attrib["d"])
            checks.append(Check(check_id="svg_parse", status="pass",
                                message=f"SVG XML and {len(paths)} Bézier paths parsed successfully"))
        except Exception as exc:
            checks.append(Check(check_id="svg_parse", status="fail", message=f"SVG parse failed: {exc}"))
    if png_path:
        try:
            with Image.open(png_path) as image:
                image.verify()
            with Image.open(png_path) as image:
                difference = ImageChops.difference(image.convert("RGB"), Image.new("RGB", image.size, "white"))
                if difference.getbbox() is None:
                    raise ValueError("image is blank")
                dimensions = f"{image.width}x{image.height}"
            checks.append(Check(check_id="png_render", status="pass", message=f"PNG is valid and nonblank: {dimensions}"))
        except Exception as exc:
            checks.append(Check(check_id="png_render", status="fail", message=f"PNG check failed: {exc}"))
    pending = [e.id for e in scene.elements if e.review_status == "pending"]
    model = [e.id for e in scene.elements if e.evidence == "model_suggested"]
    uncertain = [e.id for e in scene.elements if e.uncertainty or e.category == "Uncertain"]
    checks.append(Check(check_id="source_provenance",
                        status="pass" if scene.source.sha256 else "manual_review",
                        message="Source SHA-256 recorded" if scene.source.sha256 else "Source hash missing; verify provenance"))
    checks.append(Check(check_id="model_suggestions", status="manual_review" if model or pending else "pass",
                        message="Model/pending elements require expert review" if model or pending else "No pending model suggestions",
                        evidence={"model": ",".join(model), "pending": ",".join(pending)}))
    checks.append(Check(check_id="uncertainty", status="manual_review" if uncertain else "not_applicable",
                        message="Uncertain areas must remain explicitly marked" if uncertain else "No uncertain areas declared",
                        evidence={"elements": ",".join(uncertain)}))
    checks.extend([
        Check(check_id="measurement_accuracy", status="manual_review",
              message="Pixel/vector checks cannot verify measured dimensions or scale"),
        Check(check_id="archaeological_semantics", status="manual_review",
              message="A qualified archaeologist must verify topology, completeness and drawing conventions"),
    ])
    return QAReport(scene_id=scene.scene_id, scene_revision=scene.scene_revision,
                    overall_status=_overall(checks), checks=checks)


def report_text(report: QAReport) -> str:
    lines = [f"Scene: {report.scene_id}", f"Revision: {report.scene_revision}",
             f"Overall: {report.overall_status}", ""]
    for check in report.checks:
        lines.append(f"[{check.status}] {check.check_id}: {check.message}")
    lines.extend(["", "manual_review is not a failure and must never be reported as automatic archaeological approval."])
    return "\n".join(lines) + "\n"
