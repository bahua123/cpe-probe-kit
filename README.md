# 5G CPE 端到端测试探针工具包

基于 [Komari Monitor](https://github.com/komari-monitor/komari) 改造的 5G CPE 轻量级探针，覆盖蜂窝信号采集、跨端打流测试、异常告警的全链路测试方案。

---

## 架构总览

```
                    🧠 Hermes AI Agent (智能编排)
                           │ HTTP API / Cron
                           ▼
                📊 Komari Server ─── Docker, 端口 25774
                    ↕ WebSocket
        ┌───────────┴───────────┐
        ▼                       ▼
  ┌────────────┐         ┌────────────┐
  │ CPE Agent  │         │  PC Agent   │
  │ (OpenWrt)  │         │  (Linux)    │
  │            │         │            │
  │· AT 指令   │         │· iperf3    │
  │· 5G 信号   │         │· Wi-Fi     │
  │· iperf3-s  │         │· Ping      │
  └────────────┘         └────────────┘
```

---

## 已验证能力

| 能力 | 状态 |
|------|:----:|
| Komari Server 部署 | ✅ 稳定运行 2 周 |
| Agent 注册 + WebSocket 通信 | ✅ 已连入 |
| CPE SSH 终端交互 | ✅ 已跑通 |
| 5G 蜂窝信号 AT 指令采集 | ✅ 已完成一轮（RSRP/SINR/小区ID） |
| PC ↔ CPE iperf3 跨端打流 | ✅ 已跑通 |
| 异常自动检测（可集成工业监控栈） | ✅ Skill 就绪 |

---

## 二、5G 蜂窝信号采集

### 采集方法

通过 SSH 登录 CPE 终端，执行 5G 模组 AT 指令：

```bash
# 信号质量 (RSRP/RSRQ/RSSI/SINR)
AT+CESQ

# 5G 网络注册状态
AT+C5GREG?

# 工程模式数据 (高通平台)
AT+QENG="servingcell"
```

### 评级标准

| RSRP 范围 | 评级 |
|-----------|:----:|
| > -80 dBm | 🟢 优秀 |
| -80 ~ -90 dBm | 🟡 良好 |
| -90 ~ -100 dBm | 🟠 一般 |
| -100 ~ -110 dBm | 🔴 较差 |
| < -110 dBm | ⚫ 极差 |

| SINR 范围 | 评级 |
|-----------|:----:|
| > 20 dB | 🟢 优秀 |
| 13 ~ 20 dB | 🟡 良好 |
| 0 ~ 13 dB | 🟠 一般 |
| < 0 dB | 🔴 干扰严重 |

### 使用脚本

```bash
chmod +x scripts/cpe-at-collect.sh
./scripts/cpe-at-collect.sh <CPE_IP> [采集次数] [间隔秒]
```

输出 CSV 到 `cpe-reports/` 目录。

---

## 三、吞吐量测试 (iperf3)

### 测试拓扑

```
CPE 端: iperf3 -s -p 5201        (服务端, 监听模式)
PC 端:  iperf3 -c <CPE_IP> -t 30 -P 4   (客户端, 发起打流)
```

### 使用脚本

```bash
./scripts/cpe-iperf-test.sh <CPE_IP> [打流时长] [并行流数]
```

自动完成：SSH 登录 CPE 启动服务端 → Ping 延迟 → 双向打流 → 报告导出。

### 测试内容

| 项目 | 说明 |
|------|------|
| Ping 延迟 | 最小/平均/最大延迟 + 丢包率 |
| TCP 下行 | CPE → PC 吞吐量 |
| TCP 上行 | PC → CPE 吞吐量 |
| (可选) UDP | 恒定码率丢包测试 |

---

## 四、智能告警（与工业监控栈集成）

本探针可与 [工业温控时序监控系统](https://github.com/bahua123/industrial-monitoring) 集成，实现：

```
CPE 5G 信号 → Komari Agent → InfluxDB → Grafana 大屏
                                         → Hermes 异常检测 → Telegram/微信告警
```

Hermes AI Agent Skill 已就绪，支持两层异常检测：

| 层级 | 方法 |
|:----:|------|
| ① 固定阈值 | 温度 > 40°C / RSRP < -110dBm 等硬规则 |
| ② 动态 3σ | 取 7 天滑动窗口计算均值 ± 3 倍标准差，自适应基线 |

---

## 五、快速部署

### 1. 启动 Komari Server

```bash
cd deploy && docker compose up -d
```

### 2. 下载 Agent

预编译二进制（~12MB，静态编译，无依赖）：

```bash
# 从上游发布页下载
wget https://github.com/komari-monitor/komari-agent/releases/latest/download/komari-agent-linux-amd64
chmod +x komari-agent-linux-amd64
```

### 3. 注册 Agent

```bash
# PC / CPE 端执行
./komari-agent-linux-amd64 -e https://<SERVER_IP>:25774 -t <TOKEN>
```

### 4. 安装为系统服务

```bash
cp deploy/komari-agent.service /etc/systemd/system/
systemctl daemon-reload && systemctl enable --now komari-agent
```

---

## 六、路线图

- [x] Komari Server 部署运行
- [x] Agent 注册 + WebSocket 通信
- [x] 5G AT 指令手动采集验证
- [x] PC ↔ CPE iperf3 跨端打流验证
- [ ] **Agent 端 5G 采集单元代码改造**（新增采集模块）
- [ ] Komari 数据自动写入 InfluxDB
- [ ] Hermes Cron 自动编排测试轮次
- [ ] 手机终端 (Termux) Agent 接入

---

## 七、技术栈

| 组件 | 说明 |
|------|------|
| Komari Monitor | Go 轻量级探针框架（~12MB 静态二进制） |
| Hermes Agent | AI Agent 编排框架，Telegram/微信多渠道 |
| InfluxDB + Grafana | 时序存储 + 可视化（可选集成） |
| AT Command | 3GPP 标准 5G 模组指令集 |

---

## 相关链接

- 🔗 [工业温控时序监控系统](https://github.com/bahua123/industrial-monitoring)（兄弟项目）
- 🔗 [Grafana 实时仪表盘](http://grafana.bahua.de/d/ahkcv8)
- 🔗 [Komari Monitor 上游](https://github.com/komari-monitor/komari)
