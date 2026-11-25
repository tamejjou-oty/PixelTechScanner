"""
Asynchronous worker thread for non-blocking UI background tasks.
"""

from PySide6.QtCore import QThread, Signal
from typing import Callable, Any
from core.logging_manager import logger


class WorkerThread(QThread):
    """Generic thread worker to run long-running tasks without blocking the UI."""
    
    progress = Signal(int, int, str)  # current, total, message
    finished = Signal(object)          # result
    error = Signal(str)               # error message

    def __init__(self, task_func: Callable, *args, **kwargs):
        super().__init__()
        self.task_func = task_func
        self.args = args
        self.kwargs = kwargs

    def run(self):
        try:
            # Inject progress callback into kwargs if supported
            def on_progress(cur: int, tot: int, msg: str):
                self.progress.emit(cur, tot, msg)

            if "progress_callback" in self.kwargs or "progress_callback" in self.task_func.__code__.co_varnames:
                self.kwargs["progress_callback"] = on_progress

            result = self.task_func(*self.args, **self.kwargs)
            self.finished.emit(result)
        except Exception as e:
            logger.error(f"[WorkerThread] Uncaught exception: {e}", exc_info=True)
            self.error.emit(str(e))
