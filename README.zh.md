# Liki MCP 产品仓库

`liki-mcp` 是仓库名，不是部署产品名。它可以承载多个 Liki 产品运行时。

当前唯一产品是 **`counsel-mcp`**。

| 层 | 名称 | 含义 |
| --- | --- | --- |
| 仓库 | `liki-mcp` | 源码仓库和所有权边界 |
| 当前产品 | `counsel-mcp` | 当前唯一部署的 MCP 产品 |
| 免费面 | `/free/mcp` | 公开 Counsel 工具 |
| 保护面 | `/pro/mcp` | Bearer key 保护的 Counsel 工具 |
| 领域 API | `/mingligo/api/*` | MingliGo 确定性领域事实 API |

不要新增名为 `liki-mcp` 的运行时服务、镜像、环境变量前缀或公共路由。

## 架构

```text
Web / Agent / MCP client
  → counsel-mcp /free/mcp
  → counsel-mcp /pro/mcp
      → mingligo-api /mingligo/api/*
```

`counsel-mcp` 负责本命/流盘/合盘事实、本命与流年断语、起名、六爻、奇门、黄历择日与风水事实能力。确定性领域事实由 `mingligo-api` 提供，不在提示词中生成。

## 本地运行

```bash
MINGLIGO_API_URL=http://127.0.0.1:18082/mingligo/api make run
```

健康检查：

```bash
curl http://127.0.0.1:8087/healthz
curl http://127.0.0.1:8087/readyz
```

MCP 入口：

```text
http://127.0.0.1:8087/free/mcp
http://127.0.0.1:8087/pro/mcp
```

`/pro/mcp` 是 fail-closed：未配置 `COUNSEL_MCP_PRO_API_KEY` 时返回 503；
Bearer key 不正确时返回 401。

## 构建

```bash
make check
make test
make image-counsel
```

## 许可证

本项目基于 [MIT License](./LICENSE) 发布。

> For Astrology, use [Liki](https://github.com/ml8s/liki)。
