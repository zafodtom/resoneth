"""Bounded MPD control over Unix socket. Never kills or restarts the daemon."""
import asyncio

class MPDError(Exception): pass

def quote(value):
    value=str(value)
    if any(ord(c)<32 for c in value):
        raise ValueError("Invalid MPD argument")
    return '"'+value.replace("\\","\\\\").replace('"','\\"')+'"'

def fields(lines):
    return dict(line.split(": ",1) for line in lines if ": " in line)

class MPD:
    def __init__(self,path="/run/mpd/socket",timeout=3):
        self.path=path
        self.timeout=timeout

    async def call(self,command,*args,timeout=None):
        writer=None
        try:
            async with asyncio.timeout(timeout or self.timeout):
                reader,writer=await asyncio.open_unix_connection(self.path,limit=1024*1024)
                hello=await reader.readline()
                if not hello.startswith(b"OK MPD "): raise MPDError("Invalid MPD greeting")
                writer.write((command+"".join(" "+quote(a) for a in args)+"\n").encode())
                await writer.drain()
                lines=[]
                while True:
                    line=(await reader.readline()).decode("utf-8","replace").rstrip("\r\n")
                    if line=="OK": return lines
                    if line.startswith("ACK"): raise MPDError("MPD rejected "+command)
                    if not line: raise MPDError("MPD connection closed")
                    lines.append(line)
                    if len(lines)>20000: raise MPDError("MPD response too large")
        except (OSError,TimeoutError) as exc:
            raise MPDError("MPD control unavailable") from exc
        finally:
            if writer:
                writer.close()

    async def status(self): return fields(await self.call("status"))
    async def playlist(self):
        rows=[]
        for line in await self.call("playlistinfo"):
            if line.startswith("file: "): rows.append({})
            if rows and ": " in line:
                key,value=line.split(": ",1);rows[-1][key]=value
        return rows
