---
title: 读懂雷鹏 06｜工单和它的时间线存在哪两张表里？
description: 翻开工单表和事件表，把 SELECT、WHERE、JOIN 练一遍，再看懂 GORM 和事务。
date: 2026-12-30
updated: 2026-12-30
category: 笔记
series: thunderroc
tags: [ThunderRoc, SQL]
---

上一篇沿着请求读了三层代码，这次低头看数据库。先用只读查询找工单，后面的建表实验用独立的 SQLite 内存库。`internal/model/ticket.go` 里有两个结构体：`Ticket` 的 `TableName()` 返回 `itsm_ticket`，`TicketEvent` 的 `TableName()` 返回 `itsm_ticket_event`。GORM 默认把结构体名变成复数蛇形表名，这里用 `TableName` 方法直接指定。第一次看数据表，不用背整张表，先找出主键和它跟谁相连。看不懂的英文词先放过，照着一行行读下去就行。

## 主表与事件表 {#tables}

[![工单主表中 id 为 1 的一行，关联事件表里 ticket_id 为 1 的四行，依版本记录创建、认领、解决和关闭。](assets/images/thunderroc/thunderroc-06.svg)](assets/images/thunderroc/thunderroc-06.svg)

`itsm_ticket` 一行就是一张工单。关键列有 `id`（自增主键）、`ticket_no`（唯一单号）、`title`、`description`、`status`（取值 `open`、`in_progress`、`resolved`、`closed`）、`version`、`applicant_id`、`assignee_id`、`create_time`、`update_time`。`itsm_ticket_event` 记时间线：`ticket_id` 指向工单的 `id`，`version`、`action`、`actor_id`、`from_status`、`to_status`、`note` 记下每一次动作。两张表靠 `ticket_id = id` 关联。

主键 `id` 不能重复。`version` 从 1 开始，每做一个动作就加一。`applicant_id` 是申请人，`assignee_id` 是经办人，没人接单时是 `NULL`。`create_time`、`update_time` 是创建和最后修改的时间。`id` 是给程序看的，`ticket_no` 是给人看的，`IT-000001` 这种单号由服务层拿自增 id 生成。`action` 的取值来自 model 的常量，例如 `create`、`claim`、`resolve`、`close`。`from_status` 和 `to_status` 记下这一步从哪个状态改到哪个状态。

为什么单独放一张事件表？一张工单会被反复处理，每次认领、解决、关闭都要留记录。只改工单表只能看到最新状态，事件表却能一行一行还原整个过程。一张工单对多条事件，这是一对多。

事件表有两个重要的唯一索引。`uk_itsm_ticket_event_version` 管 `(ticket_id, version)`，同一张工单的同一个版本只能有一条事件。`uk_itsm_ticket_event_request` 管 `(actor_id, action, request_key, target_id)`，同一个请求标识只生效一次。前者保证版本号不重，后者是重试时的幂等靠山。合适的索引还能帮助数据库缩小查找范围。这些索引写在 GORM 的 `uniqueIndex` 标签里，启动时的 `AutoMigrate` 会自动建出来。

## 三句 SQL {#sql}

`SELECT` 挑列，`WHERE` 过滤行，`ORDER BY` 排序。`SELECT` 后面写列名，`*` 表示所有列。`WHERE` 后面每个条件为真才留下来。多个条件可用 `AND`、`OR` 连接。`ORDER BY` 默认升序，加 `DESC` 就是降序。`LIMIT 2` 只看前两行，`OFFSET 1` 跳过第一行，列表页的翻页靠的就是它们。

```sql
SELECT id, ticket_no, title, status
FROM itsm_ticket
WHERE status = 'open'
ORDER BY id;
```

`JOIN` 把另一张表接上来。`internal/repository/ticket_repository.go` 的 `ticketBaseQuery` 用了三个 `LEFT JOIN`，给工单接上申请人、经办人两张 `sys_user` 和 `sys_dept` 部门表。简化成纯 SQL：

```sql
SELECT t.ticket_no, t.title, u.nick_name AS applicant_name
FROM itsm_ticket AS t
LEFT JOIN sys_user AS u ON u.user_id = t.applicant_id
WHERE t.status = 'in_progress';
```

`LEFT JOIN` 保留左表每一行，右表没匹配上就填 `NULL`。`t`、`u` 是表别名，`ON` 后面写两张表凭什么连起来。`AS` 给列起新名字。`internal/repository/ticket_repository.go` 的 `ListEventsUpToVersion` 也有一条只读查询，翻成 SQL 是 `SELECT * FROM itsm_ticket_event WHERE ticket_id = ? AND version <= ? ORDER BY version ASC, id ASC`，`?` 是占位符，执行时才代入数字。

## 纸上数据，先猜结果 {#paper}

把下面三行当作 `itsm_ticket` 的全部数据，`assignee_id` 空表示 NULL。`sys_user` 只记 `user_id / nick_name`：`2 王小虎`，`3 李雷`，`9 张工`。

| id | ticket_no | title | status | applicant_id | assignee_id | version |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | IT-000001 | 打印机卡纸 | closed | 2 | 9 | 4 |
| 2 | IT-000002 | 邮箱收不到信 | in_progress | 3 | 9 | 2 |
| 3 | IT-000003 | 显示器黑屏 | open | 2 | NULL | 1 |

**预测**：第一句 SQL 命中哪一行？第二句 SQL 返回哪几列、哪一行？**预期**：第一句只有 `3 | IT-000003 | 显示器黑屏 | open`。第二句如下：

| ticket_no | title | applicant_name |
| --- | --- | --- |
| IT-000002 | 邮箱收不到信 | 李雷 |

接着在 `itsm_ticket_event` 放七行，列 `(ticket_id, version, action, from_status, to_status)` 依次是 `(1,1,create,'',open)`、`(1,2,claim,open,in_progress)`、`(1,3,resolve,in_progress,resolved)`、`(1,4,close,resolved,closed)`、`(2,1,create,'',open)`、`(2,2,claim,open,in_progress)`、`(3,1,create,'',open)`。执行：

```sql
SELECT t.ticket_no, e.version, e.action, e.from_status, e.to_status
FROM itsm_ticket AS t
JOIN itsm_ticket_event AS e ON e.ticket_id = t.id
WHERE t.id = 1
ORDER BY e.version;
```

**预测**：返回几行？**预期**：4 行，`IT-000001` 从 `1 create` 到 `4 close`，最后的状态和主表 `version = 4` 对上了。

| ticket_no | version | action | from_status | to_status |
| --- | --- | --- | --- | --- |
| IT-000001 | 1 | create | | open |
| IT-000001 | 2 | claim | open | in_progress |
| IT-000001 | 3 | resolve | in_progress | resolved |
| IT-000001 | 4 | close | resolved | closed |

## 可执行实验 {#lab}

把下面的脚本保存成 UTF-8 编码的 `lab.sql`。在装有 SQLite 命令行的电脑上进入同一目录，运行 `sqlite3 :memory: ".read lab.sql"`。这个练习只在内存里建两张简化表，退出后数据就消失了。

```sql
CREATE TABLE itsm_ticket (
  id INTEGER PRIMARY KEY, ticket_no TEXT, title TEXT, status TEXT,
  applicant_id INTEGER, assignee_id INTEGER, version INTEGER);
INSERT INTO itsm_ticket VALUES
  (1,'IT-000001','打印机卡纸','closed',2,9,4),
  (2,'IT-000002','邮箱收不到信','in_progress',3,9,2),
  (3,'IT-000003','显示器黑屏','open',2,NULL,1);
CREATE TABLE sys_user (user_id INTEGER PRIMARY KEY, nick_name TEXT);
INSERT INTO sys_user VALUES (2,'王小虎'),(3,'李雷'),(9,'张工');
SELECT t.ticket_no, t.title, u.nick_name AS applicant_name
FROM itsm_ticket AS t
LEFT JOIN sys_user AS u ON u.user_id = t.applicant_id
WHERE t.status = 'in_progress';
```

**预测**：这段脚本最后一行会输出什么？**预期**：`IT-000002|邮箱收不到信|李雷`。把 `LEFT` 去掉或把 `'in_progress'` 换成 `'open'`，再猜猜结果怎么变。

## GORM 与事务 {#gorm}

雷鹏这里用 GORM 把 Go 里的方法调用翻译成 SQL。`r.db.Where("config_key = ?", key).First(&config)` 里的 `?` 会把参数安全代入，只取一条记录。`r.db.Create(ticket)` 是 INSERT，成功后自增主键写回 `ticket.ID`，所以服务层能接着用 `fmt.Sprintf("IT-%06d", ticket.ID)` 生成单号。`r.db.Model(&model.Ticket{}).Where("id = ?", ticketID).UpdateColumn("ticket_no", ticketNo)` 只改一列，`gorm.Expr("version + 1")` 则让数据库自己把版本加一。这些方法最后都看 `.Error` 判错，用 `RowsAffected` 看改了几行。表名取自 `TableName()`，列名取自 `gorm:"column:..."` 标签，二者的写法不一定相同，比如字段 `TicketNo` 对应列 `ticket_no`。

建单要同时写工单和事件。`internal/repository/ticket_repository.go` 的 `TicketRepo.Transaction`：

```go
func (r *TicketRepo) Transaction(fn func(TicketStore) error) error {
	return r.db.Transaction(func(tx *gorm.DB) error {
		return fn(NewTicketRepo(tx))
	})
}
```

`r.db.Transaction` 开启事务，把 `tx` 交给闭包。闭包返回 `nil` 才提交，返回任何 `error` 都整体回滚。`TicketService.Create` 里是 `s.repo.Transaction(func(tx repository.TicketStore) error { ... })`，依次 `tx.InsertTicket(ticket)`、`tx.UpdateTicketNo(ticket.ID, ticketNo)`、`tx.InsertEvent(event)`，其中一步失败，前面写入的内容也会撤回。内部一律用 `tx`，不要用 `r.db`。

## 自测解答 {#quiz}

- `WHERE status = 'open'` 和 `WHERE status = "open"` 一样吗？**答**：标准 SQL 用单引号写字符串，双引号可能被当成标识符，请用单引号。
- 为什么事件表要存 `version`？**答**：它和 `ticket_id` 组成唯一索引，一条工单每个版本只许一行事件，也对应主表 `version` 的每次加一。
- `tx.InsertEvent(event)` 返回错误会怎样？**答**：闭包把错误往上传，`gorm.DB.Transaction` 回滚，前面插入的工单也一起撤销。
- 不写 `ORDER BY` 时，能保证事件按版本顺序返回吗？**答**：不能，数据库不保证返回顺序，要排序就明写 `ORDER BY`。
- `LEFT JOIN` 和 `JOIN` 有什么区别？**答**：`LEFT JOIN` 保留左表没匹配的行并用 NULL 补右表，内层 `JOIN` 只留两边都匹配的行。

---

[对照源码](https://github.com/ThunderRocLabs/ThunderRoc/blob/2fd8ee89adbdefa1d511f4697fd7c9ab1899313e/internal/model/ticket.go#L47) · [上一篇](thunderroc-05.md) · [下一篇](thunderroc-07.md)
