---
title: 雷鹏 OS 架构复盘｜六个请求，为什么只能建一张工单？
description: 从一次 MariaDB 死锁出发，拆解雷鹏如何划分工单与审批、处理并发和重试，以及这套单体架构应该先测哪处瓶颈。
date: 2026-12-30
updated: 2026-12-30
category: 笔记
series: thunderroc
tags: [ThunderRoc]
---

如果面试官让我讲雷鹏，我会从一次失败的验收开始。

测试把同一个人的同一份报修请求，同时发了六遍。预期很简单，数据库里只有一张工单，六个请求拿回同一个单号。第一轮，MariaDB 报了 **1213，死锁**。

后来修复这件事，核心改动只有几行。原来，同一个人重试同一份请求，每次都会得到相同的临时单号。修复之后，**每次尝试插入，都给它一个不同的临时单号**。这听起来正好反了。既然要防重复，为什么反而要让两次写入长得不一样？[首次验收记录](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/docs/S01-STATUS.md#L16) · [修复提交 24115f7](https://github.com/ThunderRocLabs/ThunderRocOS/commit/24115f75e8b1bbf13161973a091641b11cdc45fa)

答案藏在雷鹏对三件事的区分里。一个请求可以被发送很多次，一张工单可以被修改很多次，一次业务动作却只能生效一次。请求、工单和动作各有身份。把它们混在一起，换什么框架都容易出错。

## 一台电脑坏了，系统里有三种不同的决定 {#boundaries}

雷鹏是一个给企业内部团队用的协作平台。想象一下，小林的电脑坏了。他先报修，又申请领一台备用机。主管同意了，设备管理员第二天才把电脑交给他。

在界面上，这些事都可以放进「我的待办」。但如果问「现在谁能操作，做完以后哪条记录应该变化」，它们就分开了。

| 业务问题 | 谁做决定 | 哪条记录说了算 |
| --- | --- | --- |
| 这张报修单归谁处理？ | 工程师认领或主管指派 | 工单上的状态、处理人和版本 |
| 备用机还要谁批准？ | 按已发布流程的节点与条件选路 | 流程实例和当前待办任务 |
| 电脑已经交到谁手里？ | 设备管理员确认实物交接 | 设备持有人和领用记录 |

这解释了项目里一个很容易被忽略的选择。雷鹏已有可视化流程设计器和用 Go 实现的 BPMN 执行逻辑，首期报修仍然单独建了工单状态机。BPMN 是一套描述业务流程的图形规范，擅长表达「采购金额超过 5000 元就转财务」这种会随组织变化的规则。报修里真正难的部分，是把「申请人不能抢自己的单」「退回交还原工程师」「主管收回才重新入队」落实到每次写入。[首期产品取舍](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/docs/PRD.md#L18) · [工单动作定义](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/ticket_action.go#L31) · [审批选路](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/wf_progress.go#L37)

把报修也画成 BPMN 当然可行。代价是还得决定，签收任务和占有工单是不是同一件事，撤回流程和主管收回如何对应，待办表与工单表若各有一个处理人，以谁为准。现在的选择更适合几个服务共用同一套认领和验收规则。代价也很具体，管理员可以发布新的行政报修表单，却不能在设计器里直接给工单状态机插入一个「备件出库」状态。

我会用一个需求检验这个边界。明天增加「超过一万元的维修先审批」，可以把预算批准交给审批模块，工单保留维修责任和验收记录。两者之间要明确审批取消后能否继续维修。这是新需求的设计推演。仓库里已经落地的跨模块例子是设备领用。

### 换成 Flowable 会更好吗？

这个问题可以用三份验收标准来回答。「技术部和财务部都要批」，可以画两条并行分支，再汇合。「三个人里谁有空谁批」，可以让三人共享一条待办，任一人办完就结束。「三个人至少两票同意」，则要计票，还得决定第二票通过后，第三个人手里的任务怎么办。三者在需求会上都可能被简称为「会签」，运行结果完全不同。

雷鹏的 `checkMultiInstance` 会明确拒绝串行会签和带完成条件的多实例任务。看到接口路径里有 `/flowable`，也不能据此承诺兼容整套 Flowable 引擎。现在内嵌的 Go 实现便于沿用同一套身份和数据库事务。如果客户频繁带来复杂多实例流程，我会拿真实 XML 做一次 Flowable 对照验证，逐条核对第二票之后剩余待办、取消历史和失败恢复，再比较继续自研的成本与额外运行 JVM 服务、协调跨系统写入的成本。[设计器支持范围](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/docs/流程设计器使用说明.md#L60) · [执行限制](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/wf_progress.go#L139)

## 为什么保留一个 Go 服务 {#topology}

[![Vue 经 Nginx 访问同一 Go 进程。Redis 保存会话，工单与工作流模块共享 MariaDB。](assets/images/thunderroc/thunderroc-architecture.svg)](assets/images/thunderroc/thunderroc-architecture.svg)

沿着 `cmd/server/main.go` 读，先找 `newRouter`。它把工单、资产、流程、知识和定时任务组装在同一个进程里。完整部署时，另外三个容器分别运行 Nginx、MariaDB 和 Redis。Nginx 提供 Vue 构建产物并转发接口，Redis 保存登录会话等数据，业务记录落在 MariaDB。四个容器里只有一个负责这些业务规则的 Go 后端。[部署清单](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/compose.full.yml) · [后端组装入口](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/cmd/server/main.go#L149)

**这里保留单体的直接收益，是一次数据库提交就能让几个模块的记录保持一致。** 看 `AssetService.Apply`。它锁住这台设备，检查设备状态和未结束的申请，在同一个事务连接 `tx` 上构造流程服务。随后启动审批、插入领用申请、把申请 ID 写回设备。最后一步失败，前面的流程实例和申请也随事务撤销。[资产申请](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/asset_service.go#L152) · [设备行锁](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/repository/asset_repository.go#L17)

注意事务结束的时刻。小林点完申请，数据库就可以提交了。人等了两天审批，数据库无需锁着设备两天。两天里占住设备的是已经持久化的 `CurrentRequestID`，下一位申请者进来时要核对关联流程状态。审批通过之后，`Handover` 还会在发放时检查流程已完成、申请人有效、设备尚无持有人，才写入 `OwnerID`。因此「已批准，尚未交付」可以正常存在。[发放与归还](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/asset_service.go#L232)

如果把资产和审批拆成各自有数据库的微服务，流程服务可能已经成功建了实例，资产服务却在保存申请时失败。常规 HTTP 调用无法把两边的提交捆在一起。一个可选设计是资产侧先写「等待发起」和一条待发送消息，由后台重试发起，流程侧按申请 ID 去重，再处理取消和对账。它换来了独立部署，也增加了一种用户看得见的中间状态。对这条要求紧密的写入链路，我会先保留本地事务。

这也解释了部署上的另一个选择。雷鹏给不同企业启动独立 Compose 项目，分开数据库、Redis、凭据和上传卷。公司内部的 IT 与行政报修才通过 `serviceKey` 分流。共享库加 `tenant_id` 能降低大量小客户的实例成本，却要求查询、唯一索引、缓存键和后台任务都遵守租户边界。独立实例把这部分复杂度转到了批量升级、备份和恢复。它也要求运维方继续管好共用宿主机的权限。[企业实例工具](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/deploy/tenant.mjs) · [交付说明](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/README.md#L91)

## 六次建单为什么需要六个临时号 {#deadlock}

回到开头。数据库在插入工单后才分配自增 `id`，最终单号要用它格式化成 `IT-000043`。偏偏 `ticket_no` 又有非空和唯一约束，所以插入时必须先填一个临时值。拿到 ID 后，事务再更新正式单号，最后写入创建事件。[创建事务](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/ticket_service.go#L190) · [表结构与索引](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/model/ticket.go#L58)

旧代码根据用户 ID 和请求键生成临时号。同一请求并发进入，多个事务还没走到事件表，就先去争同一个临时唯一值，随后又要把它改掉。修复提交让每次插入使用 `P-` 加独立 UUID。验收记录给出了死锁错误和修复结果，缺少当时的完整锁等待图，因此无法仅凭这份 diff 还原具体哪两把锁构成了环。

那两笔插入都成功了，怎么收场？看事件表的两条唯一约束。

| 约束中的列 | 需要守住的规则 |
| --- | --- |
| `ticket_id, version` | 同一张工单的同一版只能有一条事件 |
| `actor_id, action, request_key, target_id` | 同一操作者对同一目标的同一种动作，用同一请求键只能记一次 |

**建单时最巧妙的一个值是 `target_id = 0`。** 两个事务各自分到不同的工单 ID。若直接把新 ID 当作去重目标，两条记录的组合键就不同了。创建动作统一用 0 表示「尚无既有目标」，两个事务才会在同一个业务键上相遇。认领、退回等动作已有工单，目标就是那张单的 ID。[事件定义](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/model/ticket.go#L86) · [创建事件](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/ticket_service.go#L243)

[![两个并发请求各自插入临时工单。事件唯一键只允许一份创建记录提交，另一笔事务回滚后读取原回执。](assets/images/thunderroc/thunderroc-retry.svg)](assets/images/thunderroc/thunderroc-retry.svg)

图里假设两个请求都通过了前置查询。A 先提交，B 写事件撞上唯一约束，B 这笔事务里面刚插入的工单也随之回滚。服务在事务外重新查找 A 的事件，核对内容摘要、申请人、服务和设备，再返回保存的回执。同一请求键换了内容，会得到业务码 409。先查一次可以省掉常见重试的写入成本，两个请求同时查到空时，最后仍要靠数据库裁决。[冲突恢复](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/ticket_service.go#L261) · [回执核对](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/ticket_service.go#L754)

这里还有个产品细节。假如回信丢了，工程师已经认领，小林刷新页面重试创建，得到的仍可能是第 1 版的 `open`。那份回执回答「当时创建成功了吗」。要知道「现在谁在修」，页面需要再查详情。Vue 把结果未知的请求暂存在 `sessionStorage`，让同一标签页刷新后有机会带着原 `requestId` 重试。重新填一份、生成新 ID，系统就会把它当作新的意图。[前端待确认请求](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/thunderroc-ui/src/views/itsm/pendingWrites.ts#L30) · [提交与详情跳转](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/thunderroc-ui/src/views/itsm/index.vue#L1124)

另一种做法是先在 Redis 里用 `SET NX` 抢一个有过期时间的键。它能拦住一部分重复请求，但还要回答两个问题。抢到键以后数据库回滚了怎么办？数据库提交成功、把回执写回缓存前进程崩了怎么办？在雷鹏里，事件、回执和业务数据本来就在同一个库里，用同一事务提交能直接消掉这两个时间窗口。代价是要管理事件保留周期。将来若清理事件，也要一起定义老请求还能重试多久。

## 两个人抢一张单，为什么又要版本号 {#concurrency}

小周和小陈各点一次认领。操作者不同，请求键也不同，两次操作都完全合法。幂等键在这场竞争里帮不上忙。这里要限制的是**同一版工单只能被成功推进一次**。

把 `TransitionTicket` 里认领分支的 GORM 调用简化成 SQL，省略时间字段后是这样。两个工程师都从页面读到了第 1 版。

```sql
UPDATE itsm_ticket
SET assignee_id = ?, status = 'in_progress', version = version + 1
WHERE id = ? AND version = 1 AND status = 'open'
  AND assignee_id IS NULL AND applicant_id <> ?;
```

首尾的占位符都填当前工程师 ID。假定小周的事务先提交，数据库里已经是第 2 版，小陈的旧条件匹配零行。仓库层检查 `RowsAffected == 1`，服务层只为成功的更新写事件。事件插入出错，处理人和版本号也一起回滚。这里常说的乐观并发控制，指的是读页面时不提前占锁，提交时用旧值做条件。数据库执行更新时依然可能等待行锁。[条件更新](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/repository/ticket_repository.go#L185) · [动作事务](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/ticket_action.go#L201)

**面试追问：已经检查了 `open` 和无人认领，删掉 `version` 行不行？**

让小陈停在第 1 版的旧页面。小周认领，变成第 2 版。主管收回，变成第 3 版。此时状态又是 `open`，处理人又是空。小陈旧页面的操作会穿过只检查状态的条件。版本号保留了「中间发生过变化」这个事实。这就是这里的 ABA 问题。

另一个容易答错的地方是失败响应。小陈落败后，原单可能已经不属于他的可见队列。服务会重新检查可见性，越界返回业务码 404，仍可见但版本冲突才可能是 409。验收记录中，新装和升级环境各跑了六轮双人抢单，每轮一人成功，另一人收到 404。这个项目把这些业务错误放在 HTTP 200 的响应体里，所以查代理日志只数 HTTP 409，会漏掉实际竞争。[可见性判断](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/ticket_action.go#L283) · [错误映射](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/handler/ticket_handler.go#L339) · [历史验收](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/docs/S01-STATUS.md#L26)

### 审批为什么先锁住整个流程实例？

设想采购需要技术和财务分别走两条并行分支，两条待办都办完后才生成一条下单任务。如果两个人只更新自己那行任务，各自都可能看到对方还没完成，于是都停在汇合点。每条任务单独看都正确，整条流程却没人往下推。这个反例取决于事务的读写顺序，适合用来检验设计。

雷鹏在普通审批通过路径里，先对共同的流程实例行执行 `SELECT … FOR UPDATE`。拿到锁以后，事务内再次确认实例运行中、有权完成这条待办，记录历史和变量，再根据剩余活跃任务判断能否穿过并行汇合点。不同实例各锁自己的行。同一实例下不同人可以同时阅读、填写审批意见，最后推进的那一小段会串行。[实例锁](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/repository/wf_instance_repository.go#L31) · [办理事务](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/wf_task_service.go#L1156) · [汇合判断](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/wf_progress.go#L37)

| 同一个问题：谁能把业务往前推？ | 竞争发生在哪里 | 另一种选择的代价 |
| --- | --- | --- |
| 两人认领 | 一行工单，条件更新就能表达胜负 | 先锁再读也能做，需在持锁期间完成判断 |
| 两个并行分支结束 | 多条任务共同决定同一实例的下一步 | 也可给实例加版本，但冲突后需重读活跃任务、重算路径 |
| 同一人重发建单 | 创建前还没有共同的工单行 | 单靠工单版本无处比较，需要稳定的请求身份 |

## 哪些东西必须记住过去，哪些要看现在 {#time}

一张工单上同时有 `version`、`service_version` 和 `form_revision`。最短的区分方法是拿一次改版试验。上午小林打开表单，下午管理员把「位置」选项 2 从「整层」改成「会议室」，发布了新版本，又把响应时限从 30 分钟改成 10 分钟。

- **上午已经提交的单**保存了表单结构、字段值、服务版本和绝对截止时间。旧单上的 2 仍显示「整层」，也沿用原来的截止时间。每单保存结构快照会重复占用空间，好处是详情页能独立解释那次提交。
- **上午打开、下午才提交的新单**带着旧的 `form_revision`。建单事务会重新读取配置并比对修订标识。读到的生效版本已经变化时，接口要求刷新，避免悄悄把「整层」写成「会议室」。
- **下午有人认领旧单**，要提交的是工单自身的 `version`。它随工单动作递增，与模板发布次数无关。[快照落库](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/ticket_service.go#L190) · [版本校验](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/ticket_service.go#L688)

有一种信息不能跟着表单一起永久冻结，就是谁还能看这张单。看修复提交 `64a87af` 的回归用例。某人是行政服务的全局主管，又是 IT 的本部门主管。如果先把两份角色的数据范围合并成「全部」，再检查有没有管理按钮，他就能跨部门看 IT 工单。代码先按当前服务裁剪角色，再对同一权限合并范围。认领这种同时依赖待接单、认领、我处理的、提交结果的动作，最后取四项范围的交集。[角色隔离修复](https://github.com/ThunderRocLabs/ThunderRocOS/commit/64a87af) · [跨服务回归用例](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/desk_boundary_test.go#L9) · [范围交集用例](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/ticket_service_test.go#L620)

这里的「当前」也有时间差。普通请求验证 JWT 后，会从 Redis 取登录时保存的角色与权限。服务发布规则可以在请求时重新取，已登录用户的角色却可能仍是旧的。需要立即撤权时，要让旧会话失效。与只验证自包含 JWT 的方案相比，雷鹏多了一次 Redis 依赖，换来按会话强制下线的能力。仅靠改数据库里的角色记录，无法承诺旧会话马上失权。[认证中间件](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/middleware/auth.go#L33) · [会话生成](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/token_service.go#L50) · [服务授权](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/desk_access.go#L43)

## 为什么工单退回了，报表上还算按时解决 {#metrics}

假设解决期限是当天 17:00。工程师 16:50 第一次提交处理结果，申请人 16:55 退回，工程师 17:20 再次提交，17:30 验收关闭。主管问「这张单超时了吗？」

| 观察时刻 | 页面显示 | 运营指标怎么记 |
| --- | --- | --- |
| 16:55 | 回到处理中，当前解决时间清空 | 第一次解决仍是 16:50，算按时，退回一次 |
| 17:30 | 已关闭，最近解决时间 17:20 | 48 小时验收率暂不计入这张单 |
| 两天后 16:50 | 仍然已关闭 | 观察窗口结束，计入验收率分母且计入达标分子 |

`deskOpsFirstResolvedAt` 找版本最早的 `resolve` 事件。`accumulateDeskServiceMetrics` 用它计算首次解决是否达标，等观察窗口完整结束才把样本纳入验收率。因此管理者若要衡量「用户等到真正恢复花了多久」，还需要看退回次数和最终关闭耗时。仅看首次解决达标率，会把上例里返工的半小时藏起来。[统计实现](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/desk_ops_metrics.go#L145) · [首次解决时间](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/desk_ops_scan.go#L427)

这也是保留事件表的第三个理由，前两个是时间线和重试回执。与完整事件溯源相比，雷鹏直接更新主表，列表查询不需要重放历史事件。事件里也没有创建时全部表单和设备数据，单靠它无法重建整张工单。这样的选择让日常查询简单，但任何绕开动作事务直接改状态的维护脚本，都可能让页面和报表讲出不同的故事。

## 让模型提建议，谁有权派单 {#assistant}

项目里有条测试数据很能说明问题。模型返回了一段语法正确的 JSON，分类是网络故障，摘要也有内容，末尾多了一个 `"dispatchAssignee":7`。这条测试要求拒绝这份模型输出。[模型输出回归测试](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/desk_knowledge_assistant_test.go#L241)

为什么连一个多余的字段都值得测？因为这里同时存在两种看起来很像的「推荐」。工单助手从可用知识里检索，默认用本地规则做分类，启用外部模型后可以补充建议，超时或格式不合格就退回本地结果。派单候选列表则从有资格的工程师里按负载排序。主管确认后，服务在事务中重新检查主管权限、目标工程师资格和工单版本。候选列表打开的几分钟里，另一个人可能已经接了单。[建议生成](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/desk_knowledge_assistant.go#L95) · [派单提交](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/ticket_dispatch.go#L181)

如果目标是减少人工点击，可以设计自动派单。但那需要明确轮班、负载上限、失败回队和责任追踪。即便将来模型能把故障分类做得非常准，这些规则仍然要有人定义。面试时我会把两个验收问题分开问：建议到底准不准，要看真实样本和纠正反馈。建议错了会不会把工单交给无权处理的人，要看写入路径能否独立拒绝它。这里的测试只覆盖后一个问题的一部分。

## 如果规模扩大十倍，我会先测哪里 {#scale}

我会先看提醒扫描。`Scan` 读取活跃工单、关联事件和有效用户。每一张待接单都会在 `notifyQueue` 里遍历有效用户，按服务角色和数据范围判断收件人。假设有 2000 张待接单、5000 个有效用户，仅这一段一轮就要访问 **1000 万个候选组合**。这是根据循环结构算出的访问次数，用户和范围有缓存，不能把它当成 1000 万条 SQL，也不能据此推算线上耗时。[扫描入口](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/desk_ops_scan.go#L12) · [候选人循环](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/desk_ops_scan.go#L136)

加几台 Go 实例会怎样？当前调度器跟着进程启动。多个实例可能各自做一遍扫描，通知去重能挡住重复落库，挡不住前面的遍历。这里还存在一个语义取舍。工单在两次扫描之间创建又被认领，扫描器看到的是已认领状态，工程师可能从未收到「可认领」通知。对于一个待办队列，这样做有道理。对一份要求逐次送达的审计订阅，这个保证就不够。[调度注册](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/cmd/server/main.go#L233) · [提醒去重规则](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/desk_ops_scan.go#L380)

我会采集每轮扫描耗时的第 95 百分位、候选人数、实际新增通知数和超时提醒延迟。若一分钟一轮的任务经常跑满一分钟，先按服务和角色缩小候选集合，保留最终逐单鉴权，再解决多进程重复调度。若产品要求每次状态变动都送达外部系统，再考虑在写工单的事务里追加待投递记录，由消费者重试并去重。定时到期仍需要计时机制，即使一张单一整天没人碰，它也会超时。

## 面试追问：哪些结论有证据？ {#interview}

雷鹏的代码大量由 AI 生成。我能为一项技术决策负责到什么程度，可以用下面三道追问检查。

**「你说解决了死锁，能保证再也不会死锁吗？」** 我能指出原来的临时号竞争点，给出移除它的提交，以及修复后真实库三轮、每轮六路并发的验收记录。要分析另一次 1213，还需要当次死锁日志、事务顺序和索引信息。那三轮验证的是这个特定场景。[原始记录](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/docs/S01-STATUS.md#L16)

**「如果必须删一张表，你敢删事件表吗？」** 删掉它，主表仍能显示谁在处理。原请求回执、首次解决时间、退回次数却会一起丢。得先决定这些职责分别迁到哪里，以及历史单怎么迁移。只备份工单主表，恢复后也会碰到同样的问题。

**「这套设计你亲自验证过什么？」** 在 `cb9d8f5` 版本上，我复跑了 15 个顶层测试，覆盖认领条件、旧版本重试、事务回滚、角色隔离、服务改版、指标口径、派单资格和模型降级。下面挑三个最容易讲明白的例子，打开项目根目录就能运行。

```powershell
go test -count=1 ./internal/service -run '^Test(TicketActionEventFailureRollsBack|CompleteTask_Rollback|DefaultITExcludesDedicatedRolesUntilExplicitlyGranted)$' -v
```

第一个故意让事件写入失败，检查工单仍停在第 2 版。第二个模拟办理人变化或历史写入失败，检查流程事务回滚。第三个把行政全局角色和 IT 部门角色给同一个人，检查前者有没有扩大后者的可见范围。它们使用内存对象或模拟数据库。真实 MariaDB 的并发结果来自仓库已有的隔离环境验收，本次没有重跑。若要复现抢单时两个连接如何竞争，可以从 `TestTicketServiceClaimRaceA03` 和隔离库说明开始。[工单回滚测试](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/ticket_service_test.go#L1208) · [审批回滚测试](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/wf_progress_tx_test.go#L15) · [真实库抢单测试](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/internal/service/ticket_integration_test.go#L244) · [环境准备](https://github.com/ThunderRocLabs/ThunderRocOS/blob/cb9d8f56e3c244f773da757387d5d3eb41a34c98/README.md#L260)

我希望自己最后能答出这样一个问题：小林把同一份报修发了六次，小周和小陈又各抢了一次，数据库里应该剩下什么？假设两人都有资格，只有一人认领成功，后续没有其他动作，应该是一张第 2 版的工单、一个处理人、两条事件。把其中任意一个数字改掉，沿着上面的事务和索引，就能开始查原因。

[继续读：从申请人和工程师的视角走完一张单](thunderroc-01.md)
