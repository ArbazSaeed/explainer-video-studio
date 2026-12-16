#!/usr/bin/env python3
"""Validate a scene plan against the production rules.

Usage:
  validate_scene_plan.py PLAN.json [--stage storyboard|render] [--json]

Exit codes: 0 = no errors (warnings allowed), 1 = errors found, 2 = bad input.
"""
import argparse
import json
import sys

REQUIRED_SCENE_FIELDS = ["id", "narration", "duration_s", "idea", "hero", "shot", "camera", "layout"]


def word_count(text):
    return len(str(text).split())


def validate(plan, stage):
    errors, warnings = [], []
    proj = plan.get("project", {})
    scenes = plan.get("scenes", [])

    if not scenes:
        errors.append("no scenes defined")
        return errors, warnings

    max_words = proj.get("max_onscreen_words_per_scene", 12)
    max_sub = proj.get("max_subtitle_words", 4)
    smin = proj.get("shot_seconds", {}).get("min", 2)
    smax = proj.get("shot_seconds", {}).get("max", 8)
    target = proj.get("target_seconds")
    tol = proj.get("tolerance_percent", 10) / 100.0

    ids = [s.get("id") for s in scenes]
    if len(set(ids)) != len(ids):
        errors.append("duplicate scene ids")

    prev = None
    total = 0.0
    hero_seen = {}

    for idx, s in enumerate(scenes):
        sid = s.get("id", f"#{idx + 1}")
        where = f"scene {sid}"

        for f in REQUIRED_SCENE_FIELDS:
            if f not in s or s[f] in ("", None):
                errors.append(f"{where}: missing '{f}'")

        dur = s.get("duration_s")
        if isinstance(dur, (int, float)):
            total += dur
            if dur < smin or dur > smax:
                errors.append(f"{where}: duration {dur}s outside {smin}-{smax}s")
        else:
            errors.append(f"{where}: duration_s must be a number")

        supporting = s.get("supporting", [])
        if len(supporting) > 2:
            errors.append(f"{where}: {len(supporting)} supporting elements (max 2)")

        text_items = s.get("onscreen_text", [])
        words = sum(word_count(t) for t in text_items)
        if words > max_words:
            errors.append(f"{where}: {words} on-screen words (max {max_words})")

        for t in text_items:
            if word_count(t) > 8:
                warnings.append(f"{where}: on-screen line '{t[:40]}...' is long; consider a subtitle or cutting it")

        hero = (s.get("hero") or "").strip().lower()
        if hero:
            if hero in hero_seen and not s.get("callback", False):
                warnings.append(
                    f"{where}: hero '{hero}' already used in scene {hero_seen[hero]}; "
                    "mark \"callback\": true if the story returns to it transformed"
                )
            hero_seen.setdefault(hero, sid)

        if prev is not None:
            if s.get("shot") and s.get("shot") == prev.get("shot"):
                errors.append(f"{where}: same shot type '{s.get('shot')}' as previous scene")
            if s.get("layout") and s.get("layout") == prev.get("layout"):
                warnings.append(f"{where}: same layout as previous scene")
            if not str(s.get("new_vs_previous", "")).strip():
                errors.append(f"{where}: missing 'new_vs_previous' (what is new compared with the previous scene)")

        if stage == "render" and not s.get("qc_passed", False):
            errors.append(f"{where}: qc_passed is not true")

        prev = s

    if target:
        lo, hi = target * (1 - tol), target * (1 + tol)
        if not (lo <= total <= hi):
            warnings.append(f"total runtime {total:.0f}s is outside target {target}s ±{int(tol*100)}%")

    if stage == "render" and not proj.get("storyboard_approved", False):
        errors.append("project.storyboard_approved is false: do not render final before approval")

    if stage == "storyboard" and proj.get("storyboard_approved", False):
        warnings.append("storyboard_approved is already true; confirm the approval was for this plan version")

    return errors, warnings


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("plan")
    ap.add_argument("--stage", choices=["storyboard", "render"], default="storyboard")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    try:
        with open(args.plan, encoding="utf-8") as fh:
            plan = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"bad input: {exc}", file=sys.stderr)
        return 2

    errors, warnings = validate(plan, args.stage)
    if args.json:
        print(json.dumps({"errors": errors, "warnings": warnings}, indent=2))
    else:
        for e in errors:
            print(f"ERROR   {e}")
        for w in warnings:
            print(f"WARNING {w}")
        status = "FAIL" if errors else "PASS"
        print(f"{status}: {len(errors)} error(s), {len(warnings)} warning(s), stage={args.stage}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
