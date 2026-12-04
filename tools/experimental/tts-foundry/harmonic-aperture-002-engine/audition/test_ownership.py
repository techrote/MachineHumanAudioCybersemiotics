#!/usr/bin/env python3
"""Actual Tk event and native waveform regression for shared note ownership."""
import ctypes as C
import os
import sys
import tkinter as tk
os.environ['SDL_AUDIODRIVER']='dummy'
from audition import Audio, Engine, Keyboard, BLOCK


def run(path, scenario):
    root=tk.Tk(); eng=Engine(path); ref=Engine(path); audio=Audio()
    app=Keyboard(root,eng,audio)
    try:
        assert audio.driver=='dummy'
        # Freeze autonomous scheduling, then step real engines against a
        # single-note reference. The initial two silent blocks are matched.
        root.after_cancel(app.job); app.job=None
        for _ in range(app.blocks): ref.render([], .7, .5)
        root.update(); root.focus_force(); root.update()
        def key(k, down=True):
            root.event_generate('<KeyPress>' if down else '<KeyRelease>',keysym=k)
            root.update_idletasks()
        def mouse(k, down=True):
            app.labels[k].event_generate('<ButtonPress-1>' if down else '<ButtonRelease-1>')
        def match(expected=(), blocks=1):
            for n in range(blocks):
                events=app.pending; app.pending=[]
                actual=C.string_at(eng.render(events,.7,.5),BLOCK*8)
                wanted=C.string_at(ref.render(expected if n==0 else [],.7,.5),BLOCK*8)
                assert actual==wanted, (scenario,n,events,expected)
            return actual
        if scenario=='octave-alias':
            app.octave.set(5); key('a'); match([(1,0,72,100,0)],4)
            app.octave.set(4); key('k'); match(blocks=4)
            key('a',False); match(blocks=12); assert 'k' in app.held
            key('k',False); final=match([(0,0,72,0,0)],20)
        elif scenario=='mouse-first':
            mouse('a'); match([(1,0,60,100,0)],4)
            key('a'); match(blocks=4)
            mouse('a',False); match(blocks=12); assert 'a' in app.held
            key('a',False); final=match([(0,0,60,0,0)],20)
        elif scenario=='keyboard-first':
            key('a'); match([(1,0,60,100,0)],4)
            mouse('a'); match(blocks=4)
            key('a',False); match(blocks=12); assert 'a' in app.held
            mouse('a',False); final=match([(0,0,60,0,0)],20)
        elif scenario=='panic':
            key('a'); mouse('a'); match([(1,0,60,100,0)],4)
            app.panic(); final=match([(3,0,0,0,0)],20)
            key('a',False); mouse('a',False); match(); assert not app.held
            key('a'); match([(1,0,60,100,0)],4)
            key('a',False); final=match([(0,0,60,0,0)],20)
        else: raise AssertionError(scenario)
        assert not app.held and not any(final), scenario
        print(scenario, 'PASS exact reference audio, final silence')
    finally:
        app.close(); ref.close()

if __name__=='__main__':
    for scenario in sys.argv[2:] or ['octave-alias','mouse-first','keyboard-first','panic']:
        run(sys.argv[1],scenario)
