<h1 align="center">
  <img src="assets/logo.svg" alt="Liki MCP 标志" width="96" align="absmiddle">
  Liki MCP
</h1>

<p align="center">
  <strong>Liki 命理的生产级 MCP 运行时。</strong><br>
  确定性排盘 · 有依据断语 · 中文起名 · 六爻 · 奇门
</p>

<p align="center">
  <a href="https://github.com/ml8s/liki-mcp/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/ml8s/liki-mcp/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  <a href="https://modelcontextprotocol.io"><img alt="MCP" src="https://img.shields.io/badge/MCP-compatible-0891B2?style=flat-square"></a>
  <a href="./LICENSE"><img alt="License" src="https://img.shields.io/github/license/ml8s/liki-mcp?style=flat-square"></a>
  <a href="https://liki.hk"><img alt="Website" src="https://img.shields.io/badge/site-liki.hk-22A374?style=flat-square"></a>
  <a href="./README.md"><img alt="English" src="https://img.shields.io/badge/docs-English-2563EB?style=flat-square"></a>
</p>

> **要安装或直接使用助手能力？** 请使用
> [Liki Skill](https://github.com/ml8s/liki)。本仓库是它背后的产品服务。想直接
> 在网页中排盘，请访问 [liki.hk](https://liki.hk)。

## 项目定位

Liki MCP 是一个可部署的产品进程。它把确定性的中国命理计算、断语、起名和占问
能力聚合到统一的 MCP 合同中，而不是用提示词直接“心算排盘”。排盘事实由
[MingliGo](https://github.com/ml8s/mingligo) 提供；Liki MCP 负责产品路由、工具
暴露、断语服务和 `hk.liki` 发布边界。

和 [Liki](https://github.com/ml8s/liki) 一样，本仓库是品牌对外的产品窗口。
它有意保持 Liki 专属：负责 Liki 产品网关、断语语义、专家组装、付费墙和
`hk.liki` MCP 身份，不是通用库，也不是通用 Agent 运行时。

```mermaid
flowchart LR
    client["MCP 客户端 / 产品网关"]

    subgraph liki["Liki MCP 进程"]
        product["/mcp 产品聚合面"]
        counsel["/counsel/mcp 断语面"]
    end

    engine["MingliGo 事实服务"]

    client -->|Streamable HTTP| product
    client -->|Streamable HTTP| counsel
    product -->|排盘事实| engine
    counsel -->|排盘事实| engine

    classDef client fill:#fff7ed,stroke:#ea580c,stroke-width:2px,color:#7c2d12
    classDef product fill:#eef2ff,stroke:#4f46e5,stroke-width:2px,color:#312e81
    classDef core fill:#ecfeff,stroke:#0891b2,stroke-width:2px,color:#164e63

    class client client
    class product,counsel product
    class engine core
    linkStyle default stroke:#94a3b8,stroke-width:2px
```

这里保持产品层与计算核心分离：[MingliGo](https://github.com/ml8s/mingligo)
拥有可复现的领域事实；本仓库拥有产品路由、工具白名单、断语与发布元数据。
[AgentGo](https://github.com/ml8s/agentgo) 只用于按通用运行时合同校验生成的
专家部署。

## MCP 面

| 路由 | MCP 身份 | 用途 |
| --- | --- | --- |
| `/mcp` | `hk.liki/liki` | 产品聚合面，包含工具白名单和可选付费墙 |
| `/counsel/mcp` | `hk.liki/counsel` | 断语、起名、六爻和奇门问事能力 |
| `/engine/mcp` | `hk.liki/engine` | 公共排盘事实路由，由边缘代理到 MingliGo |

`/engine/mcp` 由可独立部署的 MingliGo MCP 服务提供。本进程只挂载 `/mcp` 和
`/counsel/mcp`；部署路由把三个公共身份放到同一个站点下。

产品聚合面覆盖八字、紫微、六爻、八宅、玄空、黄历和城市信息等排盘工具，也
提供用神、本命问事、流年、起名、六爻和奇门问事工具。原始 `qimen_chart`
不会从产品面直出；客户端应使用更安全的 `qimen_ask` 能力。

## 为什么是 Liki MCP

| 关注点 | Liki MCP 的做法 |
| --- | --- |
| 确定性排盘 | 由 MingliGo 根据显式时间、地点和流派输入计算事实 |
| 有依据断语 | 断语结果绑定结构化因子和规则 |
| 产品边界 | 冻结工具暴露，禁止原始盘面泄漏，聚合面使用白名单 |
| 商业化 | 可选 AI A2M 付费墙，支付授权默认失败关闭 |
| 运维 | 健康与就绪探针、指标、无状态进程和摘要固定的部署输入 |
| 专家组装 | 由 AgentGo 校验生成的专家部署 |

## 本地启动

```bash
make run
```

服务默认监听 `http://127.0.0.1:8087`。MCP 客户端可以使用：

```text
http://127.0.0.1:8087/mcp
http://127.0.0.1:8087/counsel/mcp
```

调用排盘工具时需要可访问的 MingliGo MCP 上游。默认地址是
`http://127.0.0.1:8081/mcp`，可通过 `MINGLIGO_MCP_URL` 覆盖。检查服务状态：

```bash
curl http://127.0.0.1:8087/healthz
curl http://127.0.0.1:8087/readyz
```

## 部署

仓库内置的 Compose 配置会运行 MingliGo MCP、Liki MCP 和边缘路由。生产环境
必须使用摘要固定的镜像，不要替换成可变标签。

```bash
cp deploy/.env.example deploy/.env
# 将两个 @sha256:000... 值替换成不可变镜像摘要。
docker compose --env-file deploy/.env -f deploy/compose.yaml up -d

curl http://127.0.0.1:8080/engine/mcp
curl http://127.0.0.1:8080/counsel/mcp
curl http://127.0.0.1:8080/mcp
```

## 开发

```bash
make check      # 编译源码并检查依赖一致性
make test       # 运行断语、网关、组合进程、专家和发布测试
make gate       # check + test
make image-mcp  # 构建统一产品服务镜像
```

专家部署由 `expert/deployment/liki-expert`、Liki Skill 源和冻结工具目录生成。
使用 AgentGo 校验：

```bash
make validate-expert
```

## 架构

完整进程和仓库边界见 [`ARCHITECTURE.md`](./ARCHITECTURE.md)。简要如下：

- `mingligo`：纯领域计算库和事实 MCP。
- `liki-mcp`：产品聚合、断语、专家组装和发布元数据。
- `liki`：可安装 Skill 和用户侧产品分发。
- `liki-deploy`：部署输入、密钥、路由和镜像解析。

公共路由和身份已冻结：

```text
/engine/mcp  -> hk.liki/engine
/counsel/mcp -> hk.liki/counsel
/mcp         -> hk.liki/liki
```

## 参与贡献

欢迎提交 Issue 和 Pull Request。请保持产品与工具边界清晰，不要把确定性领域
规则移动到网关或提示词中；提交前请运行 `make gate`。

## 许可证

本项目基于 [MIT License](./LICENSE) 发布。

> For Astrology, use [Liki](https://github.com/ml8s/liki)。
