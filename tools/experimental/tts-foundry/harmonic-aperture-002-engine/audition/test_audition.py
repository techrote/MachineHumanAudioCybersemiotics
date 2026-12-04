#!/usr/bin/env python3
"""Native rendering and synthetic Tk/SDL2 dummy-device execution. Never opens hardware."""
import ctypes as C
import hashlib
import math
import os
from pathlib import Path
import struct
import sys
import tkinter as tk
import wave
os.environ['SDL_AUDIODRIVER']='dummy'
from audition import Engine, Audio, Keyboard, BLOCK, RATE, BYTES

def blob(b,n=BLOCK):return C.string_at(b, n*8)
def parity(path):
    a,b=Engine(path),Engine(path)
    try:
        e=[(1,0,48,100,0),(1,3,55,90,37),(1,6,60,96,127),(2,0,48,40,255),(0,3,55,0,511)]
        whole=blob(a.render(e,.8,.25))
        split=b''
        for start,end in [(0,1),(1,37),(37,128),(128,256),(256,512)]:
            ev=[(*v[:4],v[4]-start) for v in e if start<=v[4]<end]
            split+=blob(b.render(ev,.8,.25,end-start),end-start)
        assert whole==split and any(whole)
        old=blob(a.buffer)
        for bad in [[(1,16,60,1,0)],[(1,1,128,1,0)],[(1,1,60,128,0)],[(1,1,60,1,512)],[(0,1,60,1,10),(1,1,60,1,0)]]:
            try:a.render(bad,.8,.25);raise AssertionError('invalid command accepted')
            except ValueError:pass
            assert blob(a.buffer)==old
        assert blob(a.render([], .8,.25))==blob(b.render([], .8,.25))
        for x in (a,b):x.render([(3,0,0,0,0)],.8,.25)
        for i in range(10):
            sa=blob(a.render([],.8,.25));sb=blob(b.render([],.8,.25));assert sa==sb
        assert not any(sa) # IEEE +0.0 stereo
        dense=Engine(path)
        try:
            peak=0.0
            notes=[(1,i,36+3*i,127,0) for i in range(8)]
            for i in range(120):
                samples=dense.render(notes if i==0 else [], (i%17)/16, (i%11)/10)
                assert all(math.isfinite(x) and abs(x)<=.350001 for x in samples)
                peak=max(peak,max(map(abs,samples)))
            print(f'native: 8-voice modulation stress peak={peak:.8f}')
        finally:dense.close()
        print('native: exact arbitrary block splits; malformed commands transactional; release silence PASS')
    finally:a.close();b.close()

def gui(path,out):
    r=tk.Tk();e=Engine(path);audio=Audio();assert audio.driver=='dummy'
    captures=[]; app=Keyboard(r,e,audio,lambda b:captures.append(blob(b)))
    failures=[]
    def stage(fn):
        def wrapped():
            try:fn()
            except BaseException as x:__import__("traceback").print_exc();failures.append(repr(x));app.close()
        return wrapped
    def down():
        r.focus_force();r.event_generate('<KeyPress>',keysym='a');r.event_generate('<KeyPress>',keysym='d');r.event_generate('<KeyPress>',keysym='g')
        assert len(app.held)==3
        r.event_generate('<KeyPress>',keysym='a');assert len(app.held)==3
    def change():
        app.lane.set(7);app.colour.set(.95);app.opening.set(.15)
        r.event_generate('<KeyPress>',keysym='j');assert app.held['a'][0]==0 and app.held['j'][0]==6
    def release():
        for k in 'adgj':r.event_generate('<KeyRelease>',keysym=k)
    def silence():assert not app.held
    def more():
        app.lane.set(4);app.colour.set(.2);app.opening.set(.8)
        for k in 'afj':r.event_generate('<KeyPress>',keysym=k)
        assert len(app.held)==3
    def stop():
        r.event_generate('<KeyPress>',keysym='Escape');assert not app.held
    def focus_loss():
        r.event_generate("<KeyPress>",keysym="a");assert app.held
        other=tk.Toplevel(r);other.title("synthetic focus target");other.update();other.focus_force()
        def check():
            assert not app.held
            other.destroy();r.focus_force()
        r.after(80,stage(check))
    def mouse():
        app.labels["s"].event_generate("<ButtonPress-1>");assert "s" in app.held
        app.labels["s"].event_generate("<ButtonRelease-1>");assert "s" not in app.held
    def finish():
        assert app.blocks>100 and app.max_queued<=3*BYTES and not app.error
        x=[v[0] for v in struct.iter_unpack('=f',b''.join(captures))]
        assert all(math.isfinite(v) and abs(v)<=.350001 for v in x)
        assert max(abs(v) for v in x)>0.001 and not any(x[-BLOCK*4:])
        with wave.open(str(out),'wb') as f:
            f.setnchannels(2);f.setsampwidth(2);f.setframerate(RATE)
            f.writeframes(b''.join(struct.pack('<h',round(v*32767)) for v in x))
        print(f'gui: synthetic Tk key events, lane changes, sliders, all-off, focus loss, mouse, SDL2 dummy device PASS; blocks={app.blocks} max_queued={app.max_queued} empty_polls={app.empty_polls} peak={max(map(abs,x)):.8f} rms={(sum(v*v for v in x)/len(x))**.5:.8f}')
        print(f'wav_sha256 {hashlib.sha256(out.read_bytes()).hexdigest()}')
        app.close()
    for ms,fn in [(100,down),(700,change),(1300,release),(1500,silence),(1600,more),(2200,stop),(2300,focus_loss),(2480,mouse),(2900,finish)]:r.after(ms,stage(fn))
    r.after(5000,lambda:(failures.append('timeout'),app.close()))
    r.mainloop()
    if failures or app.error:raise AssertionError((failures,app.error))
    assert not e.handle and not audio.dev
if __name__=='__main__':
    path=sys.argv[1];parity(path);gui(path,Path(sys.argv[2]))
