# IntraCore — Engineering Guidelines

## Development workflow

All functional changes follow the OpenSpec specification-driven development workflow.

1. Prepare the proposal, design, specifications, and tasks with `$openspec-propose`.
2. Submit the artifacts for human review and wait for approval before starting implementation.
3. Implement the approved tasks using `$openspec-apply-change` and test-driven development.
4. Run the relevant tests, formatting checks, and static analysis. Review the code and run `openspec validate <change> --strict`.
5. Verify the behavior against the acceptance criteria.
6. Obtain user approval before archiving with `$openspec-archive-change`. Archiving updates the baseline specifications.
7. Commit the completed change in Git before moving to the next change.

Before implementing a change:

1. Read `AGENTS.md`.
2. Read `openspec/config.yaml`.
3. Inspect the existing specifications under `openspec/specs/`.
4. Inspect the active change's proposal, design, specifications, and tasks.
5. Verify dependencies and existing implementations.

## Development principles

- Follow the Red, Green, Refactor cycle of test-driven development.
- Keep modules independent and replaceable.
- Prefer composition over inheritance.
- Apply SOLID principles where appropriate.
- Avoid unnecessary abstractions and premature optimization.
- Document the purpose of every new dependency.
- Use documented physical specifications for industrial equipment.
- Use explicit SI units for physical measurements.
- Preserve deterministic behavior in simulations.

## Python backend

- Use strict type annotations and pytest for unit and integration testing.
- Separate domain logic from infrastructure.
- Use validated data models at API boundaries.
- Keep simulation independent from the graphical interface.
- Justify any global mutable state.

## Rust frontend

- Develop a native desktop application.
- Separate rendering, application state, and networking.
- Keep business rules in the Python backend.
- Keep blocking network operations off the rendering thread.
- Provide reusable graphical components and a consistent industrial UI.

## Safety and simulation

- Simulation commands must never actuate real equipment.
- Traffic priority must respect collision checks.
- Physical vehicle parameters must remain configurable.
- Industrial safety requires independent validation. Describe simulated safety behavior as simulation.

## Completion criteria

- Satisfy the task's acceptance criteria.
- Execute the relevant automated tests and verify that they pass.
- Pass formatting and static analysis checks.
- Update documentation and record known limitations.
- Keep all modifications within the approved scope.
- Report only tests that were actually executed as passing.
