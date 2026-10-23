from enum import Enum


class NotificationChannelEnum(str, Enum):
    TELEGRAM = "telegram"
    SLACK = "slack"
    DISCORD = "discord"
    MATRIX = "matrix"
    NTFY = "ntfy"
