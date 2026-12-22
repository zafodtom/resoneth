"""Read-only payload signatures, independent of FLAC metadata and DSF trailing tags."""
import hashlib
import os


def mp3_payload_start(stream, start, end):
    """Exclude a validated MPEG Layer III Xing/Info seek frame, never audio frames."""
    stream.seek(start)
    header=stream.read(4)
    if len(header)!=4 or header[0]!=255 or header[1]&0xe6!=0xe2:
        return start
    version=(header[1]>>3)&3
    rate=(header[2]>>2)&3
    index=header[2]>>4
    if version==1 or rate==3 or index in (0,15):
        return start
    mono=header[3]>>6==3
    if version==3:
        table=(0,32,40,48,56,64,80,96,112,128,160,192,224,256,320)
        side=17 if mono else 32
    else:
        table=(0,8,16,24,32,40,48,56,64,80,96,112,128,144,160)
        side=9 if mono else 17
    hz=(44100,48000,32000)[rate]//{3:1,2:2,0:4}[version]
    length=(144000 if version==3 else 72000)*table[index]//hz+((header[2]>>1)&1)
    stream.seek(start+4+side+(0 if header[1]&1 else 2))
    if stream.read(4) not in (b'Info',b'Xing') or start+length+4>end:
        return start
    stream.seek(start+length)
    following=stream.read(4)
    if len(following)!=4 or following[0]!=255 or following[1]&0xfe!=header[1]&0xfe or following[2]&12!=header[2]&12:
        return start
    return start+length


def fingerprint(file, check):
    with file.open('rb') as stream:
        end = os.fstat(stream.fileno()).st_size
        header = stream.read(28)
        start = 0
        if header.startswith(b'fLaC'):
            stream.seek(4)
            for _ in range(1024):
                block = stream.read(4)
                if len(block) != 4:
                    raise ValueError('Short metadata')
                size = int.from_bytes(block[1:], 'big')
                stream.seek(size, 1)
                if block[0] & 128:
                    start = stream.tell()
                    break
            else:
                raise ValueError('Too many metadata blocks')
        elif header.startswith(b'DSD ') and len(header)==28:
            start = 28
            end = int.from_bytes(header[20:], 'little') or end
        elif file.suffix.lower()=='.mp3':
            if header.startswith(b'ID3') and len(header)>=10:
                start = 10 + sum(n << (7*i) for i,n in enumerate(reversed(header[6:10])))
                if header[3]==4 and header[5]&16:
                    start += 10
            if end>=128:
                stream.seek(end-128)
                if stream.read(3)==b'TAG':
                    end -= 128
            start=mp3_payload_start(stream,start,end)
        if end==0:
            return None
        if end<=start or end>os.fstat(stream.fileno()).st_size:
            raise ValueError('Invalid payload bounds')
        stream.seek(start)
        digest = hashlib.sha256()
        while start<end:
            check()
            chunk = stream.read(min(end-start, 1024*1024))
            if not chunk:
                raise ValueError('Incomplete payload')
            digest.update(chunk)
            start += len(chunk)
        kind=file.suffix.lower()
        if kind=='.mp3':
            kind='.mp3v2'
        if (kind=='.flac' and not header.startswith(b'fLaC')) or (kind=='.dsf' and not header.startswith(b'DSD ')):
            kind='opaque'+kind
        return kind+':'+digest.hexdigest()
