# 店铺定位跳转功能 实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让用户点击城市详情页和菜品详情页中的店铺卡片时，跳转到高德地图查看店铺位置。

**Architecture:** 新增一个独立的 `map-helper.js` 工具文件，封装地图 URL 构造、设备检测和跳转回退逻辑。两个页面（city-detail.html、dish-detail.html）引入该脚本，并在 rest-card 渲染模板中添加 `onclick` 调用。无数据文件改动。

**Tech Stack:** 纯原生 JavaScript，无外部依赖。高德地图 URI API + 百度地图网页搜索作为备用。

---

### Task 1: 创建 map-helper.js 工具文件

**Files:**
- Create: `/workspace/travel-food-guide/map-helper.js`

- [ ] **Step 1: 创建 map-helper.js，包含设备检测、URL 构造和跳转逻辑**

```javascript
/**
 * map-helper.js
 * 店铺定位跳转工具 — 点击店铺卡片打开地图查看位置
 */
var MapHelper = (function() {
  'use strict';

  /**
   * 检测是否为移动端
   */
  function isMobile() {
    return /Android|iPhone|iPad|iPod|Mobile/i.test(navigator.userAgent);
  }

  /**
   * 构造高德网页搜索 URL
   * @param {string} query - 搜索关键词（已编码）
   */
  function getAmapWebUrl(query) {
    return 'https://uri.amap.com/search?keyword=' + encodeURIComponent(query);
  }

  /**
   * 构造高德 App scheme URL
   * @param {string} query - 搜索关键词（已编码）
   */
  function getAmapAppUrl(query) {
    return 'androidamap://poi?sourceApplication=travel-food-guide&keywords=' + encodeURIComponent(query);
  }

  /**
   * 构造百度网页搜索 URL（备用）
   * @param {string} query - 搜索关键词（已编码）
   */
  function getBaiduWebUrl(query) {
    return 'https://map.baidu.com/search/' + encodeURIComponent(query);
  }

  /**
   * 打开地图
   * @param {string} shopName - 店铺名称
   * @param {string} location - 位置信息（地址或城市名）
   */
  function openMap(shopName, location) {
    var query = shopName + ' ' + location;
    var fallbackTimer;
    var fallbackTriggered = false;

    if (isMobile()) {
      // 移动端：先尝试高德 App scheme
      var appUrl = getAmapAppUrl(query);
      var webUrl = getAmapWebUrl(query);

      // 设置回退定时器
      fallbackTimer = setTimeout(function() {
        if (!fallbackTriggered) {
          fallbackTriggered = true;
          window.open(webUrl, '_blank');
        }
      }, 1500);

      // 监听页面可见性，如果 App 成功接管则取消回退
      var visibilityHandler = function() {
        if (document.hidden) {
          clearTimeout(fallbackTimer);
          document.removeEventListener('visibilitychange', visibilityHandler);
        }
      };
      document.addEventListener('visibilitychange', visibilityHandler);

      // 尝试打开高德 App
      window.location.href = appUrl;
    } else {
      // 桌面端：直接打开高德网页搜索
      window.open(getAmapWebUrl(query), '_blank');
    }
  }

  return {
    isMobile: isMobile,
    openMap: openMap
  };
})();
```

- [ ] **Step 2: 验证文件语法**

Run: `node -c /workspace/travel-food-guide/map-helper.js`
Expected: 无错误输出（语法正确）

- [ ] **Step 3: Commit**

```bash
git add map-helper.js
git commit -m "feat: add map-helper.js for restaurant location navigation"
```

---

### Task 2: 修改 city-detail.html — 引入脚本、添加样式和点击事件

**Files:**
- Modify: `/workspace/travel-food-guide/city-detail.html`

- [ ] **Step 1: 在 CSS 中添加 rest-card 的可点击样式和 hover 导航图标**

在 `city-detail.html` 的 `</style>` 前（约第 102 行 `.btn-gold:hover` 之后）添加：

```css
    /* 店铺定位 */
    .rest-card { cursor: pointer; position: relative; }
    .rest-card::after {
      content: '';
      position: absolute;
      bottom: 0.6rem;
      right: 0.8rem;
      width: 14px;
      height: 14px;
      opacity: 0;
      transition: opacity 0.25s;
      background: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%23d4a574' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z'/%3E%3Ccircle cx='12' cy='10' r='3'/%3E%3C/svg%3E") no-repeat center;
      background-size: contain;
    }
    .rest-card:hover::after { opacity: 0.5; }
```

- [ ] **Step 2: 引入 map-helper.js 脚本**

在 `city-detail.html` 的 `</body>` 前、动态加载数据脚本的 `<script>` 之前，添加：

```html
  <script src="map-helper.js"></script>
```

- [ ] **Step 3: 修改 rest-card 渲染模板，添加 onclick 事件**

**第 280 行**（CITY_RESTAURANTS 直接渲染的模板）：
将：
```javascript
        restGrid.innerHTML = cityRestaurants.map(function(r, i) {
          return '<div class="rest-card"><div class="rest-rank">' + (i+1) + '</div><div class="rest-info"><span class="rest-tag">' + r.tag + '</span><h4>' + r.name + '</h4><div class="rest-desc">' + r.desc + '</div></div><div class="rest-rating"><div class="rest-stars">★★★★★</div>' + r.rating + '</div></div>';
        }).join('');
```
改为：
```javascript
        restGrid.innerHTML = cityRestaurants.map(function(r, i) {
          return '<div class="rest-card" onclick="MapHelper.openMap(\'' + r.name.replace(/'/g, "\\'") + '\', \'' + cityName.replace(/'/g, "\\'") + '\')"><div class="rest-rank">' + (i+1) + '</div><div class="rest-info"><span class="rest-tag">' + r.tag + '</span><h4>' + r.name + '</h4><div class="rest-desc">' + r.desc + '</div></div><div class="rest-rating"><div class="rest-stars">★★★★★</div>' + r.rating + '</div></div>';
        }).join('');
```

**第 296-298 行**（DISH_RESTAURANTS fallback 渲染的模板）：
将：
```javascript
          restGrid.innerHTML = allShops.slice(0, 10).map(function(r, i) {
            return '<div class="rest-card"><div class="rest-rank">' + (i+1) + '</div><div class="rest-info"><span class="rest-tag">' + r.tag + '</span><h4>' + r.name + '</h4><div class="rest-desc">' + r.desc + '</div></div><div class="rest-rating"><div class="rest-stars">★★★★★</div>' + r.rating + '</div></div>';
          }).join('');
```
改为：
```javascript
          restGrid.innerHTML = allShops.slice(0, 10).map(function(r, i) {
            var loc = r.address || cityName;
            return '<div class="rest-card" onclick="MapHelper.openMap(\'' + r.name.replace(/'/g, "\\'") + '\', \'' + loc.replace(/'/g, "\\'") + '\')"><div class="rest-rank">' + (i+1) + '</div><div class="rest-info"><span class="rest-tag">' + r.tag + '</span><h4>' + r.name + '</h4><div class="rest-desc">' + r.desc + '</div></div><div class="rest-rating"><div class="rest-stars">★★★★★</div>' + r.rating + '</div></div>';
          }).join('');
```

注意：fallback 路径中，店铺来自 `DISH_RESTAURANTS`，可能包含 `address` 字段，因此优先使用 `r.address`，否则用 `cityName`。

- [ ] **Step 4: 验证页面正常加载**

Run: 启动服务器后在浏览器打开 `http://localhost:8092/city-detail.html?province=hunan&idx=3`
Expected: 页面正常显示衡阳店铺列表，hover 卡片时右下角出现定位图标，点击卡片打开高德地图搜索页。

- [ ] **Step 5: Commit**

```bash
git add city-detail.html
git commit -m "feat: add location navigation to city-detail restaurant cards"
```

---

### Task 3: 修改 dish-detail.html — 引入脚本、添加样式和点击事件

**Files:**
- Modify: `/workspace/travel-food-guide/dish-detail.html`

- [ ] **Step 1: 在 CSS 中添加 rest-card 的可点击样式和 hover 导航图标**

在 `dish-detail.html` 的 `</style>` 前（约第 78 行 `.rest-rating .rest-stars` 之后）添加：

```css
    /* 店铺定位 */
    .rest-card { cursor: pointer; position: relative; }
    .rest-card::after {
      content: '';
      position: absolute;
      bottom: 0.6rem;
      right: 0.8rem;
      width: 14px;
      height: 14px;
      opacity: 0;
      transition: opacity 0.25s;
      background: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%23d4a574' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z'/%3E%3Ccircle cx='12' cy='10' r='3'/%3E%3C/svg%3E") no-repeat center;
      background-size: contain;
    }
    .rest-card:hover::after { opacity: 0.5; }
```

- [ ] **Step 2: 引入 map-helper.js 和 city-dishes.js（用于获取 cityName）**

dish-detail.html 已引入 `city-dishes.js`，确认其存在。在 `</body>` 前添加：

```html
  <script src="map-helper.js"></script>
```

- [ ] **Step 3: 修改 rest-card 渲染模板，添加 onclick 事件**

**第 287-291 行**（dish-detail 的 rest-card 渲染）：
将：
```javascript
      document.getElementById('restGrid').innerHTML = restaurants.map(function(r, i) {
        var addressHtml = r.address ? '<div style="font-size:0.72rem;color:#888;margin-top:0.2rem;">' + r.address + '</div>' : '';
        var sigHtml = r.sig ? '<div style="font-size:0.7rem;color:#a0a0a0;margin-top:0.15rem;">招牌: ' + r.sig + '</div>' : '';
        return '<div class="rest-card"><div class="rest-rank">' + (i+1) + '</div><div class="rest-info"><span class="rest-tag">' + r.tag + '</span><h4>' + r.name + '</h4><div class="rest-desc">' + r.desc + '</div>' + addressHtml + sigHtml + '</div><div class="rest-rating"><div class="rest-stars">★★★★★</div>' + r.rating + '</div></div>';
      }).join('');
```
改为：
```javascript
      document.getElementById('restGrid').innerHTML = restaurants.map(function(r, i) {
        var addressHtml = r.address ? '<div style="font-size:0.72rem;color:#888;margin-top:0.2rem;">' + r.address + '</div>' : '';
        var sigHtml = r.sig ? '<div style="font-size:0.7rem;color:#a0a0a0;margin-top:0.15rem;">招牌: ' + r.sig + '</div>' : '';
        var loc = r.address || cityName;
        var safeName = r.name.replace(/'/g, "\\'");
        var safeLoc = loc.replace(/'/g, "\\'");
        return '<div class="rest-card" onclick="MapHelper.openMap(\'' + safeName + '\', \'' + safeLoc + '\')"><div class="rest-rank">' + (i+1) + '</div><div class="rest-info"><span class="rest-tag">' + r.tag + '</span><h4>' + r.name + '</h4><div class="rest-desc">' + r.desc + '</div>' + addressHtml + sigHtml + '</div><div class="rest-rating"><div class="rest-stars">★★★★★</div>' + r.rating + '</div></div>';
      }).join('');
```

注意：`cityName` 变量在 dish-detail.html 的 `renderPage()` 函数中已存在（第 246 行 `var cityName = cityNames[p.idx] || cityNames[0];`）。

- [ ] **Step 4: 验证页面正常加载**

Run: 启动服务器后在浏览器打开 `http://localhost:8092/dish-detail.html?province=hunan&idx=3&dishIdx=0`
Expected: 页面正常显示衡阳鱼粉的代表店铺，hover 卡片时出现定位图标，点击卡片打开高德地图搜索页。

- [ ] **Step 5: Commit**

```bash
git add dish-detail.html
git commit -m "feat: add location navigation to dish-detail restaurant cards"
```

---

### Task 4: 端到端验证

**Files:** 无新文件改动

- [ ] **Step 1: 验证 city-detail.html 衡阳页面**

在浏览器打开 `http://localhost:8092/city-detail.html?province=hunan&idx=3`，验证：
1. 店铺卡片 hover 时右下角出现金色定位 pin 图标
2. 点击"紫竹林"卡片，新窗口打开高德地图搜索"紫竹林 衡阳"
3. 点击其他店铺卡片，同样正常跳转

- [ ] **Step 2: 验证 dish-detail.html 衡阳鱼粉页面**

在浏览器打开 `http://localhost:8092/dish-detail.html?province=hunan&idx=3&dishIdx=0`，验证：
1. 有 address 的店铺点击后搜索词包含地址
2. 无 address 的随机生成店铺点击后搜索词包含城市名

- [ ] **Step 3: 验证其他省份页面（抽样）**

在浏览器打开 `http://localhost:8092/city-detail.html?province=sichuan&idx=0`，验证成都店铺的跳转正常。

- [ ] **Step 4: 最终 Commit（如有修复）**

```bash
git add -A
git commit -m "fix: final adjustments from e2e testing"
```
