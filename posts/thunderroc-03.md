---
title: 读懂雷鹏 03｜点下 IT 报修，标题去了哪里？
description: 从工作台的一个链接走进 Vue 页面，跟着报修标题认识变量、对象和响应式。
date: 2026-12-30
updated: 2026-12-30
category: 笔记
series: thunderroc
tags: [ThunderRoc, Vue]
---

工作台上的「IT 报修」是一个链接。点下去，地址栏多了 `?view=mine&create=1`，同一个 Vue 页面切到了新建报修。跟着「标题」走一遍，可以碰到 JavaScript 的变量、对象和 Vue 的响应式。先看地址怎么变，再看这个字符串怎样从输入框走进一个对象，最后看 Vue 为什么能在你打字时立刻改字数。

## 地址里的两个开关 {#entry}

`thunderroc-ui/src/views/dashboard/index.vue` 的模板里，`<router-link class="repair-entry">` 的 `:to` 来自 `serviceTicketLink(selectedServiceKey, { view: 'mine', create: '1' })`。`serviceTicketLink` 对 IT 服务返回 `{ path: '/itsm/tickets', query }`，渲染出的地址就是 `/itsm/tickets?view=mine&create=1`。能否看到这个入口由 `canCreateTicket` 决定，服务要启用、允许新建并开放 `mine` 视图。

进到 `thunderroc-ui/src/views/itsm/index.vue`，`syncFromRoute` 监听 `route.query`，`applyQuery` 把它写进页面状态。`screenFromQuery` 看到 `query.create === '1'` 就返回 `'create'`。路由键一变化，`enterCreate` 被调用，再经 `loadForm` 和 `api/ticket.ts` 的 `getTicketForm` 取回报修表单。地址里没有另一个 HTML 文件，页面组件还是 `itsm/index.vue`，只是查询参数不同。`syncFromRoute` 的 `watch` 带了 `immediate: true`，直接刷新这个网址也会进入新建报修。`canonicalQuery` 还会检查当前账号有没有新建权限，没有就把 `create` 去掉。

## 标题为什么要写成 title.value {#variable}

标题在 `itsm/index.vue` 里能找到下面两行声明：

```ts
const title = ref('')
const titleLimit = 80
```

JavaScript 里用 `let` 声明的变量可以重新赋值，`const` 声明的不能。数字、字符串、布尔值这类基本类型的值直接存在变量里。对象保存的是一份引用，两个变量可以指向同一个对象，改了这个对象，两边都会看到。`ref('')` 是一个对象，字符串藏在它的 `value` 里，脚本里要写 `title.value`。模板会自动解包，所以输入框只写 `v-model="title"`。用 `title.value = '新标题'` 赋值，读 `title.value` 就得到刚写入的字符串。

TypeScript 在 JavaScript 上加类型标注，编辑器能在写错字段名时提醒，运行前它会被擦掉。它会从 `ref('')` 推断出 `Ref<string>`，也可以像 `ticketForm` 那样写 `ref<TicketForm | null>(null)` 标清楚类型。变量名也要让人一眼看出装的是什么，`title` 比 `a` 好读得多。

## 对象把字段收在一起 {#object}

`thunderroc-ui/src/types/ticket.ts` 的 `CreateTicketInput` 用 interface 描述一个对象的形状：`requestId`、`title`、`description`、`revision`、`values`。对象是一组键值对，一个名字对着一份值。类型只在编译时检查，运行时是 `submitCreate` 里拼出的普通对象：

```ts
const payload: CreateTicketInput = {
  requestId: createRequestId,
  title: title.value.trim(),
  description: description.value.trim(),
  revision: ticketForm.value.revision,
  values: ticketForm.value.mode === 'custom' ? cloneJson(values.value) : {},
}
```

字段用点号读。`ticketForm` 是 ref，套在它里面的 `value` 才是带 `revision` 的对象，所以写成 `ticketForm.value.revision`。对象里的值可以是字符串、数字、`null`，也可以是另一个对象或数组。`payload.values` 平时是空对象 `{}`，只有 `ticketForm.value.mode === 'custom'` 时才放自定义模板里填的字段。访问不存在的属性只会得到 `undefined`，不会报错，接着调用 `.trim()` 才会报错。

## 响应式会自己更新 {#reactivity}

`v-model="title"` 把输入框接到 `title`。每敲一下，`title.value` 变了，模板里读它的地方就重新渲染：字数用 `codePointLength(title.trim())`（`Array.from` 来数，不是 `.length`）显示，超过 80 个字时变红。

校验函数 `validateCreateFields` 也读 `title.value.trim()`，空值时执行 `createErrors.title = '请输入报修标题'`。`createErrors` 来自 `reactive<Record<string, string>>({ title: '', description: '' })`，改它的属性，`v-if="createErrors.title"` 的错误文字就会出来。`ref` 适合装一个值，`reactive` 适合装一组字段。

Vue 会把渲染时读到的值记成依赖，依赖变了才重新执行用到它的那一小块，不用手写「改完文字再刷新」。模板里的双大括号 `{{ }}` 把变量值插进文字，`:disabled` 这类带冒号的属性也会跟着变量走。`canCreateTicket` 这样的 `computed` 读其他响应式变量并缓存结果，依赖更新时自动重算。

[![输入框更新 title.value，去掉首尾空白后分别用于字数显示和提交校验。](assets/images/thunderroc/thunderroc-03.svg)](assets/images/thunderroc/thunderroc-03.svg)

## 动手验证 {#experiment}

先在测试环境打开「IT 报修」，在标题框里输入「 打印机无法连接 」，两边各留一个空格。猜猜计数是 7 还是 9？页面用 trim() 去掉首尾空白后再数，所以你会看到 7 / 80。删掉正文只留空格，点提交，看看校验提示。

想看工作台怎么判断入口权限，可以安装 Node.js 24，在仓库根目录运行下面的命令。首次进入前端目录后，先执行一次 `npm ci` 安装项目依赖。

```powershell
cd thunderroc-ui
npx vitest run src/views/dashboard/index.test.ts -t "建单入口必须同时具有 create 与 mine 权限"
```

运行前预测：只有 `itsm:ticket:create` 时工作台不显示工单面板。再有 `itsm:ticket:mine` 后出现「IT 报修」，链接是 `/itsm/tickets?view=mine&create=1`，页面不出现「待接单」。预期输出含 `Test Files 1 passed (1)` 和 `Tests 1 passed | 18 skipped (19)`。耗时随机器变化。`-t` 后的文字要和测试文件里 `it(...)` 的描述一字不差，`18 skipped` 是同一文件里没跑的其余用例。测试文件是 `thunderroc-ui/src/views/dashboard/index.test.ts`。它用 Vue Test Utils 挂载页面，并替换掉请求函数，不需要真实后端。

把刚才的实验倒过来想。假如字数统计去掉了 trim()，提交时仍然保留它，就会出现「页面显示 9 个字符，服务器只收到 7 个」的差异。查这种问题，先找显示和提交各自在哪里读标题。

## 自测 {#quiz}

1. `title` 是 ref，为什么模板里写 `title` 而不是 `title.value`？
2. 改 `createErrors.title` 后，红字提示为什么会自己出现？

参考答案：

1. 模板会自动解包 ref，`v-model="title"` 绑定的就是 `title.value` 里的字符串。在 `<script setup>` 的代码里访问才要写 `.value`。
2. `createErrors` 是 `reactive` 对象，模板读过 `createErrors.title`，赋值后 Vue 重新渲染依赖它的节点，`v-if` 的 `<p>` 就显示出来。

---

[对照源码](https://github.com/ThunderRocLabs/ThunderRoc/blob/2fd8ee89adbdefa1d511f4697fd7c9ab1899313e/thunderroc-ui/src/views/itsm/index.vue#L2083) · [上一篇](thunderroc-02.md) · [下一篇](thunderroc-04.md)
