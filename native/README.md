# HELX Native Modules

This folder is reserved for optional native acceleration.

Rules:

- do not move working HELX core logic here just for the sake of speed
- only add native modules for profiling-proven hotspots
- keep every native helper isolated behind a Python fallback
- ship compiled outputs through the desktop packaging layer, not by hand

Recommended future uses:

- text ranking / fuzzy match acceleration
- vector math helpers
- audio DSP utilities
- compression / archive helpers
