---
title: "Understanding ThunderRoc 11: Testing a Failed Write"
description: "Make the event write fail and see whether the ticket status, version, and timeline all roll back together."
source_updated: 2026-12-30
reviewed: 2026-12-30
---

Zhou clicks “Submit resolution” and an error appears on the screen. That raises two questions. Will Lin suddenly get a ticket awaiting confirmation? If Zhou clicks again, will it leave two repair records?

To answer them, you need to know at which step the error happens. In part 8 we discussed a request that had already succeeded while its reply got lost on the way back. This time we move the failure one step earlier, so the program has just updated the ticket and is about to write the timeline when the error occurs.

## Find the test that submits the fix {#arrange}

Open `internal/service/ticket_service_test.go` and search for `TestTicketActionEventFailureRollsBack`. Go reserves files ending in `_test.go` for tests. Here `newMemoryTicketStore()` builds a temporary store in memory for the real `TicketService` to use. When the test ends, this temporary data has done its job.

Read the first dozen lines, and you can copy four numbers onto paper. Applicant ID 11, engineer ID 21. The ticket has gone through two actions, create and claim. At this point its version is 2, and there are two events.

Next is the switch for this experiment.

```go
store.eventInsertError = errors.New("injected event failure")
```

The right-hand side creates an error, and the left-hand side puts it into the temporary store. When the service tries to insert an event, the store hands this error back to the service. A fault that normally takes luck to run into now shows up on every run.

## What should a failed write leave behind? {#assert}

Suppose you could only check one thing. Would you check “the page shows an error” or “the state when the ticket is reopened”? Imagine the program has already set the ticket to awaiting confirmation, hits an error while writing the event, and honestly shows the error message. A test that only checks the message would still pass.

The original test first requires `Resolve` to return an error, then takes the ticket out of the store and checks it item by item. Programmers call this kind of requirement about the result an assertion.

1. The status is still `in_progress`. It is not Lin's turn to confirm yet.
2. The version is still 2. The version in Zhou's hands is still valid.
3. The assignee is still 21. The ticket is still with Zhou.
4. The timeline still has two events. The failed operation left no success record.

[![Submit a resolution from version 2. If the write fails, the ticket rolls back to version 2. After the fix, a successful retry becomes version 3.](assets/images/thunderroc/en/thunderroc-11.svg)](../assets/images/thunderroc/en/thunderroc-11.svg)

Break any one of the checks above and it triggers `t.Fatalf`. The test stops and prints out the details of the scene. Next, `store.eventInsertError = nil` clears the fault, and Zhou tries again with the same `rollback-resolve` request ID and version 2. What should the version in the receipt be?

## Run it and see the result {#run}

Install a Go version that meets the requirement in the repo's `go.mod`, and open a terminal in the project root. The first run downloads dependencies.

```powershell
go test -count=1 ./internal/service -run '^TestTicketActionEventFailureRollsBack$' -v
```

`-count=1` makes this run execute the tests again. The expression after `-run` uses `^` and `$` to match the full name. `-v` prints every test that actually runs. In the output, find the start of these two lines. The elapsed time can be different.

```text
=== RUN   TestTicketActionEventFailureRollsBack
--- PASS: TestTicketActionEventFailureRollsBack
```

If you see `no tests to run`, go back and check the name. If the test really runs and passes, that means the last retry got version 3. The failed attempt did not consume a version. To see the number with your own eyes on the screen, set a breakpoint in the editor on the last condition that contains `receipt.Version != 3`, run it with Debug Test from the Go extension, and expand `receipt`.

## Try another failure and guess again {#compare}

```powershell
go test -count=1 ./internal/service -run '^TestTicketCreateBasicEventAndIdempotentRetry$' -v
```

This time, search the same file for `replayed, err := service.Create`. The first create has already succeeded, and the second call comes back with the original request. The program has to hand back the receipt from the first time. After the two calls, there is only one ticket and one create event.

Both experiments have a retry. The first retry still owes one write, and the second only owes a reply. Close the code and try explaining the difference to Zhou.

One last edge question. If the in-memory test passes, does that prove two real database connections racing for the same ticket are safe? The temporary store here simulates the transaction. To watch how the database handles the race, go back to the separate-connection experiment in post 8 and run it on a migrated isolated database.

---

[Source code](https://github.com/ThunderRocLabs/ThunderRoc/blob/2fd8ee89adbdefa1d511f4697fd7c9ab1899313e/internal/service/ticket_service_test.go#L1208) · [Previous](thunderroc-10.md) · [Next](thunderroc-12.md)
