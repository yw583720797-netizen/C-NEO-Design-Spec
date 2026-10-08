/* ==========================================================================
   C-NEO Design — 內容資料
   全部文案、色值、尺寸均取自 Figma「7颜色系统」節點樹，未經改寫。
   ========================================================================== */
window.CNEO = (function () {
  'use strict';

  /* ---------------- 頂欄選項卡 ---------------- */
  var headerTabs = ['設計', '模式', '組件', '資源'];

  /* ---------------- 左側導航（順序與文案同稿） ---------------- */
  var nav = [
    { id: 'overview', label: '總覽', page: 'overview' },
    { id: 'principle', label: '設計原則', page: 'principle' },
    { id: 'ux', label: 'C-NEO UX設計准則', page: 'ux', children: ['產品氣質', '全局設計原則', 'C-NEO 設計准則', 'C-NEO 設計指南'] },
    { id: 'consistency', label: '產品體驗一致性規范', page: 'consistency', children: ['通用視覺', '導航', '數據錄入', '數據展示', '反饋'] },
    { id: 'frame', label: '框架', page: 'frame', children: ['柵格', '布局', '層級'] },
    { id: 'layout', label: '板式', page: 'layout', children: ['通欄布局樣式', '多列布局樣式', '卡片布局樣式'] },
    { id: 'space', label: '間距', page: 'space', children: ['間距規則', '間距尺度表', '間距類型'] },
    { id: 'color', label: '顏色系統', page: 'color', current: true, children: ['設計原則', '色板'] },
    { id: 'type', label: '字體', page: 'type', children: ['設計原則', '字體設置', '設計用字', '回退邏輯', '無障礙'] },
    { id: 'icon', label: '圖標', page: 'icon', children: ['設計原則', '繪制規則', '尺寸', '圖標用色', '圖標展示'] },
    { id: 'illustration', label: '插畫', page: 'illustration', children: ['設計原則', '色彩規范', '插畫設計', '使用場景'] },
    { id: 'chart', label: '圖表可視化', page: 'chart', children: ['設計原則', '色彩原則', '布局樣式', '圖表總覽', '構成', '比較/趨勢', '聯系', '分布'] },
    { id: 'motion', label: '動效', page: 'motion', children: ['設計原則', '組件動效規則', '加載動效類型'] },
    { id: 'model', label: '模型通用規范', page: 'model', children: ['設計原則', '基本要求', '幾何體規范', '材質與貼圖規范', '命名與層級規范', '性能優化指標'] },
    { id: 'ue', label: 'UE平台模型規范', page: 'ue', children: ['設計原則', 'UE模型規范', 'UE平台模型分級交付標准', 'L1體塊級', 'L2外觀級', 'L3標准級', 'L4特寫級', 'L5仿真級'] },
    { id: 'web3d', label: 'WEB-3D模型規范', page: 'web3d', children: ['設計原則', 'WEB-3D模型執行規范', 'WEB-3D模型分級交付...', 'L1體塊級', 'L2外觀級', 'L3標准級', 'L4特寫級', 'L5級超寫實級'] },
    { id: 'loading', label: '加載', page: 'loading', children: ['通用加載', '骨架屏加載', '加載策略'] },
    { id: 'copywriting', label: '文案', page: 'copywriting', children: ['通用原則', '專業准確', '簡潔易懂', '積極友好', '一致熟悉', '標點符號', '詞表', '數據格式'] }
  ];

  /* ---------------- 顏色系統 頁面資料 ---------------- */
  var primary = {
    hex: '#22B4B3',
    name: 'C-NEO 青11',
    hsb: 'HSB 180  81  71',
    product: 'C-NEO  Design',
    version: 'V1.0',
    family: 'Primary Color',
    /* Group 17 / Frame 26 · 261×38 色帶，自上而下 */
    strip: ['#3E9B4F', '#EF5F00', '#DC3E42', '#17EE91', '#7DE0CB', '#FFDC00', '#FFBA18', '#B0E64C', '#74DAF8']
  };

  /* Group 18 · 疊加在介面示意圖上的 4 張色卡 */
  var overlays = [
    { hex: '#22B4B3', name: 'C-NEO青', tag: '青11', x: 805, y: 130, w: 332, h: 189, tagRight: false },
    { hex: '#17EE91', name: 'C-NEO綠', tag: '綠 10', x: 736, y: 384, w: 283, h: 110, tagRight: true },
    { hex: '#646464', name: '二級文本', tag: '灰色11', x: 63, y: 387, w: 283, h: 110, tagRight: true },
    { hex: '#202020', name: '一級文本', tag: '灰色12', x: 249, y: 541, w: 288, h: 110, tagRight: true }
  ];

  /* 三種展示順序 */
  var category20 = ['#00B98D', '#00C2CE', '#23A3FF', '#5579FB', '#9B64F6', '#D666F2', '#F26BA4', '#F25059', '#FA6C1C', '#ABADAF',
    '#3E9B4F', '#EF5F00', '#DC3E42', '#17EE91', '#7DE0CB', '#FFDC00', '#FFBA18', '#B0E64C', '#74DAF8', '#ABADAF'];

  var emphasis7 = ['#22B4B3', '#F0F0F3', '#E0E1E6', '#CDCED6', '#B9BBC6', '#8B8D98', '#80838D'];

  var monohue7 = ['#22B4B3', '#3BCDCC', '#51D3D1', '#67D8D7', '#7DDEDD', '#92E3E2', '#A8E9E8'];

  var functional10 = ['#00B98D', '#00C2CE', '#23A3FF', '#5579FB', '#9B64F6', '#D666F2', '#F26BA4', '#F25059', '#FA6C1C', '#ABADAF'];

  /* Group 23 / 24 · 19 階色階 */
  var cyan19 = ['#E9F9F9', '#D4F4F4', '#BDEEEE', '#A8E9E8', '#92E3E2', '#7DDEDD', '#67D8D7', '#51D3D1', '#3BCDCC', '#26C8C6',
    '#22B4B3', '#1EA09E', '#1B8C8B', '#177877', '#136463', '#0F504F', '#0B3C3C', '#082828', '#041414'];

  var green19 = ['#E7FDF4', '#D1FCE9', '#B9FADE', '#A2F8D3', '#8BF6C8', '#74F5BD', '#5CF3B2', '#45F1A7', '#2EF09C', '#17EE91',
    '#15D783', '#12BE74', '#10A766', '#0E8F57', '#0C7749', '#095F3A', '#07482C', '#05301D', '#02180F'];

  /* 頁面文案 */
  var copy = {
    title: '颜色系统',
    intro: '顏色是用戶感知界面內容及產品特性的直觀方式和媒介，合理且和諧的顏色搭配能夠提高界面的可用性，為我們的界面帶來統一且可識別的一致性，提升用戶體驗和感知。\n\nC-NEO Design 系統采用安全感和專業性並存的青綠做為主色，並采用有梯度的字體顏色，讓整體界面更加有質感。',
    principleTitle: '設計原則',
    paletteTitle: '色板',
    basicTitle: '1. 基礎色版',
    basicDesc: '基礎色板包含了我們在搭建界面中最常用到的顏色。\n如黑色的灰階用於界面中不同場景和組件的字體用色，能用顏色區分內容層級和重要級別。',
    caption: '中文版頁面',
    categoryTitle: '2. 分類色版',
    categoryDesc: '分類色板以這些顏色分類，顏色本身不代表其他含義。提供 20 種顏色，依次使用。超過 10 種，再依次循環使用。',
    orderTitle: '普通色彩展示順序',
    orderDesc: '超過 20 條顏色重復使用。',
    emphasisTitle: '重點強調色展示順序',
    emphasisDesc: '適用於需突出某一項數據的情況，超過 7 條數據灰色部分重復。',
    monohueTitle: '同色系展示',
    monohueDesc: '適用於數據小於 7 條，希望色調保持統一的情況。',
    functionalTitle: '功能色展示',
    functionalDesc: '根據具體狀態選用色彩。',
    allTitle: '3. 全部色板',
    allDesc: '基礎色板共計 422 個顏色，包含 多個主色以及衍生色。\n基本可以滿足中後台設計中對於顏色的需求，如果以下的色板還不能滿足一些特定的使用場景，可以結合透明度的推薦值，輸出顏色。',
    prevPage: '間距',
    nextPage: '字體'
  };

  return {
    headerTabs: headerTabs,
    nav: nav,
    copy: copy,
    colors: {
      primary: primary,
      overlays: overlays,
      category20: category20,
      emphasis7: emphasis7,
      monohue7: monohue7,
      functional10: functional10,
      cyan19: cyan19,
      green19: green19
    }
  };
})();
