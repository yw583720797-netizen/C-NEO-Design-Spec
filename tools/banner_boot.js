/* 外殼 banner 的「開機即套用」—— **建置輸入**，不是站點運行時檔案。
 *
 * 由 tools/build_banner_table.py 讀取本檔 + 抽出各頁 banner 元資料，
 * 一起內聯寫進 `site/index.html` 的 `<!-- BANNER-BOOT:BEGIN -->` 區塊。
 * 改完這裡要重跑：python tools/build_banner_table.py
 *
 * 為什麼要內聯而不是 `<script src>`：
 *   修這個 bug 的關鍵是「早於**首次繪製**」。外部腳本要等一個 RTT，主線程空出來
 *   的那段時間裡瀏覽器有機會把 index.html 靜態寫死的那份 banner（顏色系統）畫出來。
 *   實測：外部腳本版本首幀仍是 «颜色系统»（t=34ms），要到 t=37ms 才換成 «框架»；
 *   內聯後首幀直接就是 «框架»。
 *
 * 為什麼需要它：
 *   外殼 banner（底圖 / 動效層 / 漸層遮罩 / 圖標 / 標題 / 副標題）的資料原本只存在於
 *   **頁面內容 JS** 裡，而那個 JS 裝著整頁 body HTML、天生異步。於是：
 *     ① `index.html` 靜態寫死的是「顏色系統」那份 —— 任何硬加載（刷新 / 直開分享
 *        連結 / 首次進入）第一幀畫的都是它（冷緩存＋慢網實測約 1.4s）；
 *     ② `render()` 換路由時不碰 banner，要等 `loadPage()` 回調才 `applyBanner()`，
 *        那一瞬間屏幕上是「上一頁的 banner + 內容區正在載入…」（慢網實測 523ms）。
 *
 * 與 app.js 的分工（**靜態層只有這一份實現，別在 app.js 裡再抄一遍**）：
 *   · 本檔 `CNEO_BANNER_APPLY_STATIC` —— 底圖 / 動效圖層 / 遮罩 / 圖標 / 文字；
 *   · app.js `applyBanner()` —— 先調上面那個，再單獨處理 `<video>`（能不能播、
 *     `has-motion` 的加減、play 失敗回退底圖）。
 */
window.CNEO_BANNER = /*__BANNER_JSON__*/ null;
window.CNEO_BANNER_DEFAULT = /*__BANNER_DEFAULT__*/ null;

(function () {
  'use strict';

  var $ = function (sel) { return document.querySelector(sel); };
  var byId = function (id) { return document.getElementById(id); };

  /* 與 app.js 的 reduceMotion() 同義。這裡獨立寫一份是因為本檔要早於 app.js 執行。 */
  function reduceMotion() {
    return !!(window.matchMedia &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  }

  /* 依 banner 資料設定「靜態層」。參數 useVideo 決定動效圖層（.banner__motion-img）
     要不要讓位給影片 —— 與 app.js 的判斷保持同一個輸入，兩邊才不會互相閃。 */
  window.CNEO_BANNER_APPLY_STATIC = function (p, useVideo) {
    var banner = byId('banner');
    if (banner) banner.style.display = '';

    var bg = byId('bannerBg');
    if (bg) {
      if (p.bg && p.bg.url) { bg.src = p.bg.url; bg.style.display = ''; }
      else { bg.style.display = 'none'; }
    }

    var motion = byId('bannerMotionImg');
    if (motion) {
      if (p.motion && p.motion.url && !useVideo) {
        motion.src = p.motion.url;
        motion.style.cssText = 'position:absolute;left:' + p.motion.x + 'px;top:' +
          p.motion.y + 'px;width:' + p.motion.w + 'px;height:' + p.motion.h + 'px;';
        motion.style.display = 'block';
      } else {
        motion.style.display = 'none';
      }
    }

    /* 注意：稿中多數頁都有 veil，但沒有時**刻意不清空**（沿用上一次的值）——
       這是 app.js 原本的行為，不要在這裡「順手修好」，否則顏色系統頁換出去時
       會多一次遮罩閃動。 */
    var veil = $('.banner__veil');
    if (veil && p.veil) {
      veil.style.cssText = 'position:absolute;left:' + (p.veil.x || 0) + 'px;top:' +
        (p.veil.y || 0) + 'px;width:' + p.veil.w + 'px;height:' + p.veil.h +
        'px;opacity:' + (p.veil.opacity == null ? 1 : p.veil.opacity) + ';' +
        (p.veil.css ? 'background:' + p.veil.css + ';' : '');
    }

    var overlay = byId('bannerOverlay');
    if (overlay) {
      if (p.overlay && p.overlay.css) {
        overlay.style.cssText = 'position:absolute;left:' + (p.overlay.x || 0) + 'px;top:' +
          (p.overlay.y || 0) + 'px;width:' + p.overlay.w + 'px;height:' + p.overlay.h +
          'px;opacity:' + (p.overlay.opacity == null ? 1 : p.overlay.opacity) +
          ';background:' + p.overlay.css + ';';
      } else {
        overlay.style.cssText = 'display:none;';
      }
    }

    var icon = $('.banner__icon');
    if (icon) {
      if (p.icon) {
        icon.src = p.icon;
        icon.style.cssText = 'position:absolute;left:' + p.icon_x + 'px;top:' + p.icon_y +
          'px;width:' + p.icon_w + 'px;height:' + p.icon_h + 'px;';
        icon.style.display = '';
      } else {
        icon.style.display = 'none';
      }
    }

    var title = $('.banner__title');
    if (title) title.textContent = p.title || '';

    var sub = $('.banner__sub');
    if (sub) {
      sub.textContent = (p.sub || '').replace(/\u2028/g, '\n');
      /* 行高按頁還原：多數頁 19/32，但 1080-282 與 809-197 是 19/28.5。
         差 3.5px 多行就整段累積位移（第 5 行差 16px）。 */
      sub.style.lineHeight = p.subLh ? (p.subLh + 'px') : '';
    }
  };

  /* app.js 的 init() 會讀 .banner__sub 當「顏色系統副標題原文」。
     本檔會把它改掉，所以先留一份原始字串給 app.js 用，免得起手就抓錯。 */
  (function snapshotStatic() {
    var sub = $('.banner__sub');
    var title = $('.banner__title');
    window.CNEO_BANNER_STATIC = {
      title: title ? title.textContent : '',
      sub: sub ? sub.textContent : ''
    };
  })();

  /* ---------------------------------- 開機即套用 ---------------------------------- */
  var hash = location.hash || '';
  var m = /^#\/([\w-]+)/.exec(hash);
  var route = m ? m[1] : (window.CNEO_BANNER_DEFAULT || '');

  /* 顏色系統（color）刻意不走這條路：它的 banner 由 index.html 靜態提供、
     由 app.js 的 color 分支（手寫版，已逐像素校對）維護，這裡動它只會引入漂移。 */
  if (route && route !== 'color') {
    var table = window.CNEO_BANNER || {};
    var p = table[route];
    /* 表裡沒有的路由（例如附錄幀 1377-1762 / 2433-9043 這種整幀照稿渲染的頁）
       一律不動：它們由 app.js 決定隱藏 banner，這裡猜錯反而更糟。 */
    if (p) {
      if (p.bare) {
        var b = byId('banner');
        if (b) b.style.display = 'none';
      } else {
        window.CNEO_BANNER_APPLY_STATIC(p, !!(p.video && !reduceMotion()));
      }
    }
  }
})();
