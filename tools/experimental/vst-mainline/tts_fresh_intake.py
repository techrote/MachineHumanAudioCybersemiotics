"""Admit the two fresh Foundry 006 package outputs; not a native host test."""
import argparse
import hashlib
import io
import json
import pathlib
import re
import stat
import struct
import zipfile
from tts_source_profile import FIRST, FRESH_SECOND, verify_source_receipts, verify_runtime_controls, verify_expressive_controls

WAVES = {
    'first': ('002', '001', FIRST, 'PAYLOAD-MANIFEST.json', 'final'),
    'second': ('003', '003', FRESH_SECOND, 'manifest.json', 'extracted'),
}
MODULES = {
    'MHACLogos': ('first', 2100, 7, '0.2.0', 'logos.uidesc', 'E3B14C6F32DA44F1A221D9836F4AC587', '8D4750C2B91E4F36A3F7C0125EDE2B9A'),
    'MHACArticulum': ('first', 2200, 7, '0.2.0', 'articulum.uidesc', '5F86D4A1C7284A91B8C12F7DE09A6354', 'D21A8E9063CF4B109A287E5B4471C2DF'),
    'MHACPolyphoneme': ('second', 2300, 4, '0.1.0', 'polyphoneme.uidesc', '83E0A7C1F9B54D62A149EC7D40A3D8B6', '2D6BE914715C48AD91FEA2B7C08356E2'),
    'MHACSemanticVoices': ('second', 2400, 4, '0.1.0', 'semantic.uidesc', 'C69FD17698464E02B871A2C35169DF04', '5A9C7E13A12D4F09B4C38D1E76F25AA9'),
}
SDK = dict(root='9fad9770f2ae8542ab1a548a68c1ad1ac690abe0', base='3d2e82f8e6bff59c1d8b7a27491a29c2286b5206', cmake='de6e54eeaaab35b7145f5c32c279b5e892146e04', doc='6d4737c9e70750056e731d88d49aa06eefc8a1a4', pluginterfaces='31d6eeba6daaa3e2a8bfbe3e7a90ca0b7fbfbc1c', tutorials='33b73dfbb87f3fde3bce8c0a10cae934dc66ad34', vstgui4='76823bdbe286e4bdb9f79ab8986af5ce7202336c', **{'public.sdk':'a3911a4615dabbfdfd9d181ee26b05c70c289a95'})

def need(ok, reason):
    if not ok: raise ValueError(reason)

def sha(data): return hashlib.sha256(data).hexdigest()

def unique(pairs):
    d = {}
    for k,v in pairs:
        need(k not in d, 'duplicate JSON key'); d[k] = v
    return d

def parse(data, sdk=False):
    s = data.decode('utf-8')
    if sdk:
        s = re.sub(r'"(?:[^"\\]|\\.)*"|,(?=\s*[}\]])', lambda m: '' if m.group() == ',' else m.group(), s)
    return json.loads(s, object_pairs_hook=unique)

def archive(data):
    out, seen = {}, {}
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        need(len(z.infolist()) <= 4096 and sum(i.file_size for i in z.infolist()) <= 512*1024**2, 'archive budget')
        for i in z.infolist():
            need(i.orig_filename == i.filename, 'unsafe path: normalized ZIP member name')
            n=i.orig_filename; parts=n.split('/')
            need(all(p and p not in ('.','..') and not p.endswith((' ','.')) and not re.search(r'[\\:<>"|?*\x00-\x1f]',p) and not re.fullmatch(r'CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9]',p.split('.')[0],re.I) for p in parts), 'unsafe path')
            need(not i.is_dir() and stat.S_IFMT(i.external_attr>>16) in (0,stat.S_IFREG), 'nonregular member')
            need(n not in out, 'duplicate member')
            for j in range(1,len(parts)+1):
                p='/'.join(parts[:j]); need(seen.setdefault(p.casefold(),p)==p,'case collision')
            out[n]=z.read(i)
        need(not any('/'.join(n.split('/')[:j]) in out for n in out for j in range(1,len(n.split('/')))), 'file prefix collision')
    return out

def lock(data):
    lines=data.decode().splitlines(); need(lines[0]=='VST3 SDK: 3.8.0 build 66','SDK version')
    need(len(lines)==len(SDK)+1 and dict(l.split('=',1) for l in lines[1:])==SDK,'SDK lock')

def admit(outer, source, tree, platform, *, historical_fixture=False):
    need(platform in ('windows-x64','linux-x86_64') and all(re.fullmatch('[0-9a-f]{40}',x) for x in (source,tree)), 'expected identity')
    done=parse(outer['completed.json']); started=parse(outer['source.json'])
    verify_source_receipts(started, done, source, tree, historical_fixture=historical_fixture)
    result={}; payloads={}; win=platform=='windows-x64'
    for w,(number,_,_,manifest,tag) in WAVES.items():
        name='MHAC-VST-TTS-FOUNDRY-'+number+'.zip'; data=outer[w+'/'+name]
        need(outer[w+'/source-head.txt'].decode().strip()==source,'wave head')
        need(outer[w+'/validation/package-sha256.txt'].decode().split()==[sha(data),name],'package receipt digest')
        f=archive(data); payloads[w]=f
        inventory={k:({'bytes':len(v),'sha256':sha(v)} if w=='first' else sha(v)) for k,v in f.items() if k!=manifest}
        need(parse(f[manifest])==inventory,'manifest mismatch')
        prov=parse(f['Provenance/source.json']); need(prov['source_sha']==source and prov['source_tree']==tree,'package source')
        need(prov['platform']==(('Windows' if win else 'Linux') if w=='first' else ('win32' if win else 'linux')),'package platform')
        if w=='first': need(prov['sdk_pins']==SDK and prov['sdk_version']=='3.8.0 build 66','SDK provenance')
        else: lock(prov['sdk_pins'].encode())
        rows=prov['sdk_recursive_status' if w=='first' else 'sdk_recursive'].splitlines()
        need(len(rows)==7 and all(not row.startswith(('-', '+', 'U')) for row in rows) and {row.split()[1]:row.split()[0] for row in rows}=={k:v for k,v in SDK.items() if k!='root'},'SDK recursive pins')
        stems={m for m,v in MODULES.items() if v[0]==w}
        need({k.split('/')[0] for k in f if k.split('/')[0].lower().endswith('.vst3')}=={m+'.vst3' for m in stems},'wave bundle population')
        need(set(prov['components'])==stems,'component population')
        presets={k:v for k,v in f.items() if k.lower().endswith('.vstpreset')}; need(len(presets)==8,'wave preset count')
        for m in sorted(stems):
            _,first,count,version,ui,processor,controller=MODULES[m]; ids=list(range(first,first+count)); prefix=m+'.vst3/Contents/'
            lock(f[prefix+'Resources/SDK-LOCK.txt']); need(bool(f[prefix+'Resources/LICENSE.txt']) and bool(f[prefix+'Resources/'+ui]),'missing resources')
            info=parse(f[prefix+'Resources/moduleinfo.json'],sdk=True); classes=info['Classes']
            need(info['Name']==m and info['Version']==version and len(classes)==2 and {c['Category']:c['CID'] for c in classes}=={'Audio Module Class':processor,'Component Controller Class':controller} and all(c['Version']==version and c['SDKVersion']=='VST 3.8.0' for c in classes),'module identity/version')
            c=prov['components'][m]
            if w=='first': need(c['processor_cid']==processor and c['controller_cid']==controller and c['original_parameter_ids']==ids and c['resources']=={k:sha(f[prefix+'Resources/'+k]) for k in ('SDK-LOCK.txt','LICENSE.txt',ui)},'first wave parameter/resource contract')
            else: need(c==[first,ui,processor,controller],'second wave parameter contract')
            binary=prefix+('x86_64-win/'+m+'.vst3' if win else 'x86_64-linux/'+m+'.so'); b=f[binary]
            if win:
                need(len(b)>=64 and b[:2]==b'MZ','PE header'); off=struct.unpack_from('<I',b,60)[0]; need(b[off:off+6]==b'PE\0\0\x64\x86' and b[off+24:off+26]==b'\x0b\x02','PE architecture')
            else: need(b[:6]==b'\x7fELF\x02\x01' and b[18:20]==b'\x3e\x00','ELF architecture')
            selected={k:sha(v) for k,v in presets.items() if v[8:40]==processor.encode()}; need(len(selected)==4,'per-plugin preset population')
            for k in selected:
                v=presets[k]; need(len(v)>=76 and v[:8]==b'VST3\x01\0\0\0','preset header'); off=struct.unpack_from('<Q',v,40)[0]; need(48<off and off+28==len(v) and v[off:off+8]==b'List\x01\0\0\0' and struct.unpack_from('<4sQQ',v,off+8)==(b'Comp',48,off-48),'preset chunk bounds')
            logs={kind:outer[f'{w}/validation/{tag}-{m}-{kind}.txt'] for kind in ('validator','host','editor')}; host=logs['host'].decode(); lines=host.splitlines()
            need(re.search(r'Result: [1-9][0-9]* tests passed, 0 tests failed',logs['validator'].decode()) is not None,'validator receipt')
            need([l for l in lines if l.startswith('FACTORY_CIDS ')]==[f'FACTORY_CIDS {processor} {controller}']*2 and len([l for l in lines if l.startswith('VST_TTS_HOST_PASS ')])==2 and all(f'reload_pass={i} ' in host for i in (1,2)),'native host receipt')
            need(('VST_TTS_EDITOR_PASS' if w=='first' else 'VST_TTS003_EDITOR_PASS') in logs['editor'].decode(),'editor receipt')
            if w=='second': need(all(host.count(k)==n for k,n in [('WORKSHOP_VSTPRESET_PASS',4),('WORKSHOP_RAW_MODULE_PASS',4),('WORKSHOP_M5_CONTINUITY_PASS',2),('WORKSHOP_SESSION_STEM_PASS',1),('WORKSHOP_REFINED_STEM_PASS',1)]),'M5 replay receipt')
            if w=='second' and not historical_fixture:
                verify_runtime_controls(lines,first)
                verify_expressive_controls(lines,first)
            if w=='first':
                logs['audition']=outer[f'{w}/validation/{tag}-{m}-audition.txt']; need(b'VST_TTS_AUDITION_PASS' in logs['audition'],'audition utility receipt')
            result[m]={'wave':w,'version':version,'parameter_ids':ids,'processor':processor,'controller':controller,'binary':binary,'binary_sha256':sha(b),'presets':selected,'receipt_sha256':{k:sha(v) for k,v in logs.items()},'package_sha256':sha(data)}
    return {'source':source,'tree':tree,'platform':platform,'scope':'source-suite receipt admission only; combined final extraction and preset imports still required','modules':result},payloads

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('artifact',type=pathlib.Path); p.add_argument('--source',required=True); p.add_argument('--tree',required=True); p.add_argument('--platform',required=True); p.add_argument('--artifact-sha256',required=True); p.add_argument('--out',required=True,type=pathlib.Path); a=p.parse_args()
    data=a.artifact.read_bytes(); need(sha(data)==a.artifact_sha256,'outer artifact digest'); outer=archive(data); receipt,payloads=admit(outer,a.source,a.tree,a.platform); receipt['artifact_sha256']=sha(data)
    a.out.mkdir(parents=True,exist_ok=False)
    for w,files in payloads.items():
        for k,v in files.items():
            dest=a.out/w/k; dest.parent.mkdir(parents=True,exist_ok=True); dest.write_bytes(v)
            if a.platform=='linux-x86_64' and k=='Utilities/mhac_tts_audition': dest.chmod(0o755)
    for k,v in outer.items():
        if not k.endswith('.zip'):
            dest=a.out/'SourceSuiteEvidence'/k; dest.parent.mkdir(parents=True,exist_ok=True); dest.write_bytes(v)
    (a.out/'intake.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n',encoding='utf-8')
if __name__=='__main__': main()
