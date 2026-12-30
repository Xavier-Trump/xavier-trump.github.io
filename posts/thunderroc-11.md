---
title: 读懂雷鹏 11｜故意让一次维修失败
description: 让事件写入失败，看看工单状态、版本和时间线能不能一起退回原位。
date: 2026-12-30
updated: 2026-12-30
category: 笔记
series: thunderroc
tags: [ThunderRoc, 自动化测试]
---

小周点了「提交处理结果」，屏幕上出现一条错误。接下来有两个问题。小林会不会突然收到一张待验收的单？小周再点一次，会不会留下两次维修记录？

要回答它们，得知道错误发生在哪一步。上次我们讨论过请求已经成功、回信却丢在路上的情况。这次把故障往前挪一点，让程序刚改完工单，准备写时间线时出错。

## 找到替我们按按钮的人 {#arrange}

打开 `internal/service/ticket_service_test.go`，搜 `TestTicketActionEventFailureRollsBack`。Go 把以 `_test.go` 结尾的文件留给测试使用。这里用 `newMemoryTicketStore()` 在内存里建了一个临时仓库，给真正的 `TicketService` 使用。测试结束，这份临时数据也就完成了任务。

读开头十几行，可以在纸上抄下四个数。申请人编号 11，工程师编号 21。工单经历了创建、认领两个动作，此时版本为 2，有两条事件。

接着是这次实验的开关。

```go
store.eventInsertError = errors.New("injected event failure")
```

等号右边造了一个错误，左边把它放进临时仓库。等服务尝试插入事件时，仓库就把这份错误交还给服务。平常要碰运气才能撞见的故障，现在每跑一次都能遇到。

## 先给失败写一张验收单 {#assert}

假设你只能检查一项，你会查「页面报错」还是「重新打开单子时的状态」？试想程序已经把工单改成待验收，写事件时出了错，也老老实实显示了报错。只检查提示语，测试照样会通过。

原测试先要求 `Resolve` 返回错误，又从仓库把单子取出来，逐项检查。程序员把这种对结果的要求叫作断言。

1. 状态仍是 `in_progress`。小林还轮不到验收。
2. 版本仍为 2。小周手里的版本还能用。
3. 处理人仍是 21。单子还在小周手里。
4. 时间线仍有两条事件。失败的操作没有留下成功记录。

[![从版本 2 提交处理结果，写入失败则回滚到版本 2，修复后重试成功才成为版本 3。](assets/images/thunderroc/thunderroc-11.svg)](assets/images/thunderroc/thunderroc-11.svg)

把上面任意一项改坏，都会触发 `t.Fatalf`，测试会停下来，把现场信息打印出来。接下来 `store.eventInsertError = nil` 清掉故障，小周用相同的 `rollback-resolve` 请求标识和版本 2 再试。回执的版本应该是多少？

## 跑一次看结果 {#run}

安装符合仓库 `go.mod` 要求的 Go，在项目根目录打开终端。首次运行会下载依赖。

```powershell
go test -count=1 ./internal/service -run '^TestTicketActionEventFailureRollsBack$' -v
```

`-count=1` 让这次运行重新执行测试。`-run` 后面的表达式用 `^` 和 `$` 限定完整名字。`-v` 打印每个实际运行的用例。输出里要找到下面这两行的开头，耗时可以不同。

```text
=== RUN   TestTicketActionEventFailureRollsBack
--- PASS: TestTicketActionEventFailureRollsBack
```

碰到 `no tests to run` 要回去核对名字。真正执行并通过，就意味着最后的重试拿到了版本 3。失败那次没有消耗一个版本。想在屏幕上亲眼看到数字，可以在编辑器里给最后一个 `receipt.Version != 3` 所在的判断打断点，用 Go 扩展的 Debug Test 运行，展开 `receipt`。

## 换一个故障再猜一次 {#compare}

```powershell
go test -count=1 ./internal/service -run '^TestTicketCreateBasicEventAndIdempotentRetry$' -v
```

这次在同一个文件搜 `replayed, err := service.Create`。第一回创建已经成功，第二回带着原请求再来。程序要交回第一次那张回执。两次调用之后，只能找到一张工单和一条创建事件。

两次实验都出现了重试。第一次重试时还欠一次写入，第二次只欠一份回信。合上代码，试着把这个区别讲给小周听。

最后留一个边界问题。内存里的测试通过，能证明两条真实数据库连接同时抢单也安全吗？这里的临时仓库模拟了事务。要观察数据库如何处理竞争，还得回到第 8 篇的独立连接实验，在迁移好的隔离库上运行。

---

[对照源码](https://github.com/ThunderRocLabs/ThunderRoc/blob/2fd8ee89adbdefa1d511f4697fd7c9ab1899313e/internal/service/ticket_service_test.go#L1208) · [上一篇](thunderroc-10.md) · [下一篇](thunderroc-12.md)
