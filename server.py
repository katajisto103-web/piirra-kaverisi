from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json,secrets,random,threading,os,re
rooms={}; lock=threading.Lock()
class Handler(BaseHTTPRequestHandler):
 def send(self,status,data,typ='application/json'):
  self.send_response(status);self.send_header('Content-Type',typ);self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(data)
 def do_GET(self):
  if self.path.split('?')[0]=='/': self.send(200,Path(__file__).with_name('index.html').read_bytes(),'text/html; charset=utf-8')
  else:self.send(404,b'Not found','text/plain')
 def do_POST(self):
  try:
   n=int(self.headers.get('Content-Length',0)); assert 0<n<6000000,'Liian suuri pyyntö'; d=json.loads(self.rfile.read(n)); a=self.path.rsplit('/',1)[-1]
   with lock: out=self.action(a,d)
   self.send(200,json.dumps(out).encode())
  except Exception as e:self.send(400,json.dumps({'error':str(e) or 'Virheellinen pyyntö'}).encode())
 def action(self,a,d):
  code=d.get('room',''); token=d.get('token','')
  if a in ('create','join'):
   name=d.get('name','').strip(); assert 0<len(name)<=35,'Anna oma nimi'
   if a=='create':
    code=secrets.token_hex(3).upper()
    while code in rooms:code=secrets.token_hex(3).upper()
    rooms[code]={'players':{},'phase':'lobby'}
   assert code in rooms,'Huonetta ei löydy'; r=rooms[code]; p=r['players']; assert r['phase']=='lobby','Peli on jo alkanut'; assert len(p)<20,'Huone on täynnä'; assert name.casefold() not in [v.casefold() for v in p.values()],'Nimi on jo käytössä'; token=secrets.token_urlsafe(24);p[token]=name;return {'room':code,'token':token}
  assert code in rooms,'Huonetta ei löydy';r=rooms[code];p=r['players'];assert token in p,'Liity ensin huoneeseen'; ids=list(p);i=ids.index(token)
  if a=='start':
   assert i==0 and r['phase']=='lobby' and 2<=len(p)<=20,'Peliä ei voi aloittaa'; t=list(range(len(p)))
   while True:
    random.SystemRandom().shuffle(t)
    if all(k!=v for k,v in enumerate(t)):break
   r.update(phase='drawing',targets=t,arts={})
  elif a=='submit':
   assert r['phase']=='drawing','Peli ei ole käynnissä'; art=d.get('art','');assert re.fullmatch(r'data:image/png;base64,[A-Za-z0-9+/=]+',art),'Virheellinen kuva';r['arts'].setdefault(token,art)
   if len(r['arts'])==len(p):
    order=list(range(len(p)));random.shuffle(order);r.update(phase='guess',order=order,round=0,votes={},scores=[0]*len(p))
  elif a=='vote':
   assert r['phase']=='guess' and d.get('round')==r['round'],'Kierros vaihtui'
   artist=r['order'][r['round']]; target=r['targets'][artist]; eligible=[k for k in range(len(p)) if k!=artist]
   assert i in eligible,'Et äänestä tässä kuvassa'; choice=d.get('choice');assert type(choice)==int and 0<=choice<len(p),'Valitse nimi'
   r['votes'].setdefault(i,choice)
   if all(k in r['votes'] for k in eligible):
    for k,v in r['votes'].items():
     if v==target and k!=target:r['scores'][k]+=1
    r['phase']='reveal'
  elif a=='next':
   assert i==0 and r['phase']=='reveal' and d.get('round')==r['round'],'Odota paljastusta'
   r['round']+=1;r['votes']={};r['phase']='done' if r['round']==len(p) else 'guess'
  elif a=='restart':
   assert i==0 and r['phase']=='done','Vain huoneen luoja voi aloittaa uudelleen';r['phase']='lobby'
  elif a!='state':raise ValueError('Tuntematon toiminto')
  out={'phase':r['phase']}
  if r['phase']=='lobby':out.update(names=list(p.values()),host=i==0)
  elif r['phase']=='drawing':out.update(names=list(p.values()),name=p[token],target=p[ids[r['targets'][i]]],submitted=token in r['arts'],ready=len(r['arts']),total=len(p))
  elif r['phase'] in ('guess','reveal'):
   artist=r['order'][r['round']];target=r['targets'][artist];eligible=[k for k in range(len(p)) if k!=artist]
   out.update(names=list(p.values()),round=r['round'],art=r['arts'][ids[artist]],host=i==0,eligible=i in eligible,voted=i in r['votes'],ready=len(r['votes']),total=len(eligible))
   if r['phase']=='reveal':out.update(artist=artist,target=target,votes=r['votes'],scores=r['scores'])
  else:out.update(names=list(p.values()),targets=r['targets'],arts=[r['arts'][k] for k in ids],scores=r['scores'],host=i==0)
  return out
if __name__=='__main__':ThreadingHTTPServer(('0.0.0.0',int(os.environ.get('PORT','8000'))),Handler).serve_forever()
