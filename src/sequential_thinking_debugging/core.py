"""
Sequential Thinking Debugging — Step-by-step root cause analysis framework.

Implements structured debugging chains that maintain context across system layers.
Each thinking step builds on previous steps, propagates constraints, and traces
backward from symptoms to root causes in multi-layer architectures.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Optional


class StepType(Enum):
    OBSERVATION = "observation"
    HYPOTHESIS = "hypothesis"
    PREDICTION = "prediction"
    TEST = "test"
    ELIMINATION = "elimination"
    CONFIRMATION = "confirmation"
    ROOT_CAUSE = "root_cause"
    REVISION = "revision"


class HypothesisStatus(Enum):
    ACTIVE = "active"
    ELIMINATED = "eliminated"
    CONFIRMED = "confirmed"
    SUPERSEDED = "superseded"


@dataclass(frozen=True)
class SystemLayer:
    """A layer in the system architecture being debugged."""
    name: str
    description: str
    technologies: list[str] = field(default_factory=list)


@dataclass
class ThinkingStep:
    """A single step in the sequential thinking chain."""
    number: int
    step_type: StepType
    content: str
    references_steps: list[int] = field(default_factory=list)
    layer: Optional[str] = None
    hypothesis_id: Optional[str] = None
    constraint_applied: Optional[str] = None
    timestamp: str = ""

    def to_dict(self) -> dict:
        return {
            "number": self.number,
            "type": self.step_type.value,
            "content": self.content,
            "references": self.references_steps,
            "layer": self.layer,
            "hypothesis_id": self.hypothesis_id,
            "constraint": self.constraint_applied,
            "timestamp": self.timestamp,
        }


@dataclass
class Hypothesis:
    """A tracked hypothesis with status and evidence."""
    id: str
    description: str
    layer: str
    predicted_behavior: str
    introduced_at_step: int
    status: HypothesisStatus = HypothesisStatus.ACTIVE
    eliminated_at_step: Optional[int] = None
    elimination_reason: str = ""
    evidence_for: list[str] = field(default_factory=list)
    evidence_against: list[str] = field(default_factory=list)


@dataclass
class QuantitativeConstraint:
    """A numeric constraint that all hypotheses must explain."""
    name: str
    value: Any
    unit: str
    description: str
    introduced_at_step: int


@dataclass(frozen=True)
class RootCause:
    """The identified root cause of the bug."""
    layer: str
    description: str
    mechanism: str
    fix_description: str
    confirmed_at_step: int
    total_steps: int


@dataclass(frozen=True)
class DebugReport:
    """Complete debugging session report."""
    symptom: str
    root_cause: Optional[RootCause]
    total_steps: int
    layers_investigated: list[str]
    hypotheses_explored: int
    hypotheses_eliminated: int
    constraints_used: int
    duration_seconds: float
    steps: list[dict]


class DebuggingChain:
    """Manages a sequential thinking chain for systematic debugging.

    Key principles:
    - Start with quantitative constraints (frequencies, timings, patterns)
    - Map system layers before investigating
    - Make hypotheses explicit with predictions
    - Eliminate hypotheses that contradict constraints
    - Trace backward from symptom to root cause
    - Never stop at "unusual" — keep asking "why"
    """

    def __init__(self, symptom: str, layers: Optional[list[SystemLayer]] = None):
        self.symptom = symptom
        self.layers = list(layers) if layers else []
        self.steps: list[ThinkingStep] = []
        self.hypotheses: dict[str, Hypothesis] = {}
        self.constraints: list[QuantitativeConstraint] = []
        self._start_time = time.monotonic()
        self._hypothesis_counter = 0

    @property
    def current_step(self) -> int:
        return len(self.steps)

    def add_layer(self, name: str, description: str, technologies: Optional[list[str]] = None) -> SystemLayer:
        """Register a system layer for investigation."""
        layer = SystemLayer(name=name, description=description, technologies=technologies or [])
        self.layers.append(layer)
        return layer

    def observe(self, content: str, layer: Optional[str] = None) -> ThinkingStep:
        """Record an observation about the system."""
        return self._add_step(StepType.OBSERVATION, content, layer=layer)

    def add_constraint(self, name: str, value: Any, unit: str, description: str) -> QuantitativeConstraint:
        """Add a quantitative constraint that all hypotheses must explain."""
        step = self._add_step(
            StepType.OBSERVATION,
            f"Constraint: {name} = {value} {unit}. {description}",
        )
        constraint = QuantitativeConstraint(
            name=name, value=value, unit=unit,
            description=description, introduced_at_step=step.number,
        )
        self.constraints.append(constraint)
        return constraint

    def hypothesize(
        self,
        description: str,
        layer: str,
        predicted_behavior: str,
        references: Optional[list[int]] = None,
    ) -> Hypothesis:
        """Propose a hypothesis with a specific prediction."""
        self._hypothesis_counter += 1
        h_id = f"H{self._hypothesis_counter}"
        step = self._add_step(
            StepType.HYPOTHESIS,
            f"[{h_id}] {description}. Predicts: {predicted_behavior}",
            layer=layer,
            hypothesis_id=h_id,
            references=references,
        )
        hypothesis = Hypothesis(
            id=h_id,
            description=description,
            layer=layer,
            predicted_behavior=predicted_behavior,
            introduced_at_step=step.number,
        )
        self.hypotheses[h_id] = hypothesis
        return hypothesis

    def test_hypothesis(self, hypothesis_id: str, test_result: str, passed: bool) -> ThinkingStep:
        """Record the result of testing a hypothesis."""
        h = self.hypotheses.get(hypothesis_id)
        if not h:
            raise ValueError(f"Unknown hypothesis: {hypothesis_id}")

        if passed:
            h.evidence_for.append(test_result)
        else:
            h.evidence_against.append(test_result)

        return self._add_step(
            StepType.TEST,
            f"Test [{hypothesis_id}]: {test_result}. {'PASSED' if passed else 'FAILED'}",
            layer=h.layer,
            hypothesis_id=hypothesis_id,
        )

    def eliminate(self, hypothesis_id: str, reason: str, constraint: Optional[str] = None) -> ThinkingStep:
        """Eliminate a hypothesis with explicit reasoning."""
        h = self.hypotheses.get(hypothesis_id)
        if not h:
            raise ValueError(f"Unknown hypothesis: {hypothesis_id}")

        h.status = HypothesisStatus.ELIMINATED
        h.eliminated_at_step = self.current_step + 1
        h.elimination_reason = reason

        return self._add_step(
            StepType.ELIMINATION,
            f"ELIMINATE [{hypothesis_id}]: {reason}",
            layer=h.layer,
            hypothesis_id=hypothesis_id,
            constraint=constraint,
        )

    def confirm_root_cause(
        self,
        hypothesis_id: str,
        mechanism: str,
        fix_description: str,
    ) -> RootCause:
        """Confirm a hypothesis as the root cause."""
        h = self.hypotheses.get(hypothesis_id)
        if not h:
            raise ValueError(f"Unknown hypothesis: {hypothesis_id}")

        h.status = HypothesisStatus.CONFIRMED
        step = self._add_step(
            StepType.ROOT_CAUSE,
            f"ROOT CAUSE [{hypothesis_id}]: {mechanism}. Fix: {fix_description}",
            layer=h.layer,
            hypothesis_id=hypothesis_id,
        )

        return RootCause(
            layer=h.layer,
            description=h.description,
            mechanism=mechanism,
            fix_description=fix_description,
            confirmed_at_step=step.number,
            total_steps=self.current_step,
        )

    def revise(self, revises_step: int, new_content: str) -> ThinkingStep:
        """Revise a previous thinking step with new understanding."""
        return self._add_step(
            StepType.REVISION,
            f"REVISION of step {revises_step}: {new_content}",
            references=[revises_step],
        )

    def active_hypotheses(self) -> list[Hypothesis]:
        """Return all hypotheses that haven't been eliminated."""
        return [h for h in self.hypotheses.values() if h.status == HypothesisStatus.ACTIVE]

    def check_constraints(self, hypothesis_id: str) -> list[str]:
        """Check if a hypothesis is consistent with all quantitative constraints."""
        violations = []
        h = self.hypotheses.get(hypothesis_id)
        if not h:
            return [f"Unknown hypothesis: {hypothesis_id}"]
        # Constraints are checked by the human/agent — this returns the list for review
        for c in self.constraints:
            violations.append(
                f"Does [{hypothesis_id}] explain {c.name} = {c.value} {c.unit}? ({c.description})"
            )
        return violations

    def generate_report(self) -> DebugReport:
        """Generate the final debugging report."""
        elapsed = time.monotonic() - self._start_time
        layers_investigated = list({s.layer for s in self.steps if s.layer})
        root_cause = None
        for h in self.hypotheses.values():
            if h.status == HypothesisStatus.CONFIRMED:
                root_cause = RootCause(
                    layer=h.layer,
                    description=h.description,
                    mechanism=h.evidence_for[0] if h.evidence_for else "",
                    fix_description="",
                    confirmed_at_step=self.current_step,
                    total_steps=self.current_step,
                )

        return DebugReport(
            symptom=self.symptom,
            root_cause=root_cause,
            total_steps=self.current_step,
            layers_investigated=layers_investigated,
            hypotheses_explored=len(self.hypotheses),
            hypotheses_eliminated=sum(
                1 for h in self.hypotheses.values()
                if h.status == HypothesisStatus.ELIMINATED
            ),
            constraints_used=len(self.constraints),
            duration_seconds=round(elapsed, 2),
            steps=[s.to_dict() for s in self.steps],
        )

    def save_chain(self, output_path: Path) -> None:
        """Save the thinking chain to a JSON file."""
        report = self.generate_report()
        data = {
            "symptom": report.symptom,
            "total_steps": report.total_steps,
            "layers": [{"name": l.name, "description": l.description} for l in self.layers],
            "constraints": [
                {"name": c.name, "value": c.value, "unit": c.unit, "description": c.description}
                for c in self.constraints
            ],
            "hypotheses": {
                h_id: {
                    "description": h.description, "layer": h.layer,
                    "status": h.status.value, "introduced_at": h.introduced_at_step,
                    "eliminated_at": h.eliminated_at_step, "reason": h.elimination_reason,
                }
                for h_id, h in self.hypotheses.items()
            },
            "steps": report.steps,
            "root_cause": {
                "layer": report.root_cause.layer,
                "description": report.root_cause.description,
                "mechanism": report.root_cause.mechanism,
            } if report.root_cause else None,
        }
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(data, indent=2))

    def _add_step(
        self,
        step_type: StepType,
        content: str,
        layer: Optional[str] = None,
        hypothesis_id: Optional[str] = None,
        constraint: Optional[str] = None,
        references: Optional[list[int]] = None,
    ) -> ThinkingStep:
        step = ThinkingStep(
            number=self.current_step + 1,
            step_type=step_type,
            content=content,
            references_steps=references or [],
            layer=layer,
            hypothesis_id=hypothesis_id,
            constraint_applied=constraint,
            timestamp=datetime.now(timezone.utc).isoformat(),
        )
        self.steps.append(step)
        return step


def load_chain(path: Path) -> dict:
    """Load a saved debugging chain from JSON."""
    return json.loads(path.read_text())
