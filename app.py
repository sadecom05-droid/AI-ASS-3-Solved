"""Local browser UI using Python's standard library only."""
from http.server import BaseHTTPRequestHandler,HTTPServer
from urllib.parse import parse_qs
from email.parser import BytesParser
from email.policy import default
import json
from scheduler import load_data,validate_data,make_events,genetic_algorithm,simulated_annealing,export_csv

STATE={'result':None,'data':load_data(),'events':None,'busy':False}
STATE['events']=make_events(STATE['data'])
PAGE='''<!doctype html><meta charset="utf-8"><title>University Timetable Scheduler</title>
<style>body{font:15px Arial;margin:28px;background:#f5f7fa;color:#182230}button,select{padding:9px;margin:5px}table{border-collapse:collapse;background:white;width:100%}th,td{padding:7px;border:1px solid #ccd3dc;text-align:left}th{background:#17365d;color:white}.box{background:white;padding:16px;margin:14px 0;border-radius:8px}small{color:#52606d}</style>
<h1>Intelligent University Timetable Scheduler</h1><p>Synthetic demonstration dataset · 16 sections · 10 courses · 35 teachers · 8 rooms (5 labs)</p>
<div class="box"><form method="post" action="/solve"><label>Approach <select name="algorithm"><option>GA</option><option>SA</option></select></label><button>Generate timetable</button></form>
<form method="post" action="/disrupt"><label>Disruption <select name="disruption">{disruptions}</select></label><button>Repair timetable</button></form>
<form method="post" action="/load" enctype="multipart/form-data"><label>Load a dataset JSON <input type="file" name="datafile" accept=".json,application/json" required></label><button>Load and validate</button></form>
<a href="/export">Download current timetable CSV</a></div>{summary}{table}<small>Lab duration = 3 consecutive periods. Friday period 4 is reserved for the prayer break. Local prototype; validate all real data before deployment.</small>'''

def render():
    opts=''.join(f'<option value="teacher:{x["id"]}">Teacher unavailable: {x["id"]}</option>' for x in STATE['data']['teachers'])
    opts+=''.join(f'<option value="room:{x["id"]}">Room closed: {x["id"]}</option>' for x in STATE['data']['rooms'])
    summary='<div class="box">No timetable generated yet. Choose GA or SA to start.</div>'; table=''
    r=STATE['result']
    if r:
        summary=f'<div class="box"><b>{r["algorithm"]}</b> · hard violations: <b>{r["hard"]}</b> · soft penalty: <b>{r["soft"]}</b> · runtime: {r["runtime"]:.2f}s · moved classes: {r.get("changes",0)}</div>'
        rows=''.join(f'<tr><td>{a["section"]}</td><td>{a["course"]} {a["name"]}</td><td>{a["teacher"]}</td><td>{STATE["data"]["days"][a["day"]]}</td><td>{a["period"]+1}</td><td>{a["duration"]}</td><td>{a["room"]}</td></tr>' for a in sorted(r['schedule'],key=lambda x:(x['section'],x['day'],x['period'])) )
        table='<table><tr><th>Section</th><th>Course</th><th>Teacher</th><th>Day</th><th>Period</th><th>Hours</th><th>Room</th></tr>'+rows+'</table>'
    return PAGE.replace('{disruptions}',opts).replace('{summary}',summary).replace('{table}',table)

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path=='/export':
            if not STATE['result']: self.send_error(404,'Generate a timetable first'); return
            import io,csv
            buf=io.StringIO(); w=csv.DictWriter(buf,fieldnames=['section','course','name','teacher','day','period','duration','room','slot']); w.writeheader()
            for x in STATE['result']['schedule']:w.writerow({k:x[k] for k in w.fieldnames})
            body=buf.getvalue().encode(); self.send_response(200); self.send_header('Content-Type','text/csv'); self.send_header('Content-Disposition','attachment; filename=timetable.csv'); self.end_headers(); self.wfile.write(body); return
        body=render().encode(); self.send_response(200); self.send_header('Content-Type','text/html; charset=utf-8'); self.end_headers(); self.wfile.write(body)
    def do_POST(self):
        n=int(self.headers.get('Content-Length',0)); raw=self.rfile.read(n)
        if self.path=='/load':
            content_type=self.headers.get('Content-Type','')
            msg=BytesParser(policy=default).parsebytes(b'Content-Type: '+content_type.encode()+b'\r\nMIME-Version: 1.0\r\n\r\n'+raw)
            uploaded=next((p for p in msg.iter_parts() if p.get_param('name',header='content-disposition')=='datafile'),None)
            try:
                if uploaded is None or not uploaded.get_payload(decode=True): raise ValueError('Select a JSON data file')
                data=validate_data(json.loads(uploaded.get_payload(decode=True).decode('utf-8-sig')))
                STATE['data']=data; STATE['events']=make_events(data); STATE['result']=None
                self.send_response(303); self.send_header('Location','/'); self.end_headers(); return
            except Exception as exc:
                body=(f'<h2>Dataset not loaded</h2><p>{str(exc)}</p><a href="/">Return</a>').encode()
                self.send_response(400); self.send_header('Content-Type','text/html; charset=utf-8'); self.end_headers(); self.wfile.write(body); return
        form=parse_qs(raw.decode()); alg=form.get('algorithm',['GA'])[0]
        if self.path=='/solve': STATE['result']=genetic_algorithm(STATE['events'],STATE['data'],generations=35,population=12) if alg=='GA' else simulated_annealing(STATE['events'],STATE['data'],iterations=500)
        elif self.path=='/disrupt' and STATE['result']:
            from scheduler import repair
            what=form.get('disruption',['teacher:T01'])[0].split(':',1)
            STATE['result']=repair(STATE['events'],STATE['data'],STATE['result']['schedule'],unavailable_teacher=what[1] if what[0]=='teacher' else None,closed_room=what[1] if what[0]=='room' else None,steps=250)
        self.send_response(303); self.send_header('Location','/'); self.end_headers()
    def log_message(self,*args): pass

if __name__=='__main__':
    print('Open http://127.0.0.1:8000')
    HTTPServer(('127.0.0.1',8000),Handler).serve_forever()
