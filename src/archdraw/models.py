"""Versioned, non-executable scene format for archaeological vector drawings."""
from __future__ import annotations

import math
from typing import Annotated, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Category = Literal[
    "Profile", "Profile_Mirrored", "Symmetry_Line", "Diameter",
    "Application", "Handle", "Prospectus", "Decoration",
    "Running_Element", "Running_Element_Mirrored", "Detail", "Uncertain",
]
Evidence = Literal["measured", "digitized", "model_suggested", "derived", "reference", "unknown"]
ReviewStatus = Literal["pending", "approved", "rejected"]
CheckStatus = Literal["pass", "fail", "manual_review", "not_applicable"]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Point(Record):
    x: float
    y: float

    @field_validator("x", "y")
    @classmethod
    def finite(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("coordinates must be finite")
        return value


class LineGeometry(Record):
    kind: Literal["line"]
    start: Point
    end: Point


class PolylineGeometry(Record):
    kind: Literal["polyline", "polygon"]
    points: list[Point] = Field(min_length=2)

    @model_validator(mode="after")
    def polygon_has_three_points(self):
        if self.kind == "polygon" and len(self.points) < 3:
            raise ValueError("polygon requires at least three points")
        return self


class CubicSegment(Record):
    control1: Point
    control2: Point
    end: Point


class BezierGeometry(Record):
    kind: Literal["bezier"]
    start: Point
    segments: list[CubicSegment] = Field(min_length=1)
    closed: bool = False


class PointGeometry(Record):
    kind: Literal["point"]
    point: Point


Geometry = Annotated[
    Union[LineGeometry, PolylineGeometry, BezierGeometry, PointGeometry],
    Field(discriminator="kind"),
]


class Style(Record):
    stroke: str = "#000000"
    fill: str = "none"
    stroke_width: float = Field(default=1.0, ge=0)
    opacity: float = Field(default=1.0, ge=0, le=1)
    dasharray: Optional[list[float]] = None
    linecap: Literal["butt", "round", "square"] = "round"
    linejoin: Literal["miter", "round", "bevel"] = "round"

    @field_validator("dasharray")
    @classmethod
    def valid_dashes(cls, value):
        if value is not None and (not value or any(not math.isfinite(x) or x < 0 for x in value)):
            raise ValueError("dasharray must contain non-negative finite values")
        return value


class Canvas(Record):
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    coordinate_unit: Literal["px", "mm", "cm"] = "px"
    dpi: int = Field(default=300, gt=0)
    physical_width: Optional[float] = Field(default=None, gt=0)
    physical_height: Optional[float] = Field(default=None, gt=0)
    scale_description: str = "unknown"


class Source(Record):
    uri: str = "unknown"
    sha256: Optional[str] = Field(default=None, pattern=r"^[0-9a-fA-F]{64}$")
    evidence_type: Literal["photograph", "measured_drawing", "3d_scan", "synthetic", "other", "unknown"] = "unknown"
    citation: str = "unknown"


class Layer(Record):
    category: Category
    z_order: int
    visible: bool = True
    style: Style = Field(default_factory=Style)


class Element(Record):
    id: str = Field(min_length=1)
    category: Category
    geometry: Geometry
    style: Optional[Style] = None
    evidence: Evidence = "unknown"
    derived_from: Optional[str] = None
    transform: Optional[str] = None
    uncertainty: Optional[str] = None
    review_status: ReviewStatus = "pending"
    visible: bool = True


class Scene(Record):
    schema_version: Literal["1.0"] = "1.0"
    scene_id: str = Field(min_length=1)
    scene_revision: int = Field(default=1, ge=1)
    parent_revision: Optional[int] = Field(default=None, ge=1)
    canvas: Canvas
    source: Source
    layers: list[Layer] = Field(min_length=1)
    elements: list[Element] = Field(default_factory=list)
    metadata: dict[str, str] = Field(default_factory=dict)

    @model_validator(mode="after")
    def consistent_scene(self):
        categories = [layer.category for layer in self.layers]
        if len(categories) != len(set(categories)):
            raise ValueError("layer categories must be unique")
        ids = [element.id for element in self.elements]
        if len(ids) != len(set(ids)):
            raise ValueError("element IDs must be unique")
        known = set(ids)
        for element in self.elements:
            if element.category not in categories:
                raise ValueError(f"element {element.id!r} has no layer for {element.category}")
            if element.derived_from and element.derived_from not in known:
                raise ValueError(f"unknown derived_from ID: {element.derived_from}")
        return self


class Check(Record):
    check_id: str
    status: CheckStatus
    message: str
    evidence: dict[str, str] = Field(default_factory=dict)


class QAReport(Record):
    scene_id: str
    scene_revision: int
    overall_status: CheckStatus
    checks: list[Check]


class TranslateOperation(Record):
    op: Literal["translate"]
    element_id: str
    dx: float
    dy: float


class UpdateGeometryOperation(Record):
    op: Literal["update_geometry"]
    element_id: str
    geometry: Geometry


class AddElementOperation(Record):
    op: Literal["add_element"]
    element: Element


class SetVisibilityOperation(Record):
    op: Literal["set_visibility"]
    element_id: str
    visible: bool


class UpdateStyleOperation(Record):
    op: Literal["update_style"]
    element_id: str
    style: Style


Operation = Annotated[
    Union[TranslateOperation, UpdateGeometryOperation, AddElementOperation, SetVisibilityOperation, UpdateStyleOperation],
    Field(discriminator="op"),
]


class Revision(Record):
    schema_version: Literal["1.0"] = "1.0"
    revision_id: str = Field(min_length=1)
    target_scene_revision: int = Field(ge=1)
    author: Literal["human", "model", "offline", "test"] = "offline"
    note: str = ""
    human_approved: bool = False
    operations: list[Operation] = Field(min_length=1)
