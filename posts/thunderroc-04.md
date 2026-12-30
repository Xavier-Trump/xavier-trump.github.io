---
title: 读懂雷鹏 04｜提交报修时，浏览器发了什么？
description: 把一次「提交报修」拆成 HTTP 请求和 JSON 响应，再用浏览器的 Network 面板看一遍。
date: 2026-12-30
updated: 2026-12-30
category: 笔记
series: thunderroc
tags: [ThunderRoc, HTTP]
---

填完标题和描述，点一下「提交报修」，页面上的字就成了一张工单。中间隔着一次 HTTP 请求和一份 JSON。HTTP 是浏览器和服务端约好的说话方式：请求说清要向谁做什么，响应带回结果怎样。JSON 是两者拿来装数据的文本格式。把请求、响应和等待的过程拆开看，浏览器里的 Network 面板会把它们原样记下来。

## 一个 POST 请求 {#request}

[![浏览器先读取表单版本，提交时带上版本和请求标识。后端写入成功后返回单号。](assets/images/thunderroc/thunderroc-04.svg)](assets/images/thunderroc/thunderroc-04.svg)

`thunderroc-ui/src/views/itsm/index.vue` 的 `submitCreate` 校验通过后拼出 `payload`，交给 `sendCreate`，`sendCreate` 再调用 `thunderroc-ui/src/api/ticket.ts` 的 `createTicket`：

```ts
export function createTicket(data: CreateTicketInput) {
  return apiRequest<ApiResponse<TicketReceipt>>({ method: 'post', url: tickets, data })
}
```

`tickets` 是 `/itsm/tickets`。`method: 'post'` 表示新建，读取列表时用的则是 `get`。观察这次请求，先找方法和地址，再看头部和内容。`Authorization` 这样的键值是请求头，JSON 是请求体。

`thunderroc-ui/src/utils/request.ts` 里 axios 实例的 `baseURL` 是 `/dev-api`，所以浏览器发出的地址是 `POST /dev-api/itsm/tickets`。请求拦截器在请求发出前运行，从 `localStorage` 取出 `token`，加上 `Authorization: Bearer ...` 请求头。响应拦截器在响应回来时先跑，统一检查业务码并弹出提示。

开发时 `vite.config.ts` 的 proxy 把 `/dev-api` 转给 `http://localhost:8080` 并去掉前缀，后端看到的仍是 `/itsm/tickets`。路由注册在 `cmd/server/main.go` 的 `tickets.POST("", ...)`，要过 `itsm:ticket:create` 和 `itsm:ticket:mine` 两道权限。`apiRequest` 只是把这份配置交给 axios 实例的 `request.request(config)`：`data` 是请求体，`params` 会拼在地址后面。

## 请求体是一段 JSON {#json}

axios 会把 `data` 这个对象序列化成 JSON，请求头带 `Content-Type: application/json`，告诉服务端按 JSON 来读。JSON 的字符串必须用双引号，最后一个字段后不能多写逗号。`POST /itsm/tickets` 的请求体大致是这样：

```json
{"requestId":"ticket-create-3f6a...","title":"会议室连不上内网","description":"无法访问内部门户。","revision":"basic-v1","values":{}}
```

`requestId` 由 `requestId('create')` 生成，前缀是 `ticket-create-`。`revision` 来自 `ticketForm.value.revision`。服务端 `internal/handler/ticket_handler.go` 的 `Create` 用 `decodeTicketJSON` 解到 `internal/model/ticket_dto.go` 的 `model.CreateTicketInput`，字段与 JSON 名一一对应，例如 `Title string` 的标签是 `json:"title"`。`values: {}` 表示这张单没有自定义字段。响应文本经过 axios 解析，`response.data` 拿到的已经是对象。

成功响应也经过统一的外壳，来自 `pkg/response/response.go` 的 `response.Success`：

```json
{"code":200,"msg":"操作成功","data":{"id":7,"ticketNo":"IT-000007","status":"open","version":1}}
```

创建成功和参数格式错误两种情况的 HTTP 状态码都是 200，区别在 JSON 里的 `code`。`ticket_handler.go` 参数出错时也是 `response.ErrorWithCode(422, "请求参数格式错误")`。JSON 缺引号或带了未知字段，`decodeTicketJSON` 也会把它拦下。`utils/request.ts` 的响应拦截器只有 `result.code === undefined || result.code === 200` 才放行，其余抛 `BusinessError(msg, code)`。

## await 等着，页面不卡 {#async}

`sendCreate` 是 `async` 函数，`const response = await createTicket(payload)` 让它停在这一行，等应答回来再往下执行。等待期间浏览器还能响应点击。Promise 表示一个稍后才会有结果的操作，它可以成功，也可以失败。`async` 函数总是返回 Promise，`await` 取出它成功后的结果，写起来像从上到下的普通代码，`.then(...)` 回调也能做同样的事。代码先把 `createSubmitting.value = true`，按钮的 `:loading` 和 `:disabled` 随之生效，`finally` 里再恢复。`submitCreate` 开头还有 `if (createSubmitting.value) return`，连点也不会发出第二份请求。

成功时 `response.data` 里有 `id`，随后 `router.replace` 把地址改成 `?view=mine&id=7`，详情页顶部显示 `createdReceipt.ticketNo` 的「报修已提交」。失败分两类。`catch` 里用 `businessCode` 取得到 `BusinessError.code` 的，是业务拒绝，比如 409 会让 `markTemplateStale` 要求刷新模板，422 会回到字段校验。取不到 code 的（超时 10 秒或断网）是结果不明，页面保留 `createUnknownPayload`，按钮变成「重试提交」，原样发出同一份带 `requestId` 的载荷。重试不能换 `requestId`，否则可能生成两张单。

## 动手验证 {#experiment}

先跑通自动测试。在仓库根目录运行：

```powershell
cd thunderroc-ui
npx vitest run src/views/itsm/index.test.ts -t "提交校验定位字段"
```

运行前预测：空表单点「提交报修」会看到「请输入报修标题」「请描述遇到的问题」，没有发出 POST。填好后再点，`postBodies()[0]` 含 `title`、`description`、`revision: 'basic-v1'`、`values: {}`，且 `requestId` 以 `ticket-create-` 开头。第一次超时后点「重试提交」，第二次的请求体与第一次完全相等，地址变成 `?view=mine&id=7`，并显示单号 `IT-000007`。预期 `Tests 1 passed | 47 skipped (48)`。这条测试用替身接住 `apiRequest`，没有真的发网络请求，不用启动后端。若终端说找不到命令，先照 README 装好 Node.js 和依赖。

再开浏览器做一次 Network 实验：`npm run dev`，登录后按 F12 打开 **Network**，勾上 **Preserve log**，筛选 **Fetch/XHR**。填好标题和描述点「提交报修」。预测会出现一条 `tickets` 的 POST：Status 200，Request Headers 里有 `Authorization: Bearer ...`，Payload 里 `title` 与你输入的一致，Response 里是 `code: 200` 和 `data.id`。点开这条请求，Headers 看请求头，Payload 看你发的数据，Response 看服务端返回的原文，Preview 是格式化后的样子。想试断网时的提示，可以另开一张练习单，加载完表单后再把 Network 切到 Offline，点提交观察提示，随后恢复网络。只记录字段名和测试数据，分享截图时遮住令牌。

## 自测 {#quiz}

1. 接口返回 HTTP 200，页面却提示「请求参数格式错误」，为什么？
2. 请求超时后重新点「重试提交」，可以重新生成 `requestId` 吗？

参考答案：

1. 这里的参数校验错误通过 HTTP 200 返回 JSON。拦截器读取响应体里的 `code`，不是 200（如 422）时抛 `BusinessError`，弹窗显示 `msg`。
2. 不能。结果不明时浏览器不知道服务端有没有建单，必须用 `createUnknownPayload` 里同一个 `requestId` 原样重发，后端才能靠它幂等识别。

---

[对照源码](https://github.com/ThunderRocLabs/ThunderRoc/blob/2fd8ee89adbdefa1d511f4697fd7c9ab1899313e/thunderroc-ui/src/views/itsm/index.vue#L1124) · [上一篇](thunderroc-03.md) · [下一篇](thunderroc-05.md)
