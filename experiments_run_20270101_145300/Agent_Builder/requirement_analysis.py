"""Builder input contract for the research stage."""

ANALYSIS_INSTRUCTIONS = (
    "Derive requirement_analysis from the user idea before selecting capabilities. "
    "List non-empty strings describing inputs, observable output behavior, failure cases "
    "and how to verify the final product. Separate assumptions from verified evidence."
)


def validate_requirements(evidence):
    requirements = evidence.get("requirement_analysis")
    if not isinstance(requirements, list) or not requirements or not all(
        isinstance(item, str) and item.strip() for item in requirements
    ):
        raise ValueError("Include requirement_analysis as a non-empty list of observable requirements.")
