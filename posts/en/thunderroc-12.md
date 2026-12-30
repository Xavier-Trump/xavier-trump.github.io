---
title: "Understanding ThunderRoc 12: Designing a Five-Star Rating System"
description: "Turn a vague request for ticket ratings into acceptance tests, a design, and a code review."
source_updated: 2026-12-30
reviewed: 2026-12-30
---

“Add a satisfaction rating to a ticket. Five stars will do.”

Hand this sentence to an AI and it can draw five stars in no time. But if Lin rates one star and Zhou can also open the same ticket and change it to five, is that score still usable?

The final lesson asks you to design a new feature for ThunderRoc. The rules below are the design choices for this assignment. Each time you reach a subheading, stop first, write down your own plan, and then read on to compare.

## Write testable acceptance criteria {#spec}

For the first version I set a small scope. After the applicant confirms the fix, they can rate their own closed ticket once, with a whole number from 1 to 5. Rating is optional. Once submitted, it is locked. Only the applicant who can still view the original ticket can read their own score. Leave written comments and department leaderboards for later.

Why put the rating after closing? Think about version 3 of the first post. Zhou has finished replacing the network cable, and Lin is still waiting for the intranet portal to load. At this point, whether the repair is over is not even clear, so asking him to rate the whole repair is too early. Separate submission has another benefit. If the rating fails, the acceptance that is already complete still stands.

Write the rules on five test cards, with a column on each for the actual result.

1. Lin submits 5 points while the ticket is awaiting confirmation. Rejected, and the ticket stays awaiting confirmation.
2. Lin confirms the fix and leaves right away. The ticket is closed and the rating is left blank. A blank does not count as zero in statistics.
3. Zhou knows the ticket number and tries to submit 5 points. The backend rejects it, and the database has no new rating.
4. Lin submits 0, 6, or 3.5 points. Each is rejected, and the chance to give a first rating is still there.
5. Lin submits 1 point and 5 points at the same time in two windows. Only one record is allowed to land in the database, and the other window gets an already-rated notice. Reopen the ticket, and both sides see the same result.

## Map the change from UI to database {#design}

Start with the ticket detail page in `thunderroc-ui/src/views/itsm/index.vue`, draw to `src/api/ticket.ts`, then follow `cmd/server/main.go`, `internal/handler`, `internal/service`, and `internal/repository` all the way to the database. Beside every arrow, write clearly what is sent there.

I would propose adding a `POST /itsm/tickets/:id/rating` endpoint. The path gives the ticket number, and the request body carries the score and the request ID for this operation. The backend takes the operator from the login session, reads the original ticket, and checks the service access scope, the applicant's identity, and the closed status. That way, even someone who bypasses the button and calls the API directly has to pass the same checks.

Then draw a separate rating table. Each row stores the ticket number, the rater, the score, the request ID, and the time. Add a unique constraint on the ticket number, so even if two requests both happen to find “no rating yet”, the database accepts only one. Write your own retry rules first, then look at the example below.

```text
A · 1 star  · First submission   → Save and return 1 star
A · 1 star  · Lost response      → Verify and replay the result
A · 5 stars · Changed payload    → Reject the change, keep 1 star
B · 5 stars · Another submission → Already rated, keep 1 star
```

If the unique constraint were placed on the combination of ticket number and request ID, which row would go wrong? The last row. A and B are two different combinations, so the database would allow both to exist at the same time.

[![Rating design draft. After checking identity, ticket status, and score, the first submission saves the rating. The same request retried as is returns the original result, and other duplicate submissions are rejected.](assets/images/thunderroc/en/thunderroc-12.svg)](../assets/images/thunderroc/en/thunderroc-12.svg)

## Review the design and the diff {#review}

Open a terminal in a clean practice copy. Git uses commits to save a version of the project that you can look back at, and a branch gives this experiment its own name. First confirm that `git status --short` prints nothing, then create a new branch.

```powershell
git status --short
git switch -c study/ticket-rating
```

Give the test cards to the AI. You could ask it to do the first round of work like this.

> Design ticket ratings according to these five cards. First list the permission checks you plan to reuse, the data constraints you need to add, the endpoint return values, and the failure cases. Point out the evidence in the repository for each item. Explain how a result is decided when two requests write at the same time, and how old tickets will show. Hand in a plan first and wait for my review before implementing.

After implementation, run `git status --short` to see the new files, then `git diff HEAD` to see changes to tracked files. Open new files that are not yet tracked separately. Take the third card to the service layer's identity check, and the fifth card to the database unique constraint and concurrency test. When you cannot find the corresponding code, you have a concrete review comment.

## Test the feature before release {#check}

This plan adds a route. Update the API docs according to ThunderRoc's development conventions, then run the checks. The commands below start from the root of the practice copy, and the frontend part uses the project's Node.js 24 environment.

```powershell
go run github.com/swaggo/swag/cmd/swag@v1.16.6 init -g cmd/server/main.go
go test -count=1 ./cmd/server
go test -count=1 ./...
go vet ./...
cd thunderroc-ui
npm ci
npm test
npm run build
```

The default Go tests can run without a real database. The fifth card also needs to be verified with two connections to an isolated database. Deploy the test build to a separate environment, and prepare an old ticket that was closed before the upgrade plus a new ticket. First see whether the old ticket opens normally, then re-run the five cards on the new ticket and record the request, the business code, and the number of rows actually added to the database.

Finally, ask someone to play Zhou. Have them pick a failure scenario you did not demo. You predict the result, find the code that makes the judgment, and verify it with one experiment. Write down the places you guessed wrong as tests to add next time.

In the first post, I needed a sheet of paper to explain clearly who can close a ticket. Now turn the paper over and try to draw on your own who can rate, where the request goes, which step can fail, and what remains after a failure. This drawing is my final assignment.

---

[Source code](https://github.com/ThunderRocLabs/ThunderRoc/blob/2fd8ee89adbdefa1d511f4697fd7c9ab1899313e/README.md#开发约定) · [Previous](thunderroc-11.md)
