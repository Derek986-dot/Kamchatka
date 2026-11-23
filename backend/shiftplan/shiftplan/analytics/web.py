"""Small local HTTP API and operator dashboard for the analytics pilot."""
import json
import mimetypes
import os
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from .protocol import ConflictError, ProtocolStore, event_contract

HTML = """<!doctype html><html lang='ru'><meta charset='utf-8'><title>Смена — разбор</title>
<style>body{font:15px system-ui;margin:0;color:#15202b}header{padding:16px 24px;background:#17324d;color:white}main{display:grid;grid-template-columns:280px 1fr;gap:16px;padding:16px}.card{border:1px solid #d7dee5;border-radius:8px;padding:12px;margin-bottom:10px}.event{cursor:pointer}.event:hover{background:#eef6ff}.map{height:280px;background:#edf2f5;border-radius:8px;position:relative;color:#607080}.map span{position:absolute;inset:15px}.gps{color:#1261a0}.gap{color:#a44}.plan{color:#286b35}button{padding:7px 12px}</style>
<header><h2 id='title'>Смена</h2><span id='state'></span></header><main><aside><div class='card'><b>Очередь разбора</b><div id='events'></div></div></aside><section><div class='card'><h3>Сводка</h3><pre id='summary'></pre></div><div class='map'>Карта GPS и плана (локальный пилот)</div><div class='card'><h3 id='selected'>Выберите эпизод</h3><pre id='detail'></pre><button id='confirm' hidden>Подтвердить</button></div></section></main>
<script>const id=decodeURIComponent(location.pathname.slice(location.pathname.indexOf('/dashboard/')+10));let data;async function load(){let r=await fetch('/shifts/'+id+'/analysis');data=await r.json();title.textContent='Смена '+data.shift_id;summary.textContent=JSON.stringify(data.summary||{},null,2);state.textContent=(data.protocol?'Протокол v'+data.protocol.version:'Открытый разбор');events.innerHTML='';document.querySelector('.map').innerHTML='<span class="plan">━━ план</span><span class="gps">╱╱ GPS</span><span class="gap">··· разрыв GPS</span>';(data.events||[]).forEach(e=>{let d=document.createElement('div');d.className='event card';d.textContent=e.type+' · '+e.vehicle_id+' · '+(e.reason||'unknown');d.onclick=()=>{selected.textContent=e.type+' — '+e.vehicle_id;detail.textContent=JSON.stringify(e,null,2);confirm.hidden=false;confirm.onclick=async()=>{if(!data.protocol)return;await fetch('/analytics/events/'+e.event_id+'/review',{method:'PATCH',headers:{'content-type':'application/json'},body:JSON.stringify({protocol_version:data.protocol.version,status:'confirmed',reason:e.reason||'unknown',source:'operator'})});load()}};events.append(d)})}load();</script></html>"""
INDEX_HTML = """<!doctype html><meta charset='utf-8'><title>Смены</title><h2>Доступные смены</h2><ul id='shifts'>Загрузка…</ul><script>fetch('/shifts').then(r=>r.json()).then(x=>shifts.innerHTML=x.shifts.map(s=>'<li><a href="/dashboard/'+encodeURIComponent(s)+'">'+s+'</a></li>').join('')||'<li>Нет сохранённых анализов</li>')</script>"""


class AnalyticsHandler(BaseHTTPRequestHandler):
    store = None
    analyses = {}

    def _send(self, status, payload, content_type="application/json"):
        body = payload if isinstance(payload, bytes) else (payload.encode("utf-8") if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False).encode("utf-8"))
        self.send_response(status); self.send_header("Content-Type", content_type); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)

    def _body(self):
        n = int(self.headers.get("Content-Length", 0)); return json.loads(self.rfile.read(n) or b"{}")

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/dashboard/":
            return self._send(200, INDEX_HTML, "text/html; charset=utf-8")
        if path.startswith("/dashboard/"):
            return self._send(200, HTML, "text/html; charset=utf-8")
        if path == "/shifts":
            return self._send(200, {"shifts": self.store.analysis_shifts()})
        if path.startswith("/shifts/") and path.endswith("/analysis"):
            shift = path[len("/shifts/"):-len("/analysis")].rstrip("/"); analysis = self.store.get_analysis(shift) or self.analyses.get(shift, {"shift_id": shift, "summary": {}, "events": []})
            versions = self.store.history(shift)
            if versions:
                analysis = dict(analysis); analysis["protocol"] = versions[0]
            return self._send(200, analysis)
        if path.startswith("/shifts/") and path.endswith("/protocols"):
            shift = path[len("/shifts/"):-len("/protocols")].rstrip("/")
            return self._send(200, {"shift_id": shift, "versions": self.store.history(shift)})
        if path.startswith("/shifts/") and "/protocols/" in path:
            head, tail = path.split("/protocols/", 1)
            shift = head[len("/shifts/"):]
            ext = ".csv" if tail.endswith(".csv") else ".json"
            try: version = int(tail[:-len(ext)])
            except ValueError: version = -1
            protocol = self.store.get_version(shift, version)
            if not protocol: return self._send(404, {"error": "not found"})
            return self._send(200, self.store.export_events_csv(protocol["protocol_id"]), "text/csv; charset=utf-8") if ext == ".csv" else self._send(200, protocol)
        if path.startswith("/protocols/") and path.endswith(".json"):
            protocol = self.store.get(path.split("/")[-1][:-5]); return self._send(200 if protocol else 404, protocol or {"error":"not found"})
        if path.startswith("/protocols/") and path.endswith(".csv"):
            csv = self.store.export_events_csv(path.split("/")[-1][:-4]); return self._send(200, csv, "text/csv; charset=utf-8")
        return self._send(404, {"error": "not found"})

    def do_POST(self):
        path = urlparse(self.path).path; payload = self._body()
        if "/protocols/" in path and path.endswith("/close"):
            protocol_id = path.rsplit("/protocols/", 1)[1][:-len("/close")]
            try: return self._send(200, self.store.close_protocol(protocol_id, version=payload.get("version"), author=payload.get("author")))
            except ConflictError as e: return self._send(409, {"error": str(e)})
        if path.startswith("/shifts/") and path.endswith("/analyses"):
            shift = path[len("/shifts/"):-len("/analyses")].rstrip("/"); analysis_id = payload.get("analysis_id", "analysis-" + shift)
            events = [event_contract(dict(e, analysis_id=analysis_id)) for e in payload.get("events", [])]
            self.analyses[shift] = {"shift_id": shift, "analysis_id": analysis_id, "summary": payload.get("summary", {}), "events": events}
            self.store.save_analysis(shift, self.analyses[shift])
            return self._send(201, self.analyses[shift])
        if path.startswith("/shifts/") and path.endswith("/protocols"):
            shift = path[len("/shifts/"):-len("/protocols")].rstrip("/"); a = self.analyses.get(shift, {})
            protocol = self.store.create(shift, snapshot=payload.get("snapshot", {}), analysis_id=a.get("analysis_id"), summary=a.get("summary", {}), events=payload.get("events", a.get("events", [])), author=payload.get("author"))
            return self._send(201, protocol)
        if path.startswith("/shifts/") and path.endswith("/gps-imports"):
            shift = path[len("/shifts/"):-len("/gps-imports")].rstrip("/")
            return self._send(202, {"shift_id": shift, "status": "accepted", "import_id": payload.get("import_id")})
        return self._send(404, {"error": "not found"})

    def do_PATCH(self):
        path = urlparse(self.path).path
        if path.startswith("/analytics/events/") and path.endswith("/review"):
            event_id = path.split("/")[3]
            try: return self._send(200, self.store.review(event_id, **self._body()))
            except ConflictError as e: return self._send(409, {"error": str(e)})
            except ValueError as e: return self._send(400, {"error": str(e)})
        return self._send(404, {"error": "not found"})

    def do_PUT(self):
        return self.do_PATCH()


def serve(db="analytics.sqlite", host="127.0.0.1", port=8080):
    AnalyticsHandler.store = ProtocolStore(db)
    server = ThreadingHTTPServer((host, port), AnalyticsHandler)
    server.serve_forever()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="local shift analytics dashboard")
    parser.add_argument("--db", default="analytics.sqlite", help="SQLite analytics/protocol database")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()
    serve(args.db, args.host, args.port)
