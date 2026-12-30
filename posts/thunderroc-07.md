---
title: 读懂雷鹏 07｜为什么换了账号看不到工单？
description: 沿着登录会话、接口权限和数据范围，拆解「工单明明存在却看不到」的三个关卡。
date: 2026-12-30
updated: 2026-12-30
category: 笔记
series: thunderroc
tags: [ThunderRoc, 权限管理]
---

同一个工单，管理员能看见，工程师却只看到空列表。第一反应容易是「数据丢了」。在雷鹏里，更常见的原因是当前账号没有功能权限，或者权限覆盖不到这张工单所属的部门。登录令牌、角色权限和数据范围是三道分开的门。

## 登录时，浏览器拿到了什么 {#session}

`internal/service/login_service.go` 的 `Login` 验证密码后，会调用 `resolveUserPermissions` 查询启用角色、菜单权限和每个角色的 `DataScope`，装进 `model.LoginUser`。`internal/service/token_service.go` 的 `CreateToken` 再生成一个 UUID，把整份 `LoginUser` 存进 Redis，键名是 `login_tokens:` 加 UUID。

返回给浏览器的 JWT 并不携带整份权限。它用 HS512 签名，载荷 `LoginClaims` 里只有会话 UUID、用户名、签发和过期时间。每次请求，`internal/middleware/auth.go` 的 `RequireAuth` 先验 JWT，再凭 UUID 从 Redis 取回 `LoginUser`。所以 JWT 像会员卡号，Redis 会话才是柜台里那张完整的会员资料。

这也解释了一个容易踩的现象：角色刚改完，旧页面仍按旧权限工作。权限在登录时写进会话，不会随数据库里的角色配置自动更新。重新登录会得到新会话。管理员也可以在「在线用户」里强制下线，`internal/service/online_service.go` 的 `Logout` 会删除对应 Redis 键。旧 JWT 即使还在有效期内，也找不到会话了。

这里用到的 RBAC，翻译过来叫基于角色的访问控制。比如把「待接单」授予工程师角色，再把小周加入这个角色。来了一位新同事，只需要给他分配合适的角色，就能复用这套配置。

## 按钮权限只是第一关 {#rbac}

路由注册在 `cmd/server/main.go`。例如认领接口前挂了 `middleware.RequirePermission(model.TicketPermissionClaim)`。`internal/middleware/permission.go` 调用 `LoginUser.HasAnyPermission`，`*:*:*` 直接放行，其余情况要求精确匹配。缺少功能权限时，接口返回业务码 403。

通过这一关，只代表「能调用这个功能」。工单中心还要按当前服务裁剪职责。`internal/service/desk_access.go` 的 `DeskPrincipal` 会保留当前服务发布版本授予的工单权限和角色，避免一个无关的宽角色扩大受理范围。

## 数据范围决定能看见哪些行 {#scope}

`internal/service/ticket_scope.go` 的 `scopeFor` 汇总「授予某项权限的角色」的范围。`DataScope` 的 1 到 5 分别表示全部、自定义部门、本部门、本部门及以下、仅本人。认领要同时具备待接单、认领、我处理的、提交处理结果四项权限，`scopesFor` 为每一项求范围，`scopesAllow` 再逐项求交集。

在纸上画两个圈。左圈写 101、102，表示小周能看队列和认领的部门。右圈写 102、103，表示他能查看本人处理记录和提交结果的部门。把 102 写在重叠处。101 部门的单子能出现在队列里，但小周接下之后没有权限提交结果，所以认领时还要核对后面两项权限。

[![队列和认领覆盖 101、102，查看本人处理记录和提交结果覆盖 102、103。只有 102 同时满足四项权限。](assets/images/thunderroc/thunderroc-07.svg)](assets/images/thunderroc/thunderroc-07.svg)

最后，`internal/repository/ticket_repository.go` 的 `applyTicketScope` 把范围变成 SQL 条件：部门集合、仅本人，或全部。范围为空就追加 `1 = 0`，列表自然为零。详情对越界记录统一返回「工单不存在或不可见」，也就是业务码 404，避免通过报错探测别人的工单。

## 动手验证 {#experiment}

在仓库根目录运行：

```powershell
go test -count=1 ./internal/service -run 'Test(CreateToken_StoresSessionInRedis|GetLoginUser_ExpiredSession|TicketScopeClaimIntersectionAndExactRolePermissions|TicketScopeUnionExcludesUnrelatedRoles)'
```

运行前先预测：会话测试应证明 Redis 键存在，过期会话应读取失败。范围测试中，角色一覆盖部门 101、102，角色二覆盖 102、103，四项权限的交集只应留下 102。无关的全局管理角色不能把认领范围扩大。

预期输出是 `ok`，后面带包路径和耗时。实际耗时随机器变化。若失败，先看首个 `FAIL`，不要把后续报错一起当成独立问题。

再做一次阅读实验。打开 `internal/service/ticket_scope.go`，找到 `rolesGrantingTicketPermission`，再顺着 `scopeFor` 看它为何只收集「确实授予当前权限」的角色。然后打开 `applyTicketScope`，对照 `AllowAll`、`DeptIDs` 和 `AllowSelf` 三个字段如何落到查询条件。这样能直接验证：列表为空既可能来自空数据，也可能来自一个合法但覆盖不到数据的范围。

## 自测 {#quiz}

1. 角色已经收回权限，为什么刷新页面仍可能看到认领按钮？
2. 账号有认领权限，就一定能看到所有待接单吗？
3. 为什么不可见的工单不直接返回「权限不足」？

参考答案：

1. 刷新页面沿用旧 JWT 对应的 Redis 会话，而权限在登录时写入。重新登录，或强制下线旧会话后重新登录。
2. 不一定。待接单列表按待接单权限和对应范围筛选，还会排除本人申请的单。真正认领时才检查四项权限的范围交集。
3. `ErrTicketNotFound` 把「不存在」和「不可见」合并为业务码 404，避免调用者根据不同报错确认某张工单真实存在。

---

[对照源码](https://github.com/ThunderRocLabs/ThunderRoc/blob/2fd8ee89adbdefa1d511f4697fd7c9ab1899313e/internal/service/ticket_service_test.go#L620) · [上一篇](thunderroc-06.md) · [下一篇](thunderroc-08.md)
