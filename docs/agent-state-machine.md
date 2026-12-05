# SQL Detective Agent State Machine

## Goal

The agent lets a player investigate SQL Murder Mystery without writing SQL. The player
provides or selects a lead, and the agent prepares and executes a safe database query,
analyzes the returned evidence, saves useful notes, and suggests the next step.

The player remains responsible for deciding which lead to investigate and for submitting
the final conclusion. The agent must never access the `solution` table.

## State flow

```mermaid
flowchart TD
    WAIT_FOR_PLAYER --> ANALYZE_REQUEST

    ANALYZE_REQUEST -->|Intent and source plan are valid| PLAN_AND_VALIDATE_QUERY
    ANALYZE_REQUEST -->|Information is missing or ambiguous| ASK_CLARIFICATION

    PLAN_AND_VALIDATE_QUERY -->|Validated safe read-only query| EXECUTE_QUERY
    PLAN_AND_VALIDATE_QUERY -->|Meaning-changing information is missing| ASK_CLARIFICATION
    PLAN_AND_VALIDATE_QUERY -->|Missing table or relationship| ANALYZE_REQUEST
    PLAN_AND_VALIDATE_QUERY -->|Validation or repair budget is exhausted| REPORT_ERROR

    EXECUTE_QUERY -->|Rows returned| ANALYZE_AND_RESPOND
    EXECUTE_QUERY -->|No rows, unexpected shape, or execution error| REPAIR_OR_CLARIFY

    REPAIR_OR_CLARIFY -->|Safe correction| PLAN_AND_VALIDATE_QUERY
    REPAIR_OR_CLARIFY -->|Player interpretation is required| ASK_CLARIFICATION
    REPAIR_OR_CLARIFY -->|Repair budget is exhausted| REPORT_ERROR

    ASK_CLARIFICATION -->|Resume request analysis| ANALYZE_REQUEST
    ASK_CLARIFICATION -->|Resume query planning| PLAN_AND_VALIDATE_QUERY
    ASK_CLARIFICATION -->|Resume repair| REPAIR_OR_CLARIFY

    ANALYZE_AND_RESPOND -->|Progress through the case| WAIT_FOR_PLAYER
    ANALYZE_AND_RESPOND -->|Evidence or persistence failure| REPORT_ERROR
```

## State responsibilities

| State | Executor | Primary input | Primary output | Responsibility |
|---|---|---|---|---|
| `WAIT_FOR_PLAYER` | Code | Player text or lead selection | A normalized question or selected lead | Load the case and initialize a new turn. |
| `ANALYZE_REQUEST` | LLM + Code | Player question, case context, and described database schema | Supported intent and validated source plan with tables and relationships | Determine what the player wants to know and where the required data can be found. |
| `ASK_CLARIFICATION` | Code + LLM | Missing information, ambiguity, and pending state | Player clarification merged into the pending context | Block progression until information that affects the result is resolved. |
| `PLAN_AND_VALIDATE_QUERY` | LLM + Code | Supported intent, assumptions, and validated source plan | Validated, parameterized, read-only SQL with bound parameters | Plan and validate all SQL clauses without changing the source plan or request meaning. |
| `EXECUTE_QUERY` | Tool + Code | Approved SQL, parameters, and result limit | Rows, column names, record references, and execution metadata | Execute exactly one approved SQLite query. |
| `REPAIR_OR_CLARIFY` | Code + LLM | Empty, failed, or unexpected execution result | Safe revised plan or a clarification request | Repair technical issues while preserving the original request meaning. |
| `ANALYZE_AND_RESPOND` | LLM + Code + Tool | Valid rows, record references, and case context | Evidence-backed response, persisted notes, and next leads | Analyze evidence, validate references, save notes, and let the player choose the next step. |
| `REPORT_ERROR` | Code | Error category, failed state, and exhausted recovery attempts | Explicit error and allowed recovery options | Stop without producing a success-shaped fallback. |

## Shared state

The controller keeps the case state and current turn state outside the LLM response. A
rejected model output must not corrupt previously validated state.

### Case state

- current case goal,
- active or selected lead,
- verified facts with record references,
- open leads,
- investigation status.

### Turn state

- player question,
- analyzed intent and assumptions,
- pending state and clarification question,
- validated source plan,
- validated query specification,
- parameterized SQL and bound parameters,
- execution result,
- repair attempt count.

## Core rules

1. The agent asks for clarification only before query execution when missing information
   can change the meaning of the result.
2. `PLAN_AND_VALIDATE_QUERY` is the only state allowed to produce executable SQL. Unvalidated
   or unsafe SQL never leaves that state.
3. SQL is parameterized, single-statement, read-only, schema-validated, and limited.
4. Joins come from registered relationships; the LLM does not provide free-form `ON`
   conditions.
5. `REPAIR_OR_CLARIFY` preserves the original request meaning. It must not silently remove
   conditions or reinterpret the question.
6. `ANALYZE_AND_RESPOND` does not ask the player for clarification. Uncertainty belongs in the
   response and notes, while invalid evidence references are errors.
7. Every claim presented as evidence must reference a record returned by the query.
8. Retry and repair attempts are bounded and explicit.
9. Errors stop the transition and preserve the last valid state.

## Lead notes

A useful note contains:

- the active lead and question,
- relevant evidence with table and record references,
- observations separated from interpretation,
- uncertainty or contradictions,
- checks already performed,
- a suggested next question or action.

The note must be understandable without hidden conversation history or the original
DataFrame.

## Implementation order

1. Define state transitions and test them without model calls.
2. Implement `WAIT_FOR_PLAYER`, `ANALYZE_REQUEST`, and `ASK_CLARIFICATION`.
3. Implement the relationship registry and validated source plans.
4. Implement `PLAN_AND_VALIDATE_QUERY`, SQL validation, and read-only execution.
5. Implement bounded `REPAIR_OR_CLARIFY`.
6. Implement evidence-reference validation and note persistence.
7. Implement `ANALYZE_AND_RESPOND`.
