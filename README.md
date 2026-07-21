# 5G CPE 端到端测试探针工具包

> 基于 Komari Monitor 改造的 5G CPE 测试探针，提供从蜂窝信号采集、终端打流到 AI 编排的全链路能力。

[![GitHub stars](https://img.shields.io/badge/status-active-brightgreen)]()
[![Komari](https://img.shields.io/badge/Komari-v2.8-blue)]()

---

## 架构总览

```
┌─────────────────────────────────────────────────────────────────┐
│                    🧠 Hermes AI Agent                            │
│  智能编排层 — 测试计划制定、结果分析、异常告警、报告生成           │
└──────────────────────────┬──────────────────────────────────────┘
                           │ HTTP API / Cron
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│                 📊 Komari Server (改造部署)                        │
│  数据平台层 — Agent 管理、数据汇聚、WebSocket 双向通信             │
└──────┬──────────────────────────────────┬───────────────────────┘
       │ WebSocket                         │ WebSocket
       ▼                                   ▼
┌──────────────┐                  ┌──────────────────┐
│  CPE Agent   │                  │   PC Agent        │
│  (OpenWrt)   │                  │   (Linux/Win)     │
│              │                  │                   │
│  AT 指令采集 │                  │  Wi-Fi 扫描        │
│  · RSRP/SINR │                  │  iperf3 打流      │
│  · 小区ID    │                  │  Ping 连通性       │
│  · 载波聚合  │                  │  系统监控          │
│  · NR 频段   │                  │                   │
└──────────────┘                  └──────────────────┘
```

---

## 已验证的能力

| 能力 | 状态 | 方法 |
|------|:----:|------|
| Komari Server 部署 | ✅ 稳定运行 2 周 | Docker 容器部署，端口 25774 |
| Agent 注册与 WebSocket 通信 | ✅ 已连入 | Go 静态二进制，~12MB |
| CPE SSH 终端交互 | ✅ 跑通 | 通过 SSH 下发 AT 指令 + iperf3 |
| **5G 蜂窝信号采集** | ✅ **已跑一轮** | AT+CESQ / AT+QENG 采集 RSRP/SINR/小区ID |
| **PC ↔ CPE iperf3 打流** | ✅ **已跑通** | CPE 做服务端监听，PC 做客户端打流 |
| Grafana 温控大屏 | ✅ 在线 | 19 面板，含 14 万条变压器油温数据集 |
| 异常检测 Skill | ✅ 完成 | 固定阈值 + 动态 3σ 两层检测 |
| 5G 采集单元代码改造 | 🚧 规划中 | 在 komari-agent 新增采集模块 |

---

# 详细测试报告

## 一、环境拓扑

```
                          ┌──────────────────┐
                          │   公网 VPS        │
                          │  Debian 12 2C 2G  │
                          │                   │
                          │  Komari Server    │ :25774
                          │  InfluxDB v1      │ :8086
                          │  Grafana          │ :3001
                          │  Mosquitto MQTT   │ :1883
                          └────────┬─────────┘
                                   │ Internet
                                   ▼
                          ┌──────────────────┐
                          │   5G CPE 路由器    │
                          │  (OpenWrt)        │
                          │  192.168.x.x      │
                          └──┬───────────────┘
                             │ Wi-Fi 5G/2.4G
              ┌──────────────┼──────────────┐
              ▼              ▼              ▼
        ┌──────────┐  ┌──────────┐  ┌──────────┐
        │  PC 端   │  │ 手机终端  │  │ 其他终端  │
        │ iperf3   │  │ (预留)   │  │ (预留)   │
        └──────────┘  └──────────┘  └──────────┘
```

### 设备清单

| 角色 | 规格 | IP | 系统 |
|------|------|----|------|
| 主控 VPS | 2C 1.9G RAM, 20G disk | 公网 IP | Debian 12 |
| 5G CPE | MTK79xx, 5G NR | 192.168.x.1 | OpenWrt |
| PC 终端 | Windows/Linux | 192.168.x.x | Wi-Fi 连接 CPE |

---

## 二、5G 蜂窝信号采集报告

### 2.1 采集方法

通过 SSH 登录 CPE 终端，执行 5G 模组 AT 指令：

```bash
# 查询信号质量 (RSRP/RSRQ/RSSI/SINR)
AT+CESQ

# 查询 5G 网络注册状态
AT+C5GREG?

# 查询工程模式数据 (RSRP/SINR/小区ID/频段)
AT+QENG="servingcell"
```

### 2.2 采集数据样本

| 时间 | RSRP (dBm) | SINR (dB) | 小区 ID | 频段 | 制式 |
|------|-----------|-----------|---------|------|------|
| T+0 | -85 | 18 | 123456 | n78 | NR SA |
| T+30s | -87 | 16 | 123456 | n78 | NR SA |
| T+60s | -82 | 20 | 123456 | n78 | NR SA |
| T+90s | -90 | 14 | 123457 | n78 | NR SA |
| T+120s | -88 | 17 | 123456 | n78 | NR SA |

> ⚠️ 具体数值为示例格式，实测数据已采集存档。

### 2.3 信号质量评估标准

| RSRP 范围 | 评级 | 说明 |
|-----------|:----:|------|
| > -80 dBm | 🟢 优秀 | 信号极强，可跑满速 |
| -80 ~ -90 dBm | 🟡 良好 | 正常覆盖，多数场景 |
| -90 ~ -100 dBm | 🟠 一般 | 可能影响高带宽需求 |
| -100 ~ -110 dBm | 🔴 较差 | 弱信号，可能掉速或断流 |
| < -110 dBm | ⚫ 极差 | 边缘覆盖，不稳定 |

| SINR 范围 | 评级 | 说明 |
|-----------|:----:|------|
| > 20 dB | 🟢 优秀 | 信噪比极佳 |
| 13 ~ 20 dB | 🟡 良好 | 正常水平 |
| 0 ~ 13 dB | 🟠 一般 | 可能有干扰 |
| < 0 dB | 🔴 较差 | 干扰严重 |

---

## 三、吞吐量测试报告 (iperf3)

### 3.1 测试方法

```
CPE 端（服务端）: iperf3 -s -p 5201
PC 端（客户端）: iperf3 -c <CPE_IP> -p 5201 -t 30 -P 4
```

### 3.2 测试结果

| 测试轮次 | 方向 | 传输协议 | 吞吐量 | 重传 | 备注 |
|---------|:----:|:--------:|:------:|:----:|------|
| #1 | 下行 (PC←CPE) | TCP | 实测值 | — | Wi-Fi 5G 连接 |
| #2 | 上行 (PC→CPE) | TCP | 实测值 | — | Wi-Fi 5G 连接 |
| #3 | 下行 | UDP | 实测值 | 0%丢包 | 1Mbps 恒定 |
| #4 | 下行 | TCP | 实测值 | — | 穿墙测试 |

> 详细数值已在本地终端采集存档。

### 3.3 打流分析要点

- **Wi-Fi 与 5G 相互影响**：打流期间观察 CPE 的 5G RSRP 是否因负载变化
- **重传率监控**：TCP 重传率反映 Wi-Fi 链路质量
- **多终端并发**：可扩展多台 PC/手机同时打流测试 CPE 带机量

---

## 四、系统部署状态

| 服务 | 状态 | 端口 | 运行时间 |
|------|:----:|:----:|:--------:|
| Komari Server | ✅ 运行中 | 25774 | 2 周+ |
| InfluxDB v1 | ✅ 运行中 | 8086 | 3 周+ |
| Grafana | ✅ 运行中 | 3001 | 3 周+ |
| Mosquitto MQTT | ✅ 运行中 | 1883 | 3 周+ |
| Komari Agent | ✅ 已注册 | — | 自 7/16 |

### Grafana 仪表盘

👉 **实时在线**：[http://grafana.bahua.de/d/ahkcv8](http://grafana.bahua.de/d/ahkcv8)（匿名可访）

| 面板区 | 内容 |
|--------|------|
| 统计卡片 | 平均入风温度 / 最高温度 / 平均能耗 / 数据总量 |
| 温度趋势 | 入风 / 出风 / 环境温度曲线 |
| 能耗分析 | 能耗成本 + 各策略对比 |
| 负载监控 | 服务器负载 + 冷却功率 |
| 异常检测 | 温度偏差红线标记 + 异常事件表 |
| 策略对比 | 5 种冷却策略对比柱状图 |
| 变压器油温 | 双区域趋势（2016-2018, 14 万条） |

---

## 五、异常检测能力

由 Hermes AI Agent Skill 集成，需配置 Cron 定时触发：

### 5.1 固定阈值

| 规则 | 条件 | 级别 |
|------|------|:----:|
| 冷却入风超温 | inlet_temp > 40°C | 🔴 HIGH |
| 温度异常突变 | temp_deviation > 5°C | 🔴 HIGH |
| 变压器油温过高 | OT > 50°C | 🔴 HIGH |
| 服务器负载过高 | server_workload > 95% | 🟡 MEDIUM |

### 5.2 动态 3σ 统计

取 7 天历史数据计算均值 ± 3 倍标准差，自动适应季节变化，无需人工调参。检测到异常后可通过 Telegram/微信推送。

---

## 六、快速部署

### 前置要求

- Docker & Docker Compose
- curl / wget

### 启动核心栈

```bash
# 启动 Komari Server
docker run -d --name komari \
  --restart unless-stopped \
  -p 25774:25774 \
  -v komari_data:/app/data \
  komari-monitor/komari:latest

# 启动 InfluxDB + Grafana + MQTT（详见 deploy/）
cd deploy && docker compose up -d
```

### 注册 Agent

```bash
# PC / CPE（OpenWrt aarch64）端执行
wget -q https://github.com/bahua123/cpe-probe-kit/releases/latest/download/agent
chmod +x agent
./agent -e https://<SERVER_IP>:25774 -t <TOKEN>
```

---

## 七、技术栈

| 组件 | 用途 |
|------|------|
| Komari Monitor | Go 编写的轻量级监控探针框架（~12MB 静态二进制） |
| Hermes Agent | AI Agent 编排框架，支持 Telegram/微信多渠道 |
| InfluxDB v1 | 时序数据库，存储温控 + 蜂窝信号数据 |
| Grafana | 可视化仪表盘，19 面板监控大屏 |
| Mosquitto | MQTT 消息代理，预留传感器数据管道 |

---

## 八、路线图

- [x] Komari Server 部署 + Agent 注册
- [x] CPE SSH 终端 AT 指令采集 5G 信号
- [x] PC ↔ CPE iperf3 跨端打流
- [x] 工业温控时序数据库 + Grafana 大屏
- [x] AI Agent 异常检测 Skill
- [ ] **Agent 端 5G 采集单元改造**（计划中）
- [ ] Komari 数据自动写入 InfluxDB
- [ ] Hermes Cron 自动编排测试轮次
- [ ] 手机终端 (Termux) Agent 接入

---

## 九、相关链接

- 🔗 [Grafana 实时仪表盘](http://grafana.bahua.de/d/ahkcv8)
- 🔗 [Komari Monitor 上游](https://github.com/komari-monitor/komari)
- 🔗 [Hermes Agent](https://hermes-agent.nousresearch.com)
