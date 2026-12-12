"""Problem-specific settings. Edit this file when the problem statement arrives."""
from dataclasses import dataclass, field
import os

@dataclass
class Spec:
    id_column: str = "id"                       # unique row id in the input CSV
    input_path: str = "data/input.csv"
    output_path: str = "output/output.csv"
    sample_path: str = "data/sample.csv"        # labeled sample (inputs + expected outputs)
    output_columns: list = field(default_factory=lambda: ["id", "status", "justification"])
    # column -> allowed values (closed enums). Missing key = free text.
    enums: dict = field(default_factory=lambda: {"status": ["ok", "escalate"]})
    # columns that must be non-empty and non-generic
    required_text: list = field(default_factory=lambda: ["justification"])
    min_justification_chars: int = 25
    # columns scored in eval
    eval_columns: list = field(default_factory=lambda: ["status"])
    max_retries_validation: int = 2
    image_column: str = ""              # CSV column with image paths (";"-separated). Empty = images off
    image_base_dir: str = "."            # image paths must stay inside this folder
    max_images_per_row: int = 4
    max_image_bytes: int = 5_000_000
    rules: list = field(default_factory=list)   # fn(output_row, input_row_or_None) -> error string or None
    max_field_chars: int = 2000          # each input field is truncated to this before reaching the model

MODEL = os.environ.get("ORCH_MODEL", "claude-sonnet-5-5")
FALLBACK_MODEL = os.environ.get("ORCH_FALLBACK_MODEL", "claude-haiku-5-5")
PRICE_PER_MTOK = {"in": float(os.environ.get("ORCH_PRICE_IN", 3.0)),     # $/1M tokens; set env vars to your model's real price
                  "out": float(os.environ.get("ORCH_PRICE_OUT", 15.0))}
CACHE_DIR = ".cache"
CHECKPOINT = ".checkpoint.jsonl"
FAILED_LOG = "output/failed_rows.jsonl"

MAX_SPEND_USD = float(os.environ.get("ORCH_MAX_SPEND_USD", 2.0))   # run stops before spending more than this
