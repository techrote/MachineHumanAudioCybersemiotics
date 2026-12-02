"""Reproduce #874 defect on a disposable file; test successor CLI."""
import pathlib, subprocess, tempfile, struct, math, os, sys, hashlib
old,new=map(lambda x: str(pathlib.Path(x).resolve()),sys.argv[1:])
def run(exe,*args):
    return subprocess.run([exe,*map(str,args)],capture_output=True,timeout=20)
with tempfile.TemporaryDirectory() as t:
    d=pathlib.Path(t)
    source=d/'source.raw'; data=b''.join(struct.pack('<ff', .5*math.sin(i*.1),-.5*math.cos(i*.13)) for i in range(48000));source.write_bytes(data)
    victim=d/'victim.raw';victim.write_bytes(data[:800]);r=run(old,victim,victim);assert r.returncode==0 and victim.stat().st_size==0
    print('REPRO original identical-path truncation: 800 -> 0 bytes, exit 0')
    def refused(inp,out):
        r=run(new,inp,out);assert r.returncode!=0,(inp,out,r.stdout,r.stderr)
        assert source.read_bytes()==data
        assert not list(d.glob('.mhac-morph-*'))
    refused(source,source)
    h=d/'hardlink.raw';os.link(source,h);refused(source,h);assert h.read_bytes()==data
    sy=d/'symlink.raw';sy.symlink_to(source);refused(source,sy);assert sy.is_symlink()
    dangling=d/'dangling.raw';dangling.symlink_to(d/'absent');refused(source,dangling);assert dangling.is_symlink() and not (d/'absent').exists()
    existing=d/'existing.raw';existing.write_bytes(b'preserve');refused(source,existing);assert existing.read_bytes()==b'preserve'
    malformed=d/'malformed.raw';malformed.write_bytes(data[:9]);refused(malformed,existing);assert existing.read_bytes()==b'preserve';refused(malformed,d/'new.raw');assert not (d/'new.raw').exists()
    refused(d/'missing.raw',d/'new.raw');refused(d,d/'new.raw');refused(source,d/'missing-parent'/'new.raw');refused(source,d)
    print('PASS 11 rejection cases; input/output bytes and symlinks preserved; no residual staging directories')
    ref=d/'reference.raw';out=d/'output.raw';assert run(old,source,ref).returncode==0;assert run(new,source,out).returncode==0;assert ref.read_bytes()==out.read_bytes();assert len(out.read_bytes())==len(data)
    print('PASS 48,000 stereo frames exact old/new; SHA256 '+hashlib.sha256(out.read_bytes()).hexdigest())
    empty=d/'empty.raw';empty.touch();result=d/'empty-result.raw';assert run(new,empty,result).returncode==0 and result.stat().st_size==0
    # Concurrent independent invocations compete for the same fresh output.
    contest=d/'contest.raw';procs=[subprocess.Popen([new,str(source),str(contest)],stdout=subprocess.PIPE,stderr=subprocess.PIPE) for _ in range(4)]
    for p in procs:p.communicate(timeout=20)
    assert sorted(p.returncode for p in procs)==[0,1,1,1];assert contest.read_bytes()==ref.read_bytes();assert not list(d.glob('.mhac-morph-*'))
    print('PASS empty input and four-way output contention: one winner, exact bytes, no staging residue')
