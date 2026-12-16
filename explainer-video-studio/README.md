# Explainer Video Studio

Free, CPU-only tools for explainer videos with real maps, object scenes, pointers, flights and QA.

## Quick start
```
pip install cairosvg pillow geopandas==0.14.4 basemap-data basemap geonamescache --break-system-packages
python3 tests/test_qa.py
python3 examples/demo_datacenter_box.py out/
python3 examples/demo_example_missile.py out/ --preview
python3 examples/object_sheet.py out/ night-tactical
python3 scripts/validate_scene_plan.py templates/scene-plan.json --stage storyboard
```

## Layout
- `SKILL.md`: workflow, rules, limits
- `lib/studio/`: engine (`core.py`), objects (`objects.py`), maps (`maps.py`), styles (`styles.py`)
- `styles/`: colour and line presets chosen by name in the prompt
- `examples/`: runnable scenes (data centre, the example country missile map, object contact sheet) and their outputs in `examples/output/`
- `tests/test_qa.py`: proves each QA rule catches its defect
- `scripts/`: scene plan validator, FFmpeg assembly
- `references/`, `templates/`, `profiles/`: guidance, prompt-to-spec, channel rules

## Requirements
Python 3.10+, FFmpeg, and the Python packages above. No Blender, no GPU, no paid service.
