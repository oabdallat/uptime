from enum import Enum


class CronJobScopeEnum(str, Enum):
    ALL = "all"
    PROJECT = "project"
    ENDPOINTS = "endpoints"
