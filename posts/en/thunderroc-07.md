---
title: "Understanding ThunderRoc 07: Why Can’t I See This Ticket?"
description: "Walk through the login session, API permissions, and data scope to break down the three gates that keep an existing ticket out of sight."
source_updated: 2026-12-30
reviewed: 2026-12-30
---

The same ticket is visible to the administrator, while the engineer sees only an empty list. The first reaction is often “the data is gone.” In ThunderRoc, the more common reason is that the current account lacks a feature permission, or its permissions do not cover the department the ticket belongs to. The login token, role permissions, and data scope are three separate gates.

## What the browser receives at login {#session}

`Login` in `internal/service/login_service.go` checks the password and then calls `resolveUserPermissions` to look up the enabled roles, menu permissions, and each role’s `DataScope`, and puts them into `model.LoginUser`. `CreateToken` in `internal/service/token_service.go` then generates a UUID and stores the whole `LoginUser` in Redis under the key `login_tokens:` followed by the UUID.

The JWT returned to the browser does not carry the whole permission set. It is signed with HS512, and its payload, `LoginClaims`, contains only the session UUID, username, and issue and expiry times. On every request, `RequireAuth` in `internal/middleware/auth.go` verifies the JWT first, then uses the UUID to fetch `LoginUser` back from Redis. So the JWT is like a membership card number, while the Redis session is the complete membership record behind the counter.

This also explains an easy pitfall: right after a role is changed, an old page still works with the old permissions. Permissions are written into the session at login and do not automatically update with the role configuration in the database. Signing in again gives you a new session. An administrator can also force a sign-out from Online Users, and `Logout` in `internal/service/online_service.go` deletes the matching Redis key. Even if the old JWT is still within its validity period, it can no longer find a session.

The RBAC used here stands for role-based access control. For example, grant the “Unclaimed” permission to the engineer role, then add Zhou to that role. When a new colleague joins, you only need to give them a suitable role and the same setup is reused.

## Button permissions are only the first gate {#rbac}

Routes are registered in `cmd/server/main.go`. For example, the claim endpoint is guarded by `middleware.RequirePermission(model.TicketPermissionClaim)`. `internal/middleware/permission.go` calls `LoginUser.HasAnyPermission`: `*:*:*` passes straight through, and everything else must match exactly. When a feature permission is missing, the API returns business code 403.

Passing this gate only means “you can call this feature.” The ticket center also trims responsibilities to match the current service. `DeskPrincipal` in `internal/service/desk_access.go` keeps the ticket permissions and roles granted by the current service release, so an unrelated role with broad permissions cannot widen the range of tickets you can accept.

## Data scope decides which rows you can see {#scope}

`scopeFor` in `internal/service/ticket_scope.go` gathers the scopes of the roles that grant a permission. `DataScope` values 1 through 5 mean all, custom departments, this department, this department and below, and yourself only. Claiming requires all four permissions at once: the unclaimed queue, claim, assigned to me, and submit resolution permissions. `scopesFor` finds the scope for each one, and `scopesAllow` intersects them one by one.

Draw two circles on paper. Write 101 and 102 in the left circle. Those are the departments Zhou can see in the queue and claim from. Write 102 and 103 in the right circle. Those are the departments where he can view his own work records and submit a resolution. Write 102 in the overlap. A ticket from department 101 can appear in the queue, but Zhou would be unable to submit a resolution. The service checks all four permissions before letting him claim it.

[![View queue and claim cover 101 and 102, view assigned and resolve cover 102 and 103, and only department 102 is covered by all four permissions.](assets/images/thunderroc/en/thunderroc-07.svg)](../assets/images/thunderroc/en/thunderroc-07.svg)

Finally, `applyTicketScope` in `internal/repository/ticket_repository.go` turns the scope into a SQL condition. It is a department set, yourself only, or all. If the scope is empty, it appends `1 = 0`, and the list is naturally empty. For out-of-scope records, the ticket detail endpoint always returns “ticket does not exist or is not visible,” which is business code 404, so callers cannot use error messages to probe other people’s tickets.

## Hands-on verification {#experiment}

Run this from the repository root:

```powershell
go test -count=1 ./internal/service -run 'Test(CreateToken_StoresSessionInRedis|GetLoginUser_ExpiredSession|TicketScopeClaimIntersectionAndExactRolePermissions|TicketScopeUnionExcludesUnrelatedRoles)'
```

Before running, make a prediction: the session tests should show that the Redis key exists, and that an expired session fails to load. In the scope tests, role one covers departments 101 and 102, role two covers 102 and 103, and the intersection of all four permissions should leave only 102. An unrelated global admin role must not widen the claim scope.

The expected output is `ok` followed by the package path and elapsed time. The actual time varies by machine. If it fails, start with the first `FAIL` and do not treat every later error as a separate problem.

Then do a reading experiment. Open `internal/service/ticket_scope.go`, find `rolesGrantingTicketPermission`, and follow `scopeFor` to see why it collects only the roles that actually grant the current permission. Then open `applyTicketScope` and check how the `AllowAll`, `DeptIDs`, and `AllowSelf` fields turn into query conditions. This directly verifies that an empty list can come from empty data, or from a valid scope that does not reach the data.

## Self-check {#quiz}

1. After a role has lost a permission, why might refreshing the page still show the claim button?
2. If an account has the claim permission, does that mean it can see every unclaimed ticket?
3. Why do invisible tickets not return “permission denied” directly?

Reference answers:

1. Refreshing the page keeps using the Redis session behind the old JWT, and permissions are written at login. Sign in again, or force the old session offline and then sign in again.
2. Not necessarily. The unclaimed list is filtered by the unclaimed queue permission and its matching scope, and tickets the user applied for are also excluded. The scope intersection of all four permissions is checked only when a claim actually happens.
3. `ErrTicketNotFound` merges “does not exist” and “not visible” into business code 404, so callers cannot use the different error responses to confirm that a ticket really exists.

---

[Source code](https://github.com/ThunderRocLabs/ThunderRoc/blob/2fd8ee89adbdefa1d511f4697fd7c9ab1899313e/internal/service/ticket_service_test.go#L620) · [Previous](thunderroc-06.md) · [Next](thunderroc-08.md)
