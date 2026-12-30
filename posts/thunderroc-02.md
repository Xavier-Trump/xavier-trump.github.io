---
title: 读懂雷鹏 02｜输入 8088，为什么 Go 收到的是 8080？
description: 启动一套本地雷鹏，沿着两个网址追踪浏览器、Nginx 和 Go 各做了哪一步。
date: 2026-12-30
updated: 2026-12-30
category: 笔记
series: thunderroc
tags: [ThunderRoc, Docker]
---

在浏览器里打开 `http://127.0.0.1:8088/`，雷鹏给你一个页面。在后面接上 `dev-api/health`，屏幕上只剩一小段文字。这两个地址只差一截路径，最后接活的却是两个程序。

## 先把地址拆开 {#url}

`http` 约定了浏览器和服务怎么对话。`127.0.0.1` 指向你手上这台电脑。电脑上很多程序可以同时等着收消息，端口号 `8088` 指明消息送到哪里。最后的 `/` 或 `/dev-api/health` 是交给对方的路径。

在项目根目录找到 `compose.full.yml`。Docker 把程序和运行它需要的东西装进一个个隔离的容器。Compose 用这份清单把四个服务组织起来。

- `web` 运行 Nginx，把页面、样式和脚本交给浏览器，也负责转发接口请求。
- `backend` 运行 Go 服务，判断谁能认领一张单，处理结果该写到哪里。
- `mariadb` 保存工单、用户和操作记录。配置中的 `mariadb_data` 是存放数据库文件的数据卷。
- `redis` 保存登录会话等数据，后端可以用它快速查询当前登录信息。

在文件里搜 `depends_on`。数据库和 Redis 先通过健康检查，后端才启动。后端通过检查后，Web 再跟上。第一次启动要是停在中间，顺着这个顺序就知道先查谁。

## 在自己的电脑上跑一遍 {#start}

以下操作面向全新的本地练习环境。已经有一套能用的环境，可以直接跳到下一节。安装好 Git 和带 Compose 的 Docker Desktop，启动 Docker Desktop，在 PowerShell 里逐行运行。已有源码时直接进入仓库根目录。

```powershell
git clone https://github.com/ThunderRocLabs/ThunderRoc.git
cd ThunderRoc
if (!(Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
```

给 `TROS_DB_ROOT_PASSWORD`、`TROS_DB_PASSWORD`、`TROS_REDIS_PASSWORD` 分别填不同的随机密码。`TROS_TOKEN_SECRET` 用至少 32 个随机英文字母和数字，`TROS_ADMIN_PASSWORD` 用 12 至 20 个随机英文字母和数字。保存到本机，首次登录要用最后一项。若默认端口已占用，可以把 `WEB_PORT` 改成空闲端口，下文的 8088 也跟着换。

```powershell
docker compose -p thunderroc-study -f compose.full.yml up -d --build
docker compose -p thunderroc-study -f compose.full.yml ps
```

`-p` 给练习环境起名，`-f` 选择配置文件，`--build` 先构建镜像，`-d` 让服务在后台运行。等四个服务都显示 `healthy` 再继续。以后要查这套环境，记得沿用同一个名字。

## 在浏览器里找两份回信 {#trace}

按 F12 打开「网络 / Network」，选 All，访问首页。点开类型为 document 的请求，看 Response。这里可以找到 HTML 和脚本引用。浏览器再下载并运行 JavaScript，Vue 才能画出可以输入账号的界面。用 `admin` 和刚设置的管理员密码登录后，工作台还会请求业务数据。

另开一页访问 `http://127.0.0.1:8088/dev-api/health`。先猜它还会下载一套页面吗？预期响应如下。

```json
{"code":200,"msg":"操作成功"}
```

把第二个请求画在纸上，就能解释开头的三个端口。

[![浏览器访问本机 8088，由 Web 容器的 80 端口接收。首页直接返回，健康检查转到后端 8080。](assets/images/thunderroc/thunderroc-02.svg)](assets/images/thunderroc/thunderroc-02.svg)

`thunderroc-ui/nginx.conf` 里的 `location /dev-api/` 选中这类请求。`proxy_pass` 地址末尾的斜杠让匹配到的前缀被 `/` 替换。文件里写的主机是 `127.0.0.1`，再看同目录的 `Dockerfile`，构建镜像时它会把主机换成 `backend`。Go 在 `cmd/server/main.go` 里注册的路径正是 `/health`。

## 一道排障题 {#diagnose}

首页能开，健康检查也成功，能据此断定小林一定可以报修吗？打开 `main.go` 搜 `func health`。它直接返回成功，整个函数没有尝试登录或写入一张单。要验证小林的权限，得让他实际提交一次。

如果连健康检查都失败，先看 `ps` 的状态，再看最近的日志。练习结束可以停止容器，下次用相同参数执行 `up` 恢复。

```powershell
docker compose -p thunderroc-study -f compose.full.yml logs --tail 50 web backend
docker compose -p thunderroc-study -f compose.full.yml stop
```

---

[对照源码](https://github.com/ThunderRocLabs/ThunderRoc/blob/2fd8ee89adbdefa1d511f4697fd7c9ab1899313e/compose.full.yml) · [上一篇](thunderroc-01.md) · [下一篇](thunderroc-03.md)
