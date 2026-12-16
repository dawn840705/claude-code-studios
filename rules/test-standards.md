---
paths:
  - "tests/**"
---

# Test Standards

- Test naming: `test_[system]_[scenario]_[expected_result]` pattern
- Every test must have a clear arrange/act/assert structure
- Unit tests must not depend on external state (filesystem, network, database)
- Integration tests must clean up after themselves
- Performance tests must specify acceptable thresholds and fail if exceeded
- Test data must be defined in the test or in dedicated fixtures, never shared mutable state
- Mock external dependencies — tests should be fast and deterministic
- Every bug fix must have a regression test that would have caught the original bug

## Checkers that copy or slice product code rot

A checker that extracts methods from source and compiles them against
hand-written stubs breaks whenever the product code it copies changes — and
nobody notices until the day it is needed. ZZZ-Project (2026-12, PRs #199 and
#224) shipped two repair PRs in four days for 5-7 such checkers, and two more
were still failing to compile, each from a different feature merge.

- **Run every checker on every merge (CI), or expect it to be broken when you
  need it.** A checker that runs only "before the measurement" is a checker
  you will be repairing on measurement day.
- **Prefer testing the real assembly** (edit-mode / play-mode tests, a test
  hook in the product code) over slicing source text. Slice only when there
  is no other way in, and say why in the checker's header.
- **A failed compile is "could not run" (exit 3), not a pass and not a
  product bug.** Report it as such (`docs/deterministic-gates.md`).
- When a feature PR changes code a checker slices, the same PR updates the
  checker's stubs. If it cannot, it says so in the PR body.

## Examples

**Correct** (proper naming + Arrange/Act/Assert):

```gdscript
func test_health_system_take_damage_reduces_health() -> void:
    # Arrange
    var health := HealthComponent.new()
    health.max_health = 100
    health.current_health = 100

    # Act
    health.take_damage(25)

    # Assert
    assert_eq(health.current_health, 75)
```

**Incorrect**:

```gdscript
func test1() -> void:  # VIOLATION: no descriptive name
    var h := HealthComponent.new()
    h.take_damage(25)  # VIOLATION: no arrange step, no clear assert
    assert_true(h.current_health < 100)  # VIOLATION: imprecise assertion
```
