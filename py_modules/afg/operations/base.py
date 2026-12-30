"""Every operation: call it, get a Result. Expected problems become messages, never exceptions."""
from __future__ import annotations

from typing import Any

from ..app import App
from ..result import AfgError, Result


class Operation:
    changes_things = False      # such operations run one at a time

    def __init__(self, app: App):
        self.app = app

    def __call__(self, *args: Any, **kwargs: Any) -> Result:
        if self.changes_things and not self.app.lock.acquire(blocking=False):
            return Result.failure("busy", "Another change is still running. Wait for it to finish.")
        try:
            return self.perform(*args, **kwargs)
        except AfgError as error:
            return Result.failure(error.code, error.message)
        except PermissionError as error:
            self.app.logger.exception("%s", type(self).__name__)
            return Result.failure("permission", "No permission to change %s" % (error.filename or "a file"))
        except Exception as error:
            self.app.logger.exception("%s", type(self).__name__)
            return Result.failure("unexpected", "Something went wrong: %s" % (error or type(error).__name__))
        finally:
            if self.changes_things:
                self.app.lock.release()

    def perform(self, *args: Any, **kwargs: Any) -> Result:
        raise NotImplementedError
