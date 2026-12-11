/* Degree Days - one city */
(function () {
  "use strict";
  var DD = window.DD;
  var slug = new URLSearchParams(location.search).get("city");

  function lineChart(host, series) {
    var w = Math.max(300, host.clientWidth || 340), h = 260, padL = 34, padR = 10, padT = 12, padB = 26;
    var vals = [];
    series.forEach(function (p) { if (p.tmax !== null) vals.push(p.tmax); if (p.normal_tmax !== null) vals.push(p.normal_tmax); });
    if (!vals.length) { host.innerHTML = '<p class="empty">No temperature data in this window.</p>'; return; }
    var lo = Math.min.apply(null, vals) - 1, hi = Math.max.apply(null, vals) + 1;
    var span = Math.max(1, hi - lo);
    var x = function (i) { return padL + (i / Math.max(1, series.length - 1)) * (w - padL - padR); };
    var y = function (v) { return padT + (1 - (v - lo) / span) * (h - padT - padB); };
    var parts = ['<svg viewBox="0 0 ' + w + " " + h + '" role="img" aria-label="Daily maximum against normal">'];
    [lo, (lo + hi) / 2, hi].forEach(function (v) {
      parts.push('<line x1="' + padL + '" y1="' + y(v) + '" x2="' + (w - padR) + '" y2="' + y(v) + '" stroke="#eceff3"/>');
      parts.push('<text x="4" y="' + (y(v) + 4) + '" font-size="10" fill="#5b6672">' + v.toFixed(0) + "\u00b0</text>");
    });
    var bandPts = [], normPts = [], obsPts = [];
    series.forEach(function (p, i) {
      if (p.normal_tmax !== null && p.normal_tmax !== undefined) normPts.push(x(i) + "," + y(p.normal_tmax));
      if (p.tmax !== null && p.tmax !== undefined) obsPts.push(x(i) + "," + y(p.tmax));
    });
    series.forEach(function (p, i) {
      if (p.normal_tmax === null || p.normal_tmax === undefined) return;
      bandPts.push([x(i), y(p.normal_tmax)]);
    });
    if (bandPts.length) {
      var area = bandPts.map(function (p, i) { return (i ? "L" : "M") + p[0] + "," + p[1]; }).join(" ");
      area += " L" + bandPts[bandPts.length - 1][0] + "," + (h - padB) + " L" + bandPts[0][0] + "," + (h - padB) + " Z";
      parts.push('<path d="' + area + '" fill="#eef2f6"/>');
    }
    if (normPts.length) parts.push('<polyline points="' + normPts.join(" ") + '" fill="none" stroke="#9aa6b2" stroke-width="1.5" stroke-dasharray="4 3"/>');
    if (obsPts.length) parts.push('<polyline points="' + obsPts.join(" ") + '" fill="none" stroke="#141a21" stroke-width="2"/>');
    [0, Math.floor(series.length / 2), series.length - 1].forEach(function (i) {
      if (series[i]) parts.push('<text x="' + x(i) + '" y="' + (h - 8) + '" font-size="10" fill="#5b6672" text-anchor="middle">' + DD.day(series[i].date) + "</text>");
    });
    parts.push("</svg>");
    host.innerHTML = parts.join("");
  }

  function rainChart(host, series) {
    var w = Math.max(300, host.clientWidth || 340), h = 140, padL = 28, padR = 8, padT = 10, padB = 20;
    var max = Math.max.apply(null, series.map(function (p) { return p.precip || 0; }).concat([1]));
    var bw = (w - padL - padR) / Math.max(1, series.length);
    var parts = ['<svg viewBox="0 0 ' + w + " " + h + '" role="img" aria-label="Daily rainfall">'];
    parts.push('<text x="4" y="12" font-size="10" fill="#5b6672">' + max.toFixed(0) + " mm</text>");
    series.forEach(function (p, i) {
      var v = p.precip || 0;
      var bh = v / max * (h - padT - padB);
      if (bh > 0.4) parts.push('<rect x="' + (padL + i * bw + 1) + '" y="' + (h - padB - bh) + '" width="' + Math.max(1, bw - 2) + '" height="' + bh + '" fill="#1f5f8b" rx="1"/>');
    });
    parts.push('<line x1="' + padL + '" y1="' + (h - padB) + '" x2="' + (w - padR) + '" y2="' + (h - padB) + '" stroke="#dde3e9"/>');
    parts.push("</svg>");
    host.innerHTML = parts.join("");
  }

  Promise.all([DD.getJSON("data/summary.json"), DD.getJSON("data/runs.json")]).then(function (res) {
    var summary = res[0];
    var runs = (res[1] && res[1].runs) || [];
    var city = (summary.cities || []).filter(function (c) { return c.slug === slug; })[0];
    if (!city) {
      document.getElementById("cityname").textContent = "City not found";
      document.getElementById("meta").innerHTML = 'Pick a city from <a href="index.html">the list</a>.';
      return;
    }
    document.title = city.name + ": Degree Days";
    document.getElementById("cityname").textContent = city.name;
    document.getElementById("meta").innerHTML = DD.esc(city.state) + " &middot; window <b>" + DD.day(summary.window.start) + " &ndash; " + DD.day(summary.window.end) +
      "</b> &middot; last scan <b>" + DD.stamp(summary.generated_at) + "</b> &middot; " + (runs.length ? runs[runs.length - 1].days_read + " city-days read" : "");
    var boxes = [
      [DD.signed(city.tmax_anomaly, 1, "\u00b0"), "vs normal", true],
      [city.rain_pct === null ? "-" : Math.round(city.rain_pct) + "%", "of normal rain", false],
      [DD.fmt(city.cdd, 0), "cooling days", false],
      [city.hot_days === null ? "-" : city.hot_days, "days at 35\u00b0C+", false]
    ];
    document.getElementById("stats").innerHTML = boxes.map(function (b) {
      return '<div class="s"><div class="n">' + b[0] + '</div><div class="l">' + b[1] + "</div></div>";
    }).join("");
    lineChart(document.getElementById("chart"), city.series);
    rainChart(document.getElementById("rain"), city.series);
    var rows = [
      ["Mean daily maximum", DD.fmt(city.mean_tmax, 1, "\u00b0C")],
      ["Normal for the same dates", DD.fmt(city.normal_tmax, 1, "\u00b0C")],
      ["Anomaly", DD.signed(city.tmax_anomaly, 1, "\u00b0C") + " &middot; " + DD.esc(city.band)],
      ["Rain in the window", DD.fmt(city.rain_mm, 1, " mm")],
      ["Normal rain for the same dates", DD.fmt(city.normal_rain_mm, 1, " mm")],
      ["Rain against normal", city.rain_pct === null ? '<span class="dash">- (no baseline)</span>' : Math.round(city.rain_pct) + "% &middot; " + DD.esc(city.rain_band)],
      ["Cooling days (base 24\u00b0C)", DD.fmt(city.cdd, 1) + " against a normal of " + DD.fmt(city.normal_cdd, 1)],
      ["Days at or above 35\u00b0C", city.hot_days === null ? "-" : city.hot_days],
      ["Days with at least 1 mm", city.wet_days === null ? "-" : city.wet_days],
      ["Days used from the window", city.days_with_temp + " of " + city.days]
    ];
    document.querySelector("#detail tbody").innerHTML = rows.map(function (r) {
      return '<tr><td>' + r[0] + '</td><td class="num">' + r[1] + "</td></tr>";
    }).join("");
  }).catch(function (err) {
    document.getElementById("cityname").textContent = "Could not load";
    document.getElementById("meta").textContent = err.message;
  });
})();
