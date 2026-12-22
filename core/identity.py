"""Read-only payload signatures, independent of FLAC metadata and DSF trailing tags."""
import hashlib
import os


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
        if (kind=='.flac' and not header.startswith(b'fLaC')) or (kind=='.dsf' and not header.startswith(b'DSD ')):
            kind='opaque'+kind
        return kind+':'+digest.hexdigest()
