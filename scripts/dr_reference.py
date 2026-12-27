"""Generate private synthetic FLAC calibration tracks or compare their ordered foobar report."""
import argparse
from pathlib import Path
import json
import subprocess
from worker.analysis import analyze,read_dr_report
from core.dr import album
from core.ingest_shared import file_hash

def generate(folder):
    folder.mkdir(exist_ok=False)
    rows=[]
    for name,signal,duration,rate in [
        ('01-mono','0.2*sin(2*PI*440*t)',15,44100),
        ('02-stereo','if(lt(mod(n,80),8),0.3,0)|if(lt(mod(n,80),2),0.1,0)',30,48000),
        ('03-variable','if(lt(t,3),0.8,0.2)*if(lt(mod(n,100),4),1,0)',19,44100),
        ('04-short','if(lt(mod(n,100),2),0.2,0)',2,44100)]:
        path=folder/(name+'.flac')
        subprocess.run(['ffmpeg','-nostdin','-v','error','-n','-f','lavfi','-i',
            "aevalsrc='"+signal+"'"+f':s={rate}:d={duration}','-c:a','flac',str(path)],check=True)
        result=analyze(path)
        rows.append(dict(file=path.name,sha256=result['sha256'],dynamic_range=result['dynamic_range']))
    output=dict(tracks=rows,album=album(rows))
    (folder/'reference.json').write_text(json.dumps(output,indent=2))
    print([(r['file'],r['dynamic_range']['value']) for r in rows],output['album'])

def compare(folder,report,version):
    data=json.loads((folder/'reference.json').read_text())
    actual=read_dr_report(report)
    if actual['status']!='reported_only' or len(actual['tracks'])!=len(data['tracks']):
        raise ValueError('Expected a complete report in the original file order')
    print('Reference component:',version)
    for row,value in zip(data['tracks'],actual['tracks']):
        if file_hash(folder/row['file'])!=row['sha256']:raise ValueError('Fixture changed')
        print(row['file'],'Resoneth',row['dynamic_range']['value'],'reference',value)
    print('Album Resoneth',data['album']['value'],'reference',actual['album'])

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('--report',type=Path)
    parser.add_argument('--component')
    args=parser.parse_args()
    if args.report:
        if not args.component:parser.error('Specify component name and version')
        compare(args.folder,args.report,args.component)
    else:generate(args.folder)
