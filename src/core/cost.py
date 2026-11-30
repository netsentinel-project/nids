"""Runtime cost measurement: wall time, peak RSS memory, inference latency, hardware info."""

import os
import platform
import threading
import time
from pathlib import Path
from typing import Any

import numpy as np
import psutil


class Timer:
    """Context manager measuring elapsed wall-clock seconds."""

    def __init__(self) -> None:
        self._start: float = 0.0
        self.elapsed_seconds: float = 0.0

    def __enter__(self) -> "Timer":
        self._start = time.perf_counter()
        return self

    def __exit__(self, *_: Any) -> None:
        self.elapsed_seconds = time.perf_counter() - self._start


class PeakRSS:
    """Context manager polling process RSS every ~0.1 s to record peak memory usage."""

    def __init__(self, interval: float = 0.1) -> None:
        self._interval = interval
        self._proc = psutil.Process()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self.peak_bytes: int = 0

    @property
    def peak_mb(self) -> float:
        """Peak observed RSS in megabytes (MiB)."""
        return self.peak_bytes / (1024.0 * 1024.0)

    def _sample(self) -> None:
        rss = int(self._proc.memory_info().rss)
        if rss > self.peak_bytes:
            self.peak_bytes = rss

    def _poll(self) -> None:
        while not self._stop_event.wait(self._interval):
            self._sample()

    def __enter__(self) -> "PeakRSS":
        self.peak_bytes = int(self._proc.memory_info().rss)
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._poll, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *_: Any) -> None:
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=1.0)
        self._sample()


def measure_inference_ms_per_1k(
    model: Any,
    X_test: np.ndarray,
    n_rows: int = 1000,
    n_runs: int = 5,
) -> float:
    """Return median inference latency in ms per 1,000 rows over `n_runs` trials."""
    if len(X_test) == 0:
        return 0.0
    batch = X_test[:n_rows]
    scale_factor = 1000.0 / float(len(batch))
    timings_ms: list[float] = []
    for _ in range(n_runs):
        t0 = time.perf_counter()
        model.score(batch)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        timings_ms.append(elapsed_ms * scale_factor)
    return float(np.median(timings_ms))


def hardware_info() -> dict[str, Any]:
    """Return machine metadata (`where`, `cpu`, `cores`, `ram_gb`)."""
    is_kaggle = Path("/kaggle").exists() or bool(os.environ.get("KAGGLE_KERNEL_RUN_TYPE"))
    where = "kaggle" if is_kaggle else "local"
    cpu = platform.processor() or platform.machine() or "unknown"
    cores = os.cpu_count() or 0
    ram_gb = round(psutil.virtual_memory().total / (1024.0**3), 2)
    return {
        "where": where,
        "cpu": cpu,
        "cores": int(cores),
        "ram_gb": float(ram_gb),
    }
