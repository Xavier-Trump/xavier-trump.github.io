---
title: "Understanding ThunderRoc 08: Two Engineers, One Ticket"
description: "Use the ticket state machine, conditional updates, and idempotent receipts to see what happens when two engineers click the claim button at the same time."
source_updated: 2026-12-30
reviewed: 2026-12-30
---

Zhou and Li both see the same unclaimed ticket and click “Claim.” One gets the ticket. When the other refreshes the page, it has disappeared from the queue. How does the database pick a winner if both requests carry the same version number?

## Which transitions are allowed? {#state-machine}

`ticketActionDefinitionFor` in `internal/service/ticket_action.go` holds the action rules in one place. A claim can only go from `open` to `in_progress`, a resolve from `in_progress` to `resolved`, and closing after acceptance from `resolved` to `closed`. A return goes back to `in_progress`, and a manager’s requeue goes from `in_progress` back to `open`. The status values are defined in `internal/model/ticket.go`.

Claiming does not change just one status field. The action also requires the four engineer permissions, the ticket must be open and have no assignee, and the applicant cannot claim their own ticket. The request body is validated by `normalizeTicketAction` and must carry `requestId` and a `version` of at least 1.

## How the version check works {#concurrency}

[![Both engineers read version 1. Zhou updates successfully first and the version rises to 2. Li’s old-version condition matches zero rows.](assets/images/thunderroc/en/thunderroc-08.svg)](../assets/images/thunderroc/en/thunderroc-08.svg)

The real race happens in `TransitionTicket` in `internal/repository/ticket_repository.go`. The update condition it builds includes `id`, the expected `version`, and the source `status`; for a claim it also requires `assignee_id IS NULL` and that `applicant_id` is not the current user. When the update succeeds, the status becomes `in_progress`, the version goes up by one, and the assignee is set to the current user.

Suppose both read version 1. The database runs the first update, matches one row, and the version becomes 2. The second update still carries version 1 and `open`; this time it matches zero rows, so `RowsAffected` is 0. `performTicketAction` in `internal/service/ticket_action.go` updates the ticket and writes a `TicketEvent` in the same transaction, so you cannot get a half-finished state where “the ticket changed but the timeline did not record it,” or the other way around.

When the service layer finds the update was not applied, it goes into `resolveTicketActionAfterRace` and reads again. The losing request does not become the winner and has no claim event of its own. It ends up with `ErrTicketConflict`, or with `ErrTicketNotFound` because the ticket is no longer visible to this user. The API still returns HTTP 200; the caller looks at business code 409 or 404. `TestTicketConditionalClaimUsesIndependentConnections` in `internal/repository/ticket_integration_test.go` explicitly asserts that only one of the two participants has `applied` and that the final version is 2.

The transaction keeps the main ticket record and the timeline consistent. `TicketRepo.Transaction` wraps `TransitionTicket` and `InsertEvent` in the same database transaction. If either step fails, the database rolls back. The `ReceiptSnapshot` in the event saves the `id`, ticket number, status, and version that were returned to the user at that moment, so a retry can give exactly the same receipt as the first time.

After the race is over, the version number also serves as a refresh hint. Both the list and the detail view return the current `version`, and the frontend sends it back as-is when it submits an action. After the user sees version 1 and submits, if the other person has already completed the action, the next read returns version 2. A caller should not quietly change the request to version 2 and replay the original action, because the state may already have moved from `open` to `in_progress`, where the claim rule does not allow it in the first place.

## What happens if the reply is lost and you click again? {#idempotency}

Suppose Zhou claims successfully, but the network drops. When the connection comes back, he retries with the same request. As long as he still has access to this ticket, submitting the same operation again takes effect only once. That is idempotency. `FindEventByRequest` looks up an existing event by a hash of the operator, action, target ticket, and request identifier. Once found, `replayTicketAction` compares the content hash, and if it matches, returns the stored receipt. The same `requestId` paired with a different `version` returns `ErrTicketIdempotencyConflict`.

`TicketEvent` also has two sets of unique indexes. One prevents two records with the same version for the same ticket. The other does not allow the same operator, action, target, and request key to repeat. The database unique constraints act as the backstop, and the service layer looks the event up again and replays it. Therefore, using a new `requestId` with an old version is a new race and is rejected by the version condition. The right approach is to refresh the ticket, then decide the next step based on the new state.

## Hands-on verification {#experiment}

Run this from the repository root:

```powershell
go test -count=1 ./internal/service -run TestTicketActionIdempotencyAndStaleVersions
go test -count=1 ./internal/repository -run TestTicketTransitionUsesVersionStateAndIdentityConditions
```

Before running, predict: the first claim gives version 2. Retrying the same request unchanged gives the same receipt. The same key with different content reports an idempotency conflict. A new request identifier with an old version reports a state conflict. Both repository tests should output `ok`.

To watch a real database race, first prepare a migrated, isolated database and `config/config.yaml` following the README, then run:

```powershell
go test -tags=integration -count=1 ./internal/repository -run TestTicketConditionalClaimUsesIndependentConnections
go test -tags=integration -count=1 ./internal/service -run TestTicketServiceClaimRaceA03
```

Both should show one winner, one claim event, and a final ticket with status `in_progress` and version 2. The integration tests connect to the database in the configuration, so do not point them at a production database.

When you read the tests, focus on three assertions. The `applied` count can only be one, and the loser must not be counted as a success. When the ticket is read back, `AssigneeID` must equal the winner, and the version must change from 1 to 2. The event table must have exactly one record with `action = claim`. The service-layer race test also asserts that there is only one success receipt and the other engineer gets `ErrTicketNotFound`, because the claimed ticket is no longer in their unclaimed queue view.

## Self-check {#quiz}

1. Why can’t the second request overwrite the assignee with itself?
2. If the success receipt is lost, will an unchanged retry create another event?
3. After losing the race, why can’t you just change `version` to 2 and claim again?

Reference answers:

1. Both requests update against version 1. After the first succeeds, the version becomes 2, and the second request’s version, source status, and empty-assignee conditions no longer all hold, so the affected row count is 0.
2. No. The same operator, action, target, and `requestId` find the original event. When the content matches, the stored receipt is replayed directly, and the database unique index also stops a duplicate event.
3. The state for version 2 is already `in_progress`, and it already has an assignee. Claim only allows moving from `open` to `in_progress`, so you should refresh and work from the new state.

---

[Source code](https://github.com/ThunderRocLabs/ThunderRoc/blob/2fd8ee89adbdefa1d511f4697fd7c9ab1899313e/internal/repository/ticket_repository.go#L185) · [Previous](thunderroc-07.md) · [Next](thunderroc-09.md)
