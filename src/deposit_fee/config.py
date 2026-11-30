"""Where the files live. No user-specific paths.

Order of precedence for each location:
1. Command-line option (--input-dir, --output-dir, --log-file)
2. DEPOSIT_FEE_HOME environment variable, as the base folder
3. The folder holding the .exe (when built), or the current folder

The base folder has the same layout as the original: input/, output/, log.txt.
"""

import os
import sys
from dataclasses import dataclass
from pathlib import Path

HOME_ENV_VAR = "DEPOSIT_FEE_HOME"
DEFAULT_SETTLE_SECONDS = 2.0


@dataclass(frozen=True)
class Settings:
    input_dir: Path
    output_dir: Path
    log_file: Path
    currency: str = "EUR"
    settle_seconds: float = DEFAULT_SETTLE_SECONDS


def base_dir(env=None):
    env = os.environ if env is None else env
    if env.get(HOME_ENV_VAR):
        return Path(env[HOME_ENV_VAR])
    if getattr(sys, "frozen", False):  # running as the PyInstaller .exe
        return Path(sys.executable).resolve().parent
    return Path.cwd()


def build_settings(input_dir=None, output_dir=None, log_file=None,
                   settle_seconds=DEFAULT_SETTLE_SECONDS, env=None):
    base = base_dir(env)
    return Settings(
        input_dir=Path(input_dir) if input_dir else base / "input",
        output_dir=Path(output_dir) if output_dir else base / "output",
        log_file=Path(log_file) if log_file else base / "log.txt",
        settle_seconds=settle_seconds,
    )
