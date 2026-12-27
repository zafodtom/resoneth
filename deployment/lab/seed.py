"""Populate a fresh disposable lab volume once. Never used by the normal worker."""
import os
from pathlib import Path
from uuid import uuid4
from mutagen.flac import FLAC
from core.ingest_shared import rename_noreplace
from scripts.dr_reference import generate
from worker.ingest import main

def seed(root):
    if not (root/'.lab').is_file():raise RuntimeError('Missing lab volume marker')
    if any(entry.name!='.lab' for entry in root.iterdir()):return
    stage=root/'_import'/str(uuid4())
    stage.parent.mkdir()
    generate(stage)
    album=stage/'DR-Fixture'
    album.mkdir()
    for i,source in enumerate(sorted(stage.glob('*.flac')),1):
        audio=FLAC(source)
        for key,value in dict(title=source.stem,artist='Resoneth Lab',albumartist='Resoneth Lab',
                album='DR Calibration',tracknumber=str(i),tracktotal='4',discnumber='1',
                disctotal='1',genre='Test',date='2026').items():
            audio[key]=[value]
        audio.save()
        source.rename(album/source.name)
    incoming=root/'_nove'
    incoming.mkdir()
    rename_noreplace(album,incoming/album.name)

if __name__=='__main__':
    os.umask(0o007)
    seed(Path('/music'))
    main()
