"""Pure geometry operations; no model-provided code is executed."""
from __future__ import annotations

from typing import Callable

from pydantic import TypeAdapter

from .models import Element, Geometry, Point, Scene

_geometry_adapter = TypeAdapter(Geometry)


def geometry_points(geometry: Geometry) -> list[Point]:
    if geometry.kind == "line":
        return [geometry.start, geometry.end]
    if geometry.kind in ("polyline", "polygon"):
        return list(geometry.points)
    if geometry.kind == "bezier":
        points = [geometry.start]
        for segment in geometry.segments:
            points.extend([segment.control1, segment.control2, segment.end])
        return points
    return [geometry.point]


def map_geometry(geometry: Geometry, mapper: Callable[[Point], Point]) -> Geometry:
    def visit(value):
        if isinstance(value, dict):
            if set(value) == {"x", "y"}:
                return mapper(Point.model_validate(value)).model_dump(mode="json")
            return {key: visit(item) for key, item in value.items()}
        if isinstance(value, list):
            return [visit(item) for item in value]
        return value
    return _geometry_adapter.validate_python(visit(geometry.model_dump(mode="json")))


def translate_geometry(geometry: Geometry, dx: float, dy: float) -> Geometry:
    return map_geometry(geometry, lambda p: Point(x=p.x + dx, y=p.y + dy))


def mirror_geometry(geometry: Geometry, axis_x: float) -> Geometry:
    return map_geometry(geometry, lambda p: Point(x=2 * axis_x - p.x, y=p.y))


def mirrored_element(source: Element, new_id: str, axis_x: float) -> Element:
    category_map = {
        "Profile": "Profile_Mirrored",
        "Running_Element": "Running_Element_Mirrored",
    }
    mirrored = source.model_copy(deep=True)
    mirrored.id = new_id
    mirrored.category = category_map.get(source.category, source.category)
    mirrored.geometry = mirror_geometry(source.geometry, axis_x)
    mirrored.evidence = "derived"
    mirrored.derived_from = source.id
    mirrored.transform = f"mirror_x:{axis_x:.12g}"
    mirrored.review_status = "pending"
    return mirrored


def add_mirrored_element(scene: Scene, source_id: str, new_id: str, axis_x: float) -> Scene:
    """Return a new scene without mutating or changing the input revision."""
    if any(element.id == new_id for element in scene.elements):
        raise ValueError(f"duplicate element ID: {new_id}")
    source = next((element for element in scene.elements if element.id == source_id), None)
    if source is None:
        raise ValueError(f"unknown source ID: {source_id}")
    derived = mirrored_element(source, new_id, axis_x)
    if derived.category not in {layer.category for layer in scene.layers}:
        raise ValueError(f"missing layer for derived category: {derived.category}")
    result = scene.model_copy(deep=True)
    result.elements.append(derived)
    return Scene.model_validate(result.model_dump(mode="json"))
