"""Deterministic layered SVG generation and CairoSVG rendering."""
from __future__ import annotations

import os
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

import cairosvg
from PIL import Image, ImageChops

from .models import Element, Geometry, Scene, Style

SVG_NS = "http://www.w3.org/2000/svg"
INKSCAPE_NS = "http://www.inkscape.org/namespaces/inkscape"
ET.register_namespace("", SVG_NS)
ET.register_namespace("inkscape", INKSCAPE_NS)


def number(value: float) -> str:
    text = f"{value:.6f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def geometry_attributes(geometry: Geometry) -> tuple[str, dict[str, str]]:
    if geometry.kind == "line":
        return "line", {"x1": number(geometry.start.x), "y1": number(geometry.start.y),
                        "x2": number(geometry.end.x), "y2": number(geometry.end.y)}
    if geometry.kind in ("polyline", "polygon"):
        return geometry.kind, {"points": " ".join(f"{number(p.x)},{number(p.y)}" for p in geometry.points)}
    if geometry.kind == "bezier":
        data = [f"M {number(geometry.start.x)} {number(geometry.start.y)}"]
        for segment in geometry.segments:
            data.append("C " + " ".join(number(v) for p in
                        (segment.control1, segment.control2, segment.end) for v in (p.x, p.y)))
        if geometry.closed:
            data.append("Z")
        return "path", {"d": " ".join(data)}
    return "circle", {"cx": number(geometry.point.x), "cy": number(geometry.point.y), "r": "1"}


def style_attributes(style: Style, point: bool = False) -> dict[str, str]:
    result = {
        "stroke": style.stroke, "fill": style.fill,
        "stroke-width": number(style.stroke_width), "opacity": number(style.opacity),
        "stroke-linecap": style.linecap, "stroke-linejoin": style.linejoin,
    }
    if style.dasharray:
        result["stroke-dasharray"] = " ".join(number(x) for x in style.dasharray)
    if point:
        result["r"] = number(max(style.stroke_width, 0.5))
        if style.fill == "none":
            result["fill"] = style.stroke
    return result


def scene_to_svg(scene: Scene) -> bytes:
    root = ET.Element(f"{{{SVG_NS}}}svg", {
        "version": "1.1", "width": str(scene.canvas.width), "height": str(scene.canvas.height),
        "viewBox": f"0 0 {scene.canvas.width} {scene.canvas.height}",
        "data-scene-id": scene.scene_id, "data-scene-revision": str(scene.scene_revision),
        "data-schema-version": scene.schema_version,
    })
    title = ET.SubElement(root, f"{{{SVG_NS}}}title")
    title.text = f"{scene.scene_id} revision {scene.scene_revision}"
    by_category = {layer.category: [] for layer in scene.layers}
    for element in scene.elements:
        by_category[element.category].append(element)
    for layer in sorted(scene.layers, key=lambda item: (item.z_order, item.category)):
        group = ET.SubElement(root, f"{{{SVG_NS}}}g", {
            "id": f"layer_{layer.category}", f"{{{INKSCAPE_NS}}}groupmode": "layer",
            f"{{{INKSCAPE_NS}}}label": layer.category, "data-z-order": str(layer.z_order),
        })
        if not layer.visible:
            group.set("display", "none")
        for element in by_category[layer.category]:
            tag, attributes = geometry_attributes(element.geometry)
            style = element.style or layer.style
            attributes.update(style_attributes(style, point=element.geometry.kind == "point"))
            attributes.update({
                "id": element.id, "data-category": element.category,
                "data-evidence": element.evidence, "data-review-status": element.review_status,
            })
            if element.derived_from:
                attributes["data-derived-from"] = element.derived_from
            if element.transform:
                attributes["data-transform"] = element.transform
            if element.uncertainty:
                attributes["data-uncertainty"] = element.uncertainty
            if not element.visible:
                attributes["display"] = "none"
            ET.SubElement(group, f"{{{SVG_NS}}}{tag}", attributes)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True, short_empty_elements=True)


def write_svg_atomic(scene: Scene, path: str | Path) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=target.name + ".", suffix=".tmp", dir=target.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(scene_to_svg(scene))
        os.replace(temporary, target)
    except Exception:
        raise


def render_scene(scene: Scene, svg_path: str | Path, png_path: str | Path,
                 scale: float = 1.0) -> dict[str, object]:
    if scale <= 0:
        raise ValueError("scale must be positive")
    write_svg_atomic(scene, svg_path)
    target = Path(png_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    cairosvg.svg2png(bytestring=scene_to_svg(scene), write_to=str(target),
                     scale=scale, dpi=scene.canvas.dpi, background_color="white")
    with Image.open(target) as image:
        image.load()
        width, height = image.size
        rgb = image.convert("RGB")
        bbox = ImageChops.difference(rgb, Image.new("RGB", rgb.size, "white")).getbbox()
        extrema = rgb.getextrema()
        if bbox is None:
            raise ValueError("rendered PNG is blank")
        expected = (round(scene.canvas.width * scale), round(scene.canvas.height * scale))
        if (width, height) != expected:
            raise ValueError(f"unexpected rendered size {(width, height)}; expected {expected}")
        rgb.save(target, dpi=(scene.canvas.dpi, scene.canvas.dpi))
    return {"width": width, "height": height, "dpi": scene.canvas.dpi,
            "scale": scale, "nonempty": True, "channel_extrema": str(extrema)}
