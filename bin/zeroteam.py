"""Stage and activate pinned ZeroTeam Durability HUD Viewer without changing pack policy."""
import argparse
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import socket
import tempfile
import zipfile

# CurseForge project 1685769, file 10346665. Do not redistribute the archive.
SHA = '3750eaeff1eca0c4379340d2b759778862f0854c45e37866c5e6504d1faca076'
BP = {'pack_id':'ffc12c72-ce5c-49b9-8889-0511a3935646', 'version':[1,1,6]}
RP = {'pack_id':'8a3db70f-af02-4ceb-a17f-0d97353cbfde', 'version':[1,1,6]}
NAME = 'zeroteam-durability-hud-viewer-1.1.6'
MARKER = '[DurabilityHudViewer] Loaded.'
PACKS = {'bp': (Path('behavior_packs') / NAME, BP), 'rp': (Path('resource_packs') / NAME, RP)}
d = runpy.run_path(str(Path(__file__).with_name('durability-deploy.py')))
h = d['h']
LIVE, DATA, ASSOC = d['LIVE'], d['DATA'], d['ASSOC']
RESOURCE = ASSOC.with_name('world_resource_packs.json')


def read(path):
    return json.loads(path.read_text())


def replace_inspector(entries):
    if len(entries) != 3 or not all(d[k] in entries for k in ('DURABILITY','NAV','TELEMETRY')):
        raise RuntimeError('Expected only the inspector, navigation and telemetry')
    return [BP if e == d['DURABILITY'] else e for e in entries]


def extract(archive, root):
    if hashlib.sha256(archive.read_bytes()).hexdigest() != SHA:
        raise RuntimeError('Not the reviewed 1.1.6 archive')
    with zipfile.ZipFile(archive) as z:
        for path, _ in PACKS.values():
            (root / path).mkdir(parents=True, exist_ok=False)
        for member in z.infolist():
            prefix, *parts = member.filename.split('/')
            if prefix not in PACKS or not parts or any(p in ('', '.', '..') for p in parts):
                raise RuntimeError('Invalid pack path')
            target = (root / PACKS[prefix][0]).joinpath(*parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open('xb') as out:
                out.write(z.read(member))
    # Keep the client pack untouched. Avoid logging names/equipment and default
    # to the built-in numeric display without requiring operator privileges.
    script = root / PACKS['bp'][0] / 'scripts/main.js'
    text = script.read_text()
    text, count = re.subn(r'console\.warn\(`\[DurabilityHudViewer\] ([^`$]+)\$[^`]*`(?:,\w+)?\)',
                          lambda m: 'console.warn("[DurabilityHudViewer] ' + m[1].removesuffix('for ').strip() + '")', text)
    if count != 5 or '.name}' in text or text.count('exactValues:!1') != 1:
        raise RuntimeError('Unexpected logging or settings layout')
    # The pinned dedicated server cannot import CustomForm. Omit only the
    # operator settings UI, its command and registration, retaining w() reads.
    text = text[:text.index('import{CustomForm')] + text[text.index('var L="ztp:'):]
    text = text[:text.index('function re(e)')] + text[text.index('var ce=5,'):]
    if text.count(';U();') != 1 or 'server-ui' in text:
        raise RuntimeError('Unexpected menu registration')
    script.write_text(text.replace(';U();',';').replace('exactValues:!1', 'exactValues:!0'))
    for path, entry in PACKS.values():
        header = read(root / path / 'manifest.json')['header']
        if (header['uuid'],header['version']) != (entry['pack_id'],entry['version']):
            raise RuntimeError('Pack identity mismatch')


def validate(live):
    d['require_config']()
    if not all(h['h']['healthy'](x) for x in (live, d['inspect'](d['MANAGER']))):
        raise RuntimeError('Server or manager unhealthy')
    if h['h']['mount_source'](live,'/data') != DATA or live['Config']['Labels'].get('com.docker.compose.project') != LIVE:
        raise RuntimeError('Unexpected Docker ownership')
    for p in (ASSOC, RESOURCE, DATA, d['WORLD'], d['PACK'], d['PROPS'], d['TARGET']):
        if p.is_symlink():
            raise RuntimeError('Unexpected symlink')
    if RESOURCE.exists() or d['file_map'](d['PACK']) != d['file_map'](d['SOURCE']):
        raise RuntimeError('Unexpected world resource association or inspector drift')
    for path, _ in PACKS.values():
        destination = DATA / path
        if destination.parent.is_symlink() or destination.is_symlink() or destination.exists():
            raise RuntimeError('Unexpected existing ZeroTeam path')
    return replace_inspector(read(ASSOC))


def check_runtime(before, since, marker):
    after = h['wait_healthy']()
    if before['Id'] != after['Id'] or before['Image'] != after['Image']:
        raise RuntimeError('Bedrock replaced unexpectedly')
    log = d['wait_for'](since, lambda s: marker in s and '[VANILLA_PLUS_NAV] ready 0.2.0' in s
                        and d['event_count'](s,'telemetry.started'), 'pack startup')
    count = d['event_count'](log,'snapshot.finished')
    d['cmd']('docker','exec',LIVE,'send-command','scriptevent','bedrock_telemetry:sync','full')
    log = d['wait_for'](since,lambda s: d['event_count'](s,'snapshot.finished') > count,'fresh telemetry snapshot')
    if not h['h']['healthy'](d['inspect'](d['MANAGER'])):
        raise RuntimeError('Manager unhealthy')
    if re.search(r'(?:ERROR\] \[Scripting\]|\[(Scripting|Script)\].*\[error\])',log,re.I):
        raise RuntimeError('Script error detected during startup')
    if marker == MARKER and ('[VANILLA_PLUS_DURABILITY] ready' in log or '[DurabilityHudViewer] Could not update' in log):
        raise RuntimeError('Conflicting or failing durability monitor')


def deploy(root, apply):
    before = d['inspect'](LIVE)
    desired = validate(before)
    d['require_idle']()
    h['require_empty']()
    if not apply:
        print('PASS: ready for guarded ZeroTeam deployment')
        return
    recovery = Path(tempfile.mkdtemp(prefix='zeroteam-',dir='/var/backups/homelab/minecraft-bedrock'))
    print('Recovery:', recovery, flush=True)
    installed = []
    switched = resource_added = stopped = False
    try:
        d['require_idle']()
        if h['h']['identity'](d['inspect'](LIVE)) != h['h']['identity'](before):
            raise RuntimeError('Server changed during preflight')
        h['require_empty']()
        stopped = True
        h['compose']('stop','-t','60',LIVE)
        h['require_clean_stop'](d['inspect'](LIVE),before['Id'])
        (recovery/'backup-id').write_text(h['fresh_backup'](before['Id'])+'\n')
        d['require_config']()
        if replace_inspector(read(ASSOC)) != desired or RESOURCE.exists():
            raise RuntimeError('World associations changed')
        original = recovery / ASSOC.name
        d['cmd']('cp','-a','--',str(ASSOC),str(original))
        if ASSOC.read_bytes()!=original.read_bytes():
            raise RuntimeError('Association backup mismatch')
        for path, _ in PACKS.values():
            dst = DATA / path
            with tempfile.TemporaryDirectory(dir=dst.parent,prefix='.zero-stage-') as temp:
                pack = Path(temp)/'pack'
                shutil.copytree(root/path,pack)
                for f in [pack,*pack.rglob('*')]:
                    os.chown(f,568,568)
                    f.chmod(0o755 if f.is_dir() else 0o644)
                if dst.exists() or dst.is_symlink():
                    raise RuntimeError('New pack path conflict')
                pack.rename(dst)
                installed.append(path)
        for target, entries in ((RESOURCE,[RP]),(ASSOC,desired)):
            stage = recovery / ('new-'+target.name)
            stage.write_text(json.dumps(entries,indent=2)+'\n')
            os.chown(stage,568,568)
            stage.chmod(0o644)
            h['atomic_restore'](stage,target)
            if target == RESOURCE:
                resource_added=True
            else:
                switched=True
        since=datetime.now(timezone.utc).isoformat()
        h['compose']('start',LIVE)
        check_runtime(before,since,MARKER)
        if read(ASSOC)!=desired or read(RESOURCE)!=[RP] or h['properties'](d['PROPS']).get('texturepack-required')!='false':
            raise RuntimeError('Pack association or policy mismatch')
        if any(d['file_map'](DATA/path)!=d['file_map'](root/path) for path in installed):
            raise RuntimeError('Pack file readback mismatch')
        print('PASS: ZeroTeam 1.1.6 loaded, both packs verified; optional downloads, navigation and fresh CraftControl snapshot')
    except BaseException:
        if not stopped:
            raise
        if installed and d['inspect'](LIVE)['State']['Running']:
            h['require_empty']()
            h['compose']('stop','-t','60',LIVE)
            h['require_clean_stop'](d['inspect'](LIVE),before['Id'])
        if switched:
            if read(ASSOC)!=desired:
                raise RuntimeError('Rollback blocked by association drift')
            h['atomic_restore'](original,ASSOC)
        if resource_added:
            if read(RESOURCE)!=[RP]:
                raise RuntimeError('Rollback blocked by resource drift')
            shutil.move(str(RESOURCE),str(recovery/'failed-resource.json'))
        for path in installed:
            if d['file_map'](DATA/path)!=d['file_map'](root/path):
                raise RuntimeError('Rollback blocked by pack drift')
            shutil.move(str(DATA/path),str(recovery/path.parent.name))
        if not d['inspect'](LIVE)['State']['Running']:
            since=datetime.now(timezone.utc).isoformat()
            h['compose']('start',LIVE)
            check_runtime(before,since,'[VANILLA_PLUS_DURABILITY] ready 0.2.1')
        validate(d['inspect'](LIVE))
        print('PASS: original panel restored without reverting world progress')
        raise


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive',type=Path)
    parser.add_argument('--apply',action='store_true')
    args=parser.parse_args()
    if socket.gethostname().split('.')[0]!='nexus' or os.geteuid()!=0:
        parser.error('Run as root on Nexus only')
    with open('/run/lock/minecraft-telemetry-deploy.lock','a') as lock, open('/run/lock/craftcontrol-backup.lock','a') as backup_lock, tempfile.TemporaryDirectory(dir=args.archive.absolute().parent) as temp:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        fcntl.flock(backup_lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        extract(args.archive,Path(temp))
        deploy(Path(temp),args.apply)
