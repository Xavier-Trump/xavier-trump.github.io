---
title: 读懂雷鹏 08｜两个人同时认领，谁能成功？
description: 用工单状态机、条件更新和幂等回执，看懂两个工程师同时点下认领按钮之后发生了什么。
date: 2026-12-30
updated: 2026-12-30
category: 笔记
series: thunderroc
tags: [ThunderRoc, 并发控制]
---

两位工程师同时打开同一张待接单，也同时点了「认领」。页面最终只应出现一个处理人，另一位刷新后看到工单已经离开队列。实现这个结果靠的不是「谁网速快」，而是状态机、带版本的条件更新和幂等记录一起守住边界。

## 每一步都规定来路和去向 {#state-machine}

`internal/service/ticket_action.go` 的 `ticketActionDefinitionFor` 集中保存动作规则。认领只能从 `open` 到 `in_progress`，解决从 `in_progress` 到 `resolved`，验收关闭从 `resolved` 到 `closed`。退回会回到 `in_progress`，主管收回会从 `in_progress` 回到 `open`。状态值定义在 `internal/model/ticket.go`。

认领不是只改一个状态字段。动作还要求四项工程师权限，工单必须处于待接单且没有处理人，申请人不能认领自己的单。请求体由 `normalizeTicketAction` 校验，必须带 `requestId` 和至少为 1 的 `version`。

## 版本号让后到的更新失效 {#concurrency}

[![两名工程师都读到版本 1。小周先更新成功，版本升至 2。小李的旧版本条件匹配零行。](assets/images/thunderroc/thunderroc-08.svg)](assets/images/thunderroc/thunderroc-08.svg)

真正的竞争发生在 `internal/repository/ticket_repository.go` 的 `TransitionTicket`。它生成的更新条件包含 `id`、预期 `version`、来源 `status`，认领时还要求 `assignee_id IS NULL` 和 `applicant_id` 不是当前用户。更新成功时，状态变为 `in_progress`，版本加一，处理人写入当前用户。

假设两人都读到版本 1。数据库先执行第一条更新，匹配一行，版本变成 2。第二条更新仍带着版本 1 和 `open`，此时匹配零行，`RowsAffected` 为 0。`internal/service/ticket_action.go` 的 `performTicketAction` 在同一个事务里更新工单并写入 `TicketEvent`，所以不会出现「工单已改、时间线没记」或相反的半成品。

服务层发现未应用后，会进入 `resolveTicketActionAfterRace` 重新读取。落败者不是赢家，也没有自己的认领事件，最终得到 `ErrTicketConflict`，或因当前工单已对本人不可见而得到 `ErrTicketNotFound`。接口仍使用 HTTP 200，调用方看业务码 409 或 404。`internal/repository/ticket_integration_test.go` 的 `TestTicketConditionalClaimUsesIndependentConnections` 明确断言两名参与者中只有一个 `applied`，最终版本为 2。

事务让工单主记录和时间线保持一致。`TicketRepo.Transaction` 把 `TransitionTicket` 与 `InsertEvent` 包在同一个数据库事务里。任一步失败，数据库都会回滚。事件里的 `ReceiptSnapshot` 保存当时返回给用户的 `id`、单号、状态和版本，因此重试可以给出与第一次完全相同的回执。

竞争结束后，版本号也承担了「刷新」的提示职责。列表和详情都返回当前 `version`，前端提交动作时原样带回。用户看到版本 1 并提交后，如果另一人已经完成动作，下一次读取会得到版本 2。调用方不应偷偷把请求改成 2 再重放原动作，因为状态可能已经从 `open` 进入 `in_progress`，认领规则本身就不允许了。

## 回信丢了，再点一次会怎样 {#idempotency}

假设小周认领成功，网络却断了。等连接恢复，他带着原请求重试。只要仍有权访问这张单，同一操作重复提交也只生效一次，这就是幂等。`FindEventByRequest` 按操作者、动作、目标工单和请求标识哈希查找已有事件。找到后，`replayTicketAction` 比较内容哈希，相同就返回保存的回执。用同一 `requestId` 配上不同 `version` 则返回 `ErrTicketIdempotencyConflict`。

`TicketEvent` 还有两组唯一索引：同一工单不能出现两个相同版本，同一操作者、动作、目标和请求键也不能重复。数据库唯一约束负责兜底，服务层再回查并回放。因此，换一个 `requestId` 并提交旧版本是新的竞争，会被版本条件拒绝。正确做法是刷新工单，再基于新状态决定下一步。

## 动手验证 {#experiment}

在仓库根目录运行：

```powershell
go test -count=1 ./internal/service -run TestTicketActionIdempotencyAndStaleVersions
go test -count=1 ./internal/repository -run TestTicketTransitionUsesVersionStateAndIdentityConditions
```

运行前预测：首次认领得到版本 2。同一请求原样重试得到相同回执。同键异内容报幂等冲突。新请求标识配旧版本报状态冲突。仓库测试应全部输出 `ok`。

想观察真实数据库竞争，可先按 README 准备已迁移的隔离库和 `config/config.yaml`，再运行：

```powershell
go test -tags=integration -count=1 ./internal/repository -run TestTicketConditionalClaimUsesIndependentConnections
go test -tags=integration -count=1 ./internal/service -run TestTicketServiceClaimRaceA03
```

预期都是一名赢家、一条认领事件，最终工单为 `in_progress`、版本 2。集成测试连接的是配置中的数据库，不要指向生产库。

读测试时重点看三处断言。`applied` 统计只能为一，输家不能被算作成功。回读工单时 `AssigneeID` 必须等于赢家，版本必须从 1 变为 2。事件表中 `action = claim` 的记录数必须为一。服务层竞争测试还断言只有一个成功回执，另一名工程师得到 `ErrTicketNotFound`，因为认领后的工单已不再是他的待接单视图。

## 自测 {#quiz}

1. 为什么第二个请求不能把处理人覆盖成自己？
2. 成功回执丢了，原样重试会不会再生成一条事件？
3. 输掉竞争后，为什么不能只把 `version` 改成 2 再认领？

参考答案：

1. 两个请求都按版本 1 更新。第一条成功后版本变成 2，第二条的版本、来源状态和空处理人条件不再同时成立，受影响行数为 0。
2. 不会。相同操作者、动作、目标和 `requestId` 会找到原事件，内容一致时直接回放保存的回执，数据库唯一索引还会阻止重复事件。
3. 版本 2 对应的状态已经是 `in_progress`，并且已有处理人。认领动作只允许从 `open` 进入 `in_progress`，应当刷新后按新状态处理。

---

[对照源码](https://github.com/ThunderRocLabs/ThunderRoc/blob/2fd8ee89adbdefa1d511f4697fd7c9ab1899313e/internal/repository/ticket_repository.go#L185) · [上一篇](thunderroc-07.md) · [下一篇](thunderroc-09.md)
