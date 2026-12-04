"""Canonical native codec parity, filesystem and Tk/native audio regression."""
import ctypes as C
import os
from pathlib import Path
import random
import struct
import subprocess
import sys
import tempfile
import tkinter as tk
from unittest.mock import patch
import zlib
os.environ['SDL_AUDIODRIVER']='dummy'
from audition import Audio, Engine, Keyboard, BLOCK, encode_patch, decode_patch, read_patch, write_patch


def compare(oracle):
    samples=[(0,.5),(.125,.875),(1,0),(.7,.3)]
    native=subprocess.check_output([oracle,'samples'],text=True).splitlines()
    assert native==[encode_patch(*t).hex() for t in samples]
    rng=random.Random(823)
    good=[encode_patch(*t) for t in samples]+[encode_patch(rng.random(),rng.random()) for _ in range(128)]
    invalid=[]
    for i in range(224):
        b=bytearray(good[1]);b[i//8]^=1<<(i%8);invalid.append(bytes(b))
    for v in (-.001,1.001,float('nan'),float('inf')):
        b=struct.pack('<4sHHdd',b'APST',1,28,v,.5);invalid.append(b+struct.pack('<I',zlib.crc32(b)))
    invalid += [good[0][:-1],good[0]+b'x',b'x']
    fixtures=good+invalid
    out=subprocess.check_output([oracle,'validate'],input='\n'.join(b.hex() for b in fixtures)+'\n',text=True).splitlines()
    assert out==[b.hex() for b in good]+['REFUSE']*len(invalid)
    for b in good:assert encode_patch(*decode_patch(b))==b
    for b in invalid:
        try:decode_patch(b)
        except ValueError:continue
        raise AssertionError('accepted malformed APST')
    print('native codec parity:',len(good),'valid,',len(invalid),'refused')


def gui(native, directory):
    p=directory/'test.apst';bad=directory/'bad.apst';bad.write_bytes(b'invalid')
    root=tk.Tk();eng=Engine(native);ref=Engine(native);audio=Audio();app=Keyboard(root,eng,audio)
    try:
        assert audio.driver=='dummy'
        root.after_cancel(app.job);app.job=None
        for _ in range(app.blocks):ref.render([], .7,.5)
        root.update();root.focus_force();root.update()
        app.colour.set(.125);app.opening.set(.875)
        with patch('audition.filedialog.asksaveasfilename',return_value=str(p)):app.save_button.invoke()
        assert p.read_bytes()==encode_patch(.125,.875)
        old=p.read_bytes()
        with patch('audition.os.replace',side_effect=OSError('simulated publication refusal')):
            try:write_patch(p,.2,.3)
            except OSError:pass
            else:raise AssertionError('publication unexpectedly accepted')
        assert p.read_bytes()==old and not list(directory.glob('.apst-*'))
        app.colour.set(.7);app.opening.set(.5)
        with patch('audition.filedialog.askopenfilename',return_value=str(bad)):app.load_button.invoke()
        assert (app.colour.get(),app.opening.get())==(.7,.5) and 'refused' in app.patch_status.get()
        with patch('audition.filedialog.askopenfilename',return_value=''):app.load_button.invoke()
        assert (app.colour.get(),app.opening.get())==(.7,.5)
        with patch('audition.filedialog.askopenfilename',return_value=str(p)):app.load_button.invoke()
        assert (app.colour.get(),app.opening.get())==(.125,.875) and 'Loaded' in app.patch_status.get()
        assert read_patch(p)==(.125,.875)
        # Compare actual restored UI values in the native engine with direct targets.
        app.press('a');nonzero=False
        for i in range(12):
            events=app.pending;app.pending=[]
            a=C.string_at(eng.render(events,app.colour.get(),app.opening.get()),BLOCK*8)
            b=C.string_at(ref.render([(1,0,60,100,0)] if i==0 else [],.125,.875),BLOCK*8)
            assert a==b;nonzero |= any(a)
        assert nonzero
        app.release('a')
        for i in range(20):
            events=app.pending;app.pending=[]
            a=C.string_at(eng.render(events,app.colour.get(),app.opening.get()),BLOCK*8)
            b=C.string_at(ref.render([(0,0,60,0,0)] if i==0 else [],.125,.875),BLOCK*8)
            assert a==b
        assert not any(a)
        print('Tk buttons, refusal/cancel, atomic failure, 16384 exact native stereo frames, final silence PASS')
    finally:
        app.close();ref.close()

if __name__=='__main__':
    compare(sys.argv[2])
    with tempfile.TemporaryDirectory() as d:gui(sys.argv[1],Path(d))
