#!/bin/bash
# 5G CPE 吞吐量测试脚本
# 在 CPE 上启动 iperf3 服务端，PC 端发起打流
#
# 用法:
#   先部署: 在 CPE 上启动服务端 (SSH 执行)
#   再打流: 在 PC 端执行本脚本
#
# 一键测试:
#   ./cpe-iperf-test.sh <CPE_IP> [duration_sec] [parallel_streams]

CPE_IP="${1:-192.168.1.1}"
DURATION="${2:-30}"
PARALLEL="${3:-4}"
SSH_USER="${4:-root}"
OUTPUT_DIR="./cpe-reports"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
REPORT_FILE="${OUTPUT_DIR}/iperf_report_${TIMESTAMP}.txt"

mkdir -p "$OUTPUT_DIR"

cat > /tmp/iperf_test_batch.sh << 'SCRIPT'
#!/bin/sh
# 在 CPE 端执行的打流脚本
echo "CPE iperf3 服务端启动中..."
iperf3 -s -p 5201 -D 2>/dev/null || iperf3 -s -p 5201 &
sleep 2
echo "CPE 服务端已就绪"
SCRIPT

echo "============================================"
echo "  5G CPE 吞吐量测试"
echo "============================================"
echo "CPE IP:     $CPE_IP"
echo "打流时长:   ${DURATION}s"
echo "并行流数:   $PARALLEL"
echo "报告文件:   $REPORT_FILE"
echo ""

# 1. 在 CPE 上启动 iperf3 服务端
echo "[1/4] 在 CPE 上启动 iperf3 服务端..."
ssh -o ConnectTimeout=5 -o StrictHostKeyChecking=no \
    "${SSH_USER}@${CPE_IP}" 'killall iperf3 2>/dev/null; iperf3 -s -p 5201 -D' 2>/dev/null
sleep 2

# 2. Ping 延迟测试
echo "[2/4] Ping 延迟测试..."
ping -c 10 "$CPE_IP" > /tmp/ping_result.txt 2>&1
PING_MIN=$(awk '/rtt/ {print $4}' /tmp/ping_result.txt | cut -d'/' -f1)
PING_AVG=$(awk '/rtt/ {print $4}' /tmp/ping_result.txt | cut -d'/' -f2)
PING_MAX=$(awk '/rtt/ {print $4}' /tmp/ping_result.txt | cut -d'/' -f3)
PING_LOSS=$(awk '/loss/ {print $6}' /tmp/ping_result.txt | tr -d '%')
echo "   延迟: 最小 ${PING_MIN}ms / 平均 ${PING_AVG}ms / 最大 ${PING_MAX}ms"
echo "   丢包: ${PING_LOSS}%"

# 3. TCP 下行打流
echo "[3/4] TCP 下行打流 (${DURATION}s, ${PARALLEL}流)..."
iperf3 -c "$CPE_IP" -p 5201 -t "$DURATION" -P "$PARALLEL" > /tmp/iperf_down.txt 2>&1
DOWN_BIT=$(grep "receiver" /tmp/iperf_down.txt | awk '{print $3, $4}' 2>/dev/null || echo "N/A")
echo "   下行吞吐量: $DOWN_BIT"

# 4. TCP 上行打流
echo "[4/4] TCP 上行打流 (${DURATION}s, ${PARALLEL}流)..."
iperf3 -c "$CPE_IP" -p 5201 -t "$DURATION" -P "$PARALLEL" -R > /tmp/iperf_up.txt 2>&1
UP_BIT=$(grep "receiver" /tmp/iperf_up.txt | awk '{print $3, $4}' 2>/dev/null || echo "N/A")
echo "   上行吞吐量: $UP_BIT"

# 写入报告
{
    echo "============================================"
    echo "  5G CPE 吞吐量测试报告"
    echo "  测试时间: $(date '+%Y-%m-%d %H:%M:%S')"
    echo "============================================"
    echo ""
    echo "CPE IP:     $CPE_IP"
    echo "打流时长:   ${DURATION}s"
    echo "并行流数:   $PARALLEL"
    echo ""
    echo "--- Ping ---"
    cat /tmp/ping_result.txt | grep -E "rtt|loss|transmitted"
    echo ""
    echo "--- TCP 下行 ---"
    cat /tmp/iperf_down.txt | grep -E "Interval|receiver|sender"
    echo ""
    echo "--- TCP 上行 ---"
    cat /tmp/iperf_up.txt | grep -E "Interval|receiver|sender"
} > "$REPORT_FILE"

# 清理 CPE 端 iperf3
ssh -o ConnectTimeout=5 "${SSH_USER}@${CPE_IP}" 'killall iperf3' 2>/dev/null

echo ""
echo "============================================"
echo "  测试完成"
echo "  下行: $DOWN_BIT"
echo "  上行: $UP_BIT"
echo "  延迟: ${PING_AVG}ms / 丢包: ${PING_LOSS}%"
echo "============================================"
