---
title: "ThunderRoc OS Architecture: Six Requests, One Ticket"
description: "A MariaDB deadlock explains why ThunderRoc separates retries from competing writes, locks workflow instances, and keeps asset handover in one Go service."
source_updated: 2026-12-30
reviewed: 2026-12-30
---

If an interviewer asked me to explain ThunderRoc, I’d start with a failed acceptance test.

Six clients submitted the same repair request on behalf of the same user at the same time. We expected one ticket in the database and six receipts with the same ticket number. On the first run MariaDB returned **error 1213, a deadlock**.

The fix changed a few lines. Previously, retries by the same user shared a temporary ticket number. Now **every insert attempt gets a different temporary number**. Why introduce a difference between writes when the whole point is to prevent duplicates? [Acceptance log](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/docs/S01-STATUS.md#L16) · [Patch 24115f7](https://github.com/ThunderRocLabs/ThunderRocOS/commit/24115f75e8b1bbf13161973a091641b11cdc45fa)

Three things have distinct identities here. A request can travel over the network several times. A ticket can change many times. A single business action should take effect once. The database needs a way to tell all three apart.

## One broken laptop, three decisions {#boundaries}

ThunderRoc is an internal collaboration platform. Lin reports a broken laptop and requests a spare. A manager approves the request today. An equipment administrator hands over the spare tomorrow.

All three tasks fit in a single inbox. To find the boundaries in the code, ask who can act next and which record changes when they do.

| Business question | Decision maker | Authoritative record |
| --- | --- | --- |
| Who owns the repair? | An engineer claims it or a supervisor assigns it | Ticket status, assignee and version |
| Who approves the spare? | The deployed process selects the next step | Process instance and active tasks |
| Who has the spare in hand? | An administrator confirms the handover | Asset owner and issue record |

ThunderRoc already has a visual designer and a BPMN engine written in Go. Yet the team gave repairs their own state machine. BPMN provides a graphical vocabulary for rules that vary across organizations, such as sending purchases above 5,000 yuan to Finance. Repairs depend on rules enforced on every write. Requesters cannot claim their own tickets. A failed repair goes back to its engineer. A supervisor can put it back in the queue. [Product decisions](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/docs/PRD.md#L18) · [Ticket actions](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/ticket_action.go#L31) · [Routing](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/wf_progress.go#L37)

We could model repairs entirely in BPMN. We would then have to decide whether claiming a task means taking responsibility for the ticket, whether withdrawing a process means requeuing a repair, and which assignee wins if two tables disagree. Today IT and facilities can reuse one set of claim and acceptance rules. The cost is visible in the designer. An administrator can publish a different form for facilities, but adding a new ticket state for issuing parts requires code.

Suppose a new policy requires approval for repairs above 10,000 yuan. I’d let the workflow govern the budget and keep responsibility for the repair and final acceptance on the ticket. We’d still need a rule for what happens if someone cancels approval mid-repair. That’s a hypothetical extension. Equipment requests already show how these modules work together.

### Would a workflow engine such as Flowable be a better fit?

A useful test is to change the business rule. “Both Engineering and Finance must sign off” maps to two parallel branches and a join. “Any two of three reviewers must approve” needs a completion condition and a decision about the remaining task. Giving three people access to one shared task implements yet another rule, where one person can finish it. ThunderRoc explicitly rejects sequential multi-instance tasks and multi-instance completion conditions in `checkMultiInstance`. A route named `/flowable` tells you little about engine compatibility.

The embedded Go implementation keeps identity, business records and workflow writes inside one application. If customers routinely brought complex multi-instance definitions, I’d test representative XML files against a mature engine such as Flowable. I’d compare the tasks left open after the second vote, cancellation history and recovery after failure, then price in running a JVM service alongside Go and reconciling the two systems. [Designer support](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/docs/流程设计器使用说明.md#L60) · [Execution guard](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/wf_progress.go#L139)

## What one Go service buys us {#topology}

[![Vue reaches one Go process through Nginx. Redis holds sessions. Tickets and workflows share MariaDB.](assets/images/thunderroc/en/thunderroc-architecture.svg)](../assets/images/thunderroc/en/thunderroc-architecture.svg)

Start at `newRouter` in `cmd/server/main.go`. It wires tickets, assets, workflows, knowledge and scheduled jobs into one process. The full deployment has three other containers. Nginx serves the Vue build and proxies API requests. Redis stores login sessions and other temporary data. MariaDB holds the business records. [Compose](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/compose.full.yml) · [Service wiring](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/cmd/server/main.go#L149)

**One database commit can settle a decision across several modules.** In `AssetService.Apply`, the service locks the asset, checks its state and any outstanding request, and constructs the workflow service with the same transaction handle, `tx`. It starts approval, inserts the application and writes the request ID back to the asset. If the last write fails, the process instance and the application roll back too. [Asset request](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/asset_service.go#L152) · [Asset lock](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/repository/asset_repository.go#L17)

When does that transaction end? As soon as the application is recorded. A two-day approval doesn’t tie up a database lock for two days. The persisted `CurrentRequestID` tells the next applicant’s transaction to check the linked process. Later, `Handover` checks that approval finished, the requester is active and the asset still has no owner before writing `OwnerID`. “Approved, awaiting collection” is a valid state. [Handover](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/asset_service.go#L232)

With separate asset and approval databases, a workflow might start successfully just before saving the application fails. An ordinary HTTP call cannot commit both databases atomically. One alternative is to save a pending application and an outbox message together, retry workflow creation in the background, deduplicate by application ID and reconcile cancellations. That gives each service an independent release cycle but introduces a pending state the user can see. For this tightly coupled write, I’d keep the local transaction.

There’s also a deployment boundary. Each company gets its own Compose project, database, Redis, credentials and upload volume. Within a company, `serviceKey` distinguishes IT from facilities. A shared database with `tenant_id` could reduce infrastructure costs for many small customers. Every query, unique index, cache key and background job would have to enforce that boundary. Separate deployments move much of that work to upgrades, backups and recovery. Operators still need to control access to the shared host. [Tenant tooling](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/deploy/tenant.mjs) · [Deployment](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/README.md#L91)

## Why six attempts need six temporary numbers {#deadlock}

MariaDB allocates an auto-incrementing `id` on insert. The final human-readable number, such as `IT-000043`, depends on it. The `ticket_no` column must already be unique and non-null at insertion time. The service inserts a placeholder, replaces it with the final number once it has the ID, then writes a creation event. [Creation transaction](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/ticket_service.go#L190) · [Schema](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/model/ticket.go#L58)

The old placeholder derived from the user ID and request key. Concurrent retries competed for one temporary unique value before reaching the event table, then had to change it. The patch gives each attempt a `P-` prefix and an independent UUID. The report records the deadlock and the result of the change. Reconstructing the exact lock cycle would require the original deadlock trace.

What if both inserts succeed? Two unique constraints on the event table matter here.

| Columns | Rule |
| --- | --- |
| `ticket_id, version` | Only one event can occupy a particular version of a ticket. |
| `actor_id, action, request_key, target_id` | One actor can record a given action on a target only once for a given request key. |

The clever part of creation is **`target_id = 0`**. The two transactions get different ticket IDs. Using each new ID as its own deduplication target would make the composite keys different too. Both creates use zero to represent the absence of a pre-existing target. Later actions, such as claiming and returning a ticket, use the existing ticket ID. [Event indexes](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/model/ticket.go#L86) · [Creation event](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/ticket_service.go#L243)

[![A and B insert distinct placeholders. The unique event key allows A to commit. B rolls back and reads the original receipt.](assets/images/thunderroc/en/thunderroc-retry.svg)](../assets/images/thunderroc/en/thunderroc-retry.svg)

Assume both attempts pass the initial lookup. A commits. B hits the duplicate event key and rolls back its entire transaction, including its newly inserted ticket. Outside that transaction, the service looks up A’s event, checks the payload digest, requester, service and asset, then returns the stored receipt. A different payload with the same key gets application code 409. The first lookup saves work on routine retries. The database settles the race when both lookups miss. [Conflict handling](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/ticket_service.go#L261) · [Receipt checks](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/ticket_service.go#L754)

Suppose the response gets lost and an engineer claims the ticket before Lin retries. The original receipt may still say `open` at version 1. It answers “Did my submission succeed?” To find out who’s working on it now, the browser fetches the current details. Vue stores uncertain submissions in `sessionStorage` so a refresh in the same tab can reuse the original `requestId`. A fresh submission with a fresh ID expresses a new intent. [Pending writes](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/thunderroc-ui/src/views/itsm/pendingWrites.ts#L30) · [Submission](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/thunderroc-ui/src/views/itsm/index.vue#L1124)

A Redis `SET NX` key with a timeout could stop some duplicates. But what happens if the database rolls back after the key is set? What if the process crashes after commit and before caching the receipt? ThunderRoc already has the event, receipt and business data in one database. Committing them together closes both gaps. Retention becomes part of the contract. Deleting old events would require deciding how long old requests remain safe to retry.

## Why a claim still needs a version number {#concurrency}

Zhou and Chen each click Claim once. They have different identities and request keys. Both requests are legitimate. Here the rule is **only one write may advance a given version of a ticket**.

This is the claim branch of `TransitionTicket` expressed as simplified SQL, omitting timestamps. Both engineers loaded version 1.

```sql
UPDATE itsm_ticket
SET assignee_id = ?, status = 'in_progress', version = version + 1
WHERE id = ? AND version = 1 AND status = 'open'
  AND assignee_id IS NULL AND applicant_id <> ?;
```

The first and last parameters are the current engineer’s ID. If Zhou commits first, the row is at version 2 and Chen’s conditions match zero rows. The repository checks `RowsAffected == 1`. The service inserts an event only for a successful update. If that insert fails, the new assignee and version roll back together. Optimistic concurrency here means the page read reserves nothing. The conditional update can still wait for a row lock. [Conditional update](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/repository/ticket_repository.go#L185) · [Action transaction](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/ticket_action.go#L201)

**Interview follow-up. Could we drop `version` if we already check for an open ticket with no assignee?**

Leave Chen’s page open at version 1. Zhou claims the ticket at version 2. A supervisor requeues it at version 3. The status is `open` again and the assignee is empty again. A status-only check would accept Chen’s stale action. The version captures the intervening changes. This is the ABA problem in a ticket queue.

The response is easy to get wrong too. After losing the race, Chen may no longer be allowed to see the ticket. The service rechecks visibility. An invisible record gets application code 404. A visible record with a stale version can get 409. Historical acceptance runs on both fresh and upgraded installations recorded one success and one 404 in each of six rounds per environment. ThunderRoc carries these application errors inside HTTP 200 responses. Counting HTTP 409s in proxy logs would miss the contention. [Visibility](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/ticket_action.go#L283) · [Error mapping](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/handler/ticket_handler.go#L339) · [Acceptance results](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/docs/S01-STATUS.md#L26)

### Why lock a whole workflow instance?

Imagine parallel engineering and finance approvals that should generate one purchase task once both finish. If each transaction updates only its own task, both could see the other task as unfinished and stop at the join. Each task looks correct in isolation. Nobody advances the process. The precise interleaving matters.

For an ordinary approval, ThunderRoc uses `SELECT … FOR UPDATE` on the shared instance row. Inside the transaction it checks that the instance is running and the pending task still belongs to the assignee, saves history and variables, then inspects remaining active tasks at the parallel join. People can read and fill out their approvals concurrently. Only the final advancement of a given instance is serialized. Other instances have their own rows. [Instance lock](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/repository/wf_instance_repository.go#L31) · [Completion](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/wf_task_service.go#L1156) · [Parallel join](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/wf_progress.go#L37)

| Decision | Shared state | Cost of an alternative |
| --- | --- | --- |
| Who claims the ticket? | One row can express the winning condition. | Locking before reading also works but holds the lock through the decision. |
| Can two branches advance? | Several tasks decide the next step of one instance. | An optimistic instance version would require reloading tasks and recomputing the path on conflict. |
| Has creation already succeeded? | No shared ticket row exists yet. | A ticket version alone has nothing to compare. Creation needs a stable request identity. |

## What should a ticket remember? {#time}

A ticket has `version`, `service_version` and `form_revision`. To tell them apart, consider a form change. Lin opens a form in the morning. That afternoon an administrator changes location option 2 from “Entire floor” to “Meeting room,” shortens the response deadline from 30 minutes to 10 and publishes the new service version.

- **A ticket already filed that morning** stores the schema, values, service version and absolute deadlines. It still shows “Entire floor” and keeps the original deadline. Duplicating the schema costs storage but lets each ticket explain its own data.
- **A form opened that morning and submitted later** carries the old `form_revision`. Creation reads the configuration again inside the transaction. If the active revision has changed, the service asks for a refresh instead of silently changing the meaning of option 2.
- **An engineer claiming the old ticket** submits its own `version`. That counter tracks ticket actions independently of configuration releases. [Snapshots](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/ticket_service.go#L190) · [Revision check](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/ticket_service.go#L688)

Access has different requirements. Look at the regression case in commit `64a87af`. One person manages all facilities tickets but only their department’s IT tickets. Combining the two scopes first would produce global access. Checking for a management permission afterward would accidentally expose other departments’ IT tickets. The service filters roles by the current service first, then takes the union of scopes granting the same permission. A claim requires four permissions covering the queue, claiming, assigned tickets and resolution. The ticket must lie in the intersection of those four scopes. [Role fix](https://github.com/ThunderRocLabs/ThunderRocOS/commit/64a87af) · [Service isolation](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/desk_boundary_test.go#L9) · [Scope intersection](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/ticket_service_test.go#L620)

Even “current” has a delay. After verifying a JWT, the middleware loads the roles and permissions captured at login from Redis. The service can look up today’s published rules while the user’s session still carries yesterday’s roles. Immediate revocation requires invalidating the session. Compared with verifying a self-contained JWT alone, ThunderRoc takes on a Redis dependency in exchange for the ability to terminate individual sessions. Editing a role in the database alone cannot guarantee immediate revocation. [Middleware](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/middleware/auth.go#L33) · [Sessions](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/token_service.go#L50) · [Service roles](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/desk_access.go#L43)

## How can a returned ticket count as resolved on time? {#metrics}

The deadline is 17:00. The engineer submits a fix at 16:50, Lin sends it back at 16:55, the engineer tries again at 17:20 and Lin closes the ticket at 17:30. Did the team meet its target?

| Observation time | Ticket view | Operational metrics |
| --- | --- | --- |
| 16:55 | In progress again. The current resolution time is cleared. | First resolution at 16:50 counts as on time. One return. |
| 17:30 | Closed. Latest resolution at 17:20. | The 48-hour acceptance metric still excludes this ticket. |
| 16:50 two days later | Still closed. | The observation window has elapsed. The ticket enters both numerator and denominator. |

`deskOpsFirstResolvedAt` finds the lowest-version `resolve` event. `accumulateDeskServiceMetrics` uses that time for the resolution target and waits for the full acceptance window to elapse before counting the sample. A manager asking how long users waited for a working fix should also look at returns and time to closure. The first-resolution figure alone hides the extra half hour. [Metrics](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/desk_ops_metrics.go#L145) · [First resolution](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/desk_ops_scan.go#L427)

That’s a third use for the event table alongside the timeline and retry receipts. In a fully event-sourced design, replaying the event stream should reconstruct the state. ThunderRoc updates the main record directly. Its events lack the full original form and asset data. Lists are cheap to read without replay, but a maintenance script that changes status outside the action transaction can make the UI and the reports disagree.

## The model can suggest a fix. Who can assign the ticket? {#assistant}

One test gives the model output valid JSON, a valid network category and a summary. It also includes `"dispatchAssignee":7`. The test expects the service to reject that output. [Model output test](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/desk_knowledge_assistant_test.go#L241)

Two features can look like recommendations on the screen. The assistant retrieves relevant knowledge and classifies the ticket locally. An optional external model can help with suggestions. A timeout or invalid output falls back to local results. The assignment screen ranks eligible engineers by workload. When a supervisor confirms, the transaction rechecks the supervisor’s permissions, the target engineer’s eligibility and the ticket version. Someone else might have claimed it while the list was open. [Suggestions](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/desk_knowledge_assistant.go#L95) · [Assignment](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/ticket_dispatch.go#L181)

Automating assignment would require a policy for shifts, workload limits, failed assignments and accountability. Even a perfect classifier wouldn’t define those rules. I would ask two separate questions in a review. How often is the advice useful? That takes real examples and feedback. Can bad advice give a ticket to someone ineligible? That depends on enforcement in the write path. These tests cover part of the second question.

## Where I’d measure first at ten times the scale {#scale}

I would start with reminder scans. `Scan` loads active tickets, related events and active users. For each unclaimed ticket, `notifyQueue` loops over active users to decide who should hear about it. For 2,000 unclaimed tickets and 5,000 active users, that loop alone visits **10 million candidate pairs per scan**. This is a count derived from the loops. The scanner caches users and scopes. The estimate tells us neither the SQL query count nor the production latency. [Scan](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/desk_ops_scan.go#L12) · [Candidate loop](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/desk_ops_scan.go#L136)

Would more Go replicas help? Each process starts its own scheduler. Several replicas could repeat the scan. Deduplication can prevent duplicate notifications from being stored while the repeated CPU work remains. Scanning also has a particular meaning. A ticket opened and claimed between scans might never generate an alert that it was available. That’s reasonable for an actionable inbox. It would be inadequate for a subscriber promised every transition. [Scheduling](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/cmd/server/main.go#L233) · [Deduplication](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/desk_ops_scan.go#L380)

I’d measure p95 scan duration, candidates examined, notifications inserted and time from deadline to alert. If a one-minute job regularly takes a minute to run, I’d narrow candidates by service and role, keep the final per-ticket access check, and coordinate scheduling across instances. If subscribers need every change, an outbox written in the same transaction as the ticket would support retries and consumer deduplication. Deadlines still need a timer. A ticket can become overdue without anyone touching it.

## What I can defend in an interview {#interview}

AI generated much of this code. These are the follow-up questions I’d use to check how much of the design I can explain and verify.

**“Can you guarantee that deadlocks are gone?”** I can point to the original source of contention, the patch and three historical six-way runs against MariaDB after the change. Investigating another 1213 would require its own deadlock log, transaction order and index details. Those three runs cover this specific scenario. [Original report](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/docs/S01-STATUS.md#L16)

**“Would you drop the event table?”** The main row could still tell us who owns the ticket. We’d lose the original receipt, first resolution time and number of returns. Before dropping it we’d have to decide where each responsibility goes and how to migrate historical records. Restoring just the main ticket table from backup would pose the same problem.

**“What did you actually verify?”** On revision `cb9d8f5` I reran 15 top-level tests covering conditional updates, retries, transaction rollback, service isolation, configuration changes, metrics, assignment eligibility and model fallback. Here are three you can run from the repository root.

```powershell
go test -count=1 ./internal/service -run '^Test(TicketActionEventFailureRollsBack|CompleteTask_Rollback|DefaultITExcludesDedicatedRolesUntilExplicitlyGranted)$' -v
```

The first fails an event insert and checks that the ticket stays at version 2. The second simulates a changed assignee or a failed history write and checks for rollback. The third gives one person global facilities access and department-level IT access, then checks for scope leakage. These use in-memory stores or SQL mocks. The real MariaDB concurrency figures come from earlier isolated acceptance runs. To reproduce that part, start with `TestTicketServiceClaimRaceA03` and the integration setup instructions. [Ticket rollback](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/ticket_service_test.go#L1208) · [Workflow rollback](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/wf_progress_tx_test.go#L15) · [Database race](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/ticket_integration_test.go#L244) · [Test setup](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/README.md#L260)

Here is my closing question. Lin sends the same request six times. Zhou and Chen each try to claim the ticket. Both are eligible, one succeeds and nothing else happens. What should we find in the database? One ticket at version 2, one assignee and two events. If any count differs, the transactions and indexes above give us a place to start looking.

[Follow a ticket from the requester’s and engineer’s perspectives](thunderroc-01.md)
