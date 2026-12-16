"""VLA controlled reproduction kit.

Modules
    matrix      experiment matrix: load, expand, validate, cost estimate
    schema      episode log records: build, validate, JSONL I/O
    preprocess  the two controlled preprocessing modes (pad / centre-crop-90)
    backends    policy adapters (openpi, OpenVLA-OFT, SmolVLA, mock) and the env
    runner      episode loop, resume, per-cell card
    card        Reproducibility Card v1.1 generation
    stats       Wilson, McNemar, cluster bootstrap, logistic, LPM, MDE
    report      summaries, comparisons, CSV and LaTeX tables
    fingerprint environment fingerprint
"""

__version__ = "1.0.0"
