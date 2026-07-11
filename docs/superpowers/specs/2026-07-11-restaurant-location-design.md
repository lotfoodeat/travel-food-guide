# 店铺定位跳转功能设计文档

**日期**: 2026-07-11
**项目**: travel-food-guide（全国美食指南）
**状态**: 已批准

## 1. 背景与目标

当前网站的店铺卡片仅展示名称、标签、描述和评分，用户无法获取店铺位置信息。本功能为店铺卡片添加定位跳转能力：点击卡片即可打开地图应用查看店铺位置。

**目标**：
- 用户点击任意店铺卡片，直接跳转到地图应用中查看店铺位置
- 无需引入地图 SDK，无需查询经纬度，实现成本低
- 移动端优先打开高德 App，桌面端打开高德网页地图
- 若用户未安装地图 App，自动回退到高德网页搜索

## 2. 方案选择

**选定方案：关键词搜索跳转（方案 A）**

用 `店铺名 + 城市名`（若有 address 则用 `店铺名 + 地址`）构造地图搜索 URL，直接跳转。不预先查询经纬度。

**理由**：
- 高德地图 POI 搜索能力足够精确，绝大多数店铺能直接匹配
- 无需 API Key、无需批量查询脚本、无需维护经纬度数据
- city-restaurants.js 和 dish-restaurants.js 均无需修改数据结构

## 3. 技术设计

### 3.1 地图 URL 构造

```
移动端高德 App:     androidamap://poi?sourceApplication=travel-food-guide&keywords={query}
高德网页地图（桌面）: https://uri.amap.com/search?keyword={query}
百度网页地图（备用）:  https://map.baidu.com/search/{query}
```

`query` 的构造规则：
- 有 address 的店铺（来自 dish-restaurants.js）：`店铺名 + " " + address`
- 无 address 的店铺（来自 city-restaurants.js）：`店铺名 + " " + cityName`

`query` 需要 `encodeURIComponent()` 编码。

### 3.2 设备检测与回退

```
1. 检测是否为移动端（通过 navigator.userAgent）
2. 移动端：尝试打开高德 App scheme（androidamap://）
3. 若 scheme 打开失败（App 未安装），回退到高德网页搜索
4. 若高德网页也失败，回退到百度网页搜索
5. 桌面端：直接打开高德网页搜索
```

回退机制：通过设置一个定时器（约 1.5 秒），若 App scheme 触发后页面未隐藏（未被 App 接管），则自动跳转到网页版。

### 3.3 新增文件：map-helper.js

封装地图相关逻辑的工具文件，包含：

```
function getMapUrl(shopName, location)    — 构造地图 URL
function isMobile()                        — 检测移动端
function openMap(shopName, location)       — 执行跳转（含回退逻辑）
```

两个页面（city-detail.html、dish-detail.html）通过 `<script src="map-helper.js">` 引入。

### 3.4 交互改动

**city-detail.html 和 dish-detail.html 的 rest-card**：

- 卡片变为可点击（`cursor: pointer`）
- 卡片增加 `onclick` 事件，调用 `openMap(shopName, location)`
- hover 时显示导航图标提示（右下角出现一个定位 pin 图标，使用 CSS ::after 伪元素或 inline SVG）
- 保持现有的排名、标签、名称、描述、评分展示不变

**样式变更**：

```css
.rest-card { cursor: pointer; }
.rest-card:hover::after {
  content: '📍';  /* 或使用 inline SVG 定位图标 */
  position: absolute;
  bottom: 0.5rem;
  right: 0.5rem;
  opacity: 0.6;
  font-size: 0.9rem;
}
```

## 4. 影响范围

| 文件 | 改动类型 | 说明 |
|------|----------|------|
| `map-helper.js` | **新增** | 地图 URL 构造与跳转工具函数 |
| `city-detail.html` | 修改 | 引入 map-helper.js，rest-card 添加点击事件和 hover 样式 |
| `dish-detail.html` | 修改 | 同上 |
| `city-restaurants.js` | 不变 | 无需修改 |
| `dish-restaurants.js` | 不变 | 无需修改 |
| `data/*.json` | 不变 | 无需修改 |

## 5. 不做的事情

- 不引入高德/百度/腾讯地图 JS SDK
- 不查询经纬度数据
- 不修改现有数据文件结构
- 不在页面内嵌入交互地图
