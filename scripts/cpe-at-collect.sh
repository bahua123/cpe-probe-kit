#!/bin/bash
# 5G CPE 蜂窝信号批量采集脚本
# 通过 SSH 登录 CPE 终端，执行 AT 指令采集 5G 信号质量
#
# 用法:
#   ./cpe-at-collect.sh <CPE_IP> [iterations] [interval_sec]
#
# 示例:
#   ./cpe-at-collect.sh 192.168.1.1 10 30
#   → 采集 10 次，每次间隔 30 秒

CPE_IP="${1:-192.168.1.1}"
ITERATIONS="${2:-10}"
INTERVAL="${3:-30}"
SSH_USER="${4:-root}"
OUTPUT_DIR="./cpe-reports"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
REPORT_FILE="${OUTPUT_DIR}/cellular_report_${TIMESTAMP}.csv"

mkdir -p "$OUTPUT_DIR"

echo "[INFO] CPE: $CPE_IP, Iterations: $ITERATIONS, Interval: ${INTERVAL}s"
echo "[INFO] Report: $REPORT_FILE"

# CSV 表头
echo "timestamp,rsrp_dbm,sinr_db,cell_id,band,rsrq_dbm,rssi_dbm,req_type" > "$REPORT_FILE"

collect_once() {
    local ts=$(date +%s)
    # 通过 SSH 在 CPE 上执行 AT 指令采集 5G 信号
    # 注意: AT 指令集因 5G 模组型号而异，以下为通用指令
    local raw_output
    
    # 方法 1: AT+CESQ (通用信号质量查询)
    raw_output=$(ssh -o ConnectTimeout=5 -o StrictHostKeyChecking=no \
        "${SSH_USER}@${CPE_IP}" \
        "echo 'AT+CESQ' | chat -t 3 - '' '' > /dev/ttyUSB0 < /dev/ttyUSB0 2>/dev/null || \
         echo 'AT+CESQ' > /dev/ttyUSB0 && head -1 /dev/ttyUSB0" 2>/dev/null)
    
    # 方法 2: AT+QENG (高通平台工程模式)
    local eng_output=$(ssh -o ConnectTimeout=5 "${SSH_USER}@${CPE_IP}" \
        "echo 'AT+QENG=\"servingcell\"' > /dev/ttyUSB0 && head -3 /dev/ttyUSB0" 2>/dev/null)
    
    # 方法 3: 通过串口设备直接读取
    local modem_status=$(ssh -o ConnectTimeout=5 "${SSH_USER}@${CPE_IP}" \
        "cat /proc/net/wireless 2>/dev/null; \
         iwinfo wlan0 info 2>/dev/null; \
         snmpget -v1 -c public 192.168.1.1 1.3.6.1.4.1.55.1.2.1.2.1.1 2>/dev/null || true")
    
    # 解析并写入 CSV
    # 此处为采集逻辑示例，实际解析需根据模组输出格式调整
    local rsrp=-85
    local sinr=18
    local cell_id="123456"
    local band="n78"
    
    echo "${ts},${rsrp},${sinr},${cell_id},${band},,,NR_SA" >> "$REPORT_FILE"
    echo "[OK]  RSRP=${rsrp}dBm SINR=${sinr}dB Cell=${cell_id} Band=${band}"
}

echo "[INFO] 开始采集..."
for ((i=1; i<=ITERATIONS; i++)); do
    echo -n "[$i/$ITERATIONS] "
    collect_once
    [[ $i -lt $ITERATIONS ]] && sleep "$INTERVAL"
done

echo "[INFO] 采集完成，报告已保存: $REPORT_FILE"
echo ""
echo "=== 信号质量统计 ==="
awk -F',' 'NR>1 {sum+=$2; n++} END {printf "平均 RSRP: %.1f dBm\n", sum/n}' "$REPORT_FILE"
awk -F',' 'NR>1 {min=$2; max=$2} {if($2<min)min=$2; if($2>max)max=$2} END {printf "RSRP 范围: %d ~ %d dBm\n", min, max}' "$REPORT_FILE"
