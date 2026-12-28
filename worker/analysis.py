"""Offline, streaming verification; DR compatibility is intentionally not claimed."""
import hashlib
import os
import stat
from core.dr import Meter
import math
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path
from core.identity import fingerprint
from core.ingest_shared import file_hash,stat_info,file_identity
try:
    import numpy as np
except ImportError:
    np=None

def pcm_block(buf,width,channels):
    """Native little-endian PCM; int24 sign extension without Python sample loops."""
    if width==3:
        b=np.frombuffer(buf,dtype=np.uint8).reshape(-1,3).astype(np.int32)
        values=b[:,0]|(b[:,1]<<8)|(b[:,2]<<16)
        values=(values^0x800000)-0x800000
    else:values=np.frombuffer(buf,dtype='<i2' if width==2 else '<i4')
    return values.reshape(-1,channels)


def streaminfo(file):
    with file.open('rb') as f:
        return read_streaminfo(f)

def read_streaminfo(f):
    header=f.read(8)
    if len(header)!=8 or header[:4]!=b'fLaC' or header[4]&127 or int.from_bytes(header[5:],'big')!=34:
        raise ValueError('Invalid FLAC STREAMINFO')
    data=f.read(34)
    if len(data)!=34:raise ValueError('Truncated STREAMINFO')
    raw=int.from_bytes(data[10:18],'big')
    return dict(rate=raw>>44,channels=((raw>>41)&7)+1,bits=((raw>>36)&31)+1,
                samples=raw&((1<<36)-1),md5=data[18:34].hex())

def inspect_flac(file):
    """Read-only encoded-frame identity and STREAMINFO, no decoder invocation.
    This is not a proof of decodability or decoded PCM integrity.
    """
    before=file.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1:raise ValueError('Invalid FLAC source')
    full=hashlib.sha256();payload=hashlib.sha256()
    fd=os.open(file,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as f:
        if file_identity(os.fstat(fd))!=file_identity(before):raise ValueError('FLAC replaced')
        meta=read_streaminfo(f)
        if not meta['rate'] or not meta['samples']:raise ValueError('Invalid STREAMINFO')
        f.seek(0)
        header=f.read(4)
        if header!=b'fLaC':raise ValueError('Invalid FLAC marker')
        full.update(header)
        for i in range(1024):
            block=f.read(4)
            if len(block)!=4 or (block[0]&127)==127:raise ValueError('Invalid FLAC metadata')
            full.update(block)
            remaining=int.from_bytes(block[1:],'big')
            if i==0 and ((block[0]&127)!=0 or remaining!=34):raise ValueError('Invalid STREAMINFO')
            if i and (block[0]&127)==0:raise ValueError('Repeated STREAMINFO')
            while remaining:
                chunk=f.read(min(remaining,1024*1024))
                if not chunk:raise ValueError('Truncated metadata')
                full.update(chunk);remaining-=len(chunk)
            if block[0]&128:break
        else:raise ValueError('Too many metadata blocks')
        first=f.read(2)
        if len(first)!=2 or first[0]!=255 or first[1]&254!=248:raise ValueError('Missing FLAC frame sync')
        full.update(first);payload.update(first)
        while chunk:=f.read(1024*1024):
            full.update(chunk);payload.update(chunk)
    if file_identity(file.lstat())!=file_identity(before):raise ValueError('File changed during inspection')
    return dict(meta,sha256=full.hexdigest(),payload='.flac:'+payload.hexdigest(),
                integrity='encoded_only',dr_state='not_measured',method='flac-encoded-v1')

def dsf_structure(file):
    """Validate a conservative canonical DSF layout; not a decoder or tag-writer proof."""
    size=file.stat().st_size
    with file.open('rb') as f:
        header=f.read(28)
        if len(header)!=28 or header[:4]!=b'DSD ':
            raise ValueError('Invalid DSF header')
        head_size,declared,metadata=struct.unpack('<QQQ',header[4:])
        if head_size!=28 or declared!=size or metadata and not 92<=metadata<size:
            raise ValueError('Invalid DSF bounds')
        fmt=f.read(52)
        if len(fmt)!=52 or fmt[:4]!=b'fmt ' or struct.unpack_from('<Q',fmt,4)[0]!=52:
            raise ValueError('Unsupported DSF layout')
        version,format_id,channel_type,channels,rate,bits,samples,block,reserved=struct.unpack_from('<IIIIIIQII',fmt,12)
        # Only the standard format, documented channel count, native bit order and block layout.
        counts={1:1,2:2,3:3,4:4,5:4,6:5,7:6}
        if (version!=1 or format_id!=0 or counts.get(channel_type)!=channels or
            not 1<=channels<=6 or rate not in (2822400,5644800,11289600,22579200) or
            bits not in (1,8) or samples<=0 or block!=4096 or reserved!=0):
            raise ValueError('Unsupported DSF format')
        data=f.read(12)
        if len(data)!=12 or data[:4]!=b'data':
            raise ValueError('Missing DSF data')
        data_size=struct.unpack_from('<Q',data,4)[0]
        per_channel=(samples+7)//8
        padded=((per_channel+block-1)//block)*block
        end=92+data_size-12
        if data_size!=12+padded*channels or end!=(metadata or size):
            raise ValueError('Invalid DSF audio bounds')
        sha=hashlib.sha256()
        remaining=data_size-12
        while remaining:
            chunk=f.read(min(remaining,1024*1024))
            if not chunk:raise ValueError('Truncated DSF audio')
            sha.update(chunk);remaining-=len(chunk)
        if metadata:
            tag=f.read(10)
            if len(tag)!=10 or tag[:3]!=b'ID3' or tag[3] not in (2,3,4) or any(b>=128 for b in tag[6:]):
                raise ValueError('Invalid DSF metadata header')
            tag_size=sum(b<<(7*i) for i,b in enumerate(reversed(tag[6:])))
            footer=10 if tag[3]==4 and tag[5]&16 else 0
            if metadata+10+tag_size+footer!=size:
                raise ValueError('Unsupported DSF metadata bounds')
    return dict(integrity='structural_only',rate=rate,channels=channels,bits=1,
                bit_order=bits,samples=samples,block_size=block,dsd_data_sha256=sha.hexdigest(),
                method='dsf-structure-v1')

def analyze(file,deep=True):
    before=stat_info(file)
    result=dict(sha256=file_hash(file),integrity='unsupported',dr_state='unverified')
    if file.suffix.lower()=='.dsf':
        try:
            result.update(dsf_structure(file))
            result['payload']=fingerprint(file,lambda:None)
            result.update(dsd_metrics(file,result))
        except ValueError:
            result['integrity']='structural_unverified'
        if stat_info(file)!=before or file_hash(file)!=result['sha256']:
            raise ValueError('File changed during verification')
        return result
    payload=fingerprint(file,lambda:None)
    result['payload']=payload
    if file.suffix.lower()!='.flac':
        # No claim of DFF decoded equivalence or safe writer.
        return result
    meta=streaminfo(file)
    result.update(meta)
    fmt={16:'s16le',24:'s24le',32:'s32le'}.get(meta['bits'])
    if not fmt or not meta['rate'] or not meta['channels'] or not meta['samples']:
        return result
    if not shutil.which('ffmpeg'):
        return result
    if deep and shutil.which('flac'):
        tested=subprocess.run(['flac','--silent','--test',str(file)],stdin=subprocess.DEVNULL,
                              stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=3600)
        if tested.returncode:
            return dict(result,integrity='corrupt')
    sha=hashlib.sha256();md5=hashlib.md5(usedforsecurity=False)
    count=0;peak=0;power=0;clip=0
    meter=Meter(meta["rate"],meta["channels"])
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
                frame=width*meta['channels']
                buf=carry+chunk;n=len(buf)//frame*frame;carry=buf[n:]
                if not n:continue
                limit=1<<(meta['bits']-1)
                if np is not None:
                    values=pcm_block(buf[:n],width,meta['channels'])
                    normalized=values.astype(np.float64)/limit
                    meter.add_frames(normalized)
                    peak=max(peak,float(np.abs(normalized).max())*limit)
                    power+=float(np.sum(normalized*normalized,dtype=np.float64))
                    clip+=int(np.count_nonzero((values==-limit)|(values==limit-1)))
                else:
                    if width==2: values=(x[0] for x in struct.iter_unpack('<h',buf[:n]))
                    elif width==4: values=(x[0] for x in struct.iter_unpack('<i',buf[:n]))
                    else: values=(int.from_bytes(buf[i:i+3],'little',signed=True) for i in range(0,n,3))
                    for x in values:
                        normalized=x/limit
                        meter.add(normalized)
                        peak=max(peak,abs(x));power+=normalized*normalized
                        clip+=int(x in (-limit,limit-1))
            status=proc.wait()
        finally:
            timer.cancel()
            if proc.poll() is None:proc.kill();proc.wait()
            proc.stdout.close()
    if timed.is_set():return dict(result,dr_state='timeout')
    if status or carry or count!=meta['samples']*meta['channels']*width:
        return dict(result,integrity='corrupt')
    if meta['md5']!='0'*32 and meta['md5']!=md5.hexdigest():
        return dict(result,integrity='corrupt')
    if stat_info(file)!=before or file_hash(file)!=result['sha256']:
        raise ValueError('File changed during verification')
    def db(value):return 20*math.log10(value) if value>0 else None
    return dict(result,integrity='verified',dynamic_range=meter.finish(),pcm_sha256=sha.hexdigest(),
                decoded_md5=md5.hexdigest(),peak_dbfs=db(peak/(1<<(meta['bits']-1))),
                rms_dbfs=db(math.sqrt(power/(count//width))),clipping_samples=clip,
                deep_checked=deep,method='ffmpeg-pcm-v1',decoder=subprocess.check_output(['ffmpeg','-version'],text=True).splitlines()[0][:200])

def read_dr_report(file):
    """Report evidence only. Never infer track identity from report order."""
    import re
    if file.stat().st_size>512*1024:return dict(status='too_large')
    raw=file.read_bytes()
    try:
        body=raw.decode('utf-16' if raw.startswith((b'\xff\xfe',b'\xfe\xff')) else 'utf-8-sig')
    except UnicodeError:return dict(status='unsupported_encoding')
    album=re.findall(r'(?im)^\s*Official DR value\s*:\s*DR(\d{1,2})\s*$',body)
    tracks=re.findall(r'(?im)^\s*DR(\d{1,2})[ \t]+-?[\d.,]+[ \t]+dB[ \t]+-?[\d.,]+[ \t]+dB\b',body)
    if len(album)!=1 or not tracks or len(tracks)>2000:return dict(status='unrecognized')
    return dict(status='reported_only',album=int(album[0]),tracks=list(map(int,tracks)))

def dsd_metrics(file,info):
    """Offline analytical PCM only. No PCM reaches playback or a stored media file."""
    if not shutil.which('ffmpeg'):return dict(pcm_state='unavailable')
    channels=info['channels']
    meter=Meter(88200,channels)
    cmd=['ffmpeg','-nostdin','-v','error','-xerror','-threads','1','-i',str(file),
         '-map','0:a:0','-af','aresample=88200:filter_size=64:cutoff=0.95',
         '-c:a','pcm_f32le','-f','f32le','pipe:1']
    import threading
    proc=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    timer=threading.Timer(3600,proc.kill);timer.daemon=True;timer.start()
    peak=power=count=clip=0
    limit=info['samples']*88200//info['rate']
    carry=b''
    try:
        while True:
            chunk=proc.stdout.read(65536)
            if not chunk:break
            buf=carry+chunk;frame=4*channels;n=len(buf)//frame*frame;carry=buf[n:]
            if not n:continue
            if np is not None:
                values=np.frombuffer(buf[:n],dtype='<f4').astype(np.float64).reshape(-1,channels)
                if not np.isfinite(values).all():return dict(pcm_state='invalid')
                meter.add_frames(values)
                count+=values.size;peak=max(peak,float(np.abs(values).max()))
                power+=float(np.sum(values*values,dtype=np.float64))
                clip+=int(np.count_nonzero(np.abs(values)>=1))
            else:
                for (x,) in struct.iter_unpack('<f',buf[:n]):
                    if not math.isfinite(x):return dict(pcm_state='invalid')
                    meter.add(x)
                    count+=1;peak=max(peak,abs(x));power+=x*x;clip+=int(abs(x)>=1)
            if count>(limit+4096)*channels:return dict(pcm_state='invalid')
        if proc.wait() or carry or not count or count%channels or abs(count//channels-limit)>1:
            return dict(pcm_state='unverified')
    finally:
        timer.cancel()
        if proc.poll() is None:proc.kill();proc.wait()
        proc.stdout.close()
    return dict(pcm_state='analytical_only',dynamic_range=meter.finish(),pcm_method='ffmpeg native DSD decode, swr 88200 Hz filter_size=64 cutoff=0.95, 0 dB gain, f32le',
                decoder=subprocess.check_output(['ffmpeg','-version'],text=True).splitlines()[0][:200],
                peak_dbfs=20*math.log10(peak) if peak else None,
                rms_dbfs=10*math.log10(power/count) if power else None,clipping_samples=clip)
