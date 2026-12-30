---
title: 读懂雷鹏 09｜表单改了，旧工单为什么还认旧字段？
description: 从表单版本号和两份快照讲起，看看工单怎样把提交那一刻的字段原样留住。
date: 2026-12-30
updated: 2026-12-30
category: 笔记
series: thunderroc
tags: [ThunderRoc, 动态表单]
---

管理员把报修表单里的「设备编号」改成「设备编号新版」并保存。下午再点开上午那张工单，旧标签、旧选项还在，填过的值也没变。表单和工单并没有绑在一条记录上，工单在创建那一刻就给自己留了一份底。

这类表单不写死在代码里。管理员在表单设计器里改的是一份 JSON：`widgetList` 里每个控件的 `id`、`type` 和 `options` 决定页面上出现什么字段、能填什么值。

`TicketService.Form` 返回的就是这份 `TicketForm`。表单页只负责把 `schema` 画出来，提交时把 `revision` 和 `values` 一起发回 `Create`。

## 表单有一个版本号 {#revision}

`internal/service/ticket_service.go` 的 `resolveTicketForm` 按当前服务发布版本的 `SchemaJSON` 生成 `model.TicketForm`。能通过 `internal/service/form_schema.go` 的 `ParseFormSchema` 校验时，`Mode` 是 `custom`，`Revision` 的格式是 `<serviceKey>-v<version>-custom-<哈希前 16 位>`。没有配置结构时是 `basic`，结构不合法时降级为 `fallback`，只给一份空的基础表单。旧 IT 报修走 `resolveLegacyITTicketForm`，从 `itsm.ticket.formId` 找到 `sys_form.form_content`。

`ParseFormSchema` 的检查很细：`widgetList` 至少一项，字段 `id` 要以字母开头，同一份表里不能重名，不能占用 `title` 这类保留字。控件只认 input、textarea、number、date、select、radio、checkbox 这些类型，选项的值不能重复。服务端重新解析自己保存的 `SchemaJSON`，不照单全收浏览器传上的结构。表单接口每次也会捎上当前 `Revision`，页面提交时原样交回。

默认的 IT 报修还保留了早期配置：`itsm.ticket.formId` 指向 `sys_form` 的模板，内容放在 `Form.Content`。配置为空时是 `basic`。填的编号无效、模板不存在或结构解析失败时落到 `fallback`。处于 `fallback` 时，`Create` 必须收到 `acceptFallback: true` 才会受理，免得后台悄悄把表单降级给不知情的申请人。

这个 Revision 由模板内容算出来，像一枚指纹。模板改一个字，哈希变了，版本号就跟着变。`Create` 里的 `validateTicketCreate` 先比较 `input.revision` 与当前 `Revision`，对不上就返回 `ErrTicketFormChanged`。表单在浏览器打开后生效的版本变了，拿旧 Revision 提交的人只会收到「报修表单已变化，请刷新」。

## 两张快照记住当时的样子 {#snapshot}

假设有个单选字段叫「位置」，选项值 2 代表「整层」。以后把选项 2 改成「会议室」，只存数字 2 的旧单就可能被读错。把选项和值一起保存，查看详情时才知道当时的 2 指哪儿。

[![旧单和新单都保存选项值 2。旧版本将它解释为整层，新版本解释为会议室。](assets/images/thunderroc/thunderroc-09.svg)](assets/images/thunderroc/thunderroc-09.svg)

`internal/model/ticket.go` 的 `Ticket` 除了 `FormMode`、`FormRevision`，还有 `SchemaSnapshot` 和 `ValuesSnapshot`。`validateTicketCreate` 校验通过后返回的两段 JSON 原样写进这两列。`SchemaSnapshot` 是整份表单结构，包括字段标签与选项列表。`ValuesSnapshot` 是这次填的字段值。`ValidateFormValues` 只按服务端读到的结构核对，必填、数值范围、日期、选项都对得上，未知字段会被拒绝，多选不许重复。

`validateTicketCreate` 还按 `Mode` 区别对待：`basic` 和 `fallback` 不接受附加字段，`fallback` 还要带同意降级的标记。只有 `custom` 才逐字段校验 `values`。`SchemaSnapshot` 是服务端解析后的结构，`ValuesSnapshot` 是 `input.values` 序列化后的结果，两段文字和 `FormRevision` 一起写入 `itsm_ticket` 的同一行。

## 详情读的是自己的快照 {#detail}

`TicketService.Detail` 把 `ticket.SchemaSnapshot` 和 `ticket.ValuesSnapshot` 交给 `model.TicketDetail`，不去读当前模板。所以改的是下一张新单的模板，旧单的字段、标签、选项原封不动。`thunderroc-ui/src/views/itsm/index.vue` 的 `snapshotItems` 用 `detail.schema.widgetList` 找字段，`formatSnapshotValue` 再按快照里的 `optionItems` 把值翻回中文选项，多选值用顿号拼起来。历史工单详情页上看到的，其实是提交当时的表单。

`validTicketJSON` 读不出快照就会直接报错「工单 N 的表单快照无效」，不会偷换今天的模板。

## 动手验证 {#experiment}

在仓库根目录运行：

```powershell
go test -count=1 ./internal/service -run 'Test(TicketCreateCustomValidatesAndSnapshots|TicketFormUsesVersionedReleaseSchemaAndRevision|TicketCreateRechecksReleaseVersionInsideTransaction)'
```

运行前先预测：旧模板建单时 `FormRevision` 以 `custom-42-` 开头。把「设备编号」改成「设备编号新版」后，新 `Revision` 不再等于旧值，仍拿旧 `Revision` 提交会得到 `ErrTicketFormChanged`，第一条工单的快照里没有「设备编号新版」，第二条有。`admin-v3-custom-` 那条应带 16 位哈希尾巴。事务内重新读取到新版本时，不会留下任何工单或事件。

想确认断言盯的是快照，可搜第一个测试里 `detailValue` 那几行：它取第 1 张单的详情，断言 `Schema` 仍是旧模板，`len(detail.Events)` 为 1。

预期输出是 `ok`，后面带包路径和耗时。实际耗时随机器变化。也可以到 `thunderroc-ui` 里运行 `npm test -- src/views/itsm/index.test.ts -t "历史工单详情按提交时快照显示旧标签"`，应能看到旧设备编号、整层与会议室、网络这些旧文案。

## 自测 {#quiz}

1. 填表时管理员发布了新版模板，提交会怎样？
2. 模板改版后，旧工单详情为什么会显示旧标签？
3. `SchemaSnapshot` 和 `ValuesSnapshot` 各存什么？

参考答案：

1. `resolveTicketForm` 给出的 `Revision` 变了。`validateTicketCreate` 发现请求里的旧 `Revision` 对不上，返回 `ErrTicketFormChanged`。重新打开表单拿到新版本再提交。
2. `TicketService.Detail` 返回工单创建时写入的 `SchemaSnapshot`，其中的字段标签和选项还是当时的。它不读当前表单。前端 `snapshotItems` 按这份快照渲染。
3. 前者是当时的表单结构（`widgetList`），后者是当时的字段值。两者分列存放，都归这张工单所有。

---

[对照源码](https://github.com/ThunderRocLabs/ThunderRoc/blob/2fd8ee89adbdefa1d511f4697fd7c9ab1899313e/internal/service/ticket_service.go#L572) · [上一篇](thunderroc-08.md) · [下一篇](thunderroc-10.md)
