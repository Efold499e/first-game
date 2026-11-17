"""Check interaction asset metadata and files; never certifies appearance or contact.

Contract-only mode deliberately returns needs_review for the current draft.
Optional sprite manifests must supply the new interaction animations explicitly.
"""
import argparse
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = {
    "elevator": {"anchors": {"call_button", "doorway", "cabin_floor"},
                 "guards": {"line_of_sight", "doorway_occupied_blocks_close"},
                 "animations": {"button_press"}},
    "bench": {"anchors": {"pelvis_seat", "foot_support_left", "foot_support_right", "stand_exit"},
              "guards": {"seat_available", "standing_capsule_and_exit_clear"},
              "animations": {"sit_down", "seated", "stand_up"}},
    "bicycle": {"anchors": {"pelvis_saddle", "grip_left", "grip_right", "pedal_left", "pedal_right", "exit_left", "exit_right"},
                "guards": {"vehicle_available", "shared_rider_vehicle_heading", "only_one_motion_authority", "dismount_capsule_and_exit_clear"},
                "animations": {"mount", "riding_idle", "pedal", "stop", "dismount"}},
}


def check_contract(data, root=ROOT):
    errors, pending = [], []
    if data.get("version") != 1:
        errors.append("unsupported contract version")
    anchor = data.get("style_anchor")
    if not isinstance(anchor, str) or not (root / anchor).is_file():
        errors.append("style_anchor is missing or does not exist")
    interactions = data.get("interactions", {})
    if not isinstance(interactions, dict):
        return errors + ["interactions must be an object"], pending
    for name, spec in REQUIRED.items():
        item = interactions.get(name)
        if not isinstance(item, dict):
            errors.append(f"missing interaction: {name}")
            continue
        for field in ("anchors", "guards"):
            values = item.get(field)
            if not isinstance(values, list) or any(not isinstance(v, str) for v in values):
                errors.append(f"{name}.{field} must be a string list")
            else:
                for missing in sorted(spec[field] - set(values)):
                    errors.append(f"{name}.{field} missing {missing}")
        states = item.get("states", [])
        if not isinstance(states, list) or not states or len(states) != len(set(states)):
            errors.append(f"{name}.states must be a nonempty unique list")
    policy = data.get("retry_policy", {})
    attempts = policy.get("max_targeted_attempts_per_issue_before_method_change")
    if type(attempts) is not int or not 1 <= attempts <= 2:
        errors.append("targeted retry cap must be 1 or 2")
    for name in ("fix_source_or_camera_before_retry_if_invalid", "save_failed_originals_and_failure_reasons", "do_not_overwrite_accepted_assets"):
        if policy.get(name) is not True:
            errors.append(f"retry policy must retain {name}")
    for guard in ("source_anchor_is_expected_position_not_observed_candidate_position", "low_confidence_semantic_detection_requires_review", "numeric_pass_does_not_imply_visual_acceptance"):
        if guard not in data.get("measurement_guards", []):
            errors.append("missing measurement guard: " + guard)
    if data.get("status") != "calibrated":
        pending.append("reference/camera/tolerances are not marked calibrated")
    pending.append("actual rendered appearance, motion and contact require independent evidence")
    return errors, pending


def check_manifest(data, directory):
    errors, pending = [], []
    animations = data.get("animations", {})
    if not isinstance(animations, dict):
        return ["manifest.animations must be an object"], pending
    for group in REQUIRED.values():
        for action in sorted(group["animations"]):
            if not animations.get(action):
                errors.append("missing interaction animation: " + action)
    canvas = data.get("canvas")
    if not isinstance(canvas, list) or len(canvas) != 2 or any(type(v) is not int or v <= 0 for v in canvas):
        return errors + ["canvas must be two positive integers"], pending
    anchor = data.get("anchor")
    if not isinstance(anchor, list) or len(anchor) != 2 or any(not isinstance(v, (int, float)) or not math.isfinite(v) for v in anchor):
        errors.append("anchor must contain two finite coordinates")
    elif any(not 0 <= anchor[i] < canvas[i] for i in range(2)):
        errors.append("anchor is outside canvas")
    try:
        from PIL import Image
    except ImportError:
        return errors, pending + ["Pillow unavailable; image decode/alpha not checked"]
    for action, directions in animations.items():
        if not isinstance(directions, dict):
            errors.append(f"{action}: directions must be an object")
            continue
        for direction, frames in directions.items():
            if not isinstance(frames, list) or not frames:
                errors.append(f"{action}/{direction}: empty frame sequence")
                continue
            for index, frame in enumerate(frames):
                label = f"{action}/{direction}/{index}"
                if not isinstance(frame, dict):
                    errors.append(label + ": frame must be an object")
                    continue
                seconds = frame.get("seconds")
                if type(seconds) not in (int, float) or not math.isfinite(seconds) or seconds <= 0:
                    errors.append(label + ": duration must be positive and finite")
                filename = frame.get("file")
                if not isinstance(filename, str):
                    errors.append(label + ": file path is missing")
                    continue
                try:
                    with Image.open(directory / filename) as image:
                        image.load()
                        if list(image.size) != canvas:
                            errors.append(label + ": wrong canvas")
                        if "A" not in image.getbands():
                            errors.append(label + ": missing alpha channel")
                        else:
                            alpha = image.getchannel("A")
                            box = alpha.getbbox()
                            if not box:
                                errors.append(label + ": empty alpha")
                            elif box[0] == 0 or box[1] == 0 or box[2] == canvas[0] or box[3] == canvas[1]:
                                pending.append(label + ": edge contact requires clipping review")
                            if alpha.getextrema()[0] != 0:
                                errors.append(label + ": no fully transparent pixels")
                except (OSError, ValueError) as exc:
                    errors.append(label + ": cannot decode image: " + str(exc))
    if data.get("status") != "visually_accepted":
        pending.append("manifest is not visually accepted; this checker cannot grant that status")
    return errors, pending


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("contract", type=Path)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        data = json.loads(args.contract.read_text(encoding="utf-8"))
        errors, pending = check_contract(data)
        if args.manifest:
            manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
            more_errors, more_pending = check_manifest(manifest, args.manifest.parent)
            errors += more_errors
            pending += more_pending
    except (OSError, ValueError, TypeError, AttributeError) as exc:
        errors, pending = [str(exc)], []
    report = {"status": "reject" if errors else "needs_review" if pending else "candidate_pass",
              "errors": errors, "pending": pending,
              "note": "Contract/file checks cannot establish proportions, semantic contact, animation or visual acceptance."}
    text = json.dumps(report, ensure_ascii=False, indent=2)
    print(text)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n", encoding="utf-8")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
