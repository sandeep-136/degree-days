/* Degree Days - shared helpers plus the overview page */
(function () {
  "use strict";
  var DD = {};
  window.DD = DD;

  DD.getJSON = function (path) {
    return fetch(path, { cache: "no-store" }).then(function (r) {
      if (!r.ok) throw new Error(path + " " + r.status);
      return r.json();
    });
  };
  DD.esc = function (s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  };
  DD.fmt = function (v, digits, suffix) {
    if (v === null || v === undefined || isNaN(v)) return '<span class="dash">-</span>';
    return Number(v).toFixed(digits === undefined ? 1 : digits) + (suffix || "");
  };
  DD.signed = function (v, digits, suffix) {
    if (v === null || v === undefined || isNaN(v)) return '<span class="dash">-</span>';
    var n = Number(v);
    var cls = n > 0 ? "warm" : (n < 0 ? "cool" : "");
    var sign = n > 0 ? "+" : "";
    return '<span class="' + cls + '">' + sign + n.toFixed(digits === undefined ? 1 : digits) + (suffix || "") + "</span>";
  };
  DD.stamp = function (iso) {
    var d = new Date(iso);
    if (isNaN(d.getTime())) return "-";
    return d.toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" }) + ", " +
      d.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" }) + " IST";
  };
  DD.day = function (iso) {
    var d = new Date(iso + "T00:00:00+05:30");
    if (isNaN(d.getTime())) return iso;
    return d.toLocaleDateString("en-IN", { day: "numeric", month: "short" });
  };

  /* A horizontal bar chart of one value per city, built from DOM rows so the
     labels stay at real text size on a phone instead of scaling down with an SVG. */
  DD.barChart = function (host, rows, opts) {
    opts = opts || {};
    var max = Math.max.apply(null, rows.map(function (r) { return Math.abs(r.value || 0); }).concat([0.1]));
    host.innerHTML = rows.map(function (r) {
      var v = r.value;
      var pct = (v === null || v === undefined) ? 0 : Math.min(50, Math.abs(v) / max * 50);
      var colour = opts.colour ? opts.colour(v) : (v > 0 ? "#b4441f" : "#1f5f8b");
      var style = v >= 0
        ? "left:50%;width:" + pct + "%;background:" + colour
        : "right:50%;width:" + pct + "%;background:" + colour;
      var label = r.display === undefined ? (v === null || v === undefined ? "-" : (v > 0 ? "+" : "") + v.toFixed(1)) : r.display;
      return '<button class="brow" type="button" data-slug="' + DD.esc(r.slug || "") + '">' +
        '<span class="blabel">' + DD.esc(r.label) + "</span>" +
        '<span class="btrack"><i class="bfill" style="' + style + '"></i></span>' +
        '<span class="bval">' + DD.esc(label) + "</span></button>";
    }).join("");
    Array.prototype.forEach.call(host.querySelectorAll(".brow"), function (b) {
      b.addEventListener("click", function () {
        var slug = b.getAttribute("data-slug");
        if (slug) window.location.href = "city.html?city=" + encodeURIComponent(slug);
      });
    });
  };

  if (!document.getElementById("stats") || !document.getElementById("chart")) return;
  if (document.body.getAttribute("data-page") === "city") return;

  var sortKey = "tmax_anomaly";

  function renderStats(summary) {
    var cities = summary.cities || [];
    var warmer = cities.filter(function (c) { return c.tmax_anomaly !== null && c.tmax_anomaly >= 1; }).length;
    var drier = cities.filter(function (c) { return c.rain_pct !== null && c.rain_pct < 80; }).length;
    var withData = cities.filter(function (c) { return c.days_with_temp > 0; }).length;
    var boxes = [
      [cities.length, "cities tracked"],
      [withData, "with a full window"],
      [warmer, "more than 1\u00b0C warmer"],
      [drier, "drier than 80% of normal"]
    ];
    document.getElementById("stats").innerHTML = boxes.map(function (b) {
      return '<div class="s"><div class="n">' + b[0] + '</div><div class="l">' + b[1] + "</div></div>";
    }).join("");
  }

  function renderMeta(summary) {
    var runs = summary.__runs || [];
    var last = runs.length ? runs[runs.length - 1] : null;
    document.getElementById("meta").innerHTML = "Window <b>" + DD.day(summary.window.start) + " &ndash; " + DD.day(summary.window.end) +
      "</b> (" + summary.window.days + " days) &middot; last scan <b>" + DD.stamp(summary.generated_at) + "</b>" +
      (last ? " &middot; " + last.days_read + " city-days read" : "");
  }

  function rowsFor(cities) {
    var rows = cities.map(function (c) {
      var value = c[sortKey];
      var display;
      if (sortKey === "rain_pct") display = value === null ? "-" : Math.round(value) + "%";
      else if (sortKey === "cdd_pct") display = value === null ? "-" : Math.round(value) + "%";
      else display = value === null ? "-" : (value > 0 ? "+" : "") + value.toFixed(1) + "\u00b0";
      return { label: c.name, value: value, display: display, slug: c.slug };
    });
    var withVal = rows.filter(function (r) { return r.value !== null && r.value !== undefined; });
    var without = rows.filter(function (r) { return r.value === null || r.value === undefined; });
    withVal.sort(function (a, b) { return b.value - a.value; });
    return withVal.concat(without);
  }

  function renderChart(cities) {
    var rows = rowsFor(cities);
    DD.barChart(document.getElementById("chart"), rows, {
      label: "Cities ranked by " + sortKey,
      colour: function (v) {
        if (sortKey === "rain_pct") return v < 80 ? "#b4441f" : (v > 120 ? "#1f5f8b" : "#7a838c");
        if (sortKey === "cdd_pct") return v > 100 ? "#b4441f" : "#7a838c";
        return v > 0 ? "#b4441f" : "#1f5f8b";
      }
    });
  }

  function renderTable(cities) {
    var body = document.querySelector("#table tbody");
    body.innerHTML = cities.map(function (c) {
      return "<tr>" +
        '<td><a href="city.html?city=' + encodeURIComponent(c.slug) + '">' + DD.esc(c.name) + "</a><br><span class=\"dash\" style=\"font-size:12px\">" + DD.esc(c.state) + "</span></td>" +
        '<td class="num">' + DD.fmt(c.mean_tmax, 1, "\u00b0") + "</td>" +
        '<td class="num">' + DD.fmt(c.normal_tmax, 1, "\u00b0") + "</td>" +
        '<td class="num">' + DD.signed(c.tmax_anomaly, 1, "\u00b0") + "</td>" +
        '<td class="num">' + (c.rain_pct === null ? '<span class="dash">-</span>' : Math.round(c.rain_pct) + "%") + "</td>" +
        '<td class="num">' + DD.fmt(c.cdd, 0) + " / " + DD.fmt(c.normal_cdd, 0) + "</td>" +
        '<td class="num">' + (c.hot_days === null ? '<span class="dash">-</span>' : c.hot_days) + "</td>" +
        "</tr>";
    }).join("");
  }

  function renderLog(runs) {
    var list = (runs || []).slice().reverse().slice(0, 8);
    document.getElementById("log").innerHTML = list.length ? list.map(function (r) {
      var errs = (r.errors || []).length;
      return "<li><span>" + DD.stamp(r.at) + "</span><span>" + r.cities + " cities &middot; " + r.days_read + " city-days</span>" +
        (errs ? '<span class="err">' + errs + " error" + (errs > 1 ? "s" : "") + "</span>" : "<span>no errors</span>") + "</li>";
    }).join("") : "<li>No runs recorded yet</li>";
  }

  function sortedBy(key, cities) {
    var copy = cities.slice();
    if (key === "rain_pct") copy.sort(function (a, b) { return (a.rain_pct === null ? 1e9 : a.rain_pct) - (b.rain_pct === null ? 1e9 : b.rain_pct); });
    else if (key === "cdd_pct") copy.sort(function (a, b) { return (b.cdd_pct === null ? -1e9 : b.cdd_pct) - (a.cdd_pct === null ? -1e9 : a.cdd_pct); });
    else copy.sort(function (a, b) { return (b.tmax_anomaly === null ? -1e9 : b.tmax_anomaly) - (a.tmax_anomaly === null ? -1e9 : a.tmax_anomaly); });
    return copy;
  }

  Promise.all([DD.getJSON("data/summary.json"), DD.getJSON("data/runs.json")]).then(function (res) {
    var summary = res[0];
    summary.__runs = (res[1] && res[1].runs) || [];
    renderMeta(summary);
    renderStats(summary);
    renderChart(summary.cities);
    renderTable(sortedBy("tmax_anomaly", summary.cities));
    renderLog(summary.__runs);
    document.querySelectorAll("#sortseg button").forEach(function (b) {
      b.addEventListener("click", function () {
        sortKey = b.getAttribute("data-sort");
        document.querySelectorAll("#sortseg button").forEach(function (o) {
          o.setAttribute("aria-pressed", o === b ? "true" : "false");
        });
        renderChart(summary.cities);
      });
    });
  }).catch(function (err) {
    document.getElementById("meta").textContent = "Could not load the scan data (" + err.message + ").";
    document.getElementById("table").style.display = "none";
    document.getElementById("chart").innerHTML = '<p class="empty">The dashboard reads JSON files written by the scheduled job, and they did not load.</p>';
  });
})();
