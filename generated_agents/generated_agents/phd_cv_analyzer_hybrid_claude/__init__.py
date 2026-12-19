"""phd_cv_analyzer_hybrid_claude: multi-agent PhD applicant CV evaluation.

GAME-architecture scaffold. Four statically registered agents evaluate an
applicant's CV and research profile against a target PhD position / lab call
and produce honest, evidence-backed feedback:

    phd_admissions_evaluator    -> admissions_assessment (verdict, confidence, quotes)
    methodology_fit_auditor     -> methodology_fit (score, paradigm, toolkit gaps)
    evidence_integrity_auditor  -> integrity_report (verified/flagged claims, alerts)
    improvement_strategist      -> final_report (prioritized improvements, outlook)

Topology: diamond with a 1-level manager decision point. The integrity gate
(integrity_score >= 0.7 and no fabrication_alerts) routes to synthesis; failure
triggers one rework pass, and failure after rework blocks delivery rather than
shipping an unverified report.

Entry point: orchestrator.run(applicant_cv, target_lab_call, responder=None).
"""

from .orchestrator import run

__all__ = ["run"]
__version__ = "1.0.0"
