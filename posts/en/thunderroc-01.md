---
title: "Understanding ThunderRoc 01: Who Can Close a Ticket?"
description: "Start with a network outage in a third-floor meeting room, follow the applicant and the engineer through six steps, and draw your first business diagram."
source_updated: 2026-12-30
reviewed: 2026-12-30
---

ThunderRoc is an enterprise collaboration platform I built with AI. Here’s a question I want to be able to answer. Suppose someone points at the screen and asks me, “The engineer already clicked Resolved. Why is there still a ticket sitting there?” Can I explain why?

I will start with a network cable and learn what I built all over again. The example is the repair ticket in ThunderRoc’s test code: “The third-floor meeting room cannot connect to the intranet.”

The [architecture review](thunderroc-00.md) explains the design. The next 12 posts are hands-on exercises. The first four follow the applicant, from opening a page to the browser sending a request. The middle four follow that request and see how Go accepts a ticket, how the database keeps its records, and how two people race to claim a ticket. The last four apply this knowledge to a form redesign, a purchase approval flow, reproducing a fault, and designing a new feature. After each post, add one stroke to the diagram on your paper.

## Sketch the Two Roles {#roles}

On the left of the paper, write “Lin, the applicant”. On the right, write “Zhou, the engineer”. In the middle, draw a sticky note with the location, the fault, and a ticket number you make up. From here on, the two people always talk about the same ticket.

Zhou replaces the network cable, and the network icon on the computer comes back. He writes “Replaced the network cable” in the resolution. Lin goes back to the meeting room, opens the internal portal, and the page is still spinning.

If Zhou could close the ticket right then, what would Lin do now? Fill in the repair request again, or scroll through the chat history to find Zhou? ThunderRoc leaves that decision to Lin, who can reproduce the original problem. After Zhou submits the resolution, the ticket moves to “Awaiting confirmation”. Lin can confirm the fix, or give a reason and return it.

## Keep a Record of Every Change {#timeline}

Cover the record below first and work through it yourself. After Lin returns the ticket, Zhou reconfigures the network, and this time Lin gets the portal to open. How many actions does each of them take?

```text
v1   Lin submits the ticket      open          Waiting
v2   Zhou claims it              in_progress   In progress
v3   Zhou submits a fix          resolved      Awaiting confirmation
v4   Lin sends it back           in_progress   In progress
v5   Zhou submits another fix    resolved      Awaiting confirmation
v6   Lin confirms the fix        closed        Closed
```

Each of them takes three actions. The version number on the left keeps climbing, but the status on the right can repeat. Looking only at “In progress”, you cannot tell whether this is the first repair or a ticket that was returned after an acceptance check. To answer that question, you have to look through the timeline.

One more detail. Version 4 lands back in Zhou’s hands, so he skips the step of claiming the ticket again. “Open” appears again only when a supervisor returns an in-progress ticket to the queue. Label your arrows with verbs as you draw, and the two paths are hard to confuse.

[![After the applicant submits, the engineer claims the ticket and sends it for confirmation. A return goes back to the original engineer. Only a supervisor’s requeue puts it back in the queue.](assets/images/thunderroc/en/thunderroc-01.svg)](../assets/images/thunderroc/en/thunderroc-01.svg)

## Look in the Repository for Evidence {#evidence}

Open the test file below and press Ctrl+F to search for `TestTicketFullLifecycleActionsAndEvents`. A test is code that walks the program through the flow on our behalf and compares the results with what it expects. For now, skip the symbols you do not understand and circle only the six verbs.

```text
createBasicTicketForTest → Claim → Resolve → Return → Resolve → Close
```

After the first `Resolve`, search for `AllowedActions`. It shows the actions the current viewer can take. The applicant sees two of them, `TicketActionReturn` and `TicketActionClose`. Write them next to the two arrows at version 3 on your paper. [Ticket lifecycle test](https://github.com/ThunderRocLabs/ThunderRoc/blob/2fd8ee89adbdefa1d511f4697fd7c9ab1899313e/internal/service/ticket_service_test.go#L951)

These notes are based on ThunderRoc version `2fd8ee8`. All file paths that follow are relative to the project root. Open the whole project in your editor, press Ctrl+P and enter a path, then press Ctrl+F to search for a function name, and you can read along.

## Replay It in Two Windows {#practice}

When you have a test environment, follow the project instructions to give two test accounts the applicant and handler permissions, and sign in again. Use a normal window for one account and an incognito window for the other, so switching accounts does not overwrite the same login information. If you have not started the project yet, read the next post first and come back to this. [Repair request permissions and instructions](https://github.com/ThunderRocLabs/ThunderRoc/blob/2fd8ee89adbdefa1d511f4697fd7c9ab1899313e/README.md#跑通-it-报修)

1. Lin submits a repair ticket from the dashboard and notes the ticket number the system generates. Zhou finds it in “Unclaimed”, claims it, and submits a resolution.
2. Pause here. Predict which two buttons Lin can press at this point, then check against “Awaiting confirmation”. Choose Return and enter “The internal portal still won’t open”.
3. Zhou finds the original ticket again in “Assigned to me” and submits a second resolution. Lin confirms and closes it, then checks the timeline by ticket number.

Finally, close the page and try to answer a colleague’s follow-up question. “Two resolutions were submitted this month. Did we fix two tickets?”

Take out the diagram you just drew and you can answer. One ticket can generate two resolution records. Before you count repair work, ask whether you want to count distinct tickets or submitted resolutions.

---

[Source code](https://github.com/ThunderRocLabs/ThunderRoc/blob/2fd8ee89adbdefa1d511f4697fd7c9ab1899313e/internal/service/ticket_service_test.go#L951) · [Next](thunderroc-02.md)
