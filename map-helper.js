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
   * @param {string} query - 搜索关键词
   */
  function getAmapWebUrl(query) {
    return 'https://uri.amap.com/search?keyword=' + encodeURIComponent(query);
  }

  /**
   * 构造高德 App scheme URL
   * @param {string} query - 搜索关键词
   */
  function getAmapAppUrl(query) {
    return 'androidamap://poi?sourceApplication=travel-food-guide&keywords=' + encodeURIComponent(query);
  }

  /**
   * 构造百度网页搜索 URL（备用）
   * @param {string} query - 搜索关键词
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
