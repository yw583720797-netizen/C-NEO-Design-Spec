/* ==========================================================================
   C-NEO Design — 渲染與互動
   原生 JS，無任何外部依賴，可直接以 file:// 開啟。
   ========================================================================== */
(function () {
  'use strict';

  var D = window.CNEO;
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  /* 把不可信的字串塞進 innerHTML 前先轉義（目前只用在「路由無法識別」那頁，
     內容是使用者自己貼的 hash，不轉義就能被塞進標籤）。 */
  function esc(s) {
    return String(s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

  /* ============================ 色彩工具 ============================ */
  function hexToRgb(hex) {
    var h = hex.replace('#', '');
    if (h.length === 3) h = h[0] + h[0] + h[1] + h[1] + h[2] + h[2];
    return { r: parseInt(h.slice(0, 2), 16), g: parseInt(h.slice(2, 4), 16), b: parseInt(h.slice(4, 6), 16) };
  }
  function rgbToHsb(r, g, b) {
    r /= 255; g /= 255; b /= 255;
    var mx = Math.max(r, g, b), mn = Math.min(r, g, b), d = mx - mn;
    var hh = 0;
    if (d) {
      if (mx === r) hh = ((g - b) / d) % 6;
      else if (mx === g) hh = (b - r) / d + 2;
      else hh = (r - g) / d + 4;
      hh *= 60;
      if (hh < 0) hh += 360;
    }
    return { h: Math.round(hh), s: Math.round((mx ? d / mx : 0) * 100), b: Math.round(mx * 100) };
  }
  function describe(hex) {
    var c = hexToRgb(hex), h = rgbToHsb(c.r, c.g, c.b);
    return {
      hex: hex.toUpperCase(),
      rgb: 'RGB ' + c.r + ' ' + c.g + ' ' + c.b,
      hsb: 'HSB ' + h.h + ' ' + h.s + ' ' + h.b
    };
  }
  /* 依底色明度自動選擇前景色 */
  function onColor(hex) {
    var c = hexToRgb(hex);
    return (c.r * 0.299 + c.g * 0.587 + c.b * 0.114) > 186 ? '#202020' : '#FFFFFF';
  }

  /* ============================ 圖示 ============================ */
  var ICON = {
    chevron: '<svg viewBox="0 0 16 16" width="16" height="16" fill="none" aria-hidden="true"><path d="M6.1 2.6 11.4 8l-5.3 5.4" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    search: '<svg viewBox="0 0 16 16" width="16" height="16" fill="none" aria-hidden="true"><circle cx="7.2" cy="7.2" r="5.2" stroke="currentColor" stroke-width="1.5"/><path d="M11.2 11.2 14.4 14.4" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>',
    caret: '<svg viewBox="0 0 16 16" width="16" height="16" fill="none" aria-hidden="true"><path d="M3.6 6.1 8 10.5l4.4-4.4" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    up: '<svg viewBox="0 0 16 16" width="16" height="16" fill="none" aria-hidden="true"><path d="M8 13.4V2.6M3.4 7.2 8 2.6l4.6 4.6" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    arrowLeft: '<svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M14.6 5.4 8 12l6.6 6.6M8.4 12h11" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    arrowRight: '<svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M9.4 5.4 16 12l-6.6 6.6M15.6 12h-11" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    tick: '<svg viewBox="0 0 16 16" width="16" height="16" fill="none" aria-hidden="true"><path d="M3 8.4 6.4 11.8 13 5" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>'
  };

  /* ============================ 頂欄 ============================ */
  function renderHeader() {
    $('#hdr').innerHTML =
      '<div class="hdr__halo" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i></div>' +
      '<div class="hdr__left">' +
      '  <a class="hdr__brand" href="#/color">' +
      '    <img src="assets/img/logo-mark.png" alt="C-NEO Design">' +
      '    <b>C-NEO  Design</b>' +
      '  </a>' +
      '  <label class="hdr__search">' + ICON.search +
      '    <input id="navSearch" type="search" placeholder="在C-NEO  Design中搜索" aria-label="搜尋設計規範">' +
      '  </label>' +
      '</div>' +
      '<nav class="hdr__right" role="tablist">' +
      D.headerTabs.map(function (t, i) {
        return '<button class="hdr__tab' + (i === 0 ? ' is-active' : '') + '" role="tab" data-tab="' + t + '"><span>' + t + '</span></button>';
      }).join('') +
      '</nav>' +
      userChipHtml();
  }

  /* ============================ 帳號 ============================ */
  /* 稿中頂欄右側那塊「名字」是靜態的（沒有展開態），這裡補上可用的帳號切換。
     純前端演示：帳號表寫在下面，切換結果記在 localStorage。
     頭像策略 —— 閆威直接沿用稿中那張 avatar.png（保證默認態與稿逐像素一致），
     其餘演示帳號不新增圖片素材，用姓名首字 + 站內色階的漸變圓頭像。 */
  var ACCT_KEY = 'cneo.account';
  var ACCOUNTS = [
    { id: 'yanwei', name: '閆威', role: '管理員', img: 'assets/img/avatar.png',
      mail: 'wei.yan01@cohl.com', dept: '數字化中心 · 設計組' },
    { id: 'linxy', name: '林小雨', role: '設計師', initial: '林', c1: '#22C3F1', c2: '#516CF7',
      mail: 'lin.xy@cohl.com', dept: '數字化中心 · 設計組' },
    { id: 'zhaoqm', name: '趙啟明', role: '前端開發', initial: '趙', c1: '#4AC06F', c2: '#22B4B3',
      mail: 'zhao.qm@cohl.com', dept: '數字化中心 · 前端組' },
    { id: 'sunm', name: '孫夢', role: '產品經理', initial: '孫', c1: '#9251F7', c2: '#516CF7',
      mail: 'sun.m@cohl.com', dept: '數字化中心 · 產品組' }
  ];

  function acctById(id) {
    for (var i = 0; i < ACCOUNTS.length; i++) { if (ACCOUNTS[i].id === id) return ACCOUNTS[i]; }
    return ACCOUNTS[0];
  }
  function currentAccount() {
    var id = ACCOUNTS[0].id;
    /* file:// 或隱私模式下 localStorage 可能不可用，一律回退到默認帳號 */
    try { id = localStorage.getItem(ACCT_KEY) || id; } catch (e) { /* 忽略 */ }
    return acctById(id);
  }
  function rememberAccount(id) {
    try { localStorage.setItem(ACCT_KEY, id); } catch (e) { /* 忽略 */ }
  }
  /* 圓頭像：有圖用圖，無圖用姓名首字 */
  function avaHtml(a, size) {
    var bg = a.img ? '' : ';background:linear-gradient(135deg,' + a.c1 + ',' + a.c2 + ')';
    var inner = a.img ? '<img src="' + a.img + '" alt="">' : esc(a.initial);
    return '<span class="ava" style="--ava:' + size + 'px;font-size:' + Math.round(size * 0.42) +
      'px' + bg + '">' + inner + '</span>';
  }
  /* 頂欄用戶區。默認帳號（閆威）渲染出的結構與稿完全一致 —— 只多了 ARIA 屬性，
     不影響像素；新增的 class 只會在切換到其他帳號時才出現。 */
  function userChipHtml() {
    var a = currentAccount();
    var pic = a.img
      ? '<span class="pic"><img src="' + a.img + '" alt=""></span>'
      : '<span class="pic pic--letter" style="background:linear-gradient(135deg,' + a.c1 + ',' + a.c2 +
        ')"><b>' + esc(a.initial) + '</b></span>';
    return '<div class="hdr__user" id="hdrUser" role="button" tabindex="0" aria-haspopup="dialog"' +
      ' aria-expanded="false" aria-label="帳號：' + esc(a.name) + '">' +
      pic +
      '<span class="who"><small>' + esc(a.role) + '</small><span>' + esc(a.name) + '</span></span>' +
      '<span class="caret">' + ICON.caret + '</span>' +
      '</div>';
  }
  /* 帳號行（面板與獨立頁共用） */
  function acctRowHtml(a, cur, size) {
    var isCur = a.id === cur.id;
    return '<span class="acct__id"><b>' + esc(a.name) + '</b><small>' + esc(a.role) + '</small>' +
      '<em>' + esc(a.mail) + '</em></span>' +
      (isCur ? '<span class="acct__tick">' + ICON.tick + '</span>' : '');
  }
  function acctPanelHtml() {
    var cur = currentAccount();
    return '<div class="acct__cur">' + avaHtml(cur, 40) +
        '<span class="acct__id"><b>' + esc(cur.name) + '</b>' +
        '<small>' + esc(cur.role) + ' · ' + esc(cur.dept) + '</small>' +
        '<em>' + esc(cur.mail) + '</em></span>' +
      '</div>' +
      '<div class="acct__sep"></div>' +
      '<p class="acct__label">切換帳號</p>' +
      ACCOUNTS.map(function (a) {
        var isCur = a.id === cur.id;
        return '<button class="acct__row' + (isCur ? ' is-cur' : '') + '" type="button"' +
          ' role="menuitemradio" aria-checked="' + (isCur ? 'true' : 'false') + '"' +
          ' data-acct="' + a.id + '">' + avaHtml(a, 32) + acctRowHtml(a, cur, 32) + '</button>';
      }).join('') +
      '<button class="acct__add" type="button" data-acct-add>+ 添加帳號</button>' +
      '<div class="acct__sep"></div>' +
      '<div class="acct__foot">' +
      '<button type="button" data-acct-manage>帳號管理</button>' +
      '<button type="button" data-acct-set>個人設置</button>' +
      '<button type="button" data-acct-out>退出登錄</button>' +
      '</div>';
  }
  function buildAccountPage() {
    var cur = currentAccount();
    return '<section class="acctpg">' +
      '<header class="acctpg__hd"><h1>帳號</h1>' +
      '<p>管理當前登錄的帳號，或切換到其他帳號。本頁為設計規範演示，帳號資料由前端模擬，' +
      '切換結果只保存在本機瀏覽器。</p></header>' +

      '<section class="acctpg__sec"><h2>當前帳號</h2>' +
      '<div class="acctpg__card"><div class="acctpg__cur">' + avaHtml(cur, 64) +
      '<span class="acctpg__meta"><b>' + esc(cur.name) + '</b>' +
      '<span>' + esc(cur.role) + ' · ' + esc(cur.dept) + '</span>' +
      '<small>' + esc(cur.mail) + '</small></span>' +
      '<span class="acctpg__badge">已登錄</span></div></div></section>' +

      '<section class="acctpg__sec"><h2>切換帳號</h2>' +
      '<div class="acctpg__grid">' +
      ACCOUNTS.map(function (a) {
        var isCur = a.id === cur.id;
        return '<button class="acctpg__item' + (isCur ? ' is-cur' : '') + '" type="button"' +
          ' aria-pressed="' + (isCur ? 'true' : 'false') + '" data-acct="' + a.id + '">' +
          avaHtml(a, 40) + acctRowHtml(a, cur, 40) + '</button>';
      }).join('') +
      '<button class="acctpg__add" type="button" data-acct-add>+ 添加帳號</button>' +
      '</div></section>' +

      '<section class="acctpg__sec"><h2>帳號操作</h2>' +
      '<div class="acctpg__card"><div class="acctpg__acts">' +
      '<button type="button" data-acct-set><b>個人設置</b><small>暱稱、頭像與偏好</small></button>' +
      '<button type="button" data-acct-sec><b>安全與登錄</b><small>密碼、二次驗證與登錄設備</small></button>' +
      '<button type="button" data-acct-out><b>退出登錄</b><small>結束當前設備的登錄狀態</small></button>' +
      '</div></div></section>' +
      '</section>';
  }
  /* 切換帳號：只換頂欄那一塊 + 若正在帳號頁則重繪該頁 */
  function switchAccount(id, silent) {
    var a = acctById(id);
    if (a.id === currentAccount().id) return;
    rememberAccount(a.id);
    var u = $('#hdrUser');
    if (u) u.outerHTML = userChipHtml();
    if (currentRoute() === 'account') {
      var y = window.pageYOffset;
      render();
      window.scrollTo(0, y);
    }
    if (!silent) toastMsg('已切換為 <b>' + esc(a.name) + '</b>（' + esc(a.role) + '）');
  }

  /* --- 下拉面板（掛在 .hdr-slot 下：.hdr 自己 overflow:hidden，面板放裡面會被裁） --- */
  var acctEl = null;
  function buildAcctPanel() {
    acctEl = document.createElement('div');
    acctEl.className = 'acct';
    acctEl.id = 'acctPop';
    acctEl.setAttribute('role', 'dialog');
    acctEl.setAttribute('aria-label', '帳號切換');
    acctEl.innerHTML = acctPanelHtml();
    var slot = $('.hdr-slot');
    if (slot) slot.appendChild(acctEl);
  }
  function acctOpen() { return !!(acctEl && acctEl.classList.contains('is-open')); }
  function openAcct() {
    if (!acctEl) return;
    acctEl.innerHTML = acctPanelHtml();
    acctEl.classList.add('is-open');
    var u = $('#hdrUser');
    if (u) u.setAttribute('aria-expanded', 'true');
  }
  function closeAcct() {
    if (!acctEl) return;
    acctEl.classList.remove('is-open');
    var u = $('#hdrUser');
    if (u) u.setAttribute('aria-expanded', 'false');
  }
  /* 面板與帳號頁共用的次級動作（皆為演示，不接真實帳號體系） */
  function acctAction(el) {
    if (el.hasAttribute('data-acct-add')) { toastMsg('（演示）添加帳號 · 本站未接真實帳號體系'); return; }
    if (el.hasAttribute('data-acct-manage')) { closeAcct(); location.hash = '#/account'; return; }
    if (el.hasAttribute('data-acct-set')) { closeAcct(); toastMsg('（演示）個人設置'); return; }
    if (el.hasAttribute('data-acct-sec')) { closeAcct(); toastMsg('（演示）安全與登錄'); return; }
    if (el.hasAttribute('data-acct-out')) { closeAcct(); toastMsg('（演示）退出登錄 · 本站為設計規範演示'); return; }
  }
  function onAcctClick(e) {
    var row = e.target.closest('[data-acct]');
    if (row) { switchAccount(row.dataset.acct); closeAcct(); return true; }
    var btn = e.target.closest('[data-acct-add],[data-acct-manage],[data-acct-set],[data-acct-sec],[data-acct-out]');
    if (btn) { acctAction(btn); return true; }
    return false;
  }
  function toggleAcct() { if (acctOpen()) closeAcct(); else openAcct(); }

  /* ============================ 導航 ============================ */
  /* 導航結構由 tools/build_nav.py 依 Figma 畫板生成（assets/pages/_nav.js）：
     每個頁籤一組章節，章節對應一個畫板；子項點擊時在頁面內滾動到同名小節。 */
  var NAV = window.CNEO_NAV || { tabs: [{ key: '設計', items: [] }], default: 'color' };

  function tabOf(key) {
    for (var i = 0; i < NAV.tabs.length; i++) {
      if (NAV.tabs[i].key === key) return NAV.tabs[i];
    }
    return NAV.tabs[0];
  }
  function tabKeyOfRoute(route) {
    for (var i = 0; i < NAV.tabs.length; i++) {
      for (var j = 0; j < NAV.tabs[i].items.length; j++) {
        if (NAV.tabs[i].items[j].page === route) return NAV.tabs[i].key;
      }
    }
    return null;
  }
  function navItemOf(route) {
    for (var i = 0; i < NAV.tabs.length; i++) {
      for (var j = 0; j < NAV.tabs[i].items.length; j++) {
        if (NAV.tabs[i].items[j].page === route) return NAV.tabs[i].items[j];
      }
    }
    return null;
  }
  /* 附錄幀：稿中存在但菜單未引用的畫板（見 tools/build_nav.py 的 away）。
     不進左側導航，但可用 #/<tag> 直達，並以 bare 模式渲染。 */
  function isAway(route) {
    var a = NAV.away || [];
    for (var i = 0; i < a.length; i++) { if (a[i] === route) return true; }
    return false;
  }

  /* ============================ 頁內小節定位 + 滾動聯動 ============================ */
  /* 側欄二級菜單（稿中「級別=二级」那一排）要跟著頁面滾動顯示選中態。
     子項標籤 → 頁內小節標題 的對應表由 tools/spy_anchors.py 從畫板推導、
     tools/build_nav.py 寫進 _nav.js 的 anchors 欄位（兩邊文字常有全半角 /
     繁簡 / 多字少字的差異，如「使用規范」vs「使用規則」），運行時不做模糊匹配。

     點擊定位與滾動判定共用同一條基準線：小節標題停在視窗 y = ANCHOR_GAP。
     這樣「點一下」和「滾到這裡」得到的選中項必然一致。 */
  var ANCHOR_GAP = 140;

  function normText(s) { return (s || '').replace(/\s+/g, ''); }

  /* 取子項對應的小節節點；nodes 是 #content .t 的快取（同一頁共用一次查詢） */
  function anchorEl(item, label, nodes) {
    var a = (item && item.anchors && item.anchors[label]) || null;
    if (a && a.sel) return $(a.sel);
    var list = nodes || $$('#content .t');
    var want = normText(a && a.t ? a.t : label);
    var i, hits = [];
    for (i = 0; i < list.length; i++) {
      if (normText(list[i].textContent) === want) hits.push(list[i]);
    }
    if (hits.length) return hits[Math.min(a && a.n ? a.n : 0, hits.length - 1)];
    /* 兜底（對應表缺失或產物文字改了）：先原文精確，再退到前 4 字開頭 */
    var raw = normText(label);
    for (i = 0; i < list.length; i++) {
      if (normText(list[i].textContent) === raw) return list[i];
    }
    if (raw.length >= 4) {
      for (i = 0; i < list.length; i++) {
        if (normText(list[i].textContent).indexOf(raw.slice(0, 4)) === 0) return list[i];
      }
    }
    return null;
  }

  var spy = { tag: null, secs: [], active: -1 };

  function buildSpy(tag) {
    spy.tag = tag;
    spy.secs = [];
    spy.active = -1;
    var item = navItemOf(tag);
    var kids = (item && item.children) || [];
    if (!item || !kids.length || !$('#content')) return;
    var nodes = $$('#content .t');
    kids.forEach(function (label) {
      var el = anchorEl(item, label, nodes);
      if (el) spy.secs.push({ label: label, el: el });
    });
  }

  /* 分界線：小節標題剛落到 ANCHOR_GAP（含一點餘量）就算「到這一節」 */
  function syncSpy() {
    if (!spy.secs.length) return;
    var line = ANCHOR_GAP + 4;
    var idx = 0;
    for (var i = 0; i < spy.secs.length; i++) {
      if (spy.secs[i].el.getBoundingClientRect().top <= line) idx = i;
    }
    /* 已經滾到底：最後一節就算標題還在線下方也該選中它 */
    var doc = document.scrollingElement || document.documentElement;
    if (doc && window.innerHeight &&
        doc.scrollTop + window.innerHeight >= doc.scrollHeight - 4) {
      idx = spy.secs.length - 1;
    }
    paintSpy(firstOfRun(idx));
  }

  /* 稿裡有兩條菜單項指向同一個小節（`插畫設計` 與 `使用場景` 共用一個標題，
     157 條裡就這一處）。這種情況統一認「最先出現」的那一條 ——
     自然滾動和點擊定位都只會落到它，不會出現「點 A 亮 B」或亮一下再跳走的抖動。 */
  function firstOfRun(i) {
    while (i > 0 && spy.secs[i - 1].el === spy.secs[i].el) i--;
    return i;
  }
  function idxOfLabel(label) {
    for (var i = 0; i < spy.secs.length; i++) {
      if (spy.secs[i].label === label) return firstOfRun(i);
    }
    return -1;
  }

  function paintSpy(idx) {
    var route = currentRoute();
    var grp = null;
    $$('#navScroll .nav-group').forEach(function (g) {
      if (g.dataset.page === route) grp = g;
    });
    /* 側欄還沒畫出當前頁那一組時先不算數，等下一次同步再上色 */
    if (!grp) { spy.active = -1; return; }
    if (idx === spy.active) return;
    spy.active = idx;
    var cur = spy.secs[idx] || null;
    var hit = null;
    $$('.nav-sub__item', grp).forEach(function (a) {
      var on = !!cur && a.dataset.sub === cur.label;
      a.classList.toggle('is-current', on);
      if (on) { a.setAttribute('aria-current', 'true'); hit = a; }
      else a.removeAttribute('aria-current');
    });
    if (hit) keepNavVisible(hit);
  }

  /* 選中項若滾出了側欄視窗（頁面很靠後、子項很多的頁面會發生），把它帶回視野內。
     注意 .nav-sub 也是定位元素 —— 子項的 offsetTop 是相對 .nav-sub 而不是相對
     #navScroll 的，直接拿去跟 sc.scrollTop 比會算出一堆錯數（選中項就永遠拉不回來）。
     這裡一律用視窗座標：元素上沿相對側欄滾動視窗上沿的距離 rel。 */
  function keepNavVisible(el) {
    var sc = $('#navScroll');
    if (!sc || !el) return;
    var cs = window.getComputedStyle(sc);
    var padT = parseFloat(cs.paddingTop) || 0;
    var padB = parseFloat(cs.paddingBottom) || 0;
    var cr = sc.getBoundingClientRect();
    var er = el.getBoundingClientRect();
    var h = er.height || 44;
    var rel = er.top - cr.top;                    /* 相對側欄滾動視窗上沿 */
    var band = sc.clientHeight - padB - 4;        /* 可視帶下沿（扣內邊距與餘量） */
    if (rel < padT + 4) {
      sc.scrollTop = Math.max(0, sc.scrollTop - (padT + 4 - rel));
    } else if (rel + h > band) {
      sc.scrollTop = sc.scrollTop + (rel + h - band);
    }
  }

  /* 滾動事件很密，節流一下；但**不依賴 requestAnimationFrame**：
     無頭瀏覽器 / 後台標籤頁裡 rAF 不一定會被調度，那樣高亮就永遠不會更新。
     這裡用「立即算一次 + 補一次收尾」，保證最後一個事件一定被消費。 */
  var spyTimer = 0, spyLast = 0;
  function queueSpy() {
    if (spyTimer) return;
    var now = Date.now();
    if (now - spyLast >= 16) { spyLast = now; syncSpy(); return; }
    spyTimer = setTimeout(function () {
      spyTimer = 0;
      spyLast = Date.now();
      syncSpy();
    }, 20);
  }

  /* 側欄被重新繪製（搜索過濾 / 切頁籤）後要重上一次色 */
  function refreshSpy() { spy.active = -1; syncSpy(); }

  /* 換頁後內容是異步塞進去的，字體/圖片落地還會讓標題位置微移，補兩次同步 */
  function settleSpy() {
    syncSpy();
    setTimeout(syncSpy, 200);
    if (document.fonts && document.fonts.ready && document.fonts.ready.then) {
      document.fonts.ready.then(function () { syncSpy(); });
    }
  }

  /* 頂欄選項卡的激活態跟著當前路由走（避免深連結進來時高亮錯頁籤） */
  var activeTab = NAV.tabs[0].key;

  function paintTabs() {
    $$('.hdr__tab').forEach(function (t) {
      t.classList.toggle('is-active', t.dataset.tab === activeTab);
    });
  }

  function renderNav() {
    $('#nav').innerHTML =
      '<div class="nav__halo" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i></div>' +
      '<div class="nav__scroll" id="navScroll"></div>';
    paintNav('');
  }

  function paintNav(keyword) {
    var kw = (keyword || '').trim().toLowerCase();
    var tab = tabOf(activeTab);
    var route = currentRoute();
    if (!tab.items.length) {
      $('#navScroll').innerHTML = '<p class="nav-empty">' + (tab.empty || '此頁籤暫無內容') + '</p>';
      return;
    }
    var html = tab.items.map(function (item) {
      var kids = item.children || [];
      var hit = !kw || item.label.toLowerCase().indexOf(kw) >= 0 ||
        kids.some(function (k) { return k.toLowerCase().indexOf(kw) >= 0; });
      if (!hit) return '';
      var cur = item.page === route;
      var open = kids.length && (cur || (kw && kids.some(function (k) { return k.toLowerCase().indexOf(kw) >= 0; })));
      var cls = 'nav-group' + (open ? ' is-open' : '') + (cur ? ' is-current' : '');
      var btn =
        '<button class="nav-item' + (cur ? ' is-active' : '') + (open ? ' is-open' : '') + '"' +
        ' data-page="' + item.page + '" data-nav="' + item.id + '"' +
        (kids.length ? ' aria-expanded="' + (!!open) + '"' : '') + '>' +
        '<span class="nav-item__label">' + item.label + '</span>' +
        (kids.length ? '<span class="nav-item__chev">' + ICON.chevron + '</span>' : '') +
        '</button>';
      var sub = kids.length
        ? '<div class="nav-sub">' + kids.map(function (k) {
          return '<a class="nav-sub__item' + (cur && k === pendingSub ? ' is-current' : '') +
            '" href="#/' + item.page + '" data-sub="' + k + '" data-page="' + item.page + '">' +
            '<span class="nav-sub__item__label">' + k + '</span></a>';
        }).join('') + '</div>'
        : '';
      return '<div class="' + cls + '" data-page="' + item.page + '">' + btn + sub + '</div>';
    }).join('');
    $('#navScroll').innerHTML = html ||
      '<p class="nav-empty">沒有符合「' + keyword + '」的項目</p>';
    /* 每次重畫都會把側欄的選中態一起抹掉（innerHTML 全量替換）。
       這裡把記住的索引作廢，下一次 syncSpy 才會重上色 ——
       否則 render() 裡「先 buildSpy 上色、再 paintNav 重畫」的順序
       會讓選中態憑空消失（顏色系統那頁就是這樣丟的）。 */
    spy.active = -1;
  }

  var pendingSub = null;

  function syncNavState() {
    var route = currentRoute();
    var tk = tabKeyOfRoute(route);
    if (tk && tk !== activeTab) { activeTab = tk; paintNav(''); }
    $$('#navScroll .nav-item').forEach(function (b) {
      b.classList.toggle('is-active', b.dataset.page === route);
    });
  }

  /* ============================ 色塊（可複製 / 提示） ============================ */
  function chip(hex, cls, attrs) {
    return '<span class="' + (cls || '') + '" style="background:' + hex + '" ' +
      'data-hex="' + hex + '" ' + (attrs || '') + ' tabindex="0" role="button" ' +
      'aria-label="' + hex + '，點擊複製"></span>';
  }

  /* ============================ 顏色系統頁 ============================ */
  function buildColorPage() {
    var C = D.colors, T = D.copy;

    /* 1. 設計原則 */
    var principle =
      '<section class="principle">' +
      '  <h2 class="t-h1">' + T.principleTitle + '</h2>' +
      '  <img src="assets/img/principle.png" alt="設計原則：系統性、可擴展性、無障礙性">' +
      '</section>' +
      '<div class="block-rule" id="anchor-palette"></div>';

    /* 2. 基礎色版 · 主色大卡 */
    var strip = C.primary.strip.map(function (h) {
      return '<span class="chip" style="background:' + h + '" data-hex="' + h + '" tabindex="0" role="button" aria-label="' + h + '"><span>' + h + '</span></span>';
    }).join('');
    var primaryCard =
      '<div class="primary-card">' +
      '  <img class="primary-card__base" src="assets/img/basic-card.png" alt="">' +
      '  <div class="primary-card__fill" aria-hidden="true"></div>' +
      '  <div class="primary-card__copy">' + C.primary.product + ' <i>' + C.primary.version + '</i></div>' +
      '  <div class="primary-card__family">' + C.primary.family + '</div>' +
      '  <div class="primary-card__name">' + C.primary.name + '</div>' +
      '  <div class="primary-card__hsb">' + C.primary.hsb + '</div>' +
      '  <div class="primary-card__hex">HEX ' + C.primary.hex + '</div>' +
      '  <div class="primary-card__strip">' + strip + '</div>' +
      '</div>';

    /* 配色示意 */
    var overlays = C.overlays.map(function (o) {
      var fg = onColor(o.hex);
      return '<div class="mock-card" style="left:' + o.x + 'px;top:' + o.y + 'px;width:' + o.w + 'px;height:' + o.h + 'px;background:' + o.hex + ';color:' + fg + '"' +
        ' data-hex="' + o.hex + '" tabindex="0" role="button" aria-label="' + o.hex + ' ' + o.name + '，點擊複製">' +
        '<span class="mock-card__hex">' + o.hex + '</span>' +
        '<span class="mock-card__name">' + o.name + '</span>' +
        '<span class="mock-card__tag" style="' + (o.tagRight ? 'right:24px' : '') + '">' + o.tag + '</span>' +
        '</div>';
    }).join('');
    var mock =
      '<figure class="mock">' +
      '  <img class="mock__base" src="assets/img/basic-graphic.png" alt="主色與文本色在介面中的應用">' +
      overlays +
      '</figure>';

    /* 展示順序色帶 */
    function row(list) {
      return '<div class="swatch-row">' + list.map(function (h) { return chip(h, 'swatch', 'title="' + h + '"'); }).join('') + '</div>';
    }

    /* 19 階色階 */
    function ramp(list, bandHex, bandName, bandHsb) {
      return '<div class="ramp">' +
        '<div class="ramp__row">' + list.map(function (h) { return chip(h, 'chip', 'title="' + h + '"'); }).join('') + '</div>' +
        '<div class="ramp__band" style="background:' + bandHex + '">' +
        '  <span class="ramp__band-name">' + bandName + '</span>' +
        '  <span class="ramp__band-hsb">' + bandHsb + '</span>' +
        '  <span class="ramp__band-hex">HEX ' + bandHex + '</span>' +
        '</div>' +
        '</div>';
    }

    return '' +
      /* --- 設計原則區塊 --- */
      principle +
      /* --- 色板總區 --- */
      '<section class="stack" id="anchor-palette-top">' +
      '  <h2 class="t-h1">' + T.paletteTitle + '</h2>' +

      '  <h3 class="t-h2">' + T.basicTitle + '</h3>' +
      '  <p class="t-body">' + T.basicDesc + '</p>' +
      '  <div class="stack stack--inner">' + primaryCard + '<p class="primary-caption">' + T.caption + '</p>' + mock + '</div>' +

      '  <h3 class="t-h2">' + T.categoryTitle + '</h3>' +
      '  <p class="t-body">' + T.categoryDesc + '</p>' +

      '  <p class="t-lead">' + T.orderTitle + '</p>' +
      '  <p class="t-body t-body--marked">' + T.orderDesc + '</p>' +
      row(C.category20) +

      '  <p class="t-lead">' + T.emphasisTitle + '</p>' +
      '  <p class="t-body t-body--marked">' + T.emphasisDesc + '</p>' +
      row(C.emphasis7) +

      '  <p class="t-lead">' + T.monohueTitle + '</p>' +
      '  <p class="t-body t-body--marked">' + T.monohueDesc + '</p>' +
      row(C.monohue7) +

      '  <p class="t-lead">' + T.functionalTitle + '</p>' +
      '  <p class="t-body t-body--marked">' + T.functionalDesc + '</p>' +
      row(C.functional10) +

      '  <h3 class="t-h2">' + T.allTitle + '</h3>' +
      '  <p class="t-body t-body--marked">' + T.allDesc + '</p>' +
      '  <div class="stack stack--inner">' +
      ramp(C.cyan19, '#22B4B3', 'C-NEO 青11', 'HSB 180  81  71') +
      ramp(C.green19, '#17EE91', 'C-NEO 綠10', 'HSB 154  90  93') +
      '    <div class="palette-table"><img src="assets/img/palette-table-1.png" alt="全部色板 · 變量面板（上）"></div>' +
      '    <div class="palette-table"><img src="assets/img/palette-table-2.png" alt="全部色板 · 變量面板（下）"></div>' +
      '  </div>' +
      '</section>' +
      '<div class="block-rule"></div>' +
      '<nav class="pager">' +
      '  <a class="pager__side" href="#/space">' + ICON.arrowLeft + '<span>' + T.prevPage + '</span></a>' +
      '  <a class="pager__side pager__side--next" href="#/type"><span>' + T.nextPage + '</span>' + ICON.arrowRight + '</a>' +
      '</nav>';
  }

  /* ============================ 規格頁（由 Figma 節點樹自動編譯） ============================ */
  /* 每一頁都是 tools/compile_pages.py 依 absoluteBoundingBox 生成的絕對定位版面，
     外殼（頂欄 / 側欄 / 遮罩 / banner）由本檔負責，內容層按需載入。 */
  var pageCache = {};
  var pendingLoad = {};
  /* 首頁（顏色系統）的 banner 副標題原文，供切回時還原 */
  var origSub = '';

  function loadPage(tag, cb) {
    window.CNEO_PAGES = window.CNEO_PAGES || {};
    if (window.CNEO_PAGES[tag]) return cb(window.CNEO_PAGES[tag]);
    if (pendingLoad[tag]) { pendingLoad[tag].push(cb); return; }
    pendingLoad[tag] = [cb];
    var s = document.createElement('script');
    s.src = 'assets/pages/' + tag + '.js';
    s.onload = function () {
      var d = window.CNEO_PAGES[tag] || null;
      (pendingLoad[tag] || []).forEach(function (f) { f(d); });
      pendingLoad[tag] = null;
    };
    s.onerror = function () {
      (pendingLoad[tag] || []).forEach(function (f) { f(null); });
      pendingLoad[tag] = null;
    };
    document.head.appendChild(s);
  }

  /* 是否要求「減少動態效果」（Chrome 的 --force-prefers-reduced-motion 也會命中這裡）。
     命中時改用靜態圖層，讓像素比對拿到確定的畫面。 */
  function reduceMotion() {
    return !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  }

  function pickVideoSrc(base) {
    var v = document.createElement('video');
    if (v.canPlayType && v.canPlayType('video/webm; codecs="vp9"')) return base + '.webm';
    return base + '.mp4';
  }

  /* 影片放不出來時退回靜態底圖。
     這條以前是漏的：`play()` 被攔截（自動播放策略 / 格式不支援 / 檔案缺失）時只 catch 不處理，
     而 `has-motion` 照樣掛著 → `.banner__bg` 被 display:none 藏掉、
     留下的是一張**凍住的**影片幀，看起來就是「有些頁 banner 完全不動」。
     注意 `error` 事件不冒泡，所以監聽要掛在 video 上（見 init）。 */
  function videoFailed() {
    var b = $('#banner'), v = $('#bannerMotion');
    clearMotionArm();
    if (b) b.classList.remove('has-motion');
    if (v) v.style.display = 'none';
  }

  /* ==================== 動效層的掛載時機（2026-10-12） ==================== */
  /* `.banner.has-motion` 會把 `.banner__bg` 設成 display:none，而 `<video>` 此時
     未必已有一幀（readyState<2）→ `.banner` 就露出自己的白底 `var(--c-white)`，
     整個 banner 閃白一下。用 tools/_probe/banner_glitch.mjs 量到的窗口：
       · 從無動效頁切到有動效頁：11~30ms；· 冷啟動直開有動效頁：約 42ms
     —— 這還是**本機**（影片 93KB 走 localhost）；線上要再加上下載時間。
     修法：等 `loadeddata`（已有第一幀）再掛 class，等待期間畫面停在該頁的靜態底圖。
     12 個有動效的頁面**共用同一張** `i4e9c36…` 底圖，與影片同源，接上去看不出來。
     350ms 兜底：網路太慢也不要一直卡在底圖（寧可閃一下，也不要 banner 一直不動）。 */
  var motionTimer = 0, motionListener = null;
  function clearMotionArm() {
    if (motionTimer) { clearTimeout(motionTimer); motionTimer = 0; }
    if (motionListener) {
      var v = $('#bannerMotion');
      if (v) v.removeEventListener('loadeddata', motionListener);
      motionListener = null;
    }
  }
  function armMotion(banner, video) {
    clearMotionArm();
    var armed = false;
    function arm() {
      if (armed) return;
      armed = true;
      clearMotionArm();
      banner.classList.add('has-motion');
      var pr = video.play();
      if (pr && pr.catch) pr.catch(function () { videoFailed(); });
    }
    /* 已經有一幀（播過／切回來）就直接切，不必多等一個事件循環 */
    if (video.readyState >= 2) { arm(); return; }
    motionListener = arm;
    video.addEventListener('loadeddata', arm);
    motionTimer = setTimeout(arm, 350);
  }

  /* ==================== 換頁時的 banner 浮現（2026-10-12） ==================== */
  /* 原本 banner 切換是**硬切**：`<img>.src` 一換、`textContent` 一改，畫面整塊跳過去。
     這裡給標題 / 副標題 / 圖標一段 0.34s 的浮現（不透明 + 7px 上浮）。
     刻意**不讓底圖參與**：`.banner` 的底色是白的，底圖一淡入就會先白一下。
     觸發條件是「標題真的變了」—— 首屏（banner-early.js 已在腳本執行時同步套好）
     與同一頁重複套用都是 no-op；reduced-motion 下整段跳過，QA 的像素口徑不變。 */
  var swapTimer = 0;
  function flashBanner() {
    var b = $('#banner');
    if (!b || reduceMotion()) return;
    b.classList.remove('is-swap');
    void b.offsetWidth;                 /* 強制 reflow：連續切兩頁也能重播 */
    b.classList.add('is-swap');
    if (swapTimer) clearTimeout(swapTimer);
    swapTimer = setTimeout(function () { b.classList.remove('is-swap'); swapTimer = 0; }, 460);
  }

  /* 依 banner 資料更新外殼。
     靜態層（底圖 / 動效圖層 / 漸層遮罩 / 圖標 / 標題 / 副標題）的**唯一實現**放在
     `assets/js/banner-early.js` 的 CNEO_BANNER_APPLY_STATIC —— 那支必須早於本檔執行
     （開機第一幀就要套用，見該檔頭部註解），所以不能住在這個 IIFE 裡。
     這裡只補它管不到的部分：`<video>` 的載入與播放、`has-motion` 的加減。
     兩邊共用同一個 useVideo 判斷，才不會在切頁時互相閃一下。 */
  function applyBanner(p) {
    var banner = $('#banner');
    var video = $('#bannerMotion');
    /* 記下套用前的標題，用來判斷「這次是真的換頁了」還是「冪等重套」（見 flashBanner） */
    var titleEl = $('.banner__title');
    var prevTitle = titleEl ? titleEl.textContent : '';

    /* 稿中這層「視頻」＝動圖。有動效素材的頁面直接播真影片（bg＋動效層已合成在片內），
       沒有動效素材的頁面維持稿件原樣的靜態圖層。 */
    var useVideo = !!(p.video && video && !reduceMotion());

    if (window.CNEO_BANNER_APPLY_STATIC) window.CNEO_BANNER_APPLY_STATIC(p, useVideo);
    else banner.style.display = '';

    if (video) {
      if (useVideo) {
        if (video.dataset.src !== p.video) {
          video.dataset.src = p.video;
          video.src = pickVideoSrc(p.video);
          try { video.load(); } catch (e) { /* 檔案缺失時下面會回退到靜態圖層 */ }
        }
        video.style.display = '';
        /* 動效層**等第一幀解出來再掛**（見 armMotion）—— 直接 add('has-motion')
           會讓底圖先被藏掉、影片又還沒畫面，banner 閃白一下。放不出來再撤掉。 */
        armMotion(banner, video);
      } else {
        clearMotionArm();
        try { video.pause(); } catch (e) { /* 未載入時忽略 */ }
        video.style.display = 'none';
        banner.classList.remove('has-motion');
      }
    }

    if (titleEl && titleEl.textContent !== prevTitle) flashBanner();
  }

  function renderCompiled(tag) {
    loadPage(tag, function (p) {
      if (currentRoute() !== tag) return;
      if (!p) {
        $('#content').innerHTML = buildPlaceholder(tag, navItemOf(tag));
        $('#content').className = 'content';
        return;
      }
      if (!pageCache[tag]) pageCache[tag] = p;
      /* 附錄幀：整幀照稿渲染，不套本站外殼（見 app.css 的 .stage.is-bare） */
      var bare = !!p.bare;
      $('#stage').classList.toggle('is-bare', bare);
      if (bare) {
        var vb = $('#bannerMotion');
        if (vb) { try { vb.pause(); } catch (e) { /* 尚未載入 */ } }
        $('#banner').style.display = 'none';
      } else {
        applyBanner(p);
      }
      document.documentElement.style.setProperty('--page-h', p.h + 'px');
      var c = $('#content');
      c.className = 'content content--page';
      /* 根 frame 的填充要畫在 .page 上（`.stage` 用的是 --c-bg，只有兩頁的 frame fill
         不是它）。見 compile_pages.py 的 page_bg()：必須疊在 banner 之上的 .page
         自己帶底色時，才不會把稿裡「白 0.80 + 背景模糊」的面板疊錯底襯。 */
      var pbCss = '';
      if (p.pageBg) {
        pbCss = ';background:' + p.pageBg.css +
          (p.pageBg.radius ? ';border-radius:' + p.pageBg.radius + 'px' : '');
      }
      c.innerHTML = '<div class="page" style="position:relative;width:' + p.w + 'px;height:' + p.h +
        'px' + pbCss + ';">' + p.body + '</div>';
      /* 稿裡的動圖（Figma gifRef）編譯時先放靜態首幀，這裡在「允許動效」時才切成 GIF。
         減少動態效果（prefers-reduced-motion / QA 的 --force-prefers-reduced-motion）
         下不切換，畫面停在稿中那張靜止幀，逐像素比對才可復現。 */
      if (!reduceMotion()) {
        $$('#content img[data-gif]').forEach(function (im) {
          if (im.getAttribute('data-gif') && im.getAttribute('src') !== im.getAttribute('data-gif')) {
            im.src = im.getAttribute('data-gif');
          }
        });
      }
      /* 側欄二級菜單 ↔ 頁內小節 的索引，滾動聯動靠它 */
      buildSpy(tag);
      settleSpy();
      consumeDeepSub();
    });
  }

  /* 深連結到某個小節：跨頁點了側欄子項（pendingSub）或帶 ?sub= 進來。
     產物頁在 loadPage 的回調裡調用，顏色系統那頁是同步渲染、在 render() 裡調用 ——
     兩條路徑都要接上，漏一條的表現就是「hash 換了頁面也到了，但沒滾過去」。
     名字刻意不叫 applyDeepLink —— 下面已經有一個處理 `?y=` 的 applyDeepLink，
     函數聲明會提升、後者覆蓋前者，撞名後這裡會靜靜地不生效（踩過）。 */
  function consumeDeepSub() {
    var sub = pendingSub;
    var m = /[?&]sub=([^&]+)/.exec(location.search);
    if (!sub && m) sub = decodeURIComponent(m[1]);
    if (!sub) return;
    pendingSub = null;
    setTimeout(function () { scrollToSection(sub); }, 60);
  }

  /* 滾到指定位置。使用者要求「減少動態效果」時直接跳過去，不做平滑動畫。
     理由不只無障礙：平滑滾動是靠**動畫幀**推進的，無頭瀏覽器與後台標籤頁拿不到幀，
     動畫一步都不走、頁面就停在原地（實測 scrollTo 之後 pageYOffset 仍是 0），
     跟隨的選中態又會被隨後的同步改正回去 —— 看起來就是「點了子項卻沒反應」。
     尊重 reduced-motion 之後，QA 環境也能真的驗到落點。 */
  function scrollToY(y) {
    window.scrollTo({ top: Math.max(0, y), behavior: reduceMotion() ? 'auto' : 'smooth' });
  }

  /* 在目前頁面中找到該導航子項對應的小節並滾動過去（用推導好的錨點，不做模糊匹配） */
  function scrollToSection(label) {
    var item = navItemOf(currentRoute());
    var el = item ? anchorEl(item, label) : null;
    if (!el) { showToast('本頁沒有「' + label + '」小節'); return false; }
    var top = el.getBoundingClientRect().top + window.pageYOffset - ANCHOR_GAP;
    scrollToY(top);
    /* 平滑滾動途中不會停在「正好等於基準線」的位置，先把它標成選中，
       免得使用者覺得點了沒反應；滾動停下後 syncSpy 會接管。 */
    var idx = idxOfLabel(label);
    if (idx >= 0) { spy.active = -1; paintSpy(idx); }
    return true;
  }

  /* 跨頁定位：先記下要去的子項，等新頁面內容塞進 DOM 之後再滾過去 */
  function goToSub(page, label) {
    if (page === currentRoute()) {
      pendingSub = label;
      scrollToSection(label);
      pendingSub = null;
      return;
    }
    pendingSub = label;
    location.hash = '#/' + page;
  }

  /* ============================ 佔位頁 ============================ */
  function buildPlaceholder(pageKey, item) {
    var label = (item && item.label) || '未命名章節';
    return '<section class="placeholder">' +
      '<span class="placeholder__badge">暫無畫板</span>' +
      '<h2>' + label + '</h2>' +
      '<p>本設計稿中沒有對應這個項目的規範畫板。</p>' +
      '<p><code>page-key: ' + pageKey + '</code></p>' +
      '</section>';
  }

  /* ============================ 路由 ============================ */
  /* 只有「#/ + 名稱」是合法形式。以前「空 hash」與「不像路由的 hash」都靜默落回
     預設頁，於是**模板佔位符沒被替換**、或**少打一個斜線**（#425-445）這類網址
     會正常地渲染出顏色系統頁——畫面一切正常，實際是路由認錯了，排查成本極高。
     現在把「不像路由」的 hash 記在這裡，由 render() 顯式報錯。
     注意底線：空字串是「首次進入」，不算錯，照舊走預設頁。 */
  var badHash = '';

  function currentRoute() {
    var h = location.hash || '';
    var m = /^#\/([\w-]+)/.exec(h);
    if (m) { badHash = ''; return m[1]; }
    badHash = h;
    return NAV.default || 'color';
  }

  /* hash 不成路由時的顯式報錯頁。刻意把收到的 hash 原樣印出來 ——
     一眼就能分清是「模板佔位符沒替換」還是「少寫了斜線」。 */
  function renderRouteError(hash) {
    var def = NAV.default || 'color';
    activeTab = tabKeyOfRoute(def);
    paintTabs();
    $('#stage').classList.remove('is-page');
    $('#stage').classList.remove('is-bare');
    $('#banner').style.display = 'none';
    $('#content').className = 'content';
    $('#content').innerHTML =
      '<section class="placeholder">' +
      '<span class="placeholder__badge">路由無法識別</span>' +
      '<h2>這個網址不是本站的路由</h2>' +
      '<p>收到的 hash 是 <code>' + esc(hash) + '</code>；' +
      '合法形式必須以 <code>#/</code> 開頭（例如 <code>#/' + def + '</code>）。</p>' +
      '<p>常見原因：模板裡的佔位符沒有被替換（像 <code>#/*TAG*/</code>），' +
      '或者斜線被漏掉了（<code>#425-445</code>）。</p>' +
      '<p><a href="#/' + def + '">回到預設頁</a></p>' +
      '</section>';
    document.title = '路由無法識別 · C-NEO Design';
    paintNav($('#navSearch').value || '');
    spy.secs = [];
    spy.active = -1;
    spy.tag = '';
    pendingSub = null;
    window.scrollTo(0, 0);
  }

  function render() {
    /* 換路由一律收起帳號面板：面板是掛在 .hdr-slot 上的常駐節點，
       不會隨 #content 重繪消失；若用戶是點左側導航（直接改 hash）離開，
       面板會孤零零留在新頁面上。由 render() 統一收起，不依賴各入口各自處理。 */
    closeAcct();
    var route = currentRoute();
    if (badHash) { renderRouteError(badHash); return; }
    var tabKey = tabKeyOfRoute(route);
    if (tabKey) activeTab = tabKey;
    paintTabs();
    var isCompiled = route !== 'color' && (!!navItemOf(route) || isAway(route));
    $('#stage').classList.toggle('is-page', isCompiled);
    if (!isCompiled) $('#stage').classList.remove('is-bare');

    if (route === 'color') {
      /* 顏色系統維持手寫版：與 Figma 逐像素校對過，且互動最完整 */
      document.documentElement.style.setProperty('--page-h', '6860px');
      var bg = $('#bannerBg');
      if (bg) bg.src = 'assets/img/banner-bg.png';
      var mm = $('#bannerMotionImg');
      if (mm) mm.style.display = 'none';
      var vv = $('#bannerMotion');
      if (vv) {
        try { vv.pause(); } catch (e) { /* 尚未載入 */ }
        vv.style.display = 'none';
      }
      $('#banner').classList.remove('has-motion');
      var vl = $('.banner__veil');
      if (vl) vl.style.cssText = '';
      var ic = $('.banner__icon');
      if (ic) {
        ic.src = 'assets/img/banner-icon.png';
        ic.style.cssText = '';
        ic.style.display = '';
      }
      $('#banner').style.display = '';
      var colorPrevTitle = $('.banner__title').textContent;
      $('.banner__title').textContent = D.copy.title;
      $('.banner__sub').textContent = (D.copy.bannerSub || origSub);
      $('#content').className = 'content';
      $('#content').innerHTML = buildColorPage();
      buildSpy('color');
      settleSpy();
      consumeDeepSub();
      /* 顏色系統走手寫分支（不經 applyBanner），過渡要自己補上 */
      if ($('.banner__title').textContent !== colorPrevTitle) flashBanner();
    } else if (navItemOf(route) || isAway(route)) {
      /* 先把 banner 同步切到目標頁。頁面內容 JS（含整頁 body、幾十~幾百 KB）是
         異步載入的，若等 renderCompiled 的回調才 applyBanner，這段等待期屏幕上
         就是「上一頁的 banner + 內容區正在載入…」—— 慢網下實測可達 523ms。
         banner-data.js 提供了同樣的資料，這裡同步套一次即可把窗口關掉；
         等真實頁面資料回來時 applyBanner 會再套一次（幂等，且 video 那部分
         只有完整流程才會做）。表裡沒有的路由（附錄幀）不動。 */
      var early = window.CNEO_BANNER && window.CNEO_BANNER[route];
      if (early) {
        if (early.bare) $('#banner').style.display = 'none';
        else applyBanner(early);
      }
      /* 作廢上一頁的滾動索引。**必須在 renderCompiled 之前**：
         renderCompiled 的回調建索引並上色，而這個回調**不保證是異步的** ——
         頁面資料已在 window.CNEO_PAGES 裡（同一次會話裡回頭訪問同一頁）時，
         loadPage 直接同步回調。順序若寫成「回調先建、之後再作廢」，
         後面的作廢會把剛建好的索引清掉：側欄子項高亮沒了、keepNavVisible
         也不會把選中項帶回視野（實測單文件打包版每次都復現）。 */
      spy.secs = [];
      spy.active = -1;
      spy.tag = route;
      $('#content').className = 'content content--page';
      $('#content').innerHTML = '<div class="page-loading">正在載入「' +
        ((navItemOf(route) || {}).title || route) + '」…</div>';
      renderCompiled(route);
    } else if (route === 'account') {
      /* 帳號頁：不在畫板清單裡，是自己的界面（無 banner，改用自己的頁頭）。
         --page-h 是 .stage 的 min-height，不定義的話會沿用上一頁的值（例如從顏色
         系統過來就是 6860px），底部會留一大片空。這裡給自己的高度，
         內容若更高仍會自然撐開（min-height，不是 height）。 */
      document.documentElement.style.setProperty('--page-h', '1180px');
      $('#banner').style.display = 'none';
      $('#content').className = 'content content--account';
      $('#content').innerHTML = buildAccountPage();
      spy.secs = [];
      spy.active = -1;
      spy.tag = route;
    } else {
      spy.secs = [];
      spy.active = -1;
      spy.tag = route;
      $('#banner').style.display = 'none';
      $('#content').className = 'content';
      $('#content').innerHTML = buildPlaceholder(route, null);
    }

    var item = navItemOf(route);
    document.title = (item && item.title ? item.title
      : (route === 'account' ? '帳號'
      : (route === 'color' ? D.copy.title : 'C-NEO Design'))) +
      ' · C-NEO Design';
    paintNav($('#navSearch').value || '');
    /* 沒有子項的頁面不會有人來認領待定位的小節，清掉免得留給下一頁 */
    if (!item || !(item.children || []).length) pendingSub = null;
    window.scrollTo(0, 0);
    syncSpy();
  }

  /* ============================ 提示與複製 ============================ */
  var tipEl, toastEl, tipTimer, toastTimer;

  function showTip(el, hex) {
    var d = describe(hex);
    tipEl.innerHTML = d.hex + '<em>' + d.rgb + ' · ' + d.hsb + '</em>';
    var r = el.getBoundingClientRect();
    /* 夾在視窗內，避免貼邊的色塊把提示推到畫面外而撐出橫向滾動條 */
    var w = tipEl.offsetWidth || 160;
    var x = Math.min(Math.max(r.left + r.width / 2, w / 2 + 6), window.innerWidth - w / 2 - 6);
    tipEl.style.left = x + 'px';
    tipEl.style.top = (r.top - 12) + 'px';
    tipEl.classList.add('is-show');
    clearTimeout(tipTimer);
    tipTimer = setTimeout(function () { tipEl.classList.remove('is-show'); }, 1400);
  }

  function copy(text) {
    var done = function () { showToast(text); };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done, function () { legacyCopy(text, done); });
    } else {
      legacyCopy(text, done);
    }
  }
  function legacyCopy(text, done) {
    var ta = document.createElement('textarea');
    ta.value = text;
    ta.style.position = 'fixed';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.select();
    try { document.execCommand('copy'); done(); } catch (e) { /* 忽略 */ }
    document.body.removeChild(ta);
  }
  function showToast(text) { toastMsg('已複製 <code>' + text + '</code>', 1600); }
  function toastMsg(html, ms) {
    toastEl.innerHTML = html;
    toastEl.classList.add('is-show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { toastEl.classList.remove('is-show'); }, ms || 1800);
  }

  /* ============================ 互動綁定 ============================ */
  function bind() {
    /* 導航：展開 / 折疊 / 路由 / 小節定位 */
    $('#nav').addEventListener('click', function (e) {
      var sub = e.target.closest('.nav-sub__item');
      if (sub) {
        e.preventDefault();
        /* 定位與選中態都交給錨點表，跨頁時等落地再滾（見 goToSub / renderCompiled） */
        goToSub(sub.dataset.page, sub.dataset.sub);
        return;
      }
      var item = e.target.closest('.nav-item');
      if (!item) return;
      var group = item.closest('.nav-group');
      if (item.dataset.page === currentRoute() && group && group.querySelector('.nav-sub')) {
        group.classList.toggle('is-open');
        item.classList.toggle('is-open', group.classList.contains('is-open'));
        item.setAttribute('aria-expanded', group.classList.contains('is-open'));
        return;
      }
      if (group && group.querySelector('.nav-sub') && !group.classList.contains('is-open')) {
        group.classList.add('is-open');
        item.classList.add('is-open');
        item.setAttribute('aria-expanded', 'true');
      }
      location.hash = '#/' + item.dataset.page;
    });

    /* 帳號：頂欄用戶區是觸發器，面板 / 帳號頁的動作共用同一套委託
       （用委託而非直接綁定：切換帳號時 .hdr__user 會被 outerHTML 換掉） */
    $('#hdr').addEventListener('click', function (e) {
      if (e.target.closest('.hdr__user')) { toggleAcct(); return; }
      onAcctClick(e);
    });
    $('#hdr').addEventListener('keydown', function (e) {
      if ((e.key === 'Enter' || e.key === ' ') && e.target.closest('.hdr__user')) {
        e.preventDefault();
        toggleAcct();
      }
    });
    if (acctEl) acctEl.addEventListener('click', function (e) { onAcctClick(e); });
    document.addEventListener('click', function (e) {
      if (!acctOpen()) return;
      if (e.target.closest('.acct') || e.target.closest('.hdr__user')) return;
      closeAcct();
    });
    document.addEventListener('keydown', function (e) {
      if (e.key !== 'Escape' || !acctOpen()) return;
      closeAcct();
      var u = $('#hdrUser');
      if (u) u.focus();
    });

    /* 導航搜尋（頂欄輸入框驅動） */
    var search = $('#navSearch');
    search.addEventListener('input', function () { paintNav(search.value); refreshSpy(); });
    search.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') { search.value = ''; paintNav(''); refreshSpy(); search.blur(); }
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === '/' && document.activeElement !== search) { e.preventDefault(); search.focus(); }
    });

    /* 頂欄選項卡：切換左側導航組（設計 / 模式 / 組件 / 資源） */
    $('.hdr__right').addEventListener('click', function (e) {
      var tab = e.target.closest('.hdr__tab');
      if (!tab) return;
      $$('.hdr__tab').forEach(function (t) { t.classList.toggle('is-active', t === tab); });
      var key = tab.dataset.tab;
      activeTab = key;
      var t = tabOf(key);
      if (!t.items.length) {
        paintNav('');
        refreshSpy();
        showToast('「' + key + '」頁籤在本設計稿中沒有畫板');
        return;
      }
      var first = t.items[0].page;
      if (tabKeyOfRoute(currentRoute()) !== key) {
        location.hash = '#/' + first;
      } else {
        paintNav('');
        refreshSpy();
      }
    });

    /* 色塊：hover 提示 + 點擊複製 */
    var content = $('#content');
    content.addEventListener('mouseover', function (e) {
      var el = e.target.closest('[data-hex]');
      if (el) showTip(el, el.dataset.hex);
    });
    content.addEventListener('mouseout', function (e) {
      if (e.target.closest('[data-hex]')) tipEl.classList.remove('is-show');
    });
    content.addEventListener('click', function (e) {
      if (onAcctClick(e)) return;   /* 帳號頁裡的切換 / 添加 / 操作項 */
      var el = e.target.closest('[data-hex]');
      if (!el) return;
      copy(el.dataset.hex.toUpperCase());
    });
    content.addEventListener('keydown', function (e) {
      if (e.key !== 'Enter' && e.key !== ' ') return;
      var el = e.target.closest('[data-hex]');
      if (!el) return;
      e.preventDefault();
      copy(el.dataset.hex.toUpperCase());
    });

    /* 回到頂部 + 滾動聯動（rAF 節流） */
    var toTop = $('#toTop');
    toTop.addEventListener('click', function () { scrollToY(0); });
    window.addEventListener('scroll', function () {
      toTop.classList.toggle('is-show', window.pageYOffset > 320);
      queueSpy();
    }, { passive: true });
    /* 視窗尺寸變了會走 zoom 等比縮放，臨界線的像素位置跟著變，要重算 */
    window.addEventListener('resize', queueSpy, { passive: true });
    window.addEventListener('load', queueSpy);
  }

  /* ============================ 版面自適應 ============================ */
  /* 版面是固定 1920 寬的設計稿。視窗不足 1920（例如 1920 螢幕扣掉直向滾動條、
     或 1440/1536 的筆電）時不做橫向滾動，而是整體等比縮小到剛好放得下。
     用 zoom 而非 transform：zoom 會改變版面尺寸，sticky / fixed / 文件高度
     都跟著縮放，不需要額外補償。 */
  var PAGE_W = 1920;
  function applyFit() {
    var w = document.documentElement.clientWidth || window.innerWidth;
    var fit = Math.min(1, w / PAGE_W);
    /* 只有真的需要縮小時才寫入，避免在 1920+ 時因縮放造成亞像素渲染差異 */
    if (fit < 0.999) {
      document.documentElement.style.setProperty('--fit', fit.toFixed(5));
    } else {
      document.documentElement.style.removeProperty('--fit');
    }
  }

  /* ============================ Banner 動圖 ============================ */
  /* 稿中 banner 那層叫「視頻」的動效素材，Figma API 只給得到靜態首幀，
     所以由 tools/gen_banner_video.py 用稿中素材合成一段無縫循環影片，
     放在 site/assets/img/banner-motion.webm / .mp4（播放邏輯見 applyBanner）。
     想換成設計師給的原始影片，直接覆蓋這兩個檔案即可，無需改程式碼。 */

  /* ============================ 深連結：?y=1200 ============================ */
  /* 讓 QA / 分享連結可以直接捲到指定位置（也方便驗證選單是否真的固定在畫面上）。 */
  function applyDeepLink() {
    var m = /[?&]y=(\d+)/.exec(location.search);
    if (!m) return;
    var y = parseInt(m[1], 10);
    setTimeout(function () { window.scrollTo(0, y); }, 40);
  }

  /* ============================ 啟動 ============================ */
  function init() {
    tipEl = document.createElement('div');
    tipEl.className = 'tip';
    toastEl = document.createElement('div');
    toastEl.className = 'toast';
    document.body.appendChild(tipEl);
    document.body.appendChild(toastEl);

    applyFit();
    window.addEventListener('resize', applyFit, { passive: true });
    window.addEventListener('orientationchange', applyFit, { passive: true });
    /* 巢狀容器（iframe / 分欄）改變尺寸時 window 不一定會收到 resize */
    if (window.ResizeObserver) new ResizeObserver(applyFit).observe(document.documentElement);

    renderHeader();
    renderNav();
    buildAcctPanel();
    /* 顏色系統的副標題原文（切走再切回時還原用）。
       banner-early.js 開機時可能已把 .banner__sub 換成目標路由的內容，所以優先讀
       它動手前快照下來的那份；沒有才退回讀 DOM。 */
    origSub = (window.CNEO_BANNER_STATIC && window.CNEO_BANNER_STATIC.sub) ||
      $('.banner__sub').textContent;
    render();
    bind();
    window.addEventListener('hashchange', render);
    /* 影片解碼／載入失敗（error 事件不冒泡，只能掛在元素上）→ 退回靜態底圖 */
    var vm = $('#bannerMotion');
    if (vm) vm.addEventListener('error', videoFailed);
    applyDeepLink();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
