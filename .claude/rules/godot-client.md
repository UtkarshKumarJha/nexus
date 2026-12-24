---
paths:
  - "godot_client/**/*.gd"
  - "godot_client/**/*.tscn"
  - "godot_client/**/*.tres"
  - "godot_client/**/*.gdshader"
---

# Godot Client Rules
- Godot is the presentation and input layer, not the authoritative game simulation.
- Do not independently decide damage, cooldowns, collisions, targeting outcomes, deaths, or objective state in GDScript. Display authoritative state/events supplied by the runtime.
- Keep rendering smooth through interpolation/extrapolation of snapshots where safe; never feed interpolated visual transforms back into authoritative state.
- Separate input capture, networking/protocol, presentation, UI, and entity visuals.
- Handle disconnects, stale snapshots, missing entities, and protocol-version mismatches visibly and safely.
- Use stable entity IDs to reconcile snapshots; avoid relying on scene-tree order.
- Optimize visual effects and draw calls only after profiling on the target Fedora hardware.
- Use original or properly licensed art, sound, fonts, animations, and character designs. Track asset provenance and license in the project.
- Validate scene/resource changes with Godot's headless editor/import checks when the executable is available.
