"""Each invocation owns its attempts and report."""


class _RunState:
    def __init__(self):
        self.history = []
        self.feedback = {}

    def begin_attempt(self):
        self.handoffs = {}
        self.passed = []
        self.failed = []
        self.steps = []

    def finish_attempt(self):
        cycle = len(self.history) + 1
        self.history.append({
            "cycle": cycle, "steps": self.steps, "passed": self.passed, "failed": self.failed,
        })
        return {
            "status": "failed" if self.failed else "passed",
            "cycle_history": self.history, "cycles_executed": cycle,
            "passed": self.passed, "failed": self.failed,
        }
