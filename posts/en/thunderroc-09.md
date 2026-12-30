---
title: "Understanding ThunderRoc 09: Why Old Tickets Keep Their Fields"
description: "Start with a form revision number and two snapshots to see how a ticket keeps the fields from the moment it was submitted."
source_updated: 2026-12-30
reviewed: 2026-12-30
---

An administrator renames “Device number” in the repair request form to “Device number (new)” and saves. When they open the morning's ticket again that afternoon, the old label and the old options are still there, and the values that were filled in have not changed either. The form and the ticket are not tied to one record. The ticket kept a copy of its own at the moment it was created.

Forms like this are not hard-coded. What the administrator changes in the form designer is a JSON document: the `id`, `type` and `options` of each widget in `widgetList` decide which fields appear on the page and what values they can take.

`TicketService.Form` returns exactly this `TicketForm`. The form page only draws the `schema`, and on submit it sends the `revision` and `values` back to `Create` together.

## A form has a revision number {#revision}

`resolveTicketForm` in `internal/service/ticket_service.go` builds a `model.TicketForm` from the `SchemaJSON` of the current service release version. When it passes the `ParseFormSchema` check in `internal/service/form_schema.go`, `Mode` is `custom` and `Revision` has the format `<serviceKey>-v<version>-custom-<first 16 characters of the hash>`. With no schema configured, `Mode` is `basic`. When the structure is invalid, it falls back to `fallback`, which gives only an empty basic form. Legacy IT repair requests go through `resolveLegacyITTicketForm`, which looks up `sys_form.form_content` from `itsm.ticket.formId`.

`ParseFormSchema` checks carefully. `widgetList` must have at least one entry. A field `id` must start with a letter, field names must be unique within a form, and reserved words such as `title` cannot be used. Widgets accept only the input, textarea, number, date, select, radio and checkbox types, and option values cannot repeat. The server re-parses the `SchemaJSON` it saved itself instead of taking the structure the browser sends at face value. The form API also sends the current `Revision` every time, and the page sends it back unchanged on submit.

The default IT repair request also keeps an early configuration. `itsm.ticket.formId` points to a template in `sys_form`, whose content is in `Form.Content`. An empty config is `basic`. An invalid id, a missing template or a schema parse failure lands on `fallback`. In `fallback` mode, `Create` accepts the request only when it receives `acceptFallback: true`, so the backend cannot quietly downgrade the form for an applicant who does not know.

This Revision is computed from the template content, like a fingerprint. Change one character in the template and the hash changes, so the revision number changes with it. `validateTicketCreate` in `Create` first compares `input.revision` with the current `Revision`, and returns `ErrTicketFormChanged` when they do not match. If the active version changes after the form opens in the browser, someone who submits with an old Revision only gets “The repair request form has changed. Please refresh.”

## Two snapshots remember how it looked {#snapshot}

Suppose a single-select field is called “Location” and option value 2 means “Entire floor”. If option 2 is later changed to “Meeting room”, an old ticket that stored only the number 2 could be read wrong. Save the options and the value together, and the detail view knows where 2 pointed at the time.

[![Two tickets store the value 2. Their snapshots preserve the option label that applied to each ticket.](assets/images/thunderroc/en/thunderroc-09.svg)](../assets/images/thunderroc/en/thunderroc-09.svg)

`Ticket` in `internal/model/ticket.go` has `FormMode` and `FormRevision`, and also `SchemaSnapshot` and `ValuesSnapshot`. The two JSON fragments returned after `validateTicketCreate` passes are written into these two columns as they are. `SchemaSnapshot` is the whole form structure, including field labels and option lists. `ValuesSnapshot` is the field values filled in this time. `ValidateFormValues` checks only against the structure the server read. Required fields, numeric ranges, dates and options must match, unknown fields are rejected, and a multiple selection cannot repeat.

`validateTicketCreate` also treats each `Mode` differently. `basic` and `fallback` accept no extra fields, and `fallback` must also carry the flag that agrees to the downgrade. Only `custom` validates `values` field by field. `SchemaSnapshot` is the structure after the server parses it, `ValuesSnapshot` is the result of serializing `input.values`, and the two strings go into the same `itsm_ticket` row together with `FormRevision`.

## The detail view reads its own snapshot {#detail}

`TicketService.Detail` passes `ticket.SchemaSnapshot` and `ticket.ValuesSnapshot` to `model.TicketDetail` without reading the current template. So a template change applies to the next new ticket, while the old ticket's fields, labels and options stay exactly as they were. `snapshotItems` in `thunderroc-ui/src/views/itsm/index.vue` uses `detail.schema.widgetList` to find fields, and `formatSnapshotValue` turns values back into the Chinese option labels through the snapshot's `optionItems`, joining multiple selections with the Chinese enumeration comma. What you see on an old ticket's detail page is really the form as it was at submission.

If `validTicketJSON` cannot read the snapshot, it reports “Ticket N has an invalid form snapshot” outright and does not quietly swap in today's template.

## Try it yourself {#experiment}

Run from the repository root:

```powershell
go test -count=1 ./internal/service -run 'Test(TicketCreateCustomValidatesAndSnapshots|TicketFormUsesVersionedReleaseSchemaAndRevision|TicketCreateRechecksReleaseVersionInsideTransaction)'
```

Before you run, make a prediction. When a ticket is created from the old template, `FormRevision` starts with `custom-42-`. After “Device number” is changed to “Device number (new)”, the new `Revision` no longer equals the old value, and submitting with the old `Revision` returns `ErrTicketFormChanged`. The first ticket's snapshot has no “Device number (new)”, and the second one does. The `admin-v3-custom-` one should carry a 16-character hash suffix. When a new version is re-read inside the transaction, no ticket or event is left behind.

To confirm the assertions are looking at the snapshot, search for the `detailValue` lines in the first test. They take the detail of ticket 1 and assert that `Schema` is still the old template and that `len(detail.Events)` is 1.

For the frontend test, keep the Chinese test name in the command. It selects the case that checks historical labels against saved snapshots. The expected Go output is `ok` followed by the package path and elapsed time. Actual time varies by machine. You can also run `npm test -- src/views/itsm/index.test.ts -t "历史工单详情按提交时快照显示旧标签"` inside `thunderroc-ui` to see the old wording such as the old device number, Entire floor, Meeting room and Network.

## Quiz {#quiz}

1. You are filling in the form when an administrator publishes a new template. What happens when you submit?
2. After the template is revised, why does an old ticket's detail still show the old labels?
3. What do `SchemaSnapshot` and `ValuesSnapshot` each store?

Reference answers:

1. `resolveTicketForm` returns a different `Revision`. `validateTicketCreate` sees that the old `Revision` in the request no longer matches and returns `ErrTicketFormChanged`. Reopen the form to get the new version, then submit again.
2. `TicketService.Detail` returns the `SchemaSnapshot` written when the ticket was created, with the field labels and options from that time. It does not read the current form. The frontend `snapshotItems` renders from this snapshot.
3. The first is the form structure at the time (`widgetList`), and the second is the field values at the time. They are stored in separate columns and both belong to this ticket.

---

[Source code](https://github.com/ThunderRocLabs/ThunderRoc/blob/2fd8ee89adbdefa1d511f4697fd7c9ab1899313e/internal/service/ticket_service.go#L572) · [Previous](thunderroc-08.md) · [Next](thunderroc-10.md)
