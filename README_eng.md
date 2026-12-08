# Agent Builder

**A planned Python platform for creating AI agents that can analyze requirements, design other AI agents, and plan their implementation.**

A user describes a need. Agents created with Agent Builder determine what the target agent should do, which tools and data it needs, how its execution loop should work, and what must be verified before implementation. The result is a structured design accompanied by implementation tasks and acceptance criteria.

This README describes the overall architecture and the principles guiding the system's development. A Jupyter/Colab notebook is planned as the execution environment for validating that architecture.

> **Current status:** the project is in the design phase. The `Agent_Builder/` directory contains only a `.gitkeep` placeholder; there is no runnable Python runtime, agent, notebook, or test suite yet. The components, interfaces, and examples below are proposed designs, not implemented features.

## 1. The Problem to Solve

A request such as “create an agent to help with document research” leaves many technical decisions unresolved: document sources, retrieval methods, access permissions, tools, memory, response criteria, and stopping conditions. Before writing code, that request needs to become a design clear enough to implement and evaluate.

Agent Builder aims to provide a reusable foundation for this process. Design agents use tools to inspect the baseline, identify gaps, propose an architecture, and create plans supported by evidence.

The initial scope is **designing agents and identifying the work required to build them**. Code generation, execution of the target agent, and automated debugging are later extensions, once the design workflow has been validated. Producing a design does not mean a working agent has been built.

## 2. Three System Layers

| Layer | Responsibility | Output |
|---|---|---|
| **Agent Builder** | Provide the agent loop, tools, memory, execution environment, and extension mechanisms | A foundation for configuring and running agents |
| **Design agents** | Analyze requirements, inspect the baseline, design the target agent, and evaluate the design | A specification and implementation plan |
| **Target agent** | Perform the user's requested task, such as answering questions about documents | An agent implemented and validated in a subsequent phase |

```mermaid
flowchart TD
    U["User requirements"] --> D["Design agents"]
    B["Agent Builder: runtime and reusable components"] -->|"Create and run"| D
    C["Baseline inventory, code, and authorized documentation"] -->|"Evidence of actual capabilities"| D
    D --> S["Target agent specification and implementation plan"]
    S --> V{"Design validation"}
    V -->|"Gaps or inconsistencies"| D
    V -->|"Criteria met"| H["Design handoff for implementation"]
    H -.-> I["Future extension: coding and testing"]
    B -.->|"Reuse suitable components"| I
    I -.-> T["Working target agent"]
```

Design agents are ordinary agents running on Builder. What distinguishes them is their goals, tools, and available data: they work with requirements, software components, and evaluation criteria to produce a design for another agent.

The baseline here will be the foundation implemented by this project itself. A runnable baseline still needs to be built; examples in the learning materials are not considered an integrated library.

## 3. Foundational Principles

### 3.1. GAME: Model Agents with Explicit Components

The proposed architecture uses the **Goals, Actions, Memory, Environment** decomposition introduced in the AI agents with Python learning materials.

| Component | In the design agent | In the target agent's design |
|---|---|---|
| **Goals** | Produce a verifiable design that meets the requirements | Business objectives, constraints, and completion criteria |
| **Actions** | Inspect the baseline, request information, validate specifications, and export plans | Permitted tools and their input/output contracts |
| **Memory** | Confirmed requirements, evidence, plans, results, and decisions | Data to retain, retention periods, and sharing boundaries |
| **Environment** | An environment that allows document access, tool execution, and artifact storage | Runtime environment, dependencies, permissions, and limits on side effects |

The general loop is: build context → select an action → validate and execute the action → receive the result → update state → continue or stop. The LLM proposes actions; the runtime validates their structure, checks execution permissions, and enforces loop limits.

### 3.2. Tools Have Explicit Contracts; the Environment Supplies Dependencies

Each tool needs a name, purpose, parameter schema, result format, and error representation. For example, a tool that reads the baseline inventory should return discovered components together with evidence, rather than merely stating that something “can be reused.”

A central tool registry helps keep the descriptions presented to the model consistent with the functions actually executed. The environment supplies dependencies such as a repository reader, model client, or artifact store. The model only supplies task parameters; credentials and service connections are managed outside the prompt.

Hiding dependencies from the schema does not establish access control. The runtime must still check which paths may be read, which tools may be called, and where output may be written.

### 3.3. Capabilities Extend Agent Loop Behavior

A tool performs a specific action. **A capability is a component that participates at points in an agent's lifecycle**, such as initialization, before prompt construction, after results arrive, and when checking stopping conditions.

This design allows planning, progress tracking, or logging to be attached to an agent while preserving a shared agent loop. Adding “make a plan” to a prompt is not equivalent to having a capability that manages plans and state.

### 3.4. Planning Sets the Direction; Feedback Determines the Next Step

The system is intended to combine three mechanisms:

| Mechanism | Application to agent design |
|---|---|
| **Ahead-of-time planning** | Create an initial plan from the requirements and tools that are actually available |
| **In-loop planning** | Include the current plan and next step in context; revise them when evidence changes an assumption |
| **Intermediate progress tracking** | After an action, record results, completed work, obstacles, and remaining gaps |

For example, the initial plan might assume that a document retriever can be reused. If baseline inspection shows that this component does not exist, the agent must update the design and add development or integration work instead of continuing to treat it as available.

Updating progress does not guarantee that the plan is correct. A step is only marked complete when its result meets that step's criteria. A model-generated plan is editable data; it must not override user constraints or execution policies.

### 3.5. Balance Flexibility Against Cost

Stable operations such as schema validation, reference checks, and artifact storage should be implemented in code. Context-dependent decisions, such as breaking down requirements or weighing architectural options, can be delegated to the model.

Planning and reflection increase the number of model calls. Evaluation may occur at task milestones, after failures, or after a certain number of loop iterations; its frequency needs to be measured experimentally. The project does not assume that more planning or more agents always produces better results.

The **MATE** principles guide these choices:

- **Model efficiency:** choose a model that meets the required quality while accounting for latency and cost.
- **Action specificity:** define clear actions that reduce invalid or ambiguous parameter combinations.
- **Token efficiency:** include only relevant information and necessary state at each step.
- **Environment safety:** limit tool side effects and favor operations that can be inspected and reversed.

### 3.6. Assign Roles Based on Responsibilities and Evidence

Requirements analysis, architectural design, and result validation are distinct responsibilities. The first version can use one agent to perform them sequentially. Once there is evidence that separating roles helps, Builder can run multiple specialized agents.

If agents are separated, each handoff needs a task, relevant inputs, an output structure, and an execution budget. Separate memory prevents histories from being mixed; shared state should accept only validated results. Call counts and delegation depth must be bounded to avoid recursive call loops.

A persona in a prompt is not an independent agent. Likewise, another agent agreeing with a design does not replace code-based checks and practical experiments.

## 4. From Requirements to a Design

The roles below describe proposed responsibilities; they do not prescribe a particular number of agents or processes.

| Step | Responsibility | Required result |
|---|---|---|
| **1. Clarify requirements** | Identify goals, inputs/outputs, constraints, and open questions | A requirements document, with assumptions recorded separately |
| **2. Inspect the baseline** | Read the available component inventory, code, documentation, and tests | An evidence-backed list of components to reuse, modify, or build |
| **3. Design the agent** | Map requirements to GAME, tools, capabilities, and a workflow | A specification with reasons for the main choices |
| **4. Plan implementation** | Break down the work and identify dependencies | A backlog with outputs, ordering, and acceptance criteria |
| **5. Validate the design** | Find omitted requirements, nonexistent tools, inconsistencies, and missing stopping conditions | A validation report and items requiring revision |
| **6. Hand off the result** | Export consistent artifacts or report blocked work | A design ready for implementation, or a draft that explicitly identifies missing information |

Throughout this process, agents must distinguish **observed evidence**, **assumptions**, and **proposals**. A component that exists only as an idea must not be reported as an existing baseline feature.

When missing information directly affects architecture or access permissions, the agent asks the user and records a waiting status. When call, time, or cost limits are reached, the system returns partial results and remaining tasks rather than reporting full completion.

## 5. Verifiable State and Outputs

Operational state needs to be separate from conversation history. Proposed fields include:

| Group | Contents |
|---|---|
| `requirements` | Requirements with IDs, constraints, and confirmation status |
| `baseline_inventory` | Inspected components, evidence, and limitations |
| `plan` | Plan version, task IDs, dependencies, status, and completion criteria |
| `evidence` | Tool results, source references, and validation results |
| `decisions` | Choices, brief rationale, assumptions, and relevant alternatives |
| `open_questions` | Missing information and affected steps |
| `artifacts` | Versions of specifications, backlogs, and evaluation reports |
| `budget` | Limits and usage for calls, time, tokens, or cost where measurable |

Proposed task statuses are `pending`, `in_progress`, `blocked`, and `done`. The runtime checks evidence and completion conditions before accepting a transition to `done`. If a decision changes, dependent tasks and artifacts need to be reassessed.

Each run aims to deliver four artifacts; these filenames are proposed conventions:

1. **`agent_spec.json`** — the target agent's goals, scope, GAME structure, tool contracts, capabilities, workflow, error handling, and stopping conditions.
2. **`implementation_plan.json`** — required work, dependencies, components to reuse or build, outputs, and acceptance criteria.
3. **`evaluation_plan.json`** — test scenarios, input data, expected results, pass criteria, and measurement methods.
4. **`design_report.md`** — a human-readable explanation of the design, evidence, assumptions, decisions, and open issues.

Artifacts should link requirements → design decisions → implementation tasks → test criteria using IDs. Valid JSON only establishes structural validity; content correctness still requires evidence checks and domain evaluation.

## 6. Example: Designing a Document Question-Answering Agent

**Input request:** “I need an agent that reads course materials, answers questions in Vietnamese, and cites the materials.”

This is an illustration of the expected output, not the result of an actual system run.

The design agent first needs to establish document formats, data volume, authorized sources, and storage requirements. If answers are unavailable, the associated choices are recorded as assumptions or open questions.

| Aspect | Proposed target design |
|---|---|
| Goals | Answer using the supplied documents; explicitly state when evidence is insufficient |
| Actions | Find relevant passages, read original passages, and check citation sources |
| Memory | The question, necessary conversation context, and retrieved passages |
| Environment | An authorized document collection; no independent searches beyond the permitted scope |
| Workflow | Receive question → retrieve → assess evidence → draft answer → validate citations |
| Stopping conditions | A validated answer is available, evidence is insufficient, or the retrieval budget is exhausted |

The implementation plan could begin by inspecting the baseline, then building a document loader if needed, adding retrieval tools, assembling the agent, and testing it. Choices such as keyword search versus semantic search should depend on the data and experimental results.

Acceptance scenarios must include questions answered by the documents, questions outside their scope, conflicting sources, and document-reading tool failures. The criterion is not merely “an answer was produced”: citations must point to existing passages that actually support the answer.

## 7. The Role of a Jupyter/Colab Notebook

The notebook is intended to run and expose a complete design session: enter requirements, configure the model and budget, inspect actions and tool results, track state, validate outputs, and export artifacts.

Runtime logic, tools, capabilities, and schemas will live in Python modules under `Agent_Builder/`. The notebook imports those modules so that the same baseline can support experiments and other applications.

The notebook will also support comparisons across configurations using the same set of requirements: an agent without additional planning, an agent with an initial plan, and an agent with planning plus progress tracking. Test conditions should remain consistent, model configurations should be recorded, and repeated runs should be used when assessing variability.

Proposed metrics include specification completeness, the proportion of baseline references supported by evidence, tool contract errors, actionable implementation tasks, model call counts, tokens, and elapsed time. These measurements test the architecture's benefits without assuming in advance that any configuration will win.

## 8. Acceptance Criteria for the First Version

The first version meets its requirements when a notebook running from a fresh kernel can:

- Accept a sample request and read the actual baseline inventory.
- Produce a specification with goals, tools, state, workflow, error handling, and stopping conditions.
- Distinguish reusable components from work that still needs implementation, with supporting references.
- Export a backlog with dependencies and acceptance criteria for every task.
- Update the plan when an expected component is found to be missing.
- Detect incomplete designs, invalid references, or budget overruns and return the appropriate status.
- Export artifacts that pass schema validation and ID consistency checks.

Code-based checks are required for structure and deterministically checkable constraints. Model evaluation supports semantic review; users still need to assess domain decisions that cannot be confirmed automatically. Acceptance of the design workflow and acceptance of the target agent are separate milestones.

## 9. Current State and Next Implementation Steps

The repository currently contains this architecture README and the `Agent_Builder/` directory reserved for implementation. There are no installation instructions or Colab launch buttons yet because there is no runnable software against which to verify them.

Proposed implementation order:

1. Define schemas for requirements, state, and specifications, together with artifact validation criteria.
2. Build a minimal Python baseline using GAME, including the agent loop, tool registry, memory, environment, and execution limits.
3. Add baseline inspection tools and capabilities for planning and progress tracking.
4. Create the first design agent and a notebook that runs a complete example.
5. Evaluate results, measure cost, and determine whether multiple agents are needed.
6. Once the design workflow meets its acceptance criteria, extend it to code generation and target agent testing.

## 10. Knowledge Foundation

The design draws on the Vanderbilt learning materials currently being studied on AI agents with Python and AI agent architecture: the agent loop, GAME, tool management, self-prompting, MATE, communication between agents, dependency injection, capabilities, planning, and progress tracking.

The three-layer model, artifact contracts, and acceptance criteria in this README are proposed applications for this project. The learning materials in the workspace are excluded from Git; the public repository needs to explain its architecture on its own and must not depend on those local copies to function.
