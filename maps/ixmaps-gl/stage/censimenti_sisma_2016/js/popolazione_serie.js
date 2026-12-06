/**
 * Shared code of the population time-series maps 2002-2026
 * (sisma_2016_italia_popolazione_2002_2026_*.html).
 *
 * Needs data/popolazione_comuni_2002_2026_serie.js (var __POP_SERIE_2002_2026) loaded before,
 * and ixmaps-gl.
 *
 *   __popSerieRecords()          one object per comune: PROCOM, COMUNE, REGIONE, lat, lon, P2002..P2026
 *   __popSerieChoroRecords()     one object per 2024 polygon: PROCOM, COMUNE, P2002..P2026 and
 *                                C2002..C2026 = % change since the first year with a count
 *   __POP_YEARS                  [2002, ..., 2026]
 *   __POP_BATLOW_REV             8 batlow colours (Crameri), reversed: light = loss, dark = growth
 *   __POP_PCT_RANGES             class breaks for a % change
 *   __popSerieAggregationscale   pixel grid far out, single comuni close up
 *   __popSerieGeoref2024()       2024 comune polygons (position layer "comuni_2024")
 *   __popSerieMap(layers)        the map, with the base layers (regions, earthquake zone) under `layers`
 *   __popSerieYearControl(o)     year slider + play button in #year-control
 */
(function () {

    var S = window.__POP_SERIE_2002_2026;
    window.__POP_YEARS = S.years.slice();

    var __records = null;
    window.__popSerieRecords = function () {
        if (__records) return __records;
        __records = S.rows.map(function (row) {
            var o = {};
            S.fields.forEach(function (f, i) { o[f] = row[i]; });
            return o;
        });
        return __records;
    };

    // comuni merged after 01/01/2024 have no polygon of their own in the 2024 boundaries:
    // their values go on the predecessors' polygons
    var PRED_2024 = { 24128: [24044, 24103], 25075: [25070, 25002], 28108: [28022, 28098] };

    var __choro = null;
    window.__popSerieChoroRecords = function () {
        if (__choro) return __choro;
        __choro = [];
        __popSerieRecords().forEach(function (r) {
            var base = 0, y;
            for (y = 0; y < __POP_YEARS.length && !base; y++) base = r["P" + __POP_YEARS[y]];
            var o = { COMUNE: r.COMUNE };
            __POP_YEARS.forEach(function (year) {
                var p = r["P" + year];
                o["P" + year] = p;
                o["C" + year] = (p && base) ? Math.round((p / base - 1) * 1000) / 10 : 0;
            });
            (PRED_2024[r.PROCOM] || [r.PROCOM]).forEach(function (c) {
                __choro.push(Object.assign({ PROCOM: c }, o));
            });
        });
        return __choro;
    };

    window.__POP_BATLOW_REV = ["#faccfa", "#fdb1ab", "#e69858", "#a58b2c", "#627941", "#2c665d", "#124761", "#011959"];
    window.__POP_PCT_RANGES = [-100, -25, -15, -5, 0, 5, 15, 25, 300];

    window.__popSerieAggregationscale = [
        "1:1", "PROCOM",
        "1:100000", "10px",
        "1:2000000", "25px",
        "1:7000000", "REGIONE"
    ];

    window.__popSerieGeoref2024 = function () {
        return ixmaps.layer("comuni_2024", function (layer) {
            return layer
                .data({
                    url: "https://s3.eu-central-1.amazonaws.com/maps.ixmaps.com/Istat/comuni_2024/ondata_confini_amministrativi_api_v2_it_20240101_comuni.s.topo.json.gz",
                    type: "topojson"
                })
                .binding({ id: "pro_com", position: "geometry" })
                .type("FEATURES|NOLEGEND")
                .style({ colorscheme: ["none"], linecolor: "none", linewidth: "0.01" });
        });
    };

    // ---- base layers: Italian regions (white), earthquake zone 2016 ----
    var baseLayers = function () {
        var nuts2 = ixmaps.layer("nuts2", function (layer) {
            return layer
                .type("FEATURES|SILENT|LOCKED|NOLEGEND")
                .data({ url: "https://gisco-services.ec.europa.eu/distribution/v2/nuts/geojson/NUTS_RG_10M_2021_4326_LEVL_2.geojson", type: "geojson" })
                .binding({ id: "NUTS_ID" })
                .filter("WHERE CNTR_CODE = IT")
                .style({
                    colorscheme: ["white"], fillopacity: "1", linecolor: "#F7F6EF", linewidth: "2",
                    shadow: true, showdata: true, featurelower: "1:2000000", titlefield: "NUTS_NAME", name: "nuts2"
                });
        });
        var cratere = ixmaps.layer("cratere_sisma_2016", function (layer) {
            return layer
                .data({ url: "https://cdn.jsdelivr.net/gh/gjrichter/ixmaps-data@7bc0a88/by-project/sisma-2016-cratere/cratere_sisma_2016.geojson", type: "geojson" })
                .binding({ id: "istat", title: "name" })
                .type("FEATURE|NOLEGEND")
                .style({ colorscheme: ["none"], linecolor: "#e6550d", linewidth: "1", featureupper: "1:250000", name: "cratere_sisma_2016" });
        });
        var outline = ixmaps.layer("cratere_sisma_2016_outline", function (layer) {
            return layer
                .data({ url: "https://cdn.jsdelivr.net/gh/gjrichter/ixmaps-data@7bc0a88/by-project/sisma-2016-cratere/cratere_sisma_2016_outline.geojson", type: "geojson" })
                .type("FEATURE|SILENT|NOLEGEND")
                .style({ colorscheme: ["none"], linecolor: "#e6550d", linewidth: "3", name: "cratere_sisma_2016_outline" });
        });
        return { nuts2: nuts2, cratere: cratere, outline: outline };
    };

    // ?view=[lat,lng],zoom and ?legend=0 as on the other pages of this folder
    var params = new URLSearchParams(window.location.search);
    var view = { center: { lat: "42.30234655149951", lng: "13.987399620595363" }, zoom: "6.27681771091248" };
    if (params.get("view")) {
        var v = params.get("view"), ll = v.split("[")[1].split("]")[0].split(",");
        view = { center: { lat: ll[0], lng: ll[1] }, zoom: parseFloat(v.split(",")[2]) };
    }
    var legend = params.get("legend") === "0" ? 0 : "closed";

    /**
     * layers: { under: [themes drawn below the earthquake zone], over: [themes drawn above it] }
     *         view (optional): the page's start view { center: { lat, lng }, zoom }; ?view=... still wins
     */
    window.__popSerieMap = function (layers) {
        var b = baseLayers();
        var m = ixmaps.Map("map_div", {
            mapService: "leaflet_vt",
            mapType: "CartoDB - Positron",
            map: "../../maps/svg/maps/generic/mercator.svg",
            legend: legend,
            align: "left",
            mode: "pan",
            about: "test",
            search: "Italy"
        })
            .view(params.get("view") ? view : (layers.view || view))
            .options({
                featurescaling: "true",
                objectscaling: "true",
                normalSizeScale: "50000",
                dynamicScalePow: "3",
                flushChartDraw: "1000000",
                flushPaintShape: "1000000",
                basemapopacity: "0.5",
                hideOnPan: "false",
                freezeOnPan: "true"
            })
            .local("aggregated", "")
            .local("... creating theme ...", "...")
            .local("loading data ...", "scaricando dati ...")
            .require("https://d3js.org/d3.v3.min.js")
            .require("https://cdn.jsdelivr.net/gh/gjrichter/ixmaps-flat@master/usercharts/d3/arrow_chart.js")
            .attribution("powered by <a href=\"http://ixmaps.com\" target=\"_blank\">iXMaps</a>")
            .layer(b.nuts2);
        (layers.under || []).forEach(function (t) { m = m.layer(t); });
        m = m.layer(b.cratere).layer(b.outline);
        (layers.over || []).forEach(function (t) { m = m.layer(t); });
        return m;
    };

    /**
     * Year slider + play button, built into #year-control.
     * o: { from, to, start, interval (ms pause after a year is drawn), theme (id of the theme
     *      onYear redraws), onYear(year) }
     * Steps are driven by the draw: the next year starts once the theme has been drawn
     * (htmlgui_onDrawTheme), plus `interval`. While a year is being drawn, slider moves only
     * remember the latest year, so a fast drag doesn't queue up every year in between.
     */
    window.__popSerieYearControl = function (o) {
        var interval = o.interval != null ? o.interval : 100;
        var busy = false, queued = null, onDrawn = null, safety = null;

        // chain the page hook: called by the engine once per settled redraw, for every shown theme
        var prevHook = ixmaps.htmlgui_onDrawTheme;
        ixmaps.htmlgui_onDrawTheme = function (id) {
            if (typeof prevHook === "function") prevHook.apply(this, arguments);
            if (id === o.theme && onDrawn) { var cb = onDrawn; onDrawn = null; cb(); }
        };
        var request = function (year, done) {
            if (busy) { queued = { year: year, done: done }; return; }
            busy = true;
            label.textContent = year;
            var finish = function () {
                clearTimeout(safety);
                busy = false;
                if (queued) { var q = queued; queued = null; request(q.year, q.done); return; }
                if (done) done();
            };
            onDrawn = finish;
            safety = setTimeout(function () { if (onDrawn === finish) { onDrawn = null; finish(); } }, 5000);
            o.onYear(year);
        };

        var host = document.getElementById("year-control");
        if (!host) return;
        host.innerHTML =
            '<div class="year-row">' +
            '<button type="button" class="year-play" id="year-play" aria-label="Avvia animazione">&#9654;</button>' +
            '<input type="range" class="slider" id="year-slider" min="' + o.from + '" max="' + o.to + '" step="1" value="' + o.start + '" aria-label="Anno">' +
            '<span class="year-label" id="year-label">' + o.start + '</span>' +
            '</div>';
        var slider = document.getElementById("year-slider");
        var label = document.getElementById("year-label");
        var play = document.getElementById("year-play");
        var playing = false, timer = null;

        var stop = function () {
            playing = false;
            clearTimeout(timer);
            play.innerHTML = "&#9654;";
            play.setAttribute("aria-label", "Avvia animazione");
        };
        var step = function () {
            if (!playing) return;
            var y = parseInt(slider.value, 10) + 1;
            if (y > o.to) { stop(); return; }
            slider.value = y;
            request(y, function () { if (playing) timer = setTimeout(step, interval); });
        };
        slider.oninput = function () {
            stop();
            label.textContent = slider.value;
            request(parseInt(slider.value, 10));
        };
        play.onclick = function () {
            if (playing) { stop(); return; }
            playing = true;
            play.innerHTML = "&#10074;&#10074;";
            play.setAttribute("aria-label", "Ferma animazione");
            if (parseInt(slider.value, 10) >= o.to) {
                slider.value = o.from;
                request(o.from, function () { if (playing) timer = setTimeout(step, interval); });
            } else step();
        };
    };
})();
