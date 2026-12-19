"""Launch the two independently runnable servers together."""
import signal
import subprocess
import sys
import time
from pathlib import Path


def stop(*_):
    raise SystemExit


if __name__ == "__main__":
    processes = []
    signal.signal(signal.SIGTERM, stop)
    try:
        for module in ("backend.server", "frontend.server"):
            processes.append(subprocess.Popen([sys.executable, "-m", module], cwd=Path(__file__).parent))
        while all(p.poll() is None for p in processes):
            time.sleep(.5)
        sys.exit(next(p.returncode for p in processes if p.returncode is not None))
    except KeyboardInterrupt:
        pass
    finally:
        for p in processes:
            if p.poll() is None:
                p.terminate()
        for p in processes:
            p.wait()
