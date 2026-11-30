"""Command-line interface for deterministic drawing and explicit revisions."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from pydantic import ValidationError

from .compare import compare_images
from .io import load_revision, load_scene, write_json_atomic
from .models import Scene
from .qa import check_scene, report_text
from .render import render_scene
from .revisions import apply_revision, run_manifest


def _new_file(path: Path) -> None:
    if path.exists():
        raise FileExistsError(f"refusing to overwrite versioned output: {path}")


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="archdraw", description="Layered archaeological SVG drawing and revision checks")
    parser.add_argument("--version", action="version", version="archdraw 0.1.0")
    commands = parser.add_subparsers(dest="command", required=True)
    validate = commands.add_parser("validate", help="Validate a scene JSON")
    validate.add_argument("scene")
    validate.add_argument("--export-schema", help="Optionally write the Scene JSON Schema")
    render = commands.add_parser("render", help="Render a scene to SVG and PNG")
    render.add_argument("scene")
    render.add_argument("--svg", required=True)
    render.add_argument("--png", required=True)
    render.add_argument("--scale", type=float, default=1.0)
    render.add_argument("--manifest")
    check = commands.add_parser("check", help="Run lightweight structural and render checks")
    check.add_argument("scene")
    check.add_argument("--svg")
    check.add_argument("--png")
    check.add_argument("--report-json", required=True)
    check.add_argument("--report-text")
    overlay = commands.add_parser("overlay", help="Create reference/render overlay and side-by-side images")
    overlay.add_argument("reference")
    overlay.add_argument("rendered")
    overlay.add_argument("--overlay", required=True)
    overlay.add_argument("--side-by-side", required=True)
    overlay.add_argument("--metrics", required=True)
    overlay.add_argument("--no-resample", action="store_true")
    iterate = commands.add_parser("iterate", help="Apply a whitelisted revision JSON and render a new version")
    iterate.add_argument("scene")
    iterate.add_argument("revision")
    iterate.add_argument("--output-dir", required=True)
    iterate.add_argument("--scale", type=float, default=2.0)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "validate":
            scene = load_scene(args.scene)
            if args.export_schema:
                write_json_atomic(args.export_schema, Scene.model_json_schema())
            print(json.dumps({"scene_id": scene.scene_id, "revision": scene.scene_revision,
                              "layers": len(scene.layers), "elements": len(scene.elements)}, ensure_ascii=False))
            return 0
        if args.command == "render":
            scene = load_scene(args.scene)
            info = render_scene(scene, args.svg, args.png, args.scale)
            if args.manifest:
                report = check_scene(scene, args.svg, args.png)
                manifest = run_manifest(scene, None, args.scene, args.scene, args.svg, args.png,
                                        report.overall_status, {"scale": str(args.scale)})
                write_json_atomic(args.manifest, manifest)
            print(json.dumps(info, ensure_ascii=False))
            return 0
        if args.command == "check":
            scene = load_scene(args.scene)
            report = check_scene(scene, args.svg, args.png)
            write_json_atomic(args.report_json, report)
            if args.report_text:
                _write_text(Path(args.report_text), report_text(report))
            print(json.dumps({"overall_status": report.overall_status,
                              "checks": len(report.checks)}, ensure_ascii=False))
            return 4 if report.overall_status == "fail" else 0
        if args.command == "overlay":
            metrics = compare_images(args.reference, args.rendered, args.overlay,
                                     args.side_by_side, not args.no_resample)
            write_json_atomic(args.metrics, metrics)
            print(json.dumps({key: metrics[key] for key in
                              ("reference_resampled", "mse_0_1", "changed_pixel_fraction_threshold_0_04")}))
            return 0
        if args.command == "iterate":
            input_path = Path(args.scene).resolve()
            revision_path = Path(args.revision).resolve()
            original = load_scene(input_path)
            revision = load_revision(revision_path)
            revised = apply_revision(original, revision)
            output_dir = Path(args.output_dir)
            output_scene = output_dir / f"{revised.scene_id}_r{revised.scene_revision}.json"
            svg_path = output_dir / f"{revised.scene_id}_r{revised.scene_revision}.svg"
            png_path = output_dir / f"{revised.scene_id}_r{revised.scene_revision}.png"
            report_json = output_dir / f"{revised.scene_id}_r{revised.scene_revision}_qa.json"
            report_txt = output_dir / f"{revised.scene_id}_r{revised.scene_revision}_qa.txt"
            manifest_path = output_dir / f"{revised.scene_id}_r{revised.scene_revision}_manifest.json"
            for path in (output_scene, svg_path, png_path, report_json, report_txt, manifest_path):
                _new_file(path)
            if output_scene.resolve() == input_path:
                raise ValueError("input scene cannot be overwritten")
            output_dir.mkdir(parents=True, exist_ok=True)
            write_json_atomic(output_scene, revised)
            render_scene(revised, svg_path, png_path, args.scale)
            report = check_scene(revised, svg_path, png_path)
            write_json_atomic(report_json, report)
            _write_text(report_txt, report_text(report))
            manifest = run_manifest(revised, revision, input_path, output_scene, svg_path, png_path,
                                    report.overall_status, {"scale": str(args.scale)}, revision_path)
            write_json_atomic(manifest_path, manifest)
            print(json.dumps({"output_scene": str(output_scene), "overall_status": report.overall_status,
                              "manifest": str(manifest_path)}, ensure_ascii=False))
            return 4 if report.overall_status == "fail" else 0
        raise ValueError(f"unknown command: {args.command}")
    except (ValidationError, ValueError, FileExistsError, json.JSONDecodeError) as exc:
        print(f"validation/input error: {exc}")
        return 2
    except (RuntimeError, OSError) as exc:
        print(f"runtime error: {exc}")
        return 3
