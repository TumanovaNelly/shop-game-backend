class GameError(Exception):
    pass


class GameNotFound(GameError):
    pass


class InvalidManage(GameError):
    pass


class GameFinished(GameError):
    pass