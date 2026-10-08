export PATH="/c/Program Files/Git/usr/bin:/c/Program Files/Git/bin:/usr/bin:/bin:$PATH"
# 崩溃取证采样器：每 3 秒把内存/提交量/Chrome 进程数追加到 _qa/monitor.log。
# 若机器在几分钟后死机，这个文件最后几行就是「死机瞬间在发生什么」的证据。
cd /c/Users/Administrator/WorkBuddy/2026-09-20-14-38-06
LOG=_qa/monitor.log
echo "=== 采样开始 $(/usr/bin/date '+%H:%M:%S') ===" >> "$LOG"
i=0
while [ $i -lt 4000 ]; do
  ts=$(/usr/bin/date '+%H:%M:%S')
  # /proc/meminfo 由 Git Bash 提供，读取极快、不额外占资源
  m=$(/usr/bin/grep -E '^(MemFree|MemAvailable|SwapFree):' /proc/meminfo | /usr/bin/awk '{printf "%s=%.1fGB ", $1, $2/1048576}')
  c=$(/usr/bin/ps -W 2>/dev/null | /usr/bin/grep -ci chrome)
  last=$(/usr/bin/grep -a '^\[' _qa/qa_final.log 2>/dev/null | /usr/bin/tail -1 | /usr/bin/cut -c1-46)
  echo "$ts $m chrome=$c | $last" >> "$LOG"
  i=$((i+1))
  sleep 3
done
