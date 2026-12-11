(function () {
  "use strict";
  var DD = window.DD;
  DD.getJSON("data/summary.json").then(function (s) {
    var b = s.baseline || {};
    document.getElementById("meta").innerHTML = "Baseline <b>" + DD.esc(b.start || "-") + " &ndash; " + DD.esc(b.end || "-") +
      "</b> &middot; summary built <b>" + DD.stamp(s.generated_at) + "</b>";
  }).catch(function () {});
})();
