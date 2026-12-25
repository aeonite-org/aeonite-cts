"""Run explicitly selected C3 targets or verify their artifacts against the pinned specs."""
import os
import signal
import sys

from downstream import LANES, check, load_target, request
from run_header_prose import cancel, run_cli


if __name__ == "__main__":
    if os.name == "posix":
        signal.signal(signal.SIGTERM, cancel)
        signal.signal(signal.SIGHUP, cancel)
    sys.exit(run_cli(None, __doc__, LANES, check, load_target, request))
