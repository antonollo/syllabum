"""Formal boundary contracts shared between Product and AI Engine.

This package MUST remain free of dependencies on `product` or `ai_engine`.
"""

from contracts.base import (
    ContractModel,
    FeedbackRoute,
    HttpUrlStr,
    ItemType,
    NonEmptyStr,
    ProjectScale,
    ResourceKind,
)
from contracts.briefing import BriefingInput
from contracts.learning_engine import LearningEnginePort, StepReporter
from contracts.learning_path import (
    ActivityItem,
    CuratedReferenceResource,
    IngestedSourceResource,
    ItemResource,
    MilestoneItem,
    StudyItem,
    SynthesizedLearningPath,
    SynthesizedSection,
    SynthesizedSectionItem,
)
from contracts.proposal import (
    ExplicitExclusion,
    FeedbackInput,
    FeedbackRevisionOutput,
    MappedSource,
    PlannedItem,
    PlannedSection,
    ProposalPayload,
)

__all__ = [
    "ActivityItem",
    "BriefingInput",
    "ContractModel",
    "CuratedReferenceResource",
    "ExplicitExclusion",
    "FeedbackInput",
    "FeedbackRevisionOutput",
    "FeedbackRoute",
    "HttpUrlStr",
    "IngestedSourceResource",
    "ItemResource",
    "ItemType",
    "LearningEnginePort",
    "MappedSource",
    "MilestoneItem",
    "NonEmptyStr",
    "PlannedItem",
    "PlannedSection",
    "ProjectScale",
    "ProposalPayload",
    "ResourceKind",
    "StepReporter",
    "StudyItem",
    "SynthesizedLearningPath",
    "SynthesizedSection",
    "SynthesizedSectionItem",
]
