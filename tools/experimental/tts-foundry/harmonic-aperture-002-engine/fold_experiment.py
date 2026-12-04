"""Exploratory modulation-fold mitigation, exact parent default preserved."""
import pathlib, subprocess, sys, json, hashlib, numpy as np
root=pathlib.Path(__file__).resolve().parent
out=pathlib.Path(sys.argv[1]);out.mkdir(exist_ok=False)
source=(root/'aperture_runtime.hpp').read_text()
assert hashlib.sha1(b'blob '+str(len(source.encode())).encode()+b'\0'+source.encode()).hexdigest()=='3c1442dd8ee8e56da20689632b85e4233220615a'
# C1 upper envelope of abs: unchanged outside epsilon, never reduces headroom.
old='sum+=b*sa;norm+=std::abs(b);'
assert source.count(old)==1
variants={'baseline':source,'rounded_norm':source.replace(old,'sum+=b*sa; const double ab=std::abs(b); norm+=ab<.005 ? .5*(.005+ab*ab/.005) : ab;')}
old2='const double w=ratio<=.40?1:(.45-ratio)*20;'
assert source.count(old2)==1
variants['extra_guard']=source.replace('if(ratio>=.45)break;','if(ratio>=(k==1?.45:std::min(.45,.5-800./sr)))break;').replace(old2,'const double edge=k==1?.45:std::min(.45,.5-800./sr); const double w=ratio<=edge-.05?1:(edge-ratio)*20;')
variants['combined']=variants['extra_guard'].replace(old,'sum+=b*sa; const double ab=std::abs(b); norm+=ab<.005 ? .5*(.005+ab*ab/.005) : ab;')
# Additional candidates: larger rounded norm and differentiable finite ramps.
variants['rounded_norm_02']=variants['rounded_norm'].replace('.005','.02')
variants['smoothstep']=source.replace('const double t=1-double(remaining_)/length_;','const double u=1-double(remaining_)/length_; const double t=u*u*(3-2*u);')
variants['smoothstep_rounded']=variants['smoothstep'].replace(old,'sum+=b*sa; const double ab=std::abs(b); norm+=ab<.02 ? .5*(.02+ab*ab/.02) : ab;')
rows=[]
for name,header in variants.items():
 d=out/name;d.mkdir();(d/'aperture_runtime.hpp').write_text(header);(d/'fold_probe.cpp').write_bytes((root/'fold_probe.cpp').read_bytes())
 subprocess.run(['g++','-std=c++17','-O3','-ffp-contract=off',str(d/'fold_probe.cpp'),'-o',str(d/'probe')],check=True)
 subprocess.run([str(d/'probe'),str(d)],check=True)
 for raw in sorted(d.glob('*-1.raw')):
  sr,f,interval,_=map(int,raw.stem.split('-')); base=np.fromfile(raw,dtype='<f8'); errors=[]
  for os in (8,16):
   hi=np.fromfile(d/f'{sr}-{f}-{interval}-{os}.raw',dtype='<f8');sp=np.fft.rfft(hi);sp[sr//2:]=0
   ref=np.fft.irfft(sp,n=len(hi))[os-1::os];assert len(ref)==len(base)
   errors.append(float(20*np.log10(max(np.linalg.norm(base-ref)/max(np.linalg.norm(base),1e-30),1e-15))))
  rows.append(dict(variant=name,sr=sr,f=f,updates=interval,fold8_db=errors[0],fold16_db=errors[1],rms=float(np.sqrt(np.mean(base**2)))))
  for os in (1,8,16): (d/f'{sr}-{f}-{interval}-{os}.raw').unlink()
(out/'results.json').write_text(json.dumps(rows,indent=2)+'\n')
for name in variants:
 print(name,[(sr,round(max(x['fold16_db'] for x in rows if x['variant']==name and x['sr']==sr),2)) for sr in (8000,16000,48000)])
