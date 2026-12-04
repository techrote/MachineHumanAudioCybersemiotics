#!/usr/bin/env python3
"""#842 stopped-save component audit, not a native host acceptance verdict.
Use the original artifact SHA256 (from Actions metadata), not an inferred hash.
Historical default-off: --baseline; intervention: omit --baseline.
"""
import argparse, hashlib, json, math, re, struct, sys, xml.etree.ElementTree as ET, zipfile, zlib

SOURCE = '54a9b9cda0d8b866704f4e735f2d8e8be061c27f'
ARTIFACT = '1c95a800d880a1e95e4ed07d144a10894fecbb495b9f7abc846aa43daa85af4a'
BASELINE = '9eb0fabdfff2df6d7a3f15e9936b8654a3f30d53e685725530f04ec6c06a63f8'
ABC = '.ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+'
CASES = {
    'golden-receipt-windows-48k-256-841-stopped': ('MHAC Golden Receipt', 'AF04645CE81D4ABEAB751C90FFAD9163', 200, (0,0,.5,.5,.5), b'GR01', 16777216),
    'freeze-socket-windows-48k-256-841-stopped': ('MHAC Freeze Socket', '3F74DE8192E743E6A36CB226C39DD8CE', 100, (.5,.5,.5,0,0,.25,.5,.75,1,0), b'MHFZ\x01\0\0\0', 1000000),
}

def require(ok, why):
    if not ok: raise ValueError(why)

def sha(data): return hashlib.sha256(data).hexdigest()

def memoryblock(s):
    require(isinstance(s,str) and re.fullmatch(r'[1-9][0-9]{0,5}\.[A-Za-z0-9+.]+',s), 'invalid MemoryBlock')
    n,t=s.split('.',1); n=int(n)
    require(n<=65536 and len(t)==(8*n+5)//6, 'wrong MemoryBlock length')
    acc=bits=0; out=bytearray()
    for c in t:
        acc |= ABC.index(c)<<bits; bits+=6
        if bits>=8: out.append(acc&255); acc >>=8; bits-=8
    require(len(out)==n and acc==0, 'noncanonical MemoryBlock padding')
    return bytes(out)

def component(encoded, case):
    raw=memoryblock(encoded)
    require(raw[:4]==b'VC2!' and len(raw)>=9, 'invalid JUCE XML wrapper')
    n=struct.unpack_from('<I',raw,4)[0]
    require(n==len(raw)-9 and raw[-1:]==b'\0', 'wrong JUCE XML length')
    xml=raw[8:-1]; require(b'<!' not in xml,'unexpected XML declaration/entity')
    root=ET.fromstring(xml)
    require(root.tag=='VST3PluginState' and len(root.findall('IComponent'))==1,'missing/duplicate component')
    comp=memoryblock(root.find('IComponent').text)
    _,_,start,vals,magic,scale=CASES[case]
    require(comp.startswith(magic) and len(comp)==len(magic)+4*len(vals),'wrong component identity/size')
    q=struct.unpack_from('<'+'I'*len(vals),comp,len(magic))
    require(all(v<=scale for v in q),'out-of-range state integer')
    return comp,{start+i:v/scale for i,v in enumerate(q)}

def project_state(data, name, module_path):
    d=zlib.decompressobj(); b=d.decompress(data,1_000_000)
    require(d.eof and not d.unused_data and not d.unconsumed_tail,'invalid project compression')
    pos=0; nodes=[]
    def take(n):
        nonlocal pos
        require(0<=n<=len(b)-pos,'truncated ValueTree'); p=pos;pos+=n;return b[p:pos]
    def integer():
        n=take(1)[0];require(n<=4,'invalid compressed integer');x=take(n);v=int.from_bytes(x,'little')
        require(v<=0x7fffffff and n==(v.bit_length()+7)//8,'noncanonical compressed integer');return v
    def string():
        end=b.find(b'\0',pos);require(end>pos,'invalid ValueTree string');return take(end-pos+1)[:-1].decode('utf8')
    def node(depth=0):
        require(depth<32 and len(nodes)<1024,'ValueTree limit');kind=string();p={};nodes.append((kind,p))
        n=integer();require(n<256,'property limit')
        for _ in range(n):
            k=string();require(k not in p,'duplicate property');p[k]=take(integer())
        n=integer();require(n<1024,'child limit')
        for _ in range(n):node(depth+1)
    def s(x): return b'\x05'+x.encode('utf8')+b'\0'
    node();require(pos==len(b) and nodes[0][0]=='Session','wrong/trailing project tree')
    matches=[p for k,p in nodes if k=='Node' and p.get('format')==s('VST3')]
    require(len(matches)==1,'expected one VST3 node');p=matches[0]
    require(p.get('id')==b'\x06'+(100).to_bytes(8,'little') and p.get('name')==s(name) and p.get('identifier')==s(module_path),'wrong target node')
    v=p.get('state',b'');require(v[:1]==b'\x05' and v[-1:]==b'\0','wrong project state type')
    return v[1:-1].decode('ascii')

def params(entries):
    p={}
    for e in entries:
        k=int(e['id']);v=float(e['value']);require(k not in p and math.isfinite(v) and 0<=v<=1,'invalid parameter');p[k]=v
    return p

def mismatches(actual,expected):
    require(actual.keys()==expected.keys(),'parameter identity mismatch')
    return {str(k):{'expected':v,'actual':actual[k]} for k,v in expected.items() if abs(actual[k]-v)>1e-6}

def trace(log, case, expected, project):
    e=[l.strip() for l in log.splitlines() if l.strip().startswith(('MHAC_STOPPED_FLUSH_','MHAC_STOPPED_SAVE_SCOPE_'))]
    require(len(e)>=7 and e[0]=='MHAC_STOPPED_SAVE_SCOPE_BEGIN' and e[-1]=='MHAC_STOPPED_SAVE_SCOPE_END','invalid scope')
    p=[];i=1
    while i<len(e) and e[i].startswith('MHAC_STOPPED_FLUSH_PARAM '):
        m=re.fullmatch(r'MHAC_STOPPED_FLUSH_PARAM id=(\d+) value=(\S+) offset=0',e[i]);require(m,'invalid queue line');p.append({'id':m[1],'value':m[2]});i+=1
    q=params(p);tail=e[i:];require(q and len(tail)==5 and tail[1]==f'MHAC_STOPPED_FLUSH_CALL samples=0 inputs=0 outputs=0 events=0 queues={len(q)}' and tail[2]=='MHAC_STOPPED_FLUSH_RESULT 0','invalid process call')
    require(tail[0].startswith('MHAC_STOPPED_FLUSH_PRE ') and tail[3].startswith('MHAC_STOPPED_FLUSH_POST '),'missing component specimens')
    pre,a=component(tail[0].split(' ',1)[1],case);post,b=component(tail[3].split(' ',1)[1],case)
    require(pre!=post and post==project,'component did not change or was not saved exactly')
    require(q.keys()<=expected.keys() and all(abs(v-expected[k])<=1e-6 for k,v in q.items()),'queue differs from fixture')
    require(set(map(int,mismatches(a,expected)))<=q.keys(),'changed parameters missing from queue')
    require(not mismatches(b,expected),'post-call component differs from expected')
    return {'pre_component_sha256':sha(pre),'post_component_sha256':sha(post),'queue':q}

def audit(z, case, baseline):
    p='campaign/'+case+'/'; read=lambda n:z.read(p+n)
    j=json.loads(read('save/case.json'));restore=json.loads(read('restore/adapter.json'));name,cid,start,vals,_,_=CASES[case]
    expected=dict(enumerate(vals,start));require(j['case_id']==case and j['source']['sha']==SOURCE and j['artifact']['id']==15341395096 and j['artifact']['sha256']==ARTIFACT and j['plugin']['class_id']==cid and params(j['parameters'])==expected,'wrong fixture')
    encoded=project_state(read('audition.els'),name,j['module_path']);raw,actual=component(encoded,case)
    r=params(restore['plugin']['parameters']); require(restore['plugin']['class_id']==cid,'wrong restored plugin')
    mismatch=mismatches(actual,expected);require(not mismatches(r,actual),'restored parameters disagree with saved component')
    out={'case':case,'component_sha256':sha(raw),'project_sha256':sha(read('audition.els')),'mismatches':mismatch,'restore_matches_component':True,'restore_status':restore['status']}
    if baseline:
        require(mismatch and restore['status']=='FAIL','historical failure not reproduced');out['classification']='HISTORICAL_FAIL_CONFIRMED'
    else:
        require(not mismatch and restore['status']=='PASS','component or native restoration failed')
        out['trace']=trace(read('save/process.log').decode('utf8'),case,expected,raw)
        require(not any(l.strip().startswith(('MHAC_STOPPED_FLUSH_','MHAC_STOPPED_SAVE_SCOPE_')) for l in read('restore/process.log').decode('utf8').splitlines()),'unexpected restore trace')
        out['classification']='COMPONENT_AUDIT_PASS_ONLY'
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('zip');p.add_argument('--sha256',required=True);p.add_argument('--baseline',action='store_true');a=p.parse_args()
    try:
        with open(a.zip,'rb') as f: require(hashlib.file_digest(f,'sha256').hexdigest()==a.sha256,'archive hash mismatch')
        require(not a.baseline or a.sha256==BASELINE,'wrong historical archive')
        with zipfile.ZipFile(a.zip) as z:
            names=z.namelist();require(len(names)==len(set(names)) and z.testzip() is None,'archive inventory/CRC failure')
            rows=[audit(z,c,a.baseline) for c in CASES]
        print(json.dumps({'native_execution_by_auditor':False,'audio_and_other_gates_separate':True,'archive_sha256':a.sha256,'cases':rows},indent=2))
    except (ValueError,KeyError,OSError,ET.ParseError,struct.error,zlib.error,zipfile.BadZipFile) as e:sys.exit('FAIL: '+str(e))
if __name__=='__main__':main()
