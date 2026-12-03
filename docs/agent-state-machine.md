# Proposed SQL Detective Agent State Machine

## Goal

The agent lets a player investigate SQL Murder Mystery without writing SQL. The player
describes or selects a lead; the agent interprets the request, chooses database sources,
plans and executes a safe read-only query, validates the evidence, saves lead notes, and
suggests the next step.

The player remains responsible for the investigation decision. The agent does not run the
solution table, decide the final suspect, or execute leads without player input.

This document is an implementation guide for a first agent. Deterministic code owns state
transitions, schema validation, SQL construction, read-only execution, repair limits, and
evidence-reference checks. An LLM proposes structured interpretations and plans.

## State flow

```mermaid
flowchart TD
    WAIT_FOR_PLAYER --> UNDERSTAND_REQUEST

    UNDERSTAND_REQUEST -->|Request is clear| CHOOSE_TABLES
    UNDERSTAND_REQUEST -->|Information is missing or ambiguous| ASK_CLARIFICATION
    UNDERSTAND_REQUEST -->|Request is unsupported| ASK_CLARIFICATION

    CHOOSE_TABLES -->|Source plan is valid| PLAN_AND_VALIDATE_QUERY
    CHOOSE_TABLES -->|Tables or relationships are ambiguous| ASK_CLARIFICATION

    PLAN_AND_VALIDATE_QUERY -->|QuerySpec and SQL are valid| EXECUTE_QUERY
    PLAN_AND_VALIDATE_QUERY -->|Meaning-changing information is missing| ASK_CLARIFICATION
    PLAN_AND_VALIDATE_QUERY -->|Missing table or relationship| CHOOSE_TABLES
    PLAN_AND_VALIDATE_QUERY -->|Repair budget is exhausted or SQL is unsafe| REPORT_ERROR

    EXECUTE_QUERY -->|Rows returned| ANALYZE_AND_RESPOND
    EXECUTE_QUERY -->|No rows, unexpected shape, or execution error| REPAIR_OR_CLARIFY

    REPAIR_OR_CLARIFY -->|Safe correction| PLAN_AND_VALIDATE_QUERY
    REPAIR_OR_CLARIFY -->|Player interpretation is required| ASK_CLARIFICATION
    REPAIR_OR_CLARIFY -->|Repair budget is exhausted or result is unsafe| REPORT_ERROR

    ASK_CLARIFICATION -->|Resume understanding| UNDERSTAND_REQUEST
    ASK_CLARIFICATION -->|Resume table selection| CHOOSE_TABLES
    ASK_CLARIFICATION -->|Resume query planning| PLAN_AND_VALIDATE_QUERY
    ASK_CLARIFICATION -->|Resume repair| REPAIR_OR_CLARIFY

    ANALYZE_AND_RESPOND -->|Evidence and notes are valid| WAIT_FOR_PLAYER
    ANALYZE_AND_RESPOND -->|Evidence reference or persistence fails| REPORT_ERROR
```

## State responsibilities

| State | Executor | Responsibility |
|---|---|---|
| `WAIT_FOR_PLAYER` | Code | Read player input or lead selection, load the case, and create a new turn. |
| `UNDERSTAND_REQUEST` | LLM + Code | Interpret the request using game and database context; identify support, assumptions, ambiguity, and missing information. |
| `ASK_CLARIFICATION` | Code + LLM | Ask for missing information and persist `pending_state` plus `pending_context` until the player responds. |
| `CHOOSE_TABLES` | LLM + Code | Choose the smallest suitable table set and validate its relationship path against the schema registry. |
| `PLAN_AND_VALIDATE_QUERY` | LLM + Code | Create a structured query plan, build parameterized SQL, and validate every clause and table reference. |
| `EXECUTE_QUERY` | Tool + Code | Execute one approved read-only SQLite statement and return rows with record references. |
| `REPAIR_OR_CLARIFY` | Code + LLM | Classify empty or failed results, propose only safe corrections, or ask the player for meaning-changing choices. |
| `ANALYZE_AND_RESPOND` | LLM + Code + Tool | Analyze evidence, validate citations, create independent leads and notes, and present the response. |
| `REPORT_ERROR` | Code | Stop after the repair budget or policy limit, preserve state, and return an explicit non-success-shaped error. |

## Shared state

The controller persists a `CaseState` and a `TurnState`. They are separate from model
text and must remain valid even when an LLM response is rejected.

### `CaseState`

- `case_goal`: the investigation goal.
- `active_lead_id`: the lead currently being investigated.
- `known_facts`: confirmed observations with table and record references.
- `open_leads`: independent leads proposed by the agent.
- `selected_lead_id`: the lead selected by the player.
- `submitted_answer`: the player's proposed final suspect and explanation.
- `status`: `investigating`, `awaiting_clarification`, or `solved`.

### `TurnState`

- `turn_id`: unique identifier for the current interaction.
- `user_request`: original player text.
- `understood_request`: normalized request returned by the request-understanding step.
- `pending_state`: state to resume after clarification.
- `pending_context`: the context required by that state.
- `clarification_question`: question shown to the player.
- `selected_source_plan`: validated tables and joins.
- `query_spec`: structured plan for SQL clauses.
- `sql`: final parameterized SQL.
- `parameters`: SQL bind parameters.
- `execution_result`: rows and result metadata.
- `repair_attempts`: number of query corrections attempted.

Clarification is a shared waiting state, not a loop inside every other state. A state with
missing information stores `pending_state` and `pending_context`, transitions to
`ASK_CLARIFICATION`, and waits for the next interaction.

## State contracts

### `WAIT_FOR_PLAYER`

**Executor:** code.

**Inputs**

- user text or lead selection,
- existing `CaseState`,
- existing open leads.

**Context**

- no database schema or LLM prompt is required here,
- the state creates or loads the case and assigns a new turn ID.

**Transformations**

1. validate that the input is not empty,
2. load or create `CaseState`,
3. normalize the command or question,
4. copy the selected lead into `TurnState.active_lead_id`,
5. set `TurnState.status` to `investigating`.

**Outputs**

- updated `CaseState`,
- initialized `TurnState`,
- transition to `UNDERSTAND_REQUEST`.

**Error routing**

- missing input: stay in `WAIT_FOR_PLAYER`,
- unknown lead ID: report a player-correctable choice error.

### `UNDERSTAND_REQUEST`

**Executor:** LLM plus code.

**Inputs**

- player request,
- active lead,
- case goal,
- game capabilities,
- described database schema.

**Context passed to the LLM**

- `DESCRIBED_DB_SCHEMA` from
  `src/database/custom_db_schema.py`,
- allowed investigation topics,
- read-only database restriction,
- excluded `solution` table,
- known facts and open leads,
- case goal.

The schema is static and may be cached. It should describe table meaning, columns, types,
row meaning, primary keys, and registered relationships. The state must not pass a live
answer or query results as hidden game context.

**Transformations**

1. build the game-context prompt,
2. ask the LLM for a structured request interpretation,
3. validate the response with Pydantic,
4. identify requested facts, assumptions, missing information, ambiguity, and support,
5. preserve unsupported portions instead of silently discarding them.

A suitable output model:

```python
class UnderstoodRequest(BaseModel):
    """Describe the player request and its remaining uncertainty."""
    status: Literal["supported", "partially_supported", "unsupported", "ambiguous"]
    requested_facts: list[str]
    assumptions: list[str]
    missing_information: list[str]
    candidate_concepts: list[str]
    clarifying_question: str | None
    message: str
```

**Outputs**

- `UnderstoodRequest`,
- normalized request and assumptions,
- transition to `CHOOSE_TABLES`, `ASK_CLARIFICATION`, or an explicit unsupported response.

**Error routing**

- malformed structured output: bounded model retry,
- unresolved key information: `ASK_CLARIFICATION`,
- unsupported request: explain limits and wait for a revised request,
- exhausted retries: `REPORT_ERROR`.

### `ASK_CLARIFICATION`

**Executor:** code plus LLM.

**Inputs**

- clarification question,
- `pending_state`,
- `pending_context`,
- player response on the next interaction.

**Context passed to the LLM**

- only the clarification question and the context needed for that pending state,
- do not resend the entire unrelated conversation history.

**Transformations**

1. store `pending_state`,
2. store a complete copy of `pending_context`,
3. set case status to `awaiting_clarification`,
4. present the question once,
5. wait for the player's next interaction,
6. merge the response into the pending context,
7. set status back to `investigating`.

**Outputs**

- `clarification_question`,
- pending state and context,
- resumed state after an answer.

**Routing**

- return to `UNDERSTAND_REQUEST`,
- return to `CHOOSE_TABLES`,
- return to `PLAN_AND_VALIDATE_QUERY`,
- return to `REPAIR_OR_CLARIFY`.

The player must clarify the active issue before the controller advances. A UI loop may
implement this asynchronously, but it must persist the same state.

### `CHOOSE_TABLES`

**Executor:** generative LLM plus code.

**Inputs**

- understood request,
- described database schema,
- `pending_context`,
- any already selected tables.

**Context passed to the LLM**

- table names and descriptions,
- row meaning,
- column names and types,
- join hints,
- relationship definitions,
- excluded tables and restrictions.

**Transformations**

1. ask the LLM for the smallest useful source plan,
2. validate exact table names,
3. validate exact column names,
4. validate relationships against the schema registry,
5. reject free-form join SQL,
6. build a source plan containing the base table and ordered registered relationships.

A suitable source-plan model:

```python
class SourcePlan(BaseModel):
    """Identify the validated tables used by one query."""
    base_table: str
    relationship_ids: list[str]
    reason: str
```

**Validated output**

```python
class ValidatedSourcePlan(BaseModel):
    """Contain the trusted FROM and JOIN instructions."""
    base_table: str
    join_relationships: list[dict]
```

**Outputs**

- `ValidatedSourcePlan`,
- transition to `PLAN_AND_VALIDATE_QUERY`.

**Error routing**

- unknown table or column: reject and retry planning,
- missing relationship path: ask for clarification or report unsupported coverage,
- semantic ambiguity: `ASK_CLARIFICATION`,
- exhausted bounded retries: `REPORT_ERROR`.

### `PLAN_AND_VALIDATE_QUERY`

**Executor:** LLM plus code.

**Inputs**

- original player request,
- assumptions from `UNDERSTAND_REQUEST`,
- `ValidatedSourcePlan`,
- schema and relationship registry,
- active lead context.

**Context passed to the LLM**

- source table names,
- allowed columns for those tables,
- column types and formats,
- registered join relationship IDs,
- date formats and business rules,
- deterministic maximum row limit,
- instruction that SQL is never emitted as free-form text.

The LLM receives no need to decide joins. The source plan is the only allowed owner of
`FROM` and `JOIN`.

**Transformations**

1. ask the LLM for a structured `QuerySpec`,
2. validate the Pydantic model,
3. validate every selected column against the source plan,
4. validate operators and values against column types,
5. validate sorting and aggregation clauses,
6. apply the deterministic result-row cap,
7. build parameterized SQL in code,
8. verify that SQL is a single read-only statement,
9. verify allowed tables and no access to `solution`.

A suitable plan model:

```python
class QuerySpec(BaseModel):
    """Describe SQL clauses without inventing table joins or SQL text."""
    select: list[str]
    where: list[Predicate]
    order_by: list[OrderClause]
    group_by: list[str] = []
    having: list[Predicate] = []
    semantic_limit: int | None = None
```

The maximum executed-row cap is a policy value set by code, not by the LLM. A
`semantic_limit` may request one or several records, but it cannot exceed the policy cap.

**Outputs**

- `query_spec`,
- parameterized `sql`,
- bound `parameters`,
- execution metadata,
- transition to `EXECUTE_QUERY`.

**Error routing**

- missing meaning-changing information: `ASK_CLARIFICATION`,
- invalid column or operator: bounded model retry,
- missing table or relationship: `CHOOSE_TABLES`,
- unsafe SQL or protected table: `REPORT_ERROR`,
- exhausted retries: `REPORT_ERROR`.

### `EXECUTE_QUERY`

**Executor:** SQLite tool plus code.

**Inputs**

- validated SQL,
- bound parameters,
- approved table list,
- maximum row policy.

**Execution rules**

- open a read-only SQLite connection,
- execute exactly one statement,
- reject statements outside `SELECT`,
- never interpolate player text into SQL,
- collect column names and record identifiers,
- enforce the result-row cap.

**Outputs**

- `row_count`,
- `column_names`,
- list of row dictionaries,
- execution status,
- source table and record references,
- query identifier.

**Error routing**

- rows returned: `ANALYZE_AND_RESPOND`,
- no rows: `REPAIR_OR_CLARIFY`,
- unexpected columns or shape: `REPAIR_OR_CLARIFY`,
- SQLite or tool failure: `REPAIR_OR_CLARIFY`,
- policy violation: `REPORT_ERROR`.

### `REPAIR_OR_CLARIFY`

**Executor:** code plus LLM.

**Inputs**

- original player request,
- query specification,
- SQL and parameters,
- execution error or result shape,
- repair attempt count.

**Context passed to the LLM**

- safe error category,
- no database secrets or answer metadata,
- original request,
- assumptions,
- source plan,
- query specification,
- record count or database error category.

**Transformations**

1. classify the failure,
2. decide whether a correction preserves the original meaning,
3. return to query planning for a safe automatic correction,
4. ask the player when only the player can choose an interpretation,
5. increment `repair_attempts`,
6. stop after the configured repair limit.

Examples:

- SQLite syntax error after model output: bounded return to
  `PLAN_AND_VALIDATE_QUERY`,
- missing join: return to `CHOOSE_TABLES`,
- empty result due to an ambiguous date or name: ask the player,
- empty result with a contradictory filter: propose a meaning-preserving revision,
- protected-table or write-statement attempt: `REPORT_ERROR`,
- repeated execution failure: `REPORT_ERROR`.

No state may remove a meaning-changing condition silently.

### `ANALYZE_AND_RESPOND`

**Executor:** LLM, code, and note tool.

**Inputs**

- player request,
- active lead,
- case goal,
- validated query result,
- source table and record references,
- known facts,
- open leads.

**Context passed to the LLM**

- only the returned rows needed for the request,
- column names,
- record identifiers,
- result metadata,
- known facts,
- lead note contract.

The LLM must not receive the solution table or hidden answer metadata.

**Transformations**

1. summarize observations and mark interpretations separately,
2. cite one or more source table and record identifiers,
3. code validates that every cited record exists in the result,
4. reject unsupported claims and duplicate leads,
5. propose independent next leads,
6. draft a lead note for each meaningful lead,
7. validate that each note is self-contained,
8. persist notes through the Streamlit note tool,
9. present findings and the lead choices to the player.

A suitable lead model:

```python
class Lead(BaseModel):
    """Describe one independent investigation direction."""
    lead_id: str
    question: str
    evidence_references: list[str]
    supporting_observation: str
    uncertainty: str | None
    suggested_action: str
```

**Outputs**

- verified findings,
- independent leads,
- persisted lead notes,
- player-facing response,
- updated `known_facts` and `open_leads`.

**Error routing**

- cited record not in result: reject analysis and report a bounded evidence error,
- duplicate or unsupported lead: remove it, do not create a note,
- note persistence failure: `REPORT_ERROR`,
- player clarification is needed to interpret a contradiction: `ASK_CLARIFICATION`.

## `REPORT_ERROR`

**Executor:** code.

**Inputs**

- error category,
- state in which it occurred,
- safe user-facing explanation,
- bounded retry count.

**Transformations**

1. stop the state transition,
2. return a specific, non-success-shaped error,
3. preserve the current case and turn state,
4. offer only an allowed recovery: revise the request, choose another lead, or stop.

Never retry an unsafe query, reveal the solution, or present an empty/failed result as evidence.

## Lead note contract

Every lead note must be independently readable:

- case goal,
- active lead and question,
- relevant evidence in readable form,
- table and record identifiers,
- observations separated from interpretations,
- uncertainties or contradictions,
- checks already performed,
- suggested next question or action.

The note must not depend on hidden chat history or access to the original DataFrame.

## Optional decision model

`QUICK_TABLE_DECISION` may be added later after the complete generative-LLM flow works.
It should score only typed table-selection options and return probabilities. It must not
ask a question or bypass ambiguity handling.

Use separate evaluation data to choose the top-probability threshold `T` and
second-best margin `M`. Never use a generative LLM's self-reported confidence as a
probability. Track incorrect automatic selections, unnecessary fallbacks, and missed
ambiguities.

## Implementation order

1. Define Pydantic contracts and test state transitions without model calls.
2. Implement `WAIT_FOR_PLAYER`, `UNDERSTAND_REQUEST`, and `ASK_CLARIFICATION`.
3. Implement `CHOOSE_TABLES` and its relationship registry.
4. Implement `PLAN_AND_VALIDATE_QUERY`, SQL construction, and read-only execution.
5. Implement `REPAIR_OR_CLARIFY` with a small repair budget.
6. Implement evidence-reference validation and lead notes.
7. Implement `ANALYZE_AND_RESPOND`.
8. Add an optional quick table classifier only after the full flow passes tests.

## Minimum vertical slice

The first complete test should demonstrate:

1. player enters one natural-language question,
2. `UNDERSTAND_REQUEST` identifies support and missing information,
3. `CHOOSE_TABLES` chooses the smallest source set,
4. `PLAN_AND_VALIDATE_QUERY` creates a validated parameterized query,
5. `EXECUTE_QUERY` returns one set of SQLite rows,
6. `ANALYZE_AND_RESPOND` validates evidence and creates one lead note,
7. the player receives the result and chooses the next lead.
