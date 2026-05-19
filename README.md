# 电商价格实时监控 Pipeline

[![Python](https://img.shields.io/badge/Python-3.12-blue)](https://python.org)
[![DuckDB](https://img.shields.io/badge/DuckDB-1.5-yellow)](https://duckdb.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-green)](https://fastapi.tiangolo.com)
[![ECharts](https://img.shields.io/badge/ECharts-5.5-orange)](https://echarts.apache.org)

**端到端实时数据管道：采集 → 存储 → 聚合 → API → 可视化看板。**

10 款电商商品价格实时监控，自动检测降价并生成排行榜，适合简历项目 / 面试演示。

---

## 架构图

```
┌──────────────┐     ┌──────────────┐     ┌──────────────┐     ┌──────────────┐
│  price_crawler│────→│   DuckDB     │────→│  aggregator  │────→│  dashboard   │
│  (数据采集)   │     │  (持久化)    │     │  (流聚合)    │     │  (可视化)    │
└──────────────┘     └──────────────┘     └──────────────┘     └──────────────┘
        │                    │                    │                    │
   5s 间隔              列式存储             滑动窗口             5s 轮询
   10 款商品             price_raw 表        均价/最低/最高       折线图+排行榜
   价格波动模拟          累计持久化           降价检测             暗色主题
```

## 技术栈 & 选型理由

| 层 | 技术 | 为什么用它 |
|---|---|---|
| **数据采集** | Python 标准库 | 模拟电商价格波动，无需外部 API，稳定可靠 |
| **存储** | DuckDB | 嵌入式列式数据库，零服务端、单文件、pip install 即用；OLAP 聚合查询性能对标 ClickHouse |
| **流聚合** | Python 内存窗口 | 模拟 Flink 窗口聚合思想：按商品分组 → 计算统计值 → 降价检测 |
| **API** | FastAPI | 异步高性能，自动生成 OpenAPI 文档，CORS 开箱即用 |
| **可视化** | ECharts | 百度开源，Canvas+WebGL 双引擎，交互丰富，暗色主题适配 |

> 整个项目 **零 Docker 依赖**，`pip install` + 一条命令即可启动，面试现场演示不怕翻车。

## 项目结构

```
ecommerce-price-monitor/
├── src/
│   ├── producer/
│   │   └── price_crawler.py      ← 数据采集：模拟 10 款商品价格波动
│   ├── storage/
│   │   └── duckdb_writer.py      ← 存储层：建表、写入、查询
│   ├── consumer/
│   │   └── price_aggregator.py   ← 聚合层：分组统计、降价检测
│   └── local_runner.py           ← 总入口：一键启动全管道 + API
├── api/
│   └── main.py                   ← FastAPI：3 个数据查询接口
├── dashboard/
│   ├── index.html                ← 可视化看板
│   └── app.js                    ← 前端逻辑（5s 轮询）
├── config/
│   └── settings.py               ← 集中配置管理
├── data/                         ← DuckDB 数据库文件（自动生成）
├── .env                          ← 环境变量（数据源、阈值等）
└── requirements.txt              ← Python 依赖
```

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 一键启动

```bash
python -m src.local_runner
```

一条命令同时启动：数据采集 + 窗口聚合 + DuckDB 写入 + FastAPI 服务。

### 3. 打开看板

浏览器打开 `dashboard/index.html`，或访问 API 文档：

```
http://localhost:8001/docs
```

---

## API 接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/products` | 所有商品的最新价格和统计信息 |
| GET | `/api/price/{product_id}` | 某商品的历史价格数据（可指定 limit） |
| GET | `/api/drops` | 降价商品排行榜（当前价 vs 历史均价） |
| GET | `/api/health` | 健康检查 |

---

## 核心功能

### 数据采集
- 10 款真实价位商品（手机/笔记本/耳机/家电/电子书）
- 90% 正常波动（±3%），8% 涨价，**2% 触发大促降价（5%-15%）**
- 每 5 秒一轮采集，每轮 10 条记录

### 流处理聚合
- 按商品分组，实时计算：均价、最低价、最高价、涨跌幅
- 滑动窗口累积 30 条历史价格，对比当前价检测降价
- 降价商品在排行榜保留 2 分钟，避免闪一下就消失

### 可视化看板
- 4 个汇总卡片：监控商品数 / 降价商品数 / 最大降幅 / 累计数据量
- 价格趋势折线图：红色虚线标记基准价，支持切换商品
- 降价排行榜柱状图：降幅从大到小，红色主题

---

## 配置说明

修改 `.env` 文件即可调整参数，无需改代码：

```env
DATA_SOURCE=simulate          # 数据源
FETCH_INTERVAL_SECONDS=5      # 采集间隔
PRODUCT_COUNT=10              # 商品数量
PRICE_DROP_THRESHOLD=5.0      # 降价检测阈值（%）
API_PORT=8001                 # API 端口
```

---

## 扩展方向（面试加分项）

- [ ] **真实爬虫接入** — 用 Playwright/Selenium 爬京东/淘宝商品页替换模拟数据
- [ ] **Kafka 解耦** — 在采集和聚合之间插入 Kafka，演示消息队列的使用
- [ ] **告警推送** — 降价超过阈值时发送钉钉/邮件通知
- [ ] **Docker 部署** — 编写 Dockerfile + docker-compose，一键部署到云服务器
- [ ] **Prometheus + Grafana** — 监控管道吞吐、延迟等指标
- [ ] **Flink 迁移** — 将 Python 聚合逻辑用 PyFlink 重写，展示真正的流计算能力
