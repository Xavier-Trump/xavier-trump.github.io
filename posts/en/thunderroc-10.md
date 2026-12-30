---
title: "Understanding ThunderRoc 10: How One Yuan Changes the Approver"
description: "Use one purchase request to connect a process definition, a process instance and a task, then see how an exclusive gateway picks a path by amount."
source_updated: 2026-12-30
reviewed: 2026-12-30
---

Two purchase requests, the same item, with amounts of 5,000 yuan and 5,001 yuan. One lands in the manager's to-do list and the other arrives on Finance's desk. The code never says “if the amount is greater than five thousand, go to Finance”. That decision is drawn on a line in the BPMN diagram.

BPMN is a standard set of symbols for drawing business process diagrams. Circles mark starts and ends, boxes are approval steps, diamonds are gateways, and named arrows are sequence flows. ThunderRoc parses only the six elements an approval needs: start events, end events, user tasks, exclusive gateways, parallel gateways and sequence flows. This example uses the exclusive gateway.

The process key for this request is `purchase_apply` and its name is “Purchase request approval”. The form has two required fields: `item` for the item being purchased, and `amount` for the purchase amount in yuan.

## One diagram, two requests, a few tasks {#objects}

`ProcessDefinition` in `internal/model/wf_process_definition.go` is the process definition, the drawing itself: one record carries a BPMN XML, a Key and a Version. `WfDefinitionService.ImportFile` in `internal/service/wf_definition_service.go` uses the id in `<process id="purchase_apply">` as the Key. If the XML for the same Key is unchanged, the import returns the old record. If the XML changes, the Version goes up by one, and the new ID looks like `purchase_apply:2:<eight characters>`.

`ProcessInstance` in `internal/model/wf_process_instance.go` is one run of the process started from the diagram: `WfInstanceService.StartProcess` checks that the definition is enabled, stores the form variables together with `INITIATOR`, and points `ProcessDefinitionID` at the version chosen at the time. `Task` in `internal/model/wf_task.go` is a to-do item that flows to a node. `TaskDefinitionKey` records the BPMN node ID (such as `task_manager`), and `Status` 1 means to do while 2 means done. One version of a definition can start many instances. While an approval is in progress, an instance may have several tasks at once, and after it ends the tasks are cleared. After completing a task, `WfTaskService.CompleteTask` works out the next stage in the same transaction and creates new tasks or ends the instance.

`ProcessDefinition.Status` must be 1 to start an instance; 2 is suspended. Each `Task` also carries `ProcessInstanceID`, `Name`, `Assignee`, `Candidates` and `FormKey`. `WfTaskService.CompleteTask` first checks that the task is still a to-do item and that the signed-in user really is the assignee, then locks the instance, completes the current task, writes the approval record and saves the process variables submitted this time, and finally calls `nextAssignments` to find the next stop.

`StartProcess` also writes a start `HistoricActivity`, then `advanceProcess` creates a to-do item for the first approver. The amount field in the form must have the id `amount` so it matches the variable name in both conditions. If you change the field id, change the expressions on the lines to match.

## An exclusive gateway takes only one path {#gateway}

[![After initial review, the manager handles amounts up to 5,000 yuan and Finance handles higher amounts.](assets/images/thunderroc/en/thunderroc-10.svg)](../assets/images/thunderroc/en/thunderroc-10.svg)

The amount check is an `exclusiveGateway` whose two outgoing lines each carry a `<conditionExpression>`:

```xml
<sequenceFlow id="flow_manager" sourceRef="gateway_amount" targetRef="task_manager">
  <conditionExpression>${amount &lt;= 5000}</conditionExpression>
</sequenceFlow>
<sequenceFlow id="flow_finance" sourceRef="gateway_amount" targetRef="task_finance">
  <conditionExpression>${amount &gt; 5000}</conditionExpression>
</sequenceFlow>
```

`Parse` in `internal/bpmn/parser.go` attaches the expression to `SequenceFlow.ConditionExpression`. `EvalCondition` in `internal/bpmn/expr.go` strips the `${}` and hands the rest to the expression engine, which evaluates a boolean. The actual routing is done by `nextUserTasks` in `internal/service/wf_progress.go`. It evaluates the outgoing lines one by one in order, takes the first condition that is true, and immediately `break`s. An outgoing line without a condition stays as a fallback and is used only when no condition is true. If no line is usable, it reports “Node X has no available exit”.

So 5,000 yuan satisfies `amount <= 5000` and goes to the manager's approval. 5,001 yuan does not satisfy the first condition, so `amount > 5000` gets its turn and it goes to Finance. Change the manager's condition to strictly less than 5,000 and try 5,000 again. Neither side is true, and there is no fallback line, so this request has no way out. Testing only 4,999 and 5,001 would happen to miss this error.

## Try it yourself {#experiment}

First follow the designer guide to create the numeric field `amount` and draw “Initial review → Amount gateway → Manager or Finance approval → Merge → Place order”. When you fill in conditions in the designer, use ordinary less-than and greater-than signs. The `&lt;` and `&gt;` in the XML snippet are how they are written when saved as text. [Illustrated steps for the process designer](https://github.com/ThunderRocLabs/ThunderRoc/blob/2fd8ee89adbdefa1d511f4697fd7c9ab1899313e/docs/流程设计器使用说明.md)

With the same applicant account, start one request for 5,000 yuan and one for 5,001 yuan, and note down the two instance IDs. Complete the initial review, then sign in with the manager and finance accounts and look up the tasks by ID. You should find the manager gets the 5,000 yuan request and Finance gets the 5,001 yuan one.

The two automated test groups below borrow two other diagrams to show routing. The first sends a large purchase to a parallel technical approval, and the second routes by number of leave days.

Run from the repository root:

```powershell
go test -count=1 ./internal/bpmn -run 'Test(Day10_NestedGateways|EvalCondition_Basic)'
go test -count=1 ./internal/service -run TestStartUserTasks_ExclusiveGateway
```

Before you run, make a prediction: in the nested gateway test, `amount=3000` should land on `task_manager`, and `amount=8000` should reach both parallel branches, `task_tech_director` and `task_engineer`, at the same time. In `TestStartUserTasks_ExclusiveGateway`, `days=1` takes `normal`, `days=5` takes `urgent`, and the unconditional `fallback` is used only when the earlier conditions fail. Back in the purchase process from this article, 5,000 yuan goes to `task_manager` and 5,001 yuan goes to `task_finance`.

The expected output is `ok`, followed by the package path and elapsed time. Actual time varies by machine. If a test fails, look at the first `FAIL` and do not treat later errors as separate problems.

## Quiz {#quiz}

1. After the amount threshold is changed in the same purchase process, which version do requests already started follow?
2. If both conditions on an exclusive gateway are true at the same time, which path is taken?
3. What do a process definition, a process instance and a task each record?

Reference answers:

1. Changing the threshold creates a new Version for that Key, but the old instance's `ProcessDefinitionID` still points to the record for the old version, so it follows the old diagram. Only new instances use the new version.
2. The outgoing lines are checked in XML order. The first condition that is true is chosen and evaluation stops, looking at no other branch after that. So avoid overlapping conditions.
3. A definition records the BPMN drawing and its version. An instance records one start, the chosen definition version, the initiator and the state. A task records one to-do item at a node and its assignee (`TaskDefinitionKey` points back to the node).

---

[Source code](https://github.com/ThunderRocLabs/ThunderRoc/blob/2fd8ee89adbdefa1d511f4697fd7c9ab1899313e/internal/service/wf_progress.go#L18) · [Previous](thunderroc-09.md) · [Next](thunderroc-11.md)
