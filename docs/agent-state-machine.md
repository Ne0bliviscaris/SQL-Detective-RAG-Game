# Proposed SQL Detective Agent State Machine

## Goal and scope

The agent helps the player investigate SQL Detective by translating questions into database queries, analyzing the results, and producing useful investigation notes. The player decides which lead to explore next.

For the learning goal, the implementation should first demonstrate the complete agent
lifecycle with one simple controller and one structured LLM output at a time. The player
should be able to describe a clue or ask a question in natural language, receive evidence
from SQLite, and choose a next lead without writing SQL or knowing the database schema.

The state machine is the main teaching boundary: the language model proposes plans, but
deterministic code validates transitions, SQL, evidence references, and persisted case
data. This makes it possible to test the controller before adding model calls, stronger
models, or specialized decision components.

This design uses a generative LLM, an optional decision model, a deterministic state controller, and SQLite/note tools. It does not include autonomous lead execution, a task queue, or a multi-agent coordinator.

### Learning-oriented implementation layers

The first implementation should use these layers:

1. **Game state** - stores the player's selected lead, known facts, open leads, and final answer.
2. **Conversation state** - stores the current request, clarification question, turn ID, and pending state.
3. **Query pipeline** - translates one supported request into a validated read-only SQL query.
4. **Evidence pipeline** - validates results and turns them into observations and suggestions.
5. **User interface** - displays findings and lets the player choose or enter the next lead.

Do not expose the internal agent state or raw SQL as the primary player experience. SQL can
be shown only as an optional educational detail after a successful query.

## Architecture

The system has three kinds of executor:

- **LLM**: Generates text and semantically rich structured outputs. It interprets user intent, reasons about tables, builds a query specification, analyzes evidence, and drafts leads and notes.
- **DECISION**: Answers constrained, typed selection questions and returns probabilities for the available options; it does not generate natural-language text. A candidate for quick table selection is `nace-ai/drex-v2.0` through DeepInfra.
- **CODE/TOOL**: Runs the state controller, reads the database schema, validates plans and SQL, builds parameterized SQL, executes read-only queries, and persists notes.

`UNDERSTAND_REQUEST` prepares the available game capabilities and gives them to the LLM along with the player's request. This includes the schema, allowed tables/relationships, and tool restrictions. The schema can be cached when it is static. Table selection can initially use one generative LLM. An optional later `QUICK_TABLE_DECISION` stage can add a threshold `T` and margin `M`, but it must not ask the player a question or bypass clarification.

Do not treat a generative LLM's self-reported confidence as a calibrated probability. Although the decision model returns probabilities, evaluate them on representative table-selection examples before choosing `T` and `M`. Measure incorrect automatic selections, unnecessary fallbacks, and missed ambiguities.

## State flow

```mermaid
flowchart TD
    WAIT_FOR_PLAYER --> UNDERSTAND_REQUEST
    UNDERSTAND_REQUEST -->|Request and scope are clear| CHOOSE_TABLES
    UNDERSTAND_REQUEST -->|Information is missing or interpretation is ambiguous| ASK_CLARIFICATION
    UNDERSTAND_REQUEST -->|Request is unsupported| ASK_CLARIFICATION

    CHOOSE_TABLES -->|Tables and relationships are clear| PLAN_AND_VALIDATE_QUERY
    CHOOSE_TABLES -->|Selection remains ambiguous| ASK_CLARIFICATION

    PLAN_AND_VALIDATE_QUERY -->|Valid QuerySpec and SQL| EXECUTE_QUERY
    PLAN_AND_VALIDATE_QUERY -->|Required condition or assumption changes the result| ASK_CLARIFICATION
    PLAN_AND_VALIDATE_QUERY -->|Plan requires missing tables or relationships| CHOOSE_TABLES
    PLAN_AND_VALIDATE_QUERY -->|Unrecoverable error| REPORT_ERROR

    EXECUTE_QUERY -->|Rows returned| ANALYZE_RESULTS
    EXECUTE_QUERY -->|No rows returned| HANDLE_NO_RESULTS
    EXECUTE_QUERY -->|Query error| REPORT_ERROR

    HANDLE_NO_RESULTS -->|Safe meaning-preserving correction| PLAN_AND_VALIDATE_QUERY
    HANDLE_NO_RESULTS -->|Player must choose an interpretation| ASK_CLARIFICATION

    ASK_CLARIFICATION -->|Return to UNDERSTAND_REQUEST| UNDERSTAND_REQUEST
    ASK_CLARIFICATION -->|Return to CHOOSE_TABLES| CHOOSE_TABLES
    ASK_CLARIFICATION -->|Return to PLAN_AND_VALIDATE_QUERY| PLAN_AND_VALIDATE_QUERY
    ASK_CLARIFICATION -->|Return to HANDLE_NO_RESULTS| HANDLE_NO_RESULTS

    ANALYZE_RESULTS -->|Facts and leads are valid| SAVE_NOTE_AND_RESPOND
    ANALYZE_RESULTS -->|Evidence references are invalid| REPORT_ERROR

    SAVE_NOTE_AND_RESPOND --> WAIT_FOR_PLAYER
```

Here, `p1` is the highest DECISION probability, `p2` is the second-highest, `T` is the minimum probability threshold, and `M` is the minimum margin. Select `T` and `M` through evaluation rather than by intuition.

## State responsibilities

| State | Executor | Responsibility |
|---|---|---|
| `WAIT_FOR_PLAYER` | CODE | Read the player's question or lead selection and load or create the case. |
| `UNDERSTAND_REQUEST` | CODE + LLM | Interpret the request against the game context and identify missing information, ambiguity, support, and assumptions. |
| `ASK_CLARIFICATION` | CODE + LLM | Present one clarification question and store `pending_state` plus the context needed to resume it. |
| `CHOOSE_TABLES` | LLM + CODE | Choose the smallest suitable table set and validate its relationships against the schema registry. |
| `PLAN_AND_VALIDATE_QUERY` | LLM + CODE | Produce a `QuerySpec`, build parameterized SQL, and validate it as a bounded read-only query. |
| `EXECUTE_QUERY` | TOOL | Execute only the approved read-only query and return rows with record identifiers. |
| `HANDLE_NO_RESULTS` | CODE + LLM | Explain an empty result and use only a safe correction or a user clarification. |
| `ANALYZE_RESULTS` | LLM + CODE | Separate observations from interpretations, validate evidence references, and propose independent leads. |
| `SAVE_NOTE_AND_RESPOND` | LLM + TOOL | Persist self-contained lead notes and present verified findings to the player. |
| `REPORT_ERROR` | CODE | Report an explicit error after bounded repair attempts; never return a success-shaped fallback. |

Each state has explicit input and output contracts. When a state is missing key information, it does not enter an internal blocking loop. Instead, it transitions to `ASK_CLARIFICATION`, stores `pending_state` and the accumulated context, and waits for the next player interaction. After the answer, the controller restores that context and resumes the pending state. CLI applications can still implement the wait locally, but Streamlit or another event-driven interface should persist the pending state.

`ASK_CLARIFICATION` is a shared, explicit waiting state. It should be used instead of separate
clarification loops in `UNDERSTAND_REQUEST`, `CHOOSE_TABLES`, `PLAN_AND_VALIDATE_QUERY`, and
`HANDLE_NO_RESULTS`. The loop ends only when the pending state has enough valid information
to continue.

### Case state and lead loop

The controller should maintain a separate `CaseState` that is independent of LLM-generated
text. It can start with a case goal, the current lead, known facts, open leads, and an optional
submitted final answer. Update it only after evidence has passed reference validation.

Recommended fields:

- `case_goal`: the question the player is trying to answer.
- `active_lead_id`: the lead currently being investigated.
- `known_facts`: verified observations with record identifiers.
- `open_leads`: independent next leads accepted for player selection.
- `selected_lead_id`: the lead chosen after `SAVE_NOTE_AND_RESPOND`.
- `submitted_answer`: the player's proposed final suspect and explanation, if provided.
- `status`: `investigating`, `awaiting_clarification`, or `solved`.

The normal player loop is: select or describe a lead, collect the facts needed to plan a query,
execute it safely, analyze evidence, and receive a new set of verified leads. The agent must
not read the internal `solution` table or reveal the answer through hidden database metadata.

At the final stage, the player submits a conclusion and explanation rather than allowing the
agent to decide that the case is solved on the player's behalf. The controller can compare the
submitted conclusion with an answer key only after the player has completed that submission.

### Query planning output

`PLAN_AND_VALIDATE_QUERY` receives a `ValidatedSourcePlan` from `CHOOSE_TABLES`. The source plan owns `FROM` and joins; the query specification must not invent or rewrite them.

The Pydantic result should distinguish a ready plan from a clarification request:

- `status`: `ready` or `needs_clarification`
- `query_spec`: present only when ready
- `clarifying_question`: present only when clarification is needed
- `assumptions`: explicit assumptions that affect query meaning

The `QuerySpec` describes the remaining clauses:

- `select`: columns or supported aggregate expressions
- `where`: typed column/operator/value predicates; values become bound SQL parameters
- `order_by`: column and direction
- `group_by` and `having`: optional, only when needed
- `limit`: a user-requested semantic limit, if any

The maximum result-row cap is a deterministic policy, not an LLM-selected value. The validator checks all column references against the source plan, operator/value compatibility, grouping and sorting consistency, and the result limit. Start with AND-connected filters; introduce nested boolean groups only when a game question requires them.

Each join should reference a registered relationship ID, not provide a free-form SQL `ON` expression. The trusted schema registry resolves that ID into the join condition and records whether the relation is a foreign key or a logical link. For example, gym check-ins reach a person through the membership table, while `income.ssn = person.ssn` is a logical link. A crime-scene report has no direct person join, so the model must not invent one. If validation finds that the selected source plan lacks a required table, return to source selection instead of silently adding a join.

## Lead note contract

Each note is a self-contained handoff for the player. Include the case goal and relevant shared context; the lead/question; relevant evidence in readable form with table and record identifiers; observations separated from interpretations; uncertainties or contradictions; checks already performed; and a suggested next question or action.

The note must not depend on hidden conversation history or access to the original DataFrame. The agent stores or exports the notes; the player chooses which note to use for the next investigation question.

## Suggested implementation order

1. Define typed contracts, `CaseState`, and test state transitions without model calls.
2. Implement `UNDERSTAND_REQUEST`, `ASK_CLARIFICATION`, and `CHOOSE_TABLES`, with bounded clarification.
3. Add `PLAN_AND_VALIDATE_QUERY`, then deterministic SQL construction, validation, and read-only execution.
4. Add evidence-reference checks and one exportable note per independent lead.
5. Present findings and notes to the player; the player chooses the next lead.
6. Add an optional quick table classifier only after the full query loop works. Compare it with a simple baseline and evaluate fallback behavior.

The minimum useful vertical slice is:

- the player enters one natural-language question;
- `UNDERSTAND_REQUEST` identifies whether the request is supported;
- `CHOOSE_TABLES` chooses the smallest source table set;
- `PLAN_AND_VALIDATE_QUERY` produces a validated query specification;
- `EXECUTE_QUERY` returns read-only rows;
- `ANALYZE_RESULTS` produces an evidence-backed summary;
- `SAVE_NOTE_AND_RESPOND` offers a next lead.

## Current repository status

The existing `agent/` experiment selects tables and asks clarifying questions. It does not yet execute SQL, analyze results, or save notes. This document describes a proposed architecture, not implemented behavior.
