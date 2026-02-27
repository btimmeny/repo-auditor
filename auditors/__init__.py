from .base import BaseAuditor
from .security import SecurityAuditor
from .regulatory import RegulatoryAuditor
from .specification import SpecificationAuditor
from .code_review import CodeReviewAuditor

ALL_AUDITORS: dict[str, type[BaseAuditor]] = {
    "security": SecurityAuditor,
    "regulatory": RegulatoryAuditor,
    "specification": SpecificationAuditor,
    "code_review": CodeReviewAuditor,
}

__all__ = [
    "BaseAuditor",
    "SecurityAuditor",
    "RegulatoryAuditor",
    "SpecificationAuditor",
    "CodeReviewAuditor",
    "ALL_AUDITORS",
]
