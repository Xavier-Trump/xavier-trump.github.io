---
title: 读懂雷鹏 05｜一条报修请求怎样从路由走到服务层？
description: 盯着一条报修请求，从路由表一路走到 Service，把 Go 的函数、结构体、指针和错误看个明白。
date: 2026-12-30
updated: 2026-12-30
category: 笔记
series: thunderroc
tags: [ThunderRoc, Go]
---

POST `/itsm/tickets` 是提交报修工单的接口。浏览器里点一下「提交」，请求要经过一大串代码才落库。这篇只追一条主线：路由表在哪认路，Handler 怎样接住它，Service 又做了什么。读法很简单，每走一步只问两个问题：现在在哪一层，手上这个值是什么类型。

## 路由先认门 {#route}

[![请求先经过登录与权限检查。Handler 解码失败返回业务码 422，成功后交给 Service。](assets/images/thunderroc/thunderroc-05.svg)](assets/images/thunderroc/thunderroc-05.svg)

打开 `cmd/server/main.go`，找到 `newRouter` 函数。它返回两个值：`(*gin.Engine, *service.JobService)`，第一个就是 Gin 的引擎。前面 `auth := r.Group("")` 建了一个需要登录的路由组，`auth.Use(...)` 给它挂上鉴权中间件。再往下翻，可以看到：

```go
tickets := auth.Group("/itsm/tickets")
// 省略权限变量和其他路由
tickets.POST("", createTicket, mine, ticketHandler.Create)
```

第一行用 `:=` 声明并赋值新变量 `tickets`，冒号等号是 Go 的短变量声明，类型由右边的返回值推出来，它只能在函数里用。`auth.Group` 给这一组路由都加上 `/itsm/tickets` 的前缀，所以 `POST("")` 的完整地址就是 `/itsm/tickets`。`POST` 后面跟着三个参数，它们都是 `gin.HandlerFunc`，也就是 `func(*gin.Context)` 这个函数类型：`createTicket` 和 `mine` 由 `middleware.RequirePermission(...)` 生成，负责检查权限。最后一个 `ticketHandler.Create` 才是处理请求的函数。它后面没有括号，因为这里要的只是这个函数本身，加上括号就成了当场调用。

包里的名字首字母大写才能被别的包引用，小写的只在包内可见，例如 `writeTicketError`、`decodeTicketJSON` 就只在 handler 包里用。`func(*gin.Context)` 读作「收一个 `*gin.Context`、没有返回值」的函数类型。星号写在类型前面表示指针，`&` 写在值前面表示取地址，这两个符号是一对。`gin.Context` 装着这一次请求的路径、请求体等信息。

## Handler 接住请求 {#handler}

跳到 `internal/handler/ticket_handler.go`。`TicketHandler` 的定义长这样：

```go
type TicketHandler struct {
	ticketSvc ticketHandlerService
}

func NewTicketHandler(svc *service.TicketService) *TicketHandler {
	return &TicketHandler{ticketSvc: svc}
}
```

`struct` 是结构体，把几个字段装进一个类型里。大写开头的 `TicketHandler` 才能被别的包使用。`NewTicketHandler` 的返回值写成 `*TicketHandler`，星号说明返回的是指针：`&TicketHandler{...}` 里的 `&` 是取地址。字段 `ticketSvc` 的类型不是具体类型，而是接口 `ticketHandlerService`。接口只写方法签名，Handler 只关心「能不能调用 `Create`」。Go 的函数都用 `func` 开头，依次写名字、参数表、返回值表，最后用花括号包住函数体。参数写成「名字 类型」，类型前面的 `model.` 表示它来自 model 包。

真正的入口是方法 `func (h *TicketHandler) Create(c *gin.Context)`。括号里的 `(h *TicketHandler)` 叫接收者，可以把方法想成挂在结构体上的函数，`h` 是一个指针。函数体开头是：

```go
var body model.CreateTicketInput
if err := decodeTicketJSON(c, &body); err != nil {
	c.JSON(http.StatusOK, response.ErrorWithCode(422, "请求参数格式错误"))
	return
}
receipt, err := h.ticketSvc.Create(c, &body)
```

`var` 声明变量，不写初值就是该类型的零值。`&body` 拿到 `body` 的地址，`decodeTicketJSON` 才能把 JSON 写进调用方的变量。如果只写 `body`，JSON 解码器会因目标不是指针而报错。`if err := ...; err != nil` 把赋值和判断写在同一行，有错就提前返回。`c.JSON(...)` 负责把响应写回去。

## Service 和错误 {#service}

`internal/service/ticket_service.go` 的 `TicketService.Create` 签名是：

```go
func (s *TicketService) Create(c *gin.Context, input *model.CreateTicketInput) (*model.TicketReceipt, error) {
```

Go 的函数可以返回多个值，这里最后一个总是 `error`，这是约定。开头几行：

```go
raw, err := ticketLoginUser(c)
if err != nil {
	return nil, err
}
```

`ticketLoginUser(c)` 通过 `getLoginUser` 去 `c.Get("loginUser")` 里取登录态，再用 `val.(*model.LoginUser)` 这样的类型断言把 `any` 变回具体类型，`raw` 就是 `*model.LoginUser`。出错就 `return nil, err`，让调用者决定怎么办。没有 try/catch，错误本身就是一个值。`error` 其实是一个接口，只要求实现 `Error() string` 方法。`errors.New("...")` 就返回一个实现了它的值。文件顶部用 `errors.New("没有访问权限")` 造了一批哨兵错误，例如 `ErrTicketForbidden`。Handler 的 `writeTicketError` 里 `errors.Is(err, service.ErrTicketForbidden)` 为真，就回一个业务码 403。`errors.Is` 会顺着用 `%w` 包装过的错误链去找。注意 `input` 也是指针，Service 读的就是 Handler 解出来的同一份数据。

`TicketService` 通过 `TicketRepository` 接口访问数据，字段名 `repo`。它调用 `s.repo.Transaction(func(tx repository.TicketStore) error { ... })` 把整笔建单放进事务，这里先知道有这回事。

在 `Create` 里往下找 `hasAllTicketPermissions`。登录用户要有「提交报修」和「我申请的」两项权限。接着，服务会按具体服务的授权再查一次，之后才整理请求字段、查找是否已经处理过同一请求。

## 可执行实验 {#lab}

先在仓库根目录跑 `rg -n 'tickets.POST' cmd/server/main.go` 核对路由。再把下面的代码存成 `main.go`，在空目录里执行 `go run main.go`。

```go
package main

import (
	"errors"
	"fmt"
)

var ErrForbidden = errors.New("没有访问权限")

type Handler struct{ name string }

func (h *Handler) Rename(s string) { h.name = s }
func (h Handler) CopyRename(s string) { h.name = s }

func main() {
	h := &Handler{name: "旧"}
	h.Rename("新")
	fmt.Println(h.name)
	h.CopyRename("另一个")
	fmt.Println(h.name)

	err := fmt.Errorf("create: %w", ErrForbidden)
	fmt.Println(errors.Is(err, ErrForbidden), err)
}
```

**预测**：运行后第二行打印什么？`errors.Is` 返回什么？**预期**：

```
新
新
true create: 没有访问权限
```

**解答**：`Rename` 的接收者是指针，改的是原结构体。`CopyRename` 的接收者是值，拿到的是拷贝，所以 `h.name` 没变。`%w` 把 `ErrForbidden` 包进新错误，`errors.Is` 能识别出来。

把这条路线缩成一行：`cmd/server/main.go` 的 `tickets.POST` → `TicketHandler.Create` → `TicketService.Create`。三家靠同一个 `c *gin.Context` 串起来，`model.CreateTicketInput` 用指针从 Handler 传到 Service。看代码的时候从路由出发，认准点号：左边是包或变量，右边是函数或字段。

## 自测解答 {#quiz}

- 路由里的 `ticketHandler.Create` 为什么不加括号？**答**：加上就是当场调用，而路由要的是 `func(*gin.Context)` 这样的函数值。
- `decodeTicketJSON(c, &body)` 去掉 `&` 会怎样？**答**：解码器要求传入非空指针。传结构体值会解码失败，Handler 会返回业务码 422。
- `NewTicketHandler` 返回的 `*TicketHandler` 和 `TicketHandler` 有什么不同？**答**：前者是指针，大家改的是同一个结构体。后者是值，传给别人只会得到一份拷贝。
- 函数返回 `(*model.TicketReceipt, error)` 时，为什么要先判 `err != nil`？**答**：Go 的约定是把错误放最后一个返回值，先判错再读结果，出错时前面的返回值通常是 `nil`。

---

[对照源码](https://github.com/ThunderRocLabs/ThunderRoc/blob/2fd8ee89adbdefa1d511f4697fd7c9ab1899313e/internal/handler/ticket_handler.go#L70) · [上一篇](thunderroc-04.md) · [下一篇](thunderroc-06.md)
