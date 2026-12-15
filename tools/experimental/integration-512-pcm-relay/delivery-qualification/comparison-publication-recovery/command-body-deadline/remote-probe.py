#!/usr/bin/env python3
# Refs #512. Synthetic local owner launcher, not ordinary browser qualification.
import hashlib,json,pathlib,re,socket,subprocess,sys,time,urllib.request,urllib.error
root=pathlib.Path(sys.argv[1]).resolve()
source=root/'source/integration/live-replay-v78.cjs'
b=source.read_bytes()
assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()=='8c50a71ca2fe89fc2888286e932febe1202873b3'
p=subprocess.Popen(['node','launch.cjs','integration','--new'],cwd=root,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,bufsize=1)
s=None;checks=0
try:
 lines=[]
 while True:
  line=p.stdout.readline();assert line,p.stderr.read();lines.append(line.strip())
  if 'Type stop then Enter' in line:break
 url=next(x for x in lines if x.startswith('http://'));host=url[7:-1]
 folder=next(x[9:] for x in lines if x.startswith('Session: '))
 token=re.search(r"const token='([a-f0-9]+)'",urllib.request.urlopen(url,timeout=3).read().decode()).group(1)
 def call(body=None,revision=None):
  headers={'X-MHAC-Token':token,'Origin':url[:-1],'Content-Type':'application/json'}
  if revision:headers['X-MHAC-Revision']=revision
  r=urllib.request.Request(url+('action' if body else 'state'),data=json.dumps(body).encode() if body else None,headers=headers)
  try:
   with urllib.request.urlopen(r,timeout=5) as f:return f.status,f.read(),f.headers.get('X-MHAC-Revision')
  except urllib.error.HTTPError as e:return e.code,e.read(),e.headers.get('X-MHAC-Revision')
 def check(x):
  global checks;assert x;checks+=1
 code,_,rev=call();check(code==200 and len(rev)==64)
 code,_,rev=call({'op':'preset','name':'arbitration','policy':'dependency'},rev);check(code==200)
 _,before,seen=call();check(seen==rev);check(json.loads(before)['scheduler']['spent']==0)
 s=socket.create_connection(('127.0.0.1',int(host.split(':')[1])),timeout=5)
 s.sendall((f'POST /action HTTP/1.1\r\nHost: {host}\r\nOrigin: {url[:-1]}\r\nX-MHAC-Token: {token}\r\nX-MHAC-Revision: {rev}\r\nContent-Type: application/json\r\nContent-Length: 13\r\n\r\n').encode()+b'{"op"')
 time.sleep(.1);check(call({'op':'step'},rev)[0]==409)
 data=b''
 while True:
  part=s.recv(8192)
  if not part:break
  data+=part
 check(data.startswith(b'HTTP/1.1 408'));check(b'Connection: close' in data);check(call()[1]==before);check(call()[2]==rev)
 s.close();s=None
 code,one,new=call({'op':'step'},rev);check(code==200 and new!=rev);check(json.loads(one)['state']['scheduler']['spent']==77440)
 check(call({'op':'step'},rev)[0]==409);check(call()[2]==new);check(json.loads(call()[1])['scheduler']['spent']==77440)
 code,two,newer=call({'op':'step'},new);check(code==200 and newer!=new);final=json.loads(two)['state'];check(final['scheduler']['spent']==154880);check(len(final['recordings'])==2)
 for i,w in enumerate(final['recordings']):
  req=urllib.request.Request(url+'audio/'+str(i),headers={'X-MHAC-Token':token})
  with urllib.request.urlopen(req,timeout=5) as response:pcm=response.read()
  check(hashlib.sha256(pcm).hexdigest()==w['sha256']);check(len(pcm)==44+2*w['samples'])
 p.stdin.write('stop\n');p.stdin.flush();out,err=p.communicate(timeout=5);check(p.returncode==0);check(not pathlib.Path(folder+'.live75.lock').exists())
 print(json.dumps({'checks':checks,'http':data.decode(),'recordings':final['recordings'],'shutdown':out,'stderr':err},indent=2))
finally:
 if s:s.close()
 if p.poll() is None:p.kill();p.communicate()
