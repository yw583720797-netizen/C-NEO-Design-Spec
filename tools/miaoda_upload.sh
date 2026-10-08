#!/usr/bin/env bash
# 把 _miaoda/upload/ 的素材批量傳到妙搭應用存儲，產出 key<TAB>download_url 清單。
#
# 為什麼是 shell 而不是 Node：
#   本環境的沙箱讓 Node 的 child_process.spawn / spawnSync **一律 EBUSY**
#   （連 spawn 自己都失敗），所以「Node 腳本裡迴圈叫 CLI」這條路走不通。
#   bash 沒這個限制 —— 這裡就是純 shell 迴圈 + 少量併發。
#
#   tools/miaoda_upload.sh --app-id app_xxx [--conc 4]
#
# 產物：_miaoda/upload/_urls.tsv（餵給 tools/miaoda_build_map.py 生成 img-map.js）
set -u

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

LC="${LARK_CLI:-C:/Users/Administrator/.workbuddy/binaries/node/cli-connector-packages/lark-cli}"
APP=""
CONC=4
LIST="_miaoda/upload/_list.tsv"
# 產物清單。--out 指到別處時，這輪就只影響那個檔，
# 可以用來「只補傳變動的幾條」再自己合併，不必每次重傳 530 條。
OUT="_miaoda/upload/_urls.tsv"

while [ $# -gt 0 ]; do
  case "$1" in
    --app-id) APP="$2"; shift 2 ;;
    --conc)   CONC="$2"; shift 2 ;;
    --list)   LIST="$2"; shift 2 ;;
    --out)    OUT="$2"; shift 2 ;;
    *) echo "未知參數 $1"; shift ;;
  esac
done

[ -z "$APP" ] && { echo "用法: tools/miaoda_upload.sh --app-id app_xxx [--conc 4]"; exit 2; }
[ -f "$LIST" ] || { echo "缺少清單 $LIST（先跑 tools/prep_miaoda_assets.py 再生成）"; exit 2; }

# 不刪任何東西（這個沙箱的刪除通道會壞）—— 每輪用一個新的工作目錄
WORK="_miaoda/_upwork_$$"
mkdir -p "$WORK"

TOTAL=$(grep -c . "$LIST" || true)
echo "待上傳 $TOTAL 條，併發 $CONC"

# 按行切片，不切斷行
awk -v n="$CONC" -v d="$WORK" '{ print > sprintf("%s/chunk_%02d", d, NR%n) }' "$LIST"
ls "$WORK"/chunk_* > "$WORK/chunks" 2>/dev/null || true

upload_chunk() {
  local chunk="$1" out="$2" fail="$3" n=0 ok=0
  while IFS=$'\t' read -r key rel; do
    [ -z "${key:-}" ] && continue
    n=$((n+1))
    local url
    url=$("$LC" apps +file-upload --app-id "$APP" --file "$rel" --as user -q '.data.download_url' 2>/dev/null)
    if [ -n "$url" ] && [ "$url" != "null" ]; then
      printf '%s\t%s\n' "$key" "$url" >> "$out"
      ok=$((ok+1))
    else
      printf '%s\n' "$key" >> "$fail"
    fi
    if [ $((n % 25)) -eq 0 ]; then echo "  [$(basename "$chunk")] $ok/$n"; fi
  done < "$chunk"
}

i=0
while read -r c; do
  upload_chunk "$c" "$WORK/out_$i" "$WORK/fail_$i" &
  i=$((i+1))
done < "$WORK/chunks"
wait

cat "$WORK"/out_* > "$OUT" 2>/dev/null || true
OK=$(grep -c . "$OUT" 2>/dev/null || true); OK=${OK:-0}
# 別寫 `grep -c . || echo 0`：grep -c 在空輸入時**已經印了一個 0**、只是退出碼為 1，
# 於是 `|| echo 0` 又補一個，FAIL 變成兩行的 "0"，`[ "$FAIL" != "0" ]` 恆真、
# 每次都誤報「有失敗」。用 wc -l 乾淨。
FAIL=$(cat "$WORK"/fail_* 2>/dev/null | wc -l | tr -d ' '); FAIL=${FAIL:-0}

echo "上傳成功 $OK / 失敗 $FAIL"
if [ "$FAIL" != "0" ]; then
  echo "失敗樣本（前 10 條）："
  cat "$WORK"/fail_* 2>/dev/null | head -10
fi
echo "清單 -> $OUT"
echo "工作目錄（可留作排查）-> $WORK"
[ "$FAIL" = "0" ] && exit 0 || exit 1
