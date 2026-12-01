"""The one exception type for known failures that stop a run."""


class DepositFeeError(ValueError):
    """A known problem with the input that stops the run.

    The message is written for the operations team: what is wrong and what to
    check. It subclasses ValueError because every case is missing or bad input.
    """
