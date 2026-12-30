---
title: "Understanding ThunderRoc 02: From Port 8088 to Port 8080"
description: "Run ThunderRoc locally and follow two URLs to trace what the browser, Nginx, and Go each do."
source_updated: 2026-12-30
reviewed: 2026-12-30
---

Open `http://127.0.0.1:8088/` in your browser, and ThunderRoc gives you a page. Add `dev-api/health` to the end, and only a short piece of text is left on the screen. The two addresses differ only by a path, yet two different programs do the work.

## Take the Address Apart {#url}

`http` sets the rules for how the browser and the server talk. `127.0.0.1` points to the computer in front of you. Many programs on the computer can wait for messages at the same time, and the port number `8088` says where a message is delivered. The final `/` or `/dev-api/health` is the path passed to the other side.

Find `compose.full.yml` in the project root. Docker puts programs and everything they need into separate isolated containers. Compose uses this file to bring the four services together.

- `web` runs Nginx. It serves pages, styles, and scripts to the browser and forwards API requests.
- `backend` runs the Go service. It decides who can claim a ticket and where the resolution should be written.
- `mariadb` stores tickets, users, and operation records. In the configuration, `mariadb_data` is the volume that holds the database files.
- `redis` stores login sessions and other data, and the backend can use it to quickly look up the current sign-in information.

Search the file for `depends_on`. The database and Redis pass their health checks first, and only then does the backend start. After the backend passes its check, Web follows. If the first start stops partway, this order tells you which service to check first.

## Run It on Your Own Computer {#start}

The steps below are for a brand-new local practice environment. If you already have a working environment, skip straight to the next section. Install Git and Docker Desktop with Compose, start Docker Desktop, and run the following in PowerShell line by line. If you already have the source code, go straight to the repository root.

```powershell
git clone https://github.com/ThunderRocLabs/ThunderRoc.git
cd ThunderRoc
if (!(Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
```

Fill in a different random password for `TROS_DB_ROOT_PASSWORD`, `TROS_DB_PASSWORD`, and `TROS_REDIS_PASSWORD`. Use at least 32 random letters and digits for `TROS_TOKEN_SECRET`, and 12 to 20 random letters and digits for `TROS_ADMIN_PASSWORD`. Save the file on your computer. You will need the last value for your first sign-in. If the default port is in use, set `WEB_PORT` to a free port, and use that number instead of 8088 below.

```powershell
docker compose -p thunderroc-study -f compose.full.yml up -d --build
docker compose -p thunderroc-study -f compose.full.yml ps
```

`-p` names the practice environment, `-f` chooses the configuration file, `--build` builds the images first, and `-d` runs the services in the background. Wait until all four services show `healthy` before you continue. When you check this environment later, remember to use the same name.

## Find Two Replies in the Browser {#trace}

Press F12 to open the Network panel, choose All, and visit the home page. Open the request whose type is document and look at Response. This is where you find the HTML and the script references. The browser then downloads and runs JavaScript, and that is what lets Vue draw a screen where you can enter your account details. After you sign in with `admin` and the admin password you just set, the dashboard also requests business data.

Open `http://127.0.0.1:8088/dev-api/health` in another tab. First guess whether it will download another whole page. The expected response is below.

```json
{"code":200,"msg":"操作成功"}
```

The message means “Success.” Trace the second request through the diagram to see where each of the three ports comes in.

[![The browser visits port 8088 on your computer, received by port 80 of the web container. The home page is returned directly, and the health check is forwarded to the backend on 8080.](assets/images/thunderroc/en/thunderroc-02.svg)](../assets/images/thunderroc/en/thunderroc-02.svg)

The `location /dev-api/` block in `thunderroc-ui/nginx.conf` matches this kind of request. The trailing slash at the end of the `proxy_pass` address makes the matched prefix get replaced by `/`. The host written in the file is `127.0.0.1`. Then look at the `Dockerfile` in the same directory. When the image is built, the host is replaced with `backend`. The path Go registers in `cmd/server/main.go` is exactly `/health`.

## A Troubleshooting Question {#diagnose}

The home page opens and the health check succeeds. Does that prove that Lin can definitely submit a repair ticket? Open `main.go` and search for `func health`. It returns success directly, and the whole function never tries to sign in or write a ticket. To verify Lin’s permissions, have Lin actually submit one.

If even the health check fails, first look at the status from `ps`, then at the latest logs. When you finish practicing, you can stop the containers. Next time, run `up` with the same arguments to bring them back.

```powershell
docker compose -p thunderroc-study -f compose.full.yml logs --tail 50 web backend
docker compose -p thunderroc-study -f compose.full.yml stop
```

---

[Source code](https://github.com/ThunderRocLabs/ThunderRoc/blob/2fd8ee89adbdefa1d511f4697fd7c9ab1899313e/compose.full.yml) · [Previous](thunderroc-01.md) · [Next](thunderroc-03.md)
