from typing import Literal
from pydantic import BaseModel, Field, ConfigDict

class Model(BaseModel):
    model_config=ConfigDict(extra="forbid",allow_inf_nan=False)
class Pair(Model):
    code: str=Field(pattern=r"^\d{8}$")
    name: str=Field(min_length=1,max_length=64)
class QueueChange(Model):
    revision: int=Field(ge=0)
    track_ids: list[str]=Field(default_factory=list,max_length=100000)
    operation: Literal["replace","append","insert","reorder","move","clear","mode","remove"]="replace"
    entry_ids: list[str]=Field(default_factory=list,max_length=100000)
    move_id: str | None=None
    move_to: int | None=Field(default=None,ge=0)
    mode: Literal["sequential","random"]="sequential"
    start: bool=False
    scope: Literal["selection","all","album","artist","genre","catalog_artist","release","mapped_genre","person","playlist","random_sample"]="selection"
    value: str=Field(default="",max_length=500)
    sub: str=Field(default="",max_length=500)
    values: list[str]=Field(default_factory=list,max_length=100000)
    genre_main: str=Field(default="",max_length=500)
    genre_sub: str=Field(default="",max_length=500)
    playlist_sort:Literal['name','artist','album','duration','position','codec','dr']='position'
    playlist_desc:bool=False
    playlist_query:str=Field(default='',max_length=200)
    playlist_codec:str=Field(default='',max_length=40)
    playlist_bits:int=Field(default=0,ge=0)
    playlist_rate:int=Field(default=0,ge=0)
    playlist_dr:str=Field(default='',max_length=32)
    playlist_genre:str=Field(default='',max_length=500)
    playlist_sub:str=Field(default='',max_length=500)
    playlist_revision: int | None=Field(default=None,ge=0)
    artist_track: str=Field(default="",max_length=128)
    edition_track: str=Field(default="",max_length=128)
    album_artist: str=Field(default="",max_length=500)
class Transport(Model):
    action: Literal["play","pause","stop","next","previous","seek","select"]
    position: float | None=Field(default=None,ge=0)
    entry_id: str | None=None
class Transfer(Model):
    target_id: str = Field(min_length=1, max_length=64)
    source_revision: int = Field(ge=0, strict=True)
    target_revision: int = Field(ge=0, strict=True)
    entry_id: str = Field(min_length=1, max_length=64)
    state: Literal["play", "pause", "stop"]
    replace_target: bool = Field(default=False, strict=True)
class Preference(Model):
    value: Literal[-1,0,1]
class ListeningEvent(Model):
    id: str=Field(min_length=1,max_length=64)
    entry_id: str=Field(min_length=1,max_length=64)
    track_id: str=Field(min_length=1,max_length=64)
    revision: int=Field(ge=0)
    started: float=Field(ge=0)
    ended: float=Field(ge=0)
    elapsed: float=Field(ge=0)
    duration: float | None=Field(default=None,ge=0)
    reason: Literal["completed","skip","stop","change","unknown"]
class AnalyticsSetting(Model):
    enabled: bool
class ActionEvent(Model):
    id:str=Field(max_length=64)
    timestamp:float
    client_id:str=Field(max_length=64)
    session_id:str=Field(max_length=64)
    player_id:str | None=Field(default=None,max_length=64)
    action:str=Field(pattern=r"^[a-z0-9_.-]{1,80}$")
    screen:Literal["playback","studio"]
    ui_version:str=Field(max_length=32)
class PlayerState(Model):
    revision:int=Field(ge=-1)
    entry_id:str | None=Field(default=None,max_length=64)
    track_id:str | None=Field(default=None,max_length=64)
    state:Literal["play","pause","stop"] | None=None
    elapsed:float | None=Field(default=None,ge=0)
    duration:float | None=Field(default=None,ge=0)
    local_remaining:int=Field(default=0,ge=0,le=11)
    mpd:Literal["ok","unavailable"]
    audio:str=Field(default="unknown",max_length=40)
    storage:Literal["mounted","not_mounted","unknown"]="unknown"
    format:dict[str,str]=Field(default_factory=dict)
    error:str | None=Field(default=None,max_length=200)
    boot_id:str | None=Field(default=None,max_length=64)
