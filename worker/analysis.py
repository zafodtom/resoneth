"""Offline, streaming verification; DR compatibility is intentionally not claimed."""
import hashlib
import math
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path
from core.identity import fingerprint
from core.ingest_shared import file_hash,stat_info

def streaminfo(file):
    with file.open('rb') as f:
        header=f.read(8)
        if len(header)!=8 or header[:4]!=b'fLaC' or header[4]&127 or int.from_bytes(header[5:],'big')!=34:
            raise ValueError('Invalid FLAC STREAMINFO')
        data=f.read(34)
        if len(data)!=34:raise ValueError('Truncated STREAMINFO')
    raw=int.from_bytes(data[10:18],'big')
    return dict(rate=raw>>44,channels=((raw>>41)&7)+1,bits=((raw>>36)&31)+1,
                samples=raw&((1<<36)-1),md5=data[18:34].hex())

def analyze(file):
    before=stat_info(file)
    payload=fingerprint(file,lambda:None)
    result=dict(payload=payload,sha256=file_hash(file),integrity='unsupported',dr_state='unverified')
    if file.suffix.lower()!='.flac':
        # No claim of DSF/DFF decoded equivalence or safe writer.
        return result
    meta=streaminfo(file)
    result.update(meta)
    fmt={16:'s16le',24:'s24le',32:'s32le'}.get(meta['bits'])
    if not fmt or not meta['rate'] or not meta['channels'] or not meta['samples']:
        return result
    if not shutil.which('ffmpeg'):
        return result
    if shutil.which('flac'):
        tested=subprocess.run(['flac','--silent','--test',str(file)],stdin=subprocess.DEVNULL,
                              stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=3600)
        if tested.returncode:
            return dict(result,integrity='corrupt')
    sha=hashlib.sha256();md5=hashlib.md5(usedforsecurity=False)
    count=0;peak=0;power=0;clip=0
    width=meta['bits']//8
    # ffmpeg emits native-rate/width PCM; no resampling, gain, channel remix or audio output file.
    cmd=['ffmpeg','-nostdin','-v','error','-xerror','-err_detect','explode','-threads','1',
         '-i',str(file),'-map','0:a:0','-c:a','pcm_'+fmt,'-f',fmt,'pipe:1']
    import threading
    with tempfile.TemporaryFile() as err:
        proc=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=err)
        timed=threading.Event()
        def kill():
            timed.set();proc.kill()
        timer=threading.Timer(3600,kill);timer.daemon=True;timer.start()
        try:
            carry=b''
            while True:
                chunk=proc.stdout.read(1024*1024)
                if not chunk:break
                sha.update(chunk);md5.update(chunk);count+=len(chunk)
                buf=carry+chunk;n=len(buf)//width*width;carry=buf[n:]
                # Calculate sample peak/RMS, not a purported TT DR algorithm.
                if width==2: values=(x[0] for x in struct.iter_unpack('<h',buf[:n]))
                elif width==4: values=(x[0] for x in struct.iter_unpack('<i',buf[:n]))
                else: values=(int.from_bytes(buf[i:i+3],'little',signed=True) for i in range(0,n,3))
                limit=1<<(meta['bits']-1)
                for x in values:
                    peak=max(peak,abs(x));power+=(x/limit)**2
                    clip+=int(x in (-limit,limit-1))
            status=proc.wait()
        finally:
            timer.cancel()
            if proc.poll() is None:proc.kill();proc.wait()
            proc.stdout.close()
    if timed.is_set() or status or carry or count!=meta['samples']*meta['channels']*width:
        return dict(result,integrity='corrupt')
    if meta['md5']!='0'*32 and meta['md5']!=md5.hexdigest():
        return dict(result,integrity='corrupt')
    if stat_info(file)!=before or file_hash(file)!=result['sha256']:
        raise ValueError('File changed during verification')
    def db(value):return 20*math.log10(value) if value>0 else None
    return dict(result,integrity='verified',pcm_sha256=sha.hexdigest(),
                decoded_md5=md5.hexdigest(),peak_dbfs=db(peak/(1<<(meta['bits']-1))),
                rms_dbfs=db(math.sqrt(power/(count//width))),clipping_samples=clip,
                method='ffmpeg-pcm-v1',decoder=subprocess.check_output(['ffmpeg','-version'],text=True).splitlines()[0][:200])
