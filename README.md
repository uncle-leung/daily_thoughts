# 每日内容

每天按上海时间更新公开页面上的全部栏目。定时任务不再自动发信。发信代码、密钥用法和手动发信流程都还在，需要时可以再打开。

收件邮箱只放在 GitHub Actions 的 Secret `DIGEST_TO` 和 `DIGEST_ALSO` 里，不写进仓库，运行日志里也不打印。

| 栏目 | 上海时间 | 内容 |
| --- | --- | --- |
| GitHub 热门项目 | 08:00、17:00 | [github.com/trending](https://github.com/trending) 的今日、本周、本月榜，另加一份中文社区今日榜 |
| 国内外大事 | 08:00、17:00 | 国内 10 条、国外 10 条。每条先是中文，下面是学习用英文和生词 |
| 每日想法 | 08:00、17:00 | 10 条，中英对照，先读中文再读英文，用来学英语 |
| 中国古代文学 | 08:00、17:00 | 当天十篇。文采、气势、意境、读出来顺口。每篇写明表达、意境、好在哪里；点开有配图、原文、白话和逐句 |
| 人工智能 | 08:00、17:00 | 当天最多十条：产业和模型变化、工具怎么用、以及关于 AI 的判断。每条都链到原文 |

主题和正文里印的时间是这一档的上海时间，不是运行器迟到后的钟点。GitHub 热门、大事和想法，上午和下午不是同一组内容。中国古代文学同一天的两档是同一组十篇，按上海日历换日，四天一轮。

## 定时任务

`.github/workflows/mail-schedule.yml` 按上海时间 08:00 和 17:00 更新全部栏目，只发布到页面，不发信。GitHub 经常晚启动、漏拍，整点任务尤其容易被推迟，所以正点改在每小时的第 3 分钟，并在这一档还开着的时候加密补跑：上午从 08:00 开到 17:00，下午从 17:00 开到当天午夜。午夜到次日 08:00 不更新。页面上印的时间是这一档的上海时间，不是运行器迟到后的钟点。同一天同一档更新成功之后不再重跑。已更新的档期记在 `site-state/`。GitHub 如果连续几个小时都不启动计划任务，仓库这边无法凭空把页面改掉，只能等下一次真正跑起来的补班，或在 Actions 里手动运行站点任务。

只有默认分支 `main` 上的 workflow 会按计划运行。Actions 里手动运行站点任务时会强制再更新一次。各封信原来的手动 workflow 仍会发信。

GitHub 仍可能把计划任务推迟。上午拖过 17:00、下午拖过午夜，那一班就不再补。

## 发信

自动发信已停。下面这些仍保留，供以后重新打开或手动发送。

优先走 QQ 邮箱 SMTP（`smtp.qq.com:465`）。邮件是 HTML 加纯文本。没有授权码、并且设置了 `DIGEST_FALLBACK=formsubmit` 时，纯文本交给 [FormSubmit](https://formsubmit.co) 转发。FormSubmit 第一次会先发一封 **Activate Form** 激活信，激活之后下一次任务才送正文。激活信可能在垃圾箱。

在 **Settings → Secrets and variables → Actions** 添加：

- `DIGEST_TO`：发信邮箱。不填则拒绝发信。没填 `QQ_SMTP_USER` 时，用它登录 SMTP。可以写多个，用逗号或空格分开，第一个必须是授权码对应的那个邮箱。
- `DIGEST_ALSO`：可选。额外收件人，只收信，不拿来登录。多个邮箱用逗号或空格分开，中文逗号也可以，例如 `a@qq.com, b@qq.com`。
- `QQ_SMTP_AUTH_CODE`：QQ 邮箱授权码，不是登录密码。在 QQ 邮箱 → 设置 → 账号 → POP3/IMAP/SMTP 里生成。
- `QQ_SMTP_USER`：可选。不填就用 `DIGEST_TO` 里的第一个邮箱。
- `CURSOR_API_KEY`：可选。见下面「时事从哪里来」。

这些值只放在 Secrets 里。`.env` 已被忽略，不要把邮箱、授权码或 API Key 提交进仓库。

本地先看正文、不发信：

```bash
python3 scripts/github_trending_digest.py --html-out digests/latest.html --text-out digests/latest.txt
python3 scripts/major_events.py --text-out digests/events.txt
python3 scripts/daily_ideas.py --text-out digests/ideas.txt
python3 scripts/classics_digest.py --text-out digests/classics.txt
python3 scripts/ai_digest.py
python3 scripts/site_refresh.py
```

本地发信时从环境变量读收件人：

```bash
DIGEST_TO=发信邮箱 DIGEST_ALSO=另一个邮箱 QQ_SMTP_AUTH_CODE=你的授权码 python3 scripts/github_trending_digest.py --send
```

## 测试

```bash
python3 -m unittest discover -s tests -v
```

只用 Python 标准库。向 `main` 推送，以及打开拉取请求时，`.github/workflows/tests.yml` 会跑同一条命令。

## 公开页面

生成的正文留在 `archive/`，页面由 `docs/` 生成。定时任务提交这些文件后，触发 `.github/workflows/publish-page.yml`，部署到：

https://uncle-leung.github.io/daily_thoughts/

页面只展示上海日历的今天和昨天，每个频道只留这两天里最近更新的一档。更早的正文仍在 `archive/`，页面上不再列出。`docs/letters/` 也只保留这两天的页面，不再把更早的内容放进 GitHub Pages。中国古代文学这一栏直接列出当天十篇，点进 `docs/classics/` 里的单篇。人工智能这一栏直接列出当天最多十条，数据在 `data/ai-daily.json`。2026-10-28 上午 10:17 那三封是页面做好之前发的，只有发送记录，没有正文。

GitHub Free 只给公开仓库提供 Pages。仓库改为公开后，在 **Settings → Pages** 选择 **GitHub Actions**。这一步还没选时，部署会失败，页面内容仍会写进仓库。

## 时事从哪里来

国内外大事和每日想法在更新前，交给一个没有代码仓库的 Cursor 云端代理。代理必须先 `web_search`，再 `web_fetch` 打开原文，不能靠模型记忆写时事。默认模型是 Grok 4.7（`reasoning_effort=high`，`fast=true`）。

`CURSOR_API_KEY` 在 Cursor Dashboard → API Keys 里创建，然后放进 Actions Secret。没有这把钥匙，或代理没有真正打开网页时，大事和想法退回原来的 RSS，页面仍会更新。

GitHub 热门项目直接抓取 trending 页面，不走模型。每条排名用仓库简介和 README 整理成两三句中文说明。

人工智能一栏不走模型，也不需要新的密钥。定时任务从公开 RSS / Atom 取当天条目：Google 新闻中文检索、量子位、IT之家、雷锋网、Solidot、OpenAI、Hugging Face、Google AI、MIT Technology Review、The Verge。每天十条按来源语言各取一半：五条中文来源、五条英文来源。语言按原文判断，不按翻译后的标题判断。某一边不够五条时，用另一边的真实条目补上，不编造。英文标题和摘要用已有的公开翻译接口转成中文，并修正明显不通的译法。同一件事的中英文报道只留一条。每条都带一句摘要。取不到十条时，有几条列几条，不补编造的内容。

页面更新只走这一套 GitHub Actions。不要再并行开一套会改同一页的 Cursor Automation。
