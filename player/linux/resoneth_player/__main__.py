import argparse
import asyncio
import getpass
import json
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request,build_opener,ProxyHandler
from .agent import Agent, atomic_json

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--state-dir",default="/var/lib/resoneth-player")
    sub=parser.add_subparsers(dest="action",required=True)
    pair=sub.add_parser("pair")
    pair.add_argument("core_url")
    pair.add_argument("--name",required=True)
    pair.add_argument("--music-root",default="/mnt/resoneth/music")
    sub.add_parser("run")
    args=parser.parse_args()
    directory=Path(args.state_dir);directory.mkdir(parents=True,exist_ok=True)
    path=directory/"config.json"
    if args.action=="pair":
        if path.exists(): parser.error("Already paired; preserve identity or remove config explicitly")
        url=urlparse(args.core_url)
        if url.scheme not in ("http","https") or not url.netloc or url.path not in ("","/") or url.query or url.fragment or url.username:
            parser.error("Core URL must be an HTTP(S) origin")
        code=getpass.getpass("Pairing code: ")
        req=Request(args.core_url.rstrip("/")+"/api/v1/players/pair",
            data=json.dumps({"code":code,"name":args.name}).encode(),
            headers={"Content-Type":"application/json","X-Resoneth":"1"},method="POST")
        with build_opener(ProxyHandler({})).open(req,timeout=10) as response:
            result=json.load(response)
        atomic_json(path,{**result,"core_url":args.core_url.rstrip("/"),"music_root":args.music_root})
        print("Paired:",result["slug"])
    else:
        if not path.exists(): parser.error("Pair player first")
        asyncio.run(Agent(json.loads(path.read_text()),directory).run())

if __name__=="__main__": main()
