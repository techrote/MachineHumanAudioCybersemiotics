#!/usr/bin/env python3
"""Build the pinned real Bespoke application with the opt-in qualification patch.

Only an isolated checkout at PIN is accepted. This is not a replacement plugin
build. The source archive/licence receipt must accompany any binary distribution.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

PIN = 'e5195c38fdb2a7de5372a5e6d86fc63a0e433450'
HERE = Path(__file__).resolve().parent
BUILD_STARTED = time.time()
SYSTEM_DEPENDENCY_SWITCHES = ('BESPOKE_SYSTEM_JUCE','BESPOKE_DEVENDORED_SYSTEM_JUCE','BESPOKE_SYSTEM_PYBIND11','BESPOKE_SYSTEM_JSONCPP','BESPOKE_SYSTEM_TUNING_LIBRARY','BESPOKE_SYSTEM_ABLETONLINK','BESPOKE_SYSTEM_READERWRITERQUEUE')
DEPENDENCIES = {
 'libs/JUCE': '4f43011b96eb0636104cb3e433894cda98243626',
 'libs/ableton-link': 'a4e4c2f3e598e28e5bea90002f954b997b8c8c53',
 'libs/ableton-link/modules/asio-standalone': '01b4e87c04abd4daec58e40463bcdc150085b269',
 'libs/exprtk': 'ca58bbd8bcf1165dbe20268e91ccfd2d0e18e5dc',
 'libs/json/jsoncpp': '5defb4ed1a4293b8e2bf641e16b156fb9de498cc',
 'libs/oddsound-mts/MTS-ESP': 'fcfaa59a043d515d288c9d587bf61a0a7d7571a8',
 'libs/pybind11': 'd6ae0e163a6fb414c81c7f4a98291460e5a18bfe',
 'libs/readerwriterqueue': '8e7627d18c2108aca178888d88514179899a044f',
 'libs/tuning-library': 'eb8617be49ac3c2436cf54de6bff94a1b1c94acf',
}

def run(cmd, cwd=None, capture=False):
 return subprocess.run(cmd, cwd=cwd, check=True, text=True,
                       stdout=subprocess.PIPE if capture else None,
                       stderr=subprocess.STDOUT if capture else None,
                       timeout=3600).stdout

def digest(path):
 h=hashlib.sha256()
 with open(path,'rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
 return h.hexdigest()

def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--source',required=True,type=Path)
 p.add_argument('--build',required=True,type=Path)
 p.add_argument('--output',required=True,type=Path)
 p.add_argument('--cmake',default=os.environ.get('CMAKE_COMMAND','cmake'))
 p.add_argument('--generator',default='Ninja')
 p.add_argument('--parallel','--jobs',dest='parallel',type=int,default=2)
 p.add_argument('--cmake-arg',action='append',default=[])
 p.add_argument('--windows-software-opengl',action='store_true',help='source-build pinned Mesa softpipe WGL beside the isolated Windows application')
 a=p.parse_args(); source=a.source.resolve(); build=a.build.resolve()
 if not 1<=a.parallel<=32: p.error('--jobs/--parallel must be between 1 and 32')
 if a.windows_software_opengl and os.name!='nt': p.error('--windows-software-opengl is Windows only')
 os.environ['CMAKE_BUILD_PARALLEL_LEVEL']=str(a.parallel)
 sha=run(['git','rev-parse','HEAD'],source,True).strip()
 if sha!=PIN: raise RuntimeError(f'Bespoke pin mismatch: {sha}')
 deps={}
 for path,expected in DEPENDENCIES.items():
  actual=run(['git','rev-parse','HEAD'],source/path,True).strip()
  if actual!=expected: raise RuntimeError(f'submodule mismatch: {path} {actual}')
  if run(['git','status','--porcelain','--untracked-files=all'],source/path,True).strip():
   raise RuntimeError(f'dirty submodule: {path}')
  deps[path]=actual
 untracked=set(run(['git','ls-files','--others','--exclude-standard'],source,True).splitlines())
 allowed_copies={'Source/MHACQualification.h','Source/MHACQualification.cpp'}
 if not untracked.issubset(allowed_copies): raise RuntimeError(f'unexpected untracked upstream source: {sorted(untracked-allowed_copies)}')
 patch=HERE/'upstream.patch'
 inputs={x.name:digest(x) for x in [patch,HERE/'MHACQualification.h',HERE/'MHACQualification.cpp',HERE/'build.py',HERE/'provision_windows_opengl.py',HERE/'windows-opengl-lock.json']}
 applied=subprocess.run(['git','apply','--reverse','--check',str(patch)],cwd=source,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0
 if not applied:
  if run(['git','status','--porcelain','--untracked-files=no'],source,True).strip():
   raise RuntimeError('upstream has unrecognised tracked modifications')
  run(['git','apply','--check',str(patch)],source)
  run(['git','apply',str(patch)],source)
 # Reverse-check alone does not establish absence of unrelated changes.
 actual_diff=run(['git','diff','--binary','HEAD'],source,True)
 if actual_diff.replace('\r\n','\n')!=patch.read_text().replace('\r\n','\n'):
  raise RuntimeError('upstream diff differs from the exact qualification patch')
 for name in ['MHACQualification.h','MHACQualification.cpp']:
  shutil.copyfile(HERE/name,source/'Source'/name)
  if digest(source/'Source'/name)!=inputs[name]: raise RuntimeError(f'generated adapter copy mismatch: {name}')
 build.mkdir(parents=True,exist_ok=True)
 command=[a.cmake,'-S',str(source),'-B',str(build),'-G',a.generator,
  '-DCMAKE_BUILD_TYPE=Release','-DBESPOKE_MHAC_QUALIFICATION=ON',
  '-DBESPOKE_ENABLE_PYTHON=OFF','-DBESPOKE_ENABLE_PLUGIN_HOSTING=ON',
  '-DBESPOKE_PORTABLE=OFF','-DBESPOKE_USE_CCACHE=OFF',
  '-DBESPOKE_VST2_SDK_LOCATION=','-DBESPOKE_ASIO_SDK_LOCATION=',
  '-DBESPOKE_SPACEMOUSE_SDK_LOCATION=',
  *['-D'+name+'=OFF' for name in SYSTEM_DEPENDENCY_SWITCHES],
  '-DBESPOKE_JUCE_LOCATION='+str(source/'libs/JUCE'),*a.cmake_arg]
 run(command)
 cache={}
 for line in (build/'CMakeCache.txt').read_text().splitlines():
  if line.startswith(('#','//')) or '=' not in line or ':' not in line.split('=',1)[0]: continue
  key,value=line.split('=',1); cache[key.split(':',1)[0]]=value
 boolean_policy={**{name:False for name in SYSTEM_DEPENDENCY_SWITCHES},'BESPOKE_MHAC_QUALIFICATION':True,'BESPOKE_ENABLE_PLUGIN_HOSTING':True,'BESPOKE_ENABLE_PYTHON':False,'BESPOKE_PORTABLE':False,'BESPOKE_USE_CCACHE':False}
 for name,expected in boolean_policy.items():
  actual=cache.get(name,'').upper()
  if actual not in ({'ON','TRUE','YES','1'} if expected else {'OFF','FALSE','NO','0'}): raise RuntimeError(f'configured host policy mismatch: {name}={actual}')
 if Path(cache.get('BESPOKE_JUCE_LOCATION','')).resolve()!=(source/'libs/JUCE').resolve(): raise RuntimeError('configured JUCE location differs from pinned recursive source')
 for name in ['BESPOKE_VST2_SDK_LOCATION','BESPOKE_ASIO_SDK_LOCATION','BESPOKE_SPACEMOUSE_SDK_LOCATION']:
  if cache.get(name): raise RuntimeError(f'optional proprietary SDK unexpectedly enabled: {name}')
 configured_policy={name:cache[name] for name in sorted(boolean_policy)}
 configured_policy['BESPOKE_JUCE_LOCATION']=cache['BESPOKE_JUCE_LOCATION']
 configured_values={key:value for key,value in cache.items() if key.startswith('BESPOKE_') or key in {'CMAKE_C_COMPILER','CMAKE_CXX_COMPILER','CMAKE_C_FLAGS','CMAKE_CXX_FLAGS','CMAKE_C_FLAGS_RELEASE','CMAKE_CXX_FLAGS_RELEASE','CMAKE_EXE_LINKER_FLAGS','CMAKE_MAKE_PROGRAM','CMAKE_C_COMPILER_LAUNCHER','CMAKE_CXX_COMPILER_LAUNCHER','CMAKE_PREFIX_PATH'}}
 run([a.cmake,'--build',str(build),'--config','Release','--target','BespokeSynth','--parallel',str(a.parallel)])
 name='BespokeSynth.exe' if os.name=='nt' else 'BespokeSynth'
 candidates=[x for x in (build/'Source'/'BespokeSynth_artefacts').rglob(name) if x.is_file()]
 if len(candidates)!=1: raise RuntimeError(f'executable not unambiguous: {candidates}')
 exe=candidates[0].resolve()
 resource=exe.parent/'resource'
 if not resource.is_dir() or resource.is_symlink(): raise RuntimeError('native adjacent resource directory missing/symlink')
 payload={}; total=0
 expected_resources={str(Path(path).relative_to('resource')).replace('\\','/') for path in run(['git','ls-tree','-r','--name-only','HEAD','--','resource/'],source,True).splitlines()}
 for path in sorted(resource.rglob('*')):
  if path.is_symlink(): raise RuntimeError(f'native resource symlink: {path}')
  if not path.is_file(): continue
  relative=path.relative_to(resource).as_posix(); total+=path.stat().st_size
  if len(payload)>=4096 or total>512*1024*1024: raise RuntimeError('native resource tree exceeds bound')
  if relative not in expected_resources: raise RuntimeError(f'unexpected native resource: {relative}')
  payload[relative]=digest(path)
  if payload[relative]!=digest(source/'resource'/relative): raise RuntimeError(f'native resource copy differs from pinned source: {relative}')
 if set(payload)!=expected_resources: raise RuntimeError('native resource copy is incomplete')
 graphics=None
 if a.windows_software_opengl:
  from provision_windows_opengl import provision
  graphics_work=(Path(os.environ.get('RUNNER_TEMP',str(build.parent)))/'mhac-opengl-builds').resolve()
  if graphics_work==source or source in graphics_work.parents: raise RuntimeError('graphics source/build staging must remain outside the pristine host source')
  graphics=provision(graphics_work,exe.parent,a.output.parent/'windows-opengl-receipt.json',min(a.parallel,8))
 elif any((exe.parent/name).exists() for name in ['opengl32.dll','libgallium_wgl.dll']):
  raise RuntimeError('adjacent software graphics DLLs require explicit --windows-software-opengl provenance')
 if any(digest(HERE/name)!=value for name,value in inputs.items()): raise RuntimeError('adapter source changed during build')
 if any(digest(source/'Source'/name)!=inputs[name] for name in ['MHACQualification.h','MHACQualification.cpp']): raise RuntimeError('compiled adapter copy changed during build')
 receipt={'schema_version':1,'host':'bespoke','status':'PASS','source_sha':PIN,'source_tree':run(['git','rev-parse','HEAD^{tree}'],source,True).strip(),'build_options':command[7:],'executable':str(exe),
  'executable_sha256':digest(exe),'host_source_sha':PIN,
  'host_source_tree':run(['git','rev-parse','HEAD^{tree}'],source,True).strip(),
  'dependencies':deps,'juce_version':'7.0.12',
  'runtime_resources':[{'root':str(resource),'payload':payload}],
  'configured_dependency_policy':configured_policy,'configured_cmake_values':configured_values,
  'adapter_files':inputs,
  'configure_command':command,'cmake_version':run([a.cmake,'--version'],capture=True),
  'qualification_kind':'instrumented-application','modified_host_binary_redistribution':'not-authorized-by-this-build-receipt'}
 if graphics:
  receipt['windows_software_opengl']=graphics
  receipt['runtime_libraries']=graphics['runtime_libraries']
  receipt['build_options'].append('--windows-software-opengl')
 a.output.parent.mkdir(parents=True,exist_ok=True)
 a.output.write_text(json.dumps(receipt,indent=2)+'\n')
 print(json.dumps({'executable':str(exe),'receipt':str(a.output)}))
if __name__=='__main__':
 try:
  main()
 except Exception as error:
  if '--output' in sys.argv:
   output=Path(sys.argv[sys.argv.index('--output')+1])
   output.parent.mkdir(parents=True,exist_ok=True)
   failure={'schema_version':1,'host':'bespoke','status':'FAIL','source_sha':PIN,'error':str(error)}
   graphics=output.parent/'windows-opengl-receipt.json'
   if '--windows-software-opengl' in sys.argv and graphics.is_file() and graphics.stat().st_mtime>=BUILD_STARTED and graphics.stat().st_size<16*1024*1024:
    failure['windows_software_opengl']=json.loads(graphics.read_text(encoding='utf-8'))
   output.write_text(json.dumps(failure,indent=2)+'\n')
  raise
