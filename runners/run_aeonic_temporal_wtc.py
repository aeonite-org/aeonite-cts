#!/usr/bin/env python3
"""Recognized WTC snapshot0.1 and explicit mutable next; no transcript-based qualification."""
import argparse
import hashlib
import types
import json
from pathlib import Path
import sys
from run_aeonic_arithmetic import decode, digest, require
from wtc_binding_checks import (Runner as MutableRunner,logical_bytes,validate_assessment,
                               LANE,CAPS,PROFILE,BINDING)
ROOT=Path(__file__).resolve().parents[1]
NEXT=ROOT/'cts'/LANE/'v1'/f'{LANE}-cts.v1.next.json'
DEFAULT=ROOT/'cts'/LANE/'v1'/f'{LANE}-cts.v1.snapshot-0.1.json'
FROZEN_MANIFEST_SHA256='a627eb27b16e2121dc7039cf9e264c9205c155af246722b3ce3cb2a74ab8a418'
FROZEN_CHECKER_SHA256='f4a5a06c5c9ffeaa3b5638c1b0afa73bbc0ba97306c3d89828dfa46e5c6fc452'

class Runner:
    fill=staticmethod(MutableRunner.fill)
    def __new__(cls,args):
        require(args.capability_set in {'all',*CAPS},'Unsupported complete capability selection')
        path=args.manifest.resolve();raw=path.read_bytes();m=decode(raw.decode('utf8'))
        meta=m.get('meta',{}) if isinstance(m,dict) else {}
        frozen=(path==DEFAULT.resolve() or isinstance(meta,dict) and
                (meta.get('snapshot_id')==LANE+'-cts-v1-snapshot-0.1' or
                 meta.get('target')==LANE+'-v1-snapshot-0.1' or
                 isinstance(meta.get('conformance'),dict) and meta['conformance'].get('stable') is True))
        if not frozen:return MutableRunner(args)
        require(hashlib.sha256(raw).hexdigest()==FROZEN_MANIFEST_SHA256,'Unrecognized or modified immutable WTC manifest')
        checker=ROOT/'runners/wtc_snapshot_0_1.py'
        checker_bytes=checker.read_bytes()
        require(hashlib.sha256(checker_bytes).hexdigest()==FROZEN_CHECKER_SHA256,'Immutable WTC checker changed')
        # Execute the verified source, without a second path acquisition or pyc cache.
        module=types.ModuleType('aeonic_wtc_snapshot_0_1');module.__file__=str(checker)
        exec(compile(checker_bytes,str(checker),'exec'),module.__dict__)
        runner=module.Runner(args,raw)
        require(digest(path)==FROZEN_MANIFEST_SHA256,'Immutable WTC manifest changed during validation')
        # The dispatcher may evolve, but must not change during an execution.
        runner.artifacts[Path(__file__).resolve()]=digest(Path(__file__).resolve())
        return runner

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--specs-root',type=Path,required=True)
    choice=p.add_mutually_exclusive_group();choice.add_argument('--manifest',type=Path);choice.add_argument('--next',action='store_true')
    p.add_argument('--capability-set',choices=['all']+list(CAPS),default='all');p.add_argument('--check',action='store_true');p.add_argument('--sut');p.add_argument('--cwd',type=Path,default=Path.cwd());p.add_argument('--timeout',type=float,default=20)
    a=p.parse_args();a.manifest=a.manifest or (NEXT if a.next else DEFAULT)
    try:
        require(a.check or bool(a.sut),'--sut required for execution');require(0<a.timeout<float('inf'),'Positive finite timeout required')
        report=Runner(a).run(a.check);print(json.dumps(report,indent=2));return int(bool(report['failures']))
    except Exception as e:print(json.dumps({'status':'harness-error','failure':str(e)[:600],'stable_conformance_claim':False}));return 2
if __name__=='__main__':sys.exit(main())
