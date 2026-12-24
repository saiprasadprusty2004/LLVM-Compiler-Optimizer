#pragma once
constexpr auto pageHead = R"HTML(<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline'">
<title>LLVM Optimizer · Run report</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f5f7f6;color:#142e33;font:15px/1.5 system-ui,sans-serif}
main,header>div{max-width:1120px;margin:auto;padding:32px 5%}header{background:#102f34;color:#fff;border-top:5px solid #36d1a5}
small,dt,h3{font:600 12px/1.4 ui-monospace,monospace;letter-spacing:.09em;text-transform:uppercase}
small{color:#85ecd3}header p{color:#b4cfcf;margin:0;overflow-wrap:anywhere}
h1{font-size:clamp(26px,5vw,42px);letter-spacing:-.04em;line-height:1.1;margin:18px 0 10px;overflow-wrap:anywhere}
h2{font-size:21px;letter-spacing:-.03em;margin:34px 0 12px}h3{color:#296267;margin:0 0 10px}p{color:#496268}
dl,.pair,.charts{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px;margin:0}
dl{grid-template-columns:repeat(3,minmax(0,1fr))}dl div,section,.scroll{background:#fff;border:1px solid #d7e2e0;border-radius:10px;overflow:auto}
dl div,section{padding:20px}dt{color:#576f75}dd{margin:4px 0 0;font-size:32px;font-weight:650;letter-spacing:-.035em}
table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;white-space:nowrap}
th,td{padding:12px 16px;text-align:right;border-bottom:1px solid #e1ebea}th{color:#50666b;background:#edf3f2;font-size:13px}
th:first-child,td:first-child{text-align:left}tr:last-child td{border:0}tr:hover td{background:#f6fbfa}
pre{margin:0;background:#102f34;color:#d2f4eb;border-radius:8px;max-height:480px;padding:14px;overflow:auto;font:13px/1.6 Consolas,monospace}
.pair section{padding:12px}strong{font-weight:650;color:#096d60}.error{color:#962d1d;padding:16px;background:#ffe9e3;white-space:pre-wrap}
.charts{grid-template-columns:repeat(3,minmax(0,1fr));margin:14px 0}
.bar{display:flex;justify-content:space-between;gap:8px;font-size:13px;margin:12px 0 4px;font-variant-numeric:tabular-nums}
.track{height:8px;background:#e4eeec;border-radius:6px}.fill{height:100%;border-radius:6px;background:#187c70}
footer{margin:28px 0 0;color:#61767b;font-size:13px}a{color:#126b63}
@media(max-width:760px){.charts,.pair{grid-template-columns:1fr}dl{gap:6px}dl div{padding:10px}dt{font-size:10px;letter-spacing:0}dd{font-size:24px}}
</style></head><body>)HTML";
