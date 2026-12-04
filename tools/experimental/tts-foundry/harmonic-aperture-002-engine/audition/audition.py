#!/usr/bin/env python3
"""Standalone Harmonic Aperture keyboard; native DSP + bounded SDL2 push audio."""
import argparse
import ctypes as C
import ctypes.util
import os
import math
import struct
import tempfile
import zlib
from pathlib import Path
import sys
import time
import tkinter as tk
from tkinter import ttk, filedialog

RATE, BLOCK, LIMIT = 48000, 512, 128
BYTES = BLOCK * 2 * C.sizeof(C.c_float)
KEYS = "awsedftgyhujkolp;"
NATIVE_FORMAT = 0x8120 if sys.byteorder == "little" else 0x9120

# The existing native APST v1 component-state wire, not a .vstpreset.
def encode_patch(colour, opening):
    if not all(math.isfinite(v) and 0 <= v <= 1 for v in (colour, opening)):
        raise ValueError("Spectral targets must be finite and normalized")
    body = struct.pack("<4sHHdd", b"APST", 1, 28, colour, opening)
    return body + struct.pack("<I", zlib.crc32(body))

def decode_patch(data):
    if len(data) != 28:
        raise ValueError("APST must contain exactly 28 bytes")
    magic, version, size, colour, opening, crc = struct.unpack("<4sHHddI", data)
    if (magic, version, size) != (b"APST", 1, 28) or crc != zlib.crc32(data[:24]):
        raise ValueError("Invalid APST header or checksum")
    encode_patch(colour, opening)  # same finite-range contract as the native codec
    return colour, opening

def read_patch(path):
    with open(path, "rb") as f:
        return decode_patch(f.read(29))

def write_patch(path, colour, opening):
    data = encode_patch(colour, opening)
    dest = Path(path)
    # Same-directory staging preserves an existing file on ordinary write failure.
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(dir=dest.parent, prefix=".apst-", delete=False) as f:
            tmp = Path(f.name)
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, dest)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)

class Engine:
    def __init__(self, path):
        self.lib = C.CDLL(str(Path(path).resolve()))
        self.lib.mhac_open.argtypes = [C.c_uint]
        self.lib.mhac_open.restype = C.c_void_p
        self.lib.mhac_close.argtypes = [C.c_void_p]
        self.lib.mhac_close.restype = None
        self.lib.mhac_render.argtypes = [C.c_void_p, C.POINTER(C.c_float), C.c_uint,
            C.POINTER(C.c_int32), C.c_uint, C.c_double, C.c_double]
        self.lib.mhac_render.restype = C.c_int
        self.handle = self.lib.mhac_open(RATE)
        if not self.handle:
            raise RuntimeError("Native engine preparation failed")
        self.buffer = (C.c_float * (BLOCK * 2))()
        self.commands = (C.c_int32 * (LIMIT * 5))()
    def render(self, events, colour, opening, frames=BLOCK):
        if not 0 < frames <= BLOCK or len(events) > LIMIT:
            raise ValueError("Native block/command capacity")
        for i, e in enumerate(events):
            if len(e) != 5 or any(type(v) is not int or not -(2**31) <= v < 2**31 for v in e):
                raise ValueError("Malformed command")
            self.commands[5*i:5*i+5] = e
        if not self.lib.mhac_render(self.handle, self.buffer, frames, self.commands,
                                    len(events), colour, opening):
            raise ValueError("Native render refused")
        return self.buffer
    def close(self):
        if self.handle:
            self.lib.mhac_close(self.handle)
            self.handle = None

# SDL2 documented SDL_AudioSpec ABI; cdecl, native-endian float32 stereo.
class AudioSpec(C.Structure):
    _fields_ = [("freq", C.c_int), ("format", C.c_uint16), ("channels", C.c_uint8),
                ("silence", C.c_uint8), ("samples", C.c_uint16), ("padding", C.c_uint16),
                ("size", C.c_uint32), ("callback", C.c_void_p), ("userdata", C.c_void_p)]

class Audio:
    def __init__(self, path=None):
        self.lib = C.CDLL(path or C.util.find_library("SDL2-2.0") or
                          ("SDL2.dll" if os.name == "nt" else "libSDL2-2.0.so.0"))
        for name, args, ret in [
            ("SDL_InitSubSystem", [C.c_uint32], C.c_int),
            ("SDL_QuitSubSystem", [C.c_uint32], None),
            ("SDL_GetError", [], C.c_char_p),
            ("SDL_GetCurrentAudioDriver", [], C.c_char_p),
            ("SDL_OpenAudioDevice", [C.c_char_p,C.c_int,C.POINTER(AudioSpec),C.POINTER(AudioSpec),C.c_int], C.c_uint32),
            ("SDL_CloseAudioDevice", [C.c_uint32], None),
            ("SDL_PauseAudioDevice", [C.c_uint32,C.c_int], None),
            ("SDL_QueueAudio", [C.c_uint32,C.c_void_p,C.c_uint32], C.c_int),
            ("SDL_GetQueuedAudioSize", [C.c_uint32], C.c_uint32),
            ("SDL_ClearQueuedAudio", [C.c_uint32], None)]:
            f = getattr(self.lib,name); f.argtypes=args; f.restype=ret
        if self.lib.SDL_InitSubSystem(16):
            raise RuntimeError(self.error())
        self.dev = 0
        try:
            desired = AudioSpec(freq=RATE, format=NATIVE_FORMAT, channels=2, samples=BLOCK)
            obtained = AudioSpec()
            self.dev = self.lib.SDL_OpenAudioDevice(None,0,C.byref(desired),C.byref(obtained),0)
            if not self.dev:
                raise RuntimeError(self.error())
            if (obtained.freq,obtained.format,obtained.channels) != (RATE,NATIVE_FORMAT,2):
                raise RuntimeError("Unexpected SDL audio format")
            self.driver = self.lib.SDL_GetCurrentAudioDriver().decode()
            self.device_frames = obtained.samples
        except BaseException:
            self.close()
            raise
    def error(self):
        return self.lib.SDL_GetError().decode(errors="replace")
    def queued(self):
        return self.lib.SDL_GetQueuedAudioSize(self.dev)
    def push(self, buffer):
        if self.lib.SDL_QueueAudio(self.dev, buffer, BYTES):
            raise RuntimeError(self.error())
    def start(self):
        self.lib.SDL_PauseAudioDevice(self.dev,0)
    def close(self):
        if self.dev:
            self.lib.SDL_PauseAudioDevice(self.dev,1)
            self.lib.SDL_ClearQueuedAudio(self.dev)
            self.lib.SDL_CloseAudioDevice(self.dev)
            self.dev=0
        self.lib.SDL_QuitSubSystem(16)

class Keyboard:
    def __init__(self, root, engine, audio, observe=None):
        self.root, self.engine, self.audio, self.observe = root,engine,audio,observe
        self.pending=[]; self.held={}; self.owners={}; self.release_jobs={}; self.closed=False
        self.blocks=0; self.empty_polls=0; self.max_queued=0; self.error=None
        self.job=None
        root.title("MHAC | Harmonic Aperture — standalone audition")
        root.geometry("760x360")
        root.minsize(640,340)
        root.protocol("WM_DELETE_WINDOW", self.close)
        box=ttk.Frame(root,padding=14); box.pack(fill="both",expand=True)
        ttk.Label(box,text="Harmonic Aperture",font=("TkDefaultFont",18,"bold")).pack(anchor="w")
        ttk.Label(box,text="Eight-voice phonetic synthesis · hold multiple letter keys to play chords").pack(anchor="w",pady=(0,12))
        controls=ttk.Frame(box); controls.pack(fill="x")
        self.lane=tk.IntVar(value=1); self.octave=tk.IntVar(value=4)
        self.colour=tk.DoubleVar(value=.7); self.opening=tk.DoubleVar(value=.5)
        ttk.Label(controls,text="Phonetic lane").grid(row=0,column=0,sticky="w")
        ttk.Spinbox(controls,from_=1,to=8,textvariable=self.lane,width=4,state="readonly").grid(row=0,column=1,sticky="w")
        ttk.Label(controls,text="Octave").grid(row=0,column=2,padx=(20,4))
        ttk.Spinbox(controls,from_=1,to=7,textvariable=self.octave,width=4,state="readonly").grid(row=0,column=3)
        ttk.Button(controls,text="Release all notes",command=self.panic).grid(row=0,column=4,padx=18)
        for i,(name,var) in enumerate([("Excitation colour",self.colour),("Spectral aperture",self.opening)],1):
            ttk.Label(controls,text=name).grid(row=i,column=0,sticky="w",pady=5)
            ttk.Scale(controls,from_=0,to=1,variable=var).grid(row=i,column=1,columnspan=4,sticky="ew",pady=5)
        controls.columnconfigure(4,weight=1)
        patches=ttk.Frame(box); patches.pack(fill="x",pady=(4,0))
        self.save_button=ttk.Button(patches,text="Save spectral patch…",command=self.save_patch)
        self.save_button.pack(side="left")
        self.load_button=ttk.Button(patches,text="Load spectral patch…",command=self.load_patch)
        self.load_button.pack(side="left",padx=5)
        self.patch_status=tk.StringVar(value="APST v1 · colour and aperture only")
        ttk.Label(patches,textvariable=self.patch_status,wraplength=330).pack(side="left",padx=5)
        keys=ttk.Frame(box);keys.pack(fill="x",pady=12)
        self.labels={}
        for k in KEYS:
            w=tk.Label(keys,text=k.upper(),relief="ridge",width=3,pady=9,bg="#ededed",fg="#222222")
            w.pack(side="left",expand=True,fill="x",padx=1)
            self.labels[k]=w
            w.bind("<ButtonPress-1>",lambda _,key=k:self.press(key,"mouse"))
            w.bind("<ButtonRelease-1>",lambda _,key=k:self.release(key,"mouse"))
        self.status=tk.StringVar(value="Starting audio…")
        ttk.Label(box,textvariable=self.status).pack(anchor="w")
        root.bind_all("<KeyPress>",self.key_down,add="+")
        root.bind_all("<KeyRelease>",self.key_up,add="+")
        root.bind("<FocusOut>",lambda _:root.after_idle(self.focus_check),add="+")
        root.bind("<Unmap>",lambda _:self.panic(),add="+")
        self.pump()
        if not self.closed: audio.start()
    def save_patch(self):
        path=filedialog.asksaveasfilename(parent=self.root, defaultextension=".apst",
            filetypes=[("Aperture spectral patch", "*.apst")], confirmoverwrite=True)
        if not path:return
        try:
            write_patch(path,self.colour.get(),self.opening.get())
            self.patch_status.set("Saved: " + Path(path).name)
        except (OSError,ValueError) as e:
            self.patch_status.set("Save refused: " + str(e))
    def load_patch(self):
        path=filedialog.askopenfilename(parent=self.root,filetypes=[("Aperture spectral patch", "*.apst")])
        if not path:return
        try:
            colour,opening=read_patch(path)  # validate both before changing either
            self.colour.set(colour);self.opening.set(opening)
            self.patch_status.set("Loaded: " + Path(path).name)
        except (OSError,ValueError) as e:
            self.patch_status.set("Load refused: " + str(e))
    def enqueue(self, event):
        if len(self.pending)>=LIMIT:
            self.panic();return False
        self.pending.append(event);return True
    def key_down(self,e):
        key=e.keysym.lower()
        if key=="semicolon":key=";"
        if len(key)==1 and key in KEYS:
            self.press(key,"keyboard");return "break"
        if e.keysym=="Escape":self.panic();return "break"
    def key_up(self,e):
        key=e.keysym.lower()
        if key=="semicolon":key=";"
        if len(key)==1 and key in KEYS:
            if key not in self.release_jobs:
                self.release_jobs[key]=self.root.after_idle(lambda:self.release(key,"keyboard"))
            return "break"
    def press(self,k,source="keyboard"):
        if self.closed:return
        if source=="keyboard" and k in self.release_jobs:
            self.root.after_cancel(self.release_jobs.pop(k))
        if k in self.held:
            self.owners[k].add(source);return
        channel=self.lane.get()-1; pitch=12*(self.octave.get()+1)+KEYS.index(k)
        pair=(channel,pitch)
        # Multiple physical controls can address one native MIDI identity.
        # Coalesce them into one note until the final owner releases it.
        if pair not in self.held.values() and not self.enqueue((1,*pair,100,0)):return
        self.held[k]=pair;self.owners[k]={source};self.labels[k].configure(bg="#9ccab7")
    def release(self,k,source="keyboard"):
        if source=="keyboard":
            job=self.release_jobs.pop(k,None)
            if job is not None:self.root.after_cancel(job)
        owners=self.owners.get(k)
        if owners is None or source not in owners:return
        owners.remove(source)
        if owners:return
        del self.owners[k]
        pair=self.held.pop(k)
        if pair not in self.held.values():self.enqueue((0,*pair,0,0))
        self.labels[k].configure(bg="#ededed")
    def panic(self):
        for job in self.release_jobs.values():self.root.after_cancel(job)
        self.release_jobs.clear()
        for k in self.held:self.labels[k].configure(bg="#ededed")
        self.held.clear();self.owners.clear();self.pending=[(3,0,0,0,0)]
    def focus_check(self):
        if not self.closed:
            w=self.root.focus_get()
            if w is None or w.winfo_toplevel()!=self.root:self.panic()
    def pump(self):
        self.job=None
        if self.closed:return
        try:
            if self.audio.queued()==0 and self.blocks:self.empty_polls+=1
            for _ in range(3):
                if self.audio.queued()>=2*BYTES:break
                events=self.pending; self.pending=[]
                b=self.engine.render(events,self.colour.get(),self.opening.get())
                if self.observe:self.observe(b)
                self.audio.push(b);self.blocks+=1
                self.max_queued=max(self.max_queued,self.audio.queued())
            self.status.set(f"{self.audio.driver} · {len(self.held)} held keys · bounded preview gain · empty queue polls {self.empty_polls}")
            self.job=self.root.after(4,self.pump)
        except Exception as e:
            self.error=str(e);self.close();raise
    def close(self):
        if self.closed:return
        self.panic();self.closed=True
        if self.job is not None:self.root.after_cancel(self.job)
        self.audio.close();self.engine.close();self.root.destroy()

def main():
    p=argparse.ArgumentParser();p.add_argument("--native",required=True);p.add_argument("--sdl")
    a=p.parse_args();root=tk.Tk();e=Engine(a.native)
    try:audio=Audio(a.sdl)
    except BaseException:e.close();root.destroy();raise
    try:app=Keyboard(root,e,audio);root.mainloop()
    finally:
        if e.handle:audio.close();e.close()
    if app.error:raise RuntimeError(app.error)
if __name__=="__main__":main()
