from msgspec import Struct


class UserInfo(Struct):
    username: str
    name: str
    email: str
    roles: list[str]
