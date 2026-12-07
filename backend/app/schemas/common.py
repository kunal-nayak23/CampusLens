from enum import Enum


class Module(str, Enum):
    visual_qa = "visual_qa"
    digest = "digest"
    dot_connector = "dot_connector"


class HistoryStatus(str, Enum):
    awaiting_ai = "awaiting_ai"
    completed = "completed"
    failed = "failed"
