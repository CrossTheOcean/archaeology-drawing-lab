"""Create a synthetic vessel scene and two explicit offline revisions."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from PIL import Image, ImageDraw
from archdraw.geometry import add_mirrored_element
from archdraw.io import sha256_file, write_json_atomic
from archdraw.models import (BezierGeometry, Canvas, CubicSegment, Layer, Point,
                             PolylineGeometry, Revision, Scene, Source, Style, Element)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "samples" / "synthetic"
OUT.mkdir(parents=True, exist_ok=True)
reference = OUT / "reference.png"
image = Image.new("RGB", (600, 600), "white")
draw = ImageDraw.Draw(image)
left = [(220, 110), (180, 180), (190, 300), (250, 430), (300, 470)]
right = [(600-x, y) for x, y in left]
draw.line(left, fill="black", width=3)
draw.line(right, fill="black", width=3)
draw.line([(300, 50), (300, 540)], fill="#888888", width=1)
draw.line([(225, 160), (300, 160)], fill="black", width=2)
draw.line([(375, 160), (300, 160)], fill="black", width=2)
draw.rectangle((180, 260, 205, 290), outline="#777777", width=2)
image.save(reference, dpi=(300, 300))

categories = ["Symmetry_Line", "Diameter", "Profile", "Profile_Mirrored",
              "Running_Element", "Running_Element_Mirrored", "Decoration",
              "Application", "Handle", "Prospectus", "Detail", "Uncertain"]
layers = [Layer(category=c, z_order=i) for i, c in enumerate(categories)]
profile = Element(id="profile_left", category="Profile", evidence="digitized",
                  geometry=BezierGeometry(kind="bezier", start=Point(x=220, y=110),
                      segments=[CubicSegment(control1=Point(x=175, y=180), control2=Point(x=175, y=300), end=Point(x=230, y=400)),
                                CubicSegment(control1=Point(x=250, y=440), control2=Point(x=270, y=460), end=Point(x=300, y=470))]))
axis = Element(id="axis", category="Symmetry_Line", evidence="derived",
               geometry=PolylineGeometry(kind="polyline", points=[Point(x=300, y=50), Point(x=300, y=540)]),
               style=Style(stroke="#888888", stroke_width=0.8, dasharray=[5, 4]))
neck = Element(id="neck_left", category="Running_Element", evidence="digitized",
               geometry=PolylineGeometry(kind="polyline", points=[Point(x=225, y=150), Point(x=260, y=155), Point(x=300, y=160)]))
damage = Element(id="damage_01", category="Uncertain", evidence="model_suggested", uncertainty="Synthetic ambiguous edge; not measured",
                 geometry=PolylineGeometry(kind="polygon", points=[Point(x=180, y=260), Point(x=205, y=260), Point(x=205, y=290), Point(x=180, y=290)]),
                 style=Style(stroke="#aa3333", stroke_width=1, dasharray=[3, 3]))
scene = Scene(scene_id="synthetic_vessel", canvas=Canvas(width=600, height=600, scale_description="synthetic; not for measurement"),
              source=Source(uri="samples/synthetic/reference.png", sha256=sha256_file(reference), evidence_type="synthetic", citation="Generated test fixture"),
              layers=layers, elements=[profile, axis, neck, damage])
scene = add_mirrored_element(scene, "profile_left", "profile_right", 300)
scene = add_mirrored_element(scene, "neck_left", "neck_right", 300)
write_json_atomic(OUT / "scene_r1.json", scene)
write_json_atomic(OUT / "revision_r1_to_r2.json", Revision(revision_id="offline_shift_neck", target_scene_revision=1,
    author="offline", note="Move both neck lines downward by 10 px",
    operations=[{"op":"translate", "element_id":"neck_left", "dx":0, "dy":10},
                {"op":"translate", "element_id":"neck_right", "dx":0, "dy":10}]))
write_json_atomic(OUT / "revision_r2_to_r3.json", Revision(revision_id="offline_hide_uncertain", target_scene_revision=2,
    author="test", human_approved=False, note="Synthetic test fixture; hide uncertain region without real human approval",
    operations=[{"op":"set_visibility", "element_id":"damage_01", "visible":False}]))
print(scene.scene_id, len(scene.elements), OUT)
