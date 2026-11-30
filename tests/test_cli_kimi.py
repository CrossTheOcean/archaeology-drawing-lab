from pathlib import Path
import json

from archdraw.cli import main
from archdraw.kimi import KimiConfig, build_request, extract_revision

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "samples" / "synthetic"


def test_cli_validate_render_check_iterate(tmp_path):
    scene = SAMPLE / "scene_r1.json"
    assert main(["validate", str(scene)]) == 0
    svg, png = tmp_path / "v1.svg", tmp_path / "v1.png"
    assert main(["render", str(scene), "--svg", str(svg), "--png", str(png)]) == 0
    report = tmp_path / "qa.json"
    assert main(["check", str(scene), "--svg", str(svg), "--png", str(png),
                 "--report-json", str(report)]) == 0
    assert json.loads(report.read_text())["overall_status"] == "manual_review"
    out = tmp_path / "round2"
    args = ["iterate", str(scene), str(SAMPLE / "revision_r1_to_r2.json"),
            "--output-dir", str(out)]
    assert main(args) == 0
    assert (out / "synthetic_vessel_r2.json").exists()
    assert main(args) == 2  # versioned outputs cannot be overwritten


def test_cli_rejects_invalid_scene(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text('{"scene_id": "incomplete"}')
    assert main(["validate", str(bad)]) == 2


def test_kimi_configuration_payload_and_response(tmp_path, monkeypatch):
    for name in ("KIMI_API_KEY", "KIMI_BASE_URL", "KIMI_MODEL"):
        monkeypatch.delenv(name, raising=False)
    try:
        KimiConfig.from_env()
        assert False, "missing credentials must fail"
    except RuntimeError as exc:
        assert "offline revision JSON" in str(exc)
    config = KimiConfig(api_key="not-a-real-secret", base_url="https://example.invalid/v1", model="test-model")
    assert config.endpoint == "https://example.invalid/v1/chat/completions"
    payload = build_request(config, "Inspect drawing", [SAMPLE / "reference.png"])
    assert payload["model"] == "test-model"
    assert payload["messages"][0]["content"][1]["type"] == "image_url"
    revision = json.loads((SAMPLE / "revision_r1_to_r2.json").read_text())
    response = {"choices": [{"message": {"content": "```json\n" + json.dumps(revision) + "\n```"}}]}
    parsed = extract_revision(response)
    assert parsed.revision_id == "offline_shift_neck"
    assert parsed.target_scene_revision == 1
