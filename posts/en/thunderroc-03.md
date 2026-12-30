---
title: "Understanding ThunderRoc 03: Following a Ticket Title Through Vue"
description: "Follow one link from the dashboard into a Vue page and learn about variables, objects, and reactivity through the title of a support ticket."
source_updated: 2026-12-30
reviewed: 2026-12-30
---

On the dashboard, “IT Repair” is a link. Click it and the address bar shows `?view=mine&create=1`, while Vue opens the ticket form. Follow the “Title” field for a moment and you will meet JavaScript variables, objects, and Vue reactivity. First look at how the address changes, then how this string travels from the input box into an object, and finally why Vue can update the character count the moment you type.

## The Two Switches in the Address {#entry}

In the template of `thunderroc-ui/src/views/dashboard/index.vue`, the `:to` of `<router-link class="repair-entry">` comes from `serviceTicketLink(selectedServiceKey, { view: 'mine', create: '1' })`. For an IT service, `serviceTicketLink` returns `{ path: '/itsm/tickets', query }`, so the rendered address is `/itsm/tickets?view=mine&create=1`. Whether this entry is visible is decided by `canCreateTicket`. The service must be enabled, allow new requests, and expose the `mine` view.

Once you are in `thunderroc-ui/src/views/itsm/index.vue`, `syncFromRoute` watches `route.query` and `applyQuery` writes it into the page state. When `screenFromQuery` sees `query.create === '1'`, it returns `'create'`. As soon as the route query changes, `enterCreate` is called. It goes through `loadForm` and `getTicketForm` from `api/ticket.ts` to fetch the repair form. There is no other HTML file in the address. The page component is still `itsm/index.vue`, only the query parameters are different. The `watch` in `syncFromRoute` has `immediate: true`, so refreshing this URL directly also opens the new repair request. `canonicalQuery` also checks whether the current account has permission to create and removes `create` if it does not.

## Why the Title Is Written as title.value {#variable}

In `itsm/index.vue` you can find these two declarations:

```ts
const title = ref('')
const titleLimit = 80
```

In JavaScript, a variable declared with `let` can be reassigned while one declared with `const` cannot. Primitive values such as numbers, strings, and booleans are stored directly in the variable. An object holds a reference. Two variables can point to the same object, and a change to that object is visible through both. `ref('')` is an object, with the string tucked inside its `value`, so scripts have to write `title.value`. The template unwraps it automatically, which is why the input only writes `v-model="title"`. Assign with `title.value = 'New title'` and reading `title.value` returns the string you just wrote.

TypeScript adds type annotations to JavaScript. The editor can warn you when you misspell a field name, and the annotations are erased before the code runs. It infers `Ref<string>` from `ref('')`, or you can write the type out clearly like `ticketForm` does with `ref<TicketForm | null>(null)`. Variable names should also tell you at a glance what they hold. `title` is much easier to read than `a`.

## Objects Keep Fields Together {#object}

`CreateTicketInput` in `thunderroc-ui/src/types/ticket.ts` uses an interface to describe the shape of an object: `requestId`, `title`, `description`, `revision`, and `values`. An object is a set of key-value pairs, one name mapped to one value. Types are checked only at compile time. At runtime, what exists is the plain object built in `submitCreate`:

```ts
const payload: CreateTicketInput = {
  requestId: createRequestId,
  title: title.value.trim(),
  description: description.value.trim(),
  revision: ticketForm.value.revision,
  values: ticketForm.value.mode === 'custom' ? cloneJson(values.value) : {},
}
```

You read fields with a dot. `ticketForm` is a ref, and the `value` inside it is the object that carries `revision`, so you write `ticketForm.value.revision`. Values in an object can be strings, numbers, `null`, another object, or an array. `payload.values` is normally the empty object `{}`. It holds fields from a custom template only when `ticketForm.value.mode === 'custom'`. Reading a property that does not exist just gives `undefined` without an error. Calling `.trim()` on it is what then throws.

## Reactivity Updates on Its Own {#reactivity}

`v-model="title"` connects the input box to `title`. On every keystroke, `title.value` changes and the places in the template that read it re-render. The character count is displayed with `codePointLength(title.trim())` (counted with `Array.from`, not `.length`) and turns red when it goes over 80 characters.

The validation function `validateCreateFields` also reads `title.value.trim()`. When the value is empty, it sets `createErrors.title = 'Enter a ticket title'`. `createErrors` comes from `reactive<Record<string, string>>({ title: '', description: '' })`. Change one of its properties and the error text controlled by `v-if="createErrors.title"` appears. `ref` is a good fit for a single value and `reactive` for a set of fields.

Vue records the values it reads during rendering as dependencies. Only the small piece that uses a dependency runs again when that dependency changes, so you do not have to write “change the text, then refresh” by hand. Double curly braces `{{ }}` in the template insert a variable value into the text, and colon-prefixed attributes such as `:disabled` follow the variable as well. A `computed` such as `canCreateTicket` reads other reactive variables and caches its result. It recalculates automatically when a dependency changes.

[![The input box updates title.value. After leading and trailing whitespace is trimmed, the value is used for the character count and for submit validation.](assets/images/thunderroc/en/thunderroc-03.svg)](../assets/images/thunderroc/en/thunderroc-03.svg)

## Try It Yourself {#experiment}

First open “IT Repair” in the test environment and type “ Printer ” in the title box with one space on each side. Guess whether the count is 7 or 9. The page uses trim() to remove the leading and trailing whitespace before counting, so you will see 7 / 80. Delete the text, leave only spaces, and click submit to see the validation message.

To see how the dashboard decides on entry permission, install Node.js 24 and run the following command from the repository root. The first time you enter the frontend directory, run `npm ci` once to install the project dependencies.

```powershell
cd thunderroc-ui
npx vitest run src/views/dashboard/index.test.ts -t "建单入口必须同时具有 create 与 mine 权限"
```

Predict before you run. With only `itsm:ticket:create`, the dashboard does not show the ticket panel. Add `itsm:ticket:mine` and “IT Repair” appears, with the link `/itsm/tickets?view=mine&create=1`, and “Unclaimed” does not appear on the page. The expected output includes `Test Files 1 passed (1)` and `Tests 1 passed | 18 skipped (19)`. Timing varies by machine. Keep the Chinese text after `-t`. It selects the test that requires both create and mine permissions, and `18 skipped` is the rest of the cases in the same file that did not run. The test file is `thunderroc-ui/src/views/dashboard/index.test.ts`. It mounts the page with Vue Test Utils and replaces the request functions, so no real backend is needed.

Now think about the experiment in reverse. If the character count dropped trim() while submission kept it, you would see a mismatch where the page shows 9 characters and the server only receives 7. To trace this kind of problem, first find where the display and the submission each read the title.

## Self-Check {#quiz}

1. `title` is a ref. Why does the template write `title` instead of `title.value`?
2. After you change `createErrors.title`, why does the red error message appear on its own?

Answers:

1. The template unwraps refs automatically, so `v-model="title"` binds to the string in `title.value`. You only need to write `.value` when accessing it in `<script setup>` code.
2. `createErrors` is a `reactive` object. The template has read `createErrors.title`, so after the assignment Vue re-renders the node that depends on it and the `<p>` with `v-if` appears.

---

[Source code](https://github.com/ThunderRocLabs/ThunderRoc/blob/2fd8ee89adbdefa1d511f4697fd7c9ab1899313e/thunderroc-ui/src/views/itsm/index.vue#L2083) · [Previous](thunderroc-02.md) · [Next](thunderroc-04.md)
