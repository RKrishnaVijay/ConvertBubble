"""Runs conversions on a background thread so the bubble never freezes."""
from PySide6.QtCore import QThread, Signal

from ..converter import MERGE, ConversionError, convert, merge

GENERIC_ERROR = "Something went wrong while converting. Please try again."


class ConvertJob(QThread):
    progress = Signal(int, int)        # files done, total
    done = Signal(bool, str, object)   # ok, message for the user, last output path

    def __init__(self, paths, choice, out_dir=None, available=None):
        super().__init__()
        self.paths, self.choice, self.out_dir = list(paths), choice, out_dir
        self.available = available

    def run(self):
        if self.choice == MERGE:
            self.progress.emit(0, 1)
            try:
                out = merge(self.paths, self.out_dir)
                self.done.emit(True, f"Saved {out.name}", out)
            except ConversionError as exc:
                self.done.emit(False, str(exc), None)
            except Exception:
                self.done.emit(False, GENERIC_ERROR, None)
            return

        total, outputs, errors = len(self.paths), [], []
        for i, path in enumerate(self.paths):
            self.progress.emit(i, total)
            try:
                outputs.append(convert(path, self.choice, self.out_dir, self.available))
            except ConversionError as exc:
                errors.append(str(exc))
            except Exception:  # a bug, not the user's fault; keep it vague
                errors.append(GENERIC_ERROR)
        self.done.emit(*_summary(total, outputs, errors))


def _summary(total, outputs, errors):
    """Turn results into (ok, message, last_output). Only file names, never paths."""
    last = outputs[-1] if outputs else None
    if not errors:
        msg = f"Saved {last.name}" if total == 1 else f"Converted {total} files"
        return True, msg, last
    if not outputs:
        return False, errors[0], None
    return False, f"Converted {len(outputs)} of {total} files. {errors[0]}", last
