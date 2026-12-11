import hashlib,json,pathlib,subprocess,urllib.request,urllib.error,sys
plan=['reserve','data-first','ack-first','reserve','data-first','ack-first','reserve','ack-first','data-first','reserve']
files=['index.html','review.json']+[f'{c}/{n}' for c in ('data-first','ack-first','reserve') for n in ('session.wav','fork-slot.wav','requester.json','evaluator.json')]
sha=lambda b:hashlib.sha256(b).hexdigest()
def run(root, corrected):
 p=subprocess.Popen(['node',str(root/'launch.cjs'),'requester','--new','delayed','fine','2'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
 try:
  session=base=None
  while not base:
   line=p.stdout.readline()
   if not line:raise RuntimeError(p.stderr.read())
   if line.startswith('Session: '):session=pathlib.Path(line.strip()[9:])
   if line.startswith('http://'):base=line.strip().rstrip('/')
  def req(name,obj=None):
   q=urllib.request.Request(base+'/'+name,data=None if obj is None else json.dumps(obj).encode(),headers={'Origin':base,'Content-Type':'application/json'})
   try:
    with urllib.request.urlopen(q,timeout=60) as r:return r.status,r.read()
   except urllib.error.HTTPError as e:return e.code,e.read()
  assert req('review',{'slot':3})[0]==409
  for i,c in enumerate(plan):assert req('action',{'slot':i,'choice':c})[0]==200
  primary={n:req(n) for n in ('requester.json','evaluator.json','session.wav')}
  assert all(code==200 for code,_ in primary.values())
  for slot in (3,7):assert req('review',{'slot':slot})[0]==200
  before={slot:{n:req(f'review/{slot}/{n}') for n in files} for slot in (3,7)}
  assert all(code==200 for rows in before.values() for code,_ in rows.values())
  for slot in (3,7):
   receipt=json.loads(before[slot]['review.json'][1]);assert receipt['prefix']==slot
   for row in receipt['rows']:
    for name,key in [('session.wav','wavSha256'),('fork-slot.wav','forkSlotWavSha256')]:assert sha(before[slot][row['choice']+'/'+name][1])==row[key]
  results={}
  for name in files:
   f=session/'review-3'/name;original=f.read_bytes();assert original==before[3][name][1]
   for kind,mutant in [('same_length',original[:-1]+bytes([original[-1]^1])),('truncated',original[:-1]),('missing',None)]:
    if mutant is None:f.unlink()
    else:f.write_bytes(mutant)
    getcode,body=req('review/3/'+name);postcode,_=req('review',{'slot':3})
    expected=500 if corrected or mutant is None else 200
    assert getcode==expected,(name,kind,getcode,expected)
    assert postcode==(500 if corrected else 200),(name,kind,postcode)
    if getcode==200:assert body==mutant
    else:assert json.loads(body)['error']=='review unavailable'
    assert req('review/7/'+name)==before[7][name]
    assert all(req(n)==v for n,v in primary.items())
    assert json.loads(req('view')[1])['status']=='complete'
    results[name+'/'+kind]=[getcode,postcode]
    f.write_bytes(original);assert req('review/3/'+name)==(200,original);assert req('review',{'slot':3})[0]==200
  p.stdin.write('stop\n');p.stdin.flush();p.wait(timeout=20);assert p.returncode==0,p.stderr.read()
  return {'cases':results,'primary_hashes':{n:sha(b) for n,(_,b) in primary.items()},'gallery_hashes':{str(s):{n:sha(b) for n,(_,b) in v.items()} for s,v in before.items()},'clean_stop':True}
 finally:
  if p.poll() is None:p.kill();p.wait()
if __name__=='__main__':
 old,new=map(lambda x:pathlib.Path(x).resolve(),sys.argv[1:3]);a=run(old,False);b=run(new,True);assert a['primary_hashes']==b['primary_hashes'] and a['gallery_hashes']==b['gallery_hashes'];print(json.dumps({'node':subprocess.check_output(['node','--version'],text=True).strip(),'baseline':a,'corrected':b,'unchanged_normal_exports':True},indent=2))
