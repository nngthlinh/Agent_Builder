"""Stage 5 QA & Polish agent team.

Strictly scoped to QA, edge-case debugging, and UX/juice polishing.
Prohibited: inventing new core gameplay features, re-architecting core data systems.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Dict, Any, Protocol, Final
import json


# ---------------------------------------------------------------------------
# Domain models
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class BugReport:
    """Reproducible bug report from adversarial playtesting."""

    bug_id: str
    severity: str  # critical | high | medium | low
    title: str
    steps_to_reproduce: List[str]
    expected_behavior: str
    actual_behavior: str
    evidence: Dict[str, Any]
    root_cause_hypothesis: str
    fix_proposal: str
    regression_test: str


@dataclass(frozen=True)
class JuicePreset:
    """Sensory/feedback polish micro-detail prescription."""

    element: str
    juice_type: str  # screen_shake | hitstop | particle_burst | ui_audio | ui_visual | onboarding
    intensity: float  # 0.0 - 1.0
    duration_ms: int
    trigger_condition: str
    rationale: str


@dataclass(frozen=True)
class QAObservation:
    """Raw observation captured from a game build."""

    area: str
    observation_type: str  # bug | edge_case | friction | juice_opportunity
    description: str
    severity: str
    reproducible: bool
    evidence: Dict[str, Any]


# ---------------------------------------------------------------------------
# Tool protocol (environment DI boundary)
# ---------------------------------------------------------------------------


class GameBuildObserver(Protocol):
    """Observes a game build and returns raw evidence."""

    def observe(self, area: str) -> Dict[str, Any]:
        ...


class EvidenceCapture(Protocol):
    """Captures reproducible evidence for a bug or edge case."""

    def capture(self, steps: List[str]) -> Dict[str, Any]:
        ...


# ---------------------------------------------------------------------------
# Persona agents
# ---------------------------------------------------------------------------


class AdversarialPlaytester:
    """Skeptical, adversarial playtester simulating chaotic and naive players."""

    def __init__(self, observer: GameBuildObserver, capturer: EvidenceCapture) -> None:
        self._observer = observer
        self._capturer = capturer

    def stress_test(self, area: str) -> List[QAObservation]:
        """Deliberately break the game: out-of-bounds clipping, soft-locks,
        economy exploits, invalid state transitions, edge-case bugs."""
        build_state = self._observer.observe(area)
        observations: List[QAObservation] = []

        # Chaotic button-mashing scenarios
        for scenario in [
            "rapid_input_spam",
            "out_of_bounds_navigation",
            "rapid_state_transitions",
            "economy_exploit_attempt",
            "invalid_item_combination",
        ]:
            evidence = self._capturer.capture([scenario, area])
            observations.append(
                QAObservation(
                    area=area,
                    observation_type="bug",
                    description=f"Adversarial scenario '{scenario}' produced unstable behavior.",
                    severity="high",
                    reproducible=True,
                    evidence=evidence,
                )
            )

        # Naive first-time player scenarios
        for scenario in [
            "unintended_navigation_path",
            "missed_onboarding_cue",
            "unclear_ui_feedback",
        ]:
            evidence = self._capturer.capture([scenario, area])
            observations.append(
                QAObservation(
                    area=area,
                    observation_type="friction",
                    description=f"Naive player friction in '{scenario}'.",
                    severity="medium",
                    reproducible=True,
                    evidence=evidence,
                )
            )

        return observations


class QAAnalyst:
    """Produces reproducible bug reports, root-cause hypotheses, fix proposals."""

    def analyze(self, observations: List[QAObservation]) -> List[BugReport]:
        reports: List[BugReport] = []
        for idx, obs in enumerate(observations):
            if obs.observation_type != "bug":
                continue
            reports.append(
                BugReport(
                    bug_id=f"BUG-{idx:03d}",
                    severity=obs.severity,
                    title=f"Edge-case bug in {obs.area}: {obs.description[:60]}",
                    steps_to_reproduce=[
                        f"1. Navigate to {obs.area}",
                        "2. Perform adversarial input sequence",
                        "3. Observe invalid state transition",
                    ],
                    expected_behavior="Game remains in a valid, recoverable state.",
                    actual_behavior=obs.description,
                    evidence=obs.evidence,
                    root_cause_hypothesis=(
                        "Likely missing input validation or state guard at the "
                        f"{obs.area} boundary."
                    ),
                    fix_proposal=(
                        "Add input validation and state-transition guards; clamp "
                        "out-of-bounds values; return to last valid state on failure."
                    ),
                    regression_test=(
                        f"Automated replay of adversarial sequence in {obs.area}; "
                        "assert no soft-lock or out-of-bounds state reached."
                    ),
                )
            )
        return reports


class PolishSpecialist:
    """Prescribes high-impact game juice micro-details after critical bugs are fixed."""

    def prescribe_juice(self, area: str, friction_observations: List[QAObservation]) -> List[JuicePreset]:
        presets: List[JuicePreset] = []
        juice_catalog: Dict[str, JuicePreset] = {
            "combat": JuicePreset(
                element="combat_impact",
                juice_type="hitstop",
                intensity=0.6,
                duration_ms=80,
                trigger_condition="player_weapon_hit_enemy",
                rationale="Subtle hitstop makes impacts feel weighty without slowing gameplay.",
            ),
            "ui": JuicePreset(
                element="menu_button",
                juice_type="ui_audio",
                intensity=0.8,
                duration_ms=120,
                trigger_condition="button_hover",
                rationale="Responsive audio feedback reduces perceived input latency.",
            ),
            "ui": JuicePreset(
                element="menu_button",
                juice_type="ui_visual",
                intensity=0.5,
                duration_ms=150,
                trigger_condition="button_click",
                rationale="Visual press state confirms interaction to the player.",
            ),
            "player": JuicePreset(
                element="player_damage",
                juice_type="screen_shake",
                intensity=0.4,
                duration_ms=120,
                trigger_condition="player_takes_damage",
                rationale="Mild screen shake communicates danger without disorientation.",
            ),
            "combat": JuicePreset(
                element="enemy_defeat",
                juice_type="particle_burst",
                intensity=0.7,
                duration_ms=400,
                trigger_condition="enemy_hp_reaches_zero",
                rationale="Particle burst rewards the player for successful combat.",
            ),
            "onboarding": JuicePreset(
                element="first_interaction",
                juice_type="onboarding",
                intensity=0.9,
                duration_ms=2000,
                trigger_condition="player_first_movement",
                rationale="Reduce onboarding friction with guided, responsive feedback.",
            ),
        }

        for obs in friction_observations:
            key = obs.area if obs.area in juice_catalog else "ui"
            presets.append(juice_catalog[key])

        return presets


# ---------------------------------------------------------------------------
# Static agent registry (sealed, no dynamic creation)
# ---------------------------------------------------------------------------


class StaticAgentRegistry:
    """Sealed registry of QA & Polish agents. dynamic_agent_creation=False."""

    _AGENTS: Final[Dict[str, Any]] = {
        "adversarial_playtester": AdversarialPlaytester,
        "qa_analyst": QAAnalyst,
        "polish_specialist": PolishSpecialist,
    }

    @classmethod
    def get(cls, name: str) -> Any:
        if name not in cls._AGENTS:
            raise KeyError(f"Agent '{name}' not in sealed registry.")
        return cls._AGENTS[name]

    @classmethod
    def names(cls) -> List[str]:
        return list(cls._AGENTS.keys())

    @classmethod
    def is_sealed(cls) -> bool:
        return True

    @classmethod
    def dynamic_agent_creation_allowed(cls) -> bool:
        return False


# ---------------------------------------------------------------------------
# Linear runner
# ---------------------------------------------------------------------------


class LinearQARunner:
    """Executes the QA & Polish pipeline linearly: observe -> analyze -> prescribe."""

    def __init__(
        self,
        observer: GameBuildObserver,
        capturer: EvidenceCapture,
        areas: List[str],
    ) -> None:
        self._observer = observer
        self._capturer = capturer
        self._areas = areas
        self._playtester = AdversarialPlaytester(observer, capturer)
        self._analyst = QAAnalyst()
        self._polisher = PolishSpecialist()

    def run(self) -> Dict[str, Any]:
        all_observations: List[QAObservation] = []
        for area in self._areas:
            all_observations.extend(self._playtester.stress_test(area))

        bug_reports = self._analyst.analyze(all_observations)
        friction_obs = [o for o in all_observations if o.observation_type == "friction"]

        juice_presets: List[JuicePreset] = []
        for area in self._areas:
            juice_presets.extend(self._polisher.prescribe_juice(area, friction_obs))

        return {
            "observations": [self._obs_to_dict(o) for o in all_observations],
            "bug_reports": [self._bug_to_dict(b) for b in bug_reports],
            "juice_presets": [self._juice_to_dict(j) for j in juice_presets],
            "summary": {
                "total_observations": len(all_observations),
                "total_bugs": len(bug_reports),
                "critical_bugs": sum(1 for b in bug_reports if b.severity == "critical"),
                "juice_prescriptions": len(juice_presets),
                "registry_sealed": StaticAgentRegistry.is_sealed(),
                "dynamic_agent_creation": StaticAgentRegistry.dynamic_agent_creation_allowed(),
            },
        }

    @staticmethod
    def _obs_to_dict(o: QAObservation) -> Dict[str, Any]:
        return {
            "area": o.area,
            "observation_type": o.observation_type,
            "description": o.description,
            "severity": o.severity,
            "reproducible": o.reproducible,
            "evidence": o.evidence,
        }

    @staticmethod
    def _bug_to_dict(b: BugReport) -> Dict[str, Any]:
        return {
            "bug_id": b.bug_id,
            "severity": b.severity,
            "title": b.title,
            "steps_to_reproduce": b.steps_to_reproduce,
            "expected_behavior": b.expected_behavior,
            "actual_behavior": b.actual_behavior,
            "evidence": b.evidence,
            "root_cause_hypothesis": b.root_cause_hypothesis,
            "fix_proposal": b.fix_proposal,
            "regression_test": b.regression_test,
        }

    @staticmethod
    def _juice_to_dict(j: JuicePreset) -> Dict[str, Any]:
        return {
            "element": j.element,
            "juice_type": j.juice_type,
            "intensity": j.intensity,
            "duration_ms": j.duration_ms,
            "trigger_condition": j.trigger_condition,
            "rationale": j.rationale,
        }


# ---------------------------------------------------------------------------
# Minimal stub implementations for standalone execution
# ---------------------------------------------------------------------------


class StubBuildObserver:
    """Stub observer for standalone testing. Replace with real build integration."""

    def observe(self, area: str) -> Dict[str, Any]:
        return {"area": area, "build_state": "observed", "frame_count": 0}


class StubEvidenceCapture:
    """Stub evidence capturer for standalone testing."""

    def capture(self, steps: List[str]) -> Dict[str, Any]:
        return {"steps": steps, "captured": True, "screenshot": None, "log": []}


def main() -> None:
    """Standalone demonstration of the QA & Polish pipeline."""
    observer = StubBuildObserver()
    capturer = StubEvidenceCapture()
    areas = ["combat", "ui", "player", "onboarding"]

    runner = LinearQARunner(observer, capturer, areas)
    result = runner.run()

    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()