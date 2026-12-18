/*
 * 간단한 Pub/Sub 껍데기 (전역 EduEventBus)
 * 사용 예:
 *   const off = EduEventBus.on("topic", function (payload) { ... });
 *   EduEventBus.emit("topic", { a: 1 });
 *   off(); // 구독 해제
 */
(function (global) {
  "use strict";

  const listeners = {};

  global.EduEventBus = {
    on: function (topic, handler) {
      (listeners[topic] = listeners[topic] || []).push(handler);
      return function () {
        global.EduEventBus.off(topic, handler);
      };
    },
    off: function (topic, handler) {
      listeners[topic] = (listeners[topic] || []).filter(function (h) {
        return h !== handler;
      });
    },
    emit: function (topic, payload) {
      (listeners[topic] || []).slice().forEach(function (h) {
        try {
          h(payload);
        } catch (err) {
          console.error("[event-bus] handler error on '" + topic + "':", err);
        }
      });
    }
  };
})(window);
