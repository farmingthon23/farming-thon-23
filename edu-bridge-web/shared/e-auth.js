/*
 * E안 로그인·가입 화면 공통 동작 (비밀번호 보기 토글, 소리로 듣기, 빈칸 검사).
 *   [data-pwd-toggle="입력칸id"]       버튼. 누르면 해당 입력칸을 보이기/숨기기 한다.
 *   [data-speak="요소id"]              버튼. 해당 요소의 글을 브라우저 음성(speechSynthesis)으로 읽어 준다.
 *                                     지원하지 않는 브라우저에서는 버튼을 숨긴다. (서버로 아무것도 보내지 않는다)
 *   EduAuthUi.validateRequired(rules) rules: [{ id, errId, message }] → 빈 칸마다 오류 문구를 표시하고, 비어 있던 첫 칸으로 포커스를 옮긴다.
 *                                     모두 채워졌으면 true. 비밀번호 값은 저장하지 않는다.
 */
(function (global) {
  "use strict";

  function bindPasswordToggles() {
    var buttons = document.querySelectorAll("[data-pwd-toggle]");
    Array.prototype.forEach.call(buttons, function (btn) {
      var input = document.getElementById(btn.getAttribute("data-pwd-toggle"));
      if (!input) return;
      btn.setAttribute("aria-pressed", "false");
      btn.addEventListener("click", function () {
        var show = input.type === "password";
        input.type = show ? "text" : "password";
        btn.textContent = show ? "숨기기" : "보기";
        btn.setAttribute("aria-pressed", show ? "true" : "false");
      });
    });
  }

  function bindSpeak() {
    var buttons = document.querySelectorAll("[data-speak]");
    var supported = "speechSynthesis" in global && "SpeechSynthesisUtterance" in global;
    Array.prototype.forEach.call(buttons, function (btn) {
      if (!supported) {
        btn.hidden = true;
        return;
      }
      btn.addEventListener("click", function () {
        var target = document.getElementById(btn.getAttribute("data-speak"));
        if (!target) return;
        global.speechSynthesis.cancel();
        var utter = new global.SpeechSynthesisUtterance(target.textContent.replace(/\s+/g, " ").trim());
        utter.lang = "ko-KR";
        utter.rate = 0.9;
        global.speechSynthesis.speak(utter);
      });
    });
  }

  function validateRequired(rules) {
    var firstEmpty = null;
    rules.forEach(function (rule) {
      var input = document.getElementById(rule.id);
      var err = document.getElementById(rule.errId);
      var empty = !String(input.value || "").trim();
      err.textContent = empty ? rule.message : "";
      if (empty) input.setAttribute("aria-invalid", "true");
      else input.removeAttribute("aria-invalid");
      if (empty && !firstEmpty) firstEmpty = input;
    });
    if (firstEmpty) firstEmpty.focus();
    return !firstEmpty;
  }

  global.EduAuthUi = { validateRequired: validateRequired };
  bindPasswordToggles();
  bindSpeak();
})(window);
