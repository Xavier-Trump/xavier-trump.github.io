---
title: 读懂雷鹏 10｜5000 元和 5001 元，为什么审批人不同？
description: 用一笔采购申请串起流程定义、流程实例和待办任务，再看排他网关怎样按金额挑一条路。
date: 2026-12-30
updated: 2026-12-30
category: 笔记
series: thunderroc
tags: [ThunderRoc, BPMN]
---

两张采购申请，物品一样，金额一个是 5000 元，一个是 5001 元。一张进了经理的待办，另一张到了财务的桌上。代码里没有写「金额大于五千就找财务」，这个判断画在 BPMN 图的连线上。

BPMN 是一套画业务流程图的标准符号：圆框是开始和结束，方框是审批节点，菱形是网关，带名字的箭头是连线。雷鹏只解析审批要用的六种元素，分别是开始事件、结束事件、用户任务、排他网关、并行网关和顺序流，这里用到的是其中的排他网关。

这份申请的流程标识叫 `purchase_apply`，名称是「采购申请审批」。表单里有两个必填字段：`item` 采购物品，`amount` 采购金额（元）。

## 一张流程图，两笔申请，几条待办 {#objects}

`internal/model/wf_process_definition.go` 的 `ProcessDefinition` 是流程定义，也就是图纸：一行记录带着一份 BPMN XML、一个 Key 和一个 Version。`internal/service/wf_definition_service.go` 的 `WfDefinitionService.ImportFile` 把 `<process id="purchase_apply">` 的 id 当 Key。同一个 Key 的 XML 没变，导入会返回旧记录。XML 变了，Version 加一，生成的新 ID 形如 `purchase_apply:2:<八位>`。

`internal/model/wf_process_instance.go` 的 `ProcessInstance` 是按图发起的一次流程：`WfInstanceService.StartProcess` 校验定义处于启用状态，把表单变量连同 `INITIATOR` 存下来，并让 `ProcessDefinitionID` 指向当时选中的那个版本。`internal/model/wf_task.go` 的 `Task` 是流到某个节点的待办，`TaskDefinitionKey` 记着 BPMN 里的节点 ID（比如 `task_manager`），`Status` 的 1 表示待办、2 表示已办。同一版定义可以发起许多实例。审批进行时，一个实例可能同时有多条待办，结束后待办就清空了。`WfTaskService.CompleteTask` 办完一条任务后，在同一个事务里算出下一段并创建新任务或结束实例。

`ProcessDefinition.Status` 为 1 才能发起，2 是挂起。每个 `Task` 还带 `ProcessInstanceID`、`Name`、`Assignee`、`Candidates` 和 `FormKey`。`WfTaskService.CompleteTask` 先确认任务仍为待办、当前登录人确为办理人，再锁定实例、完成当前任务、写入审批记录并保存本次提交的流程变量，最后调用 `nextAssignments` 求出下一站。

`StartProcess` 还会写入一条开始的 `HistoricActivity`，再由 `advanceProcess` 给第一个审批人建待办。表单里金额字段的 id 必须叫 `amount`，与两条条件里的变量名对上。改变字段 id，就要同步改连线上的表达式。

## 排他网关只走一条线 {#gateway}

[![采购初审后，金额不超过 5000 元走经理审批，超过 5000 元走财务审批，随后汇合到采购下单。](assets/images/thunderroc/thunderroc-10.svg)](assets/images/thunderroc/thunderroc-10.svg)

金额判断是一个 `exclusiveGateway`，两条出线各带一个 `<conditionExpression>`：

```xml
<sequenceFlow id="flow_manager" sourceRef="gateway_amount" targetRef="task_manager">
  <conditionExpression>${amount &lt;= 5000}</conditionExpression>
</sequenceFlow>
<sequenceFlow id="flow_finance" sourceRef="gateway_amount" targetRef="task_finance">
  <conditionExpression>${amount &gt; 5000}</conditionExpression>
</sequenceFlow>
```

`internal/bpmn/parser.go` 的 `Parse` 把表达式挂到 `SequenceFlow.ConditionExpression`。`internal/bpmn/expr.go` 的 `EvalCondition` 去掉 `${}`，交给表达式引擎算出一个布尔值。真正选路的是 `internal/service/wf_progress.go` 的 `nextUserTasks`：它按出线顺序逐条求值，遇到第一条为真的条件就走过去并立刻 `break`。没有条件的出线留作兜底，只有一条条件都不成立时才用。全都没有出口就报「节点 X 没有可用出口」。

所以 5000 元满足 `amount <= 5000`，去经理审批。5001 元不满足第一条，才轮到 `amount > 5000`，去财务审批。把经理的条件改成严格小于 5000，再试着代入 5000。两边都不成立，又没有兜底线，这笔申请就找不到出口。只试 4999 和 5001，会恰好漏掉这个错误。

## 动手验证 {#experiment}

先按设计器说明创建数值字段 `amount`，画出「采购初审 → 金额网关 → 经理或财务审批 → 汇合 → 采购下单」。在设计器里填写条件时使用正常的小于号和大于号，XML 片段中的 `&lt;` 和 `&gt;` 是它们保存成文本时的写法。[流程设计器图文步骤](https://github.com/ThunderRocLabs/ThunderRoc/blob/2fd8ee89adbdefa1d511f4697fd7c9ab1899313e/docs/流程设计器使用说明.md)

用相同的申请账号各发起 5000 元和 5001 元一笔，记下两条实例编号。完成采购初审，再分别登录经理和财务账号，按编号查待办。预期经理拿到 5000 元那笔，财务拿到 5001 元那笔。

下面两组自动测试借用另外两张图来演示选路。第一张把大额采购送往技术并行审批，第二张按请假天数分流。

在仓库根目录运行：

```powershell
go test -count=1 ./internal/bpmn -run 'Test(Day10_NestedGateways|EvalCondition_Basic)'
go test -count=1 ./internal/service -run TestStartUserTasks_ExclusiveGateway
```

运行前先预测：嵌套网关测试里，`amount=3000` 应落到 `task_manager`，`amount=8000` 应同时接到 `task_tech_director` 和 `task_engineer` 两条并行分支。`TestStartUserTasks_ExclusiveGateway` 中，`days=1` 走 `normal`，`days=5` 走 `urgent`，无条件的 `fallback` 只在前面的条件不成立时启用。回到文章里的采购流程，5000 元会进 `task_manager`，5001 元会进 `task_finance`。

预期输出是 `ok`，后面带包路径和耗时。实际耗时随机器变化。若失败，先看首个 `FAIL`，不要把后续报错一起当成独立问题。

## 自测 {#quiz}

1. 同一份采购流程改了金额阈值后，已经发起的申请按哪版走？
2. 排他网关的两条条件同时为真，会走哪条？
3. 流程定义、流程实例和任务各记着什么？

参考答案：

1. 改阈值会生成该 Key 的新 Version，但旧实例的 `ProcessDefinitionID` 仍指向旧版本记录，所以还按旧图走。新实例才用新版本。
2. 按 XML 出线顺序检查，第一条条件为真的就被选中并停止，之后不再看其他分支。所以要避免条件重叠。
3. 定义是 BPMN 图纸和版本，实例是一次发起及所选定义版本、发起人和状态，任务是某节点的一条待办及办理人（`TaskDefinitionKey` 指回节点）。

---

[对照源码](https://github.com/ThunderRocLabs/ThunderRoc/blob/2fd8ee89adbdefa1d511f4697fd7c9ab1899313e/internal/service/wf_progress.go#L18) · [上一篇](thunderroc-09.md) · [下一篇](thunderroc-11.md)
