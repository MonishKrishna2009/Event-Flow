"""Expected rule failures. Messages are compared exactly by the tests."""


class ServiceError(Exception):
    message = "Something went wrong."

    def __init__(self, message=None, field=None):
        self.message = message or self.message
        self.field = field
        super().__init__(self.message)


class RegistrationClosed(ServiceError):
    message = "Registration for this competition is closed."


class TeamRequired(ServiceError):
    message = "This competition is for teams only. Create or join a team."


class IndividualOnly(ServiceError):
    message = "This competition is for individuals only."


class AlreadyRegistered(ServiceError):
    message = "You are already registered in this competition."


class TeamNameTaken(ServiceError):
    message = "A team with that name already exists in this competition."


class InvalidJoinCode(ServiceError):
    message = "That join code is not valid."


class TeamFull(ServiceError):
    message = "This team is full."


class WrongPhase(ServiceError):
    message = "This action is not allowed at this stage of the competition."


class NotRankable(ServiceError):
    message = "This entry is not ranked (absent, below minimum size, or marked did not compete)."


class UnscoredEntries(ServiceError):
    def __init__(self, names):
        super().__init__("These entries still need a score: " + ", ".join(names))


class PublishNeedsFutureClose(ServiceError):
    message = "Set a future registration closing time before publishing."


class ParentEventDraft(ServiceError):
    message = "Publish the event before publishing its competitions."


class FrozenField(ServiceError):
    message = "Team sizes and scoring direction cannot change after publishing."


class TimeLocked(ServiceError):
    message = "A time that has already passed cannot be changed, and a new time must be in the future."
    STALE = "That time has already passed; reload the page."


class ConstraintViolated(ServiceError):
    IN_USE = "This record is still in use."
    UNKNOWN_CHECK = "That value breaks a database rule."


class TryAgain(ServiceError):
    message = "Please try again."


class FinalizeFailed(ServiceError):
    message = "Finalize failed; nothing was changed. Try again."


class ValidationError(ServiceError):
    pass


class TooLongToPrint(ServiceError):
    message = ("This certificate cannot be printed: a name or title is too long to fit on one page. "
               "Ask an admin to shorten it.")


class UnsupportedCharacters(ServiceError):
    """A certificate text the bundled font cannot draw faithfully; never replaced silently."""

    def __init__(self, chars):
        listed = ", ".join(f"{c} (U+{ord(c):04X})" for c in chars)
        super().__init__(f"This certificate cannot be printed: the certificate font cannot draw {listed}. "
                         "Ask an admin for help.")
