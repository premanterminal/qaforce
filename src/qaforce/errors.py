class QAForceError(Exception):
    """An error the user can fix. `hint` says what to type or change."""

    def __init__(self, message, hint=None):
        super().__init__(message)
        self.message = message
        self.hint = hint


class MissingVariable(QAForceError):
    """A {{name}} placeholder has no value."""

    def __init__(self, name, where=""):
        super().__init__(
            f"Variable {{{{{name}}}}} is used {where} but has no value.",
            f"Add it under `variables:` (or in the active environment), or pass `--var {name}=value`.",
        )
        self.name = name
