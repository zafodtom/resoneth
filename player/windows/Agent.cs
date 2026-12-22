using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Text.Json;
using System.Text.Json.Nodes;

namespace Resoneth;

interface IAudio : IDisposable
{
    string State { get; }
    double Time { get; set; }
    double Duration { get; }
    string Output { get; }
    bool Finished { get; }
    void Open(string source, double position);
    void Pause();
    void Resume();
    void Close();
}

record Listen(string id,string entry_id,string track_id,int revision,double started,
              double ended,double elapsed,double duration,string reason);

sealed class Journal
{
    public Item[] Queue { get; set; } = [];
    public int Revision { get; set; } = -1;
    public double Position { get; set; }
    public List<Listen> Events { get; set; } = [];
    public Dictionary<string,JsonObject> Replies { get; set; } = new();

    public void Save(string path)
    {
        File.WriteAllBytes(path+".tmp",JsonSerializer.SerializeToUtf8Bytes(this));
        File.Move(path+".tmp",path,true);
    }
}

sealed class Agent
{
    readonly string file;
    readonly LibraryCache cache;
    readonly IAudio audio;
    readonly string boot = Guid.NewGuid().ToString();
    public readonly Journal Data;
    Listen? session;
    bool held;
    string? error;
    Item? First => Data.Queue.FirstOrDefault();
    static double Now => DateTimeOffset.UtcNow.ToUnixTimeMilliseconds()/1000d;
    public Agent(string file,LibraryCache cache,IAudio audio)
    {
        this.file=file;
        this.cache=cache;
        this.audio=audio;
        Data=File.Exists(file) ? JsonSerializer.Deserialize<Journal>(File.ReadAllBytes(file))! : new();
        _=cache.Fill(Data.Queue);
    }

    public JsonObject Status() => JsonSerializer.SerializeToNode(new {
        revision=Data.Revision, entry_id=First?.entry_id, track_id=First?.track_id,
        state=held?"pause":audio.State, elapsed=audio.State=="stop"?Data.Position:audio.Time,
        duration=audio.Duration, local_remaining=Data.Queue.Length, mpd="ok",
        audio=audio.Output, storage="unknown", error, boot_id=boot
    })!.AsObject();

    void End(string reason)
    {
        if(session!=null)
        {
            Data.Events.Add(session with { ended=Now,elapsed=reason=="completed"?session.duration:audio.Time,reason=reason });
            session=null;
        }
        audio.Close();
        held=false;
        Data.Position=0;
    }

    void Play(bool cachedOnly=false)
    {
        if(audio.State=="pause") { audio.Resume(); return; }
        if(audio.State=="play") return;
        var item=First??throw new InvalidOperationException();
        var path=cache.Find(item.path);
        if(cachedOnly && path==null) throw new IOException();
        audio.Open(path??cache.Source(item.path),Data.Position);
        held=false;
        session=new(Guid.NewGuid().ToString(),item.entry_id,item.track_id,Data.Revision,Now,0,0,audio.Duration,"unknown");
    }

    void Sync(JsonObject cmd)
    {
        int rev=(int)cmd["revision"]!;
        var next=cmd["items"]!.Deserialize<Item[]>()!;
        if(rev<0 || rev<Data.Revision || next.Length>11 ||
            next.Select(i=>i.entry_id).Distinct().Count()!=next.Length) throw new InvalidDataException();
        foreach(var i in next) LibraryCache.Validate(i.path);
        if(rev==Data.Revision || (bool?)cmd["preserve_current"]==true)
        {
            int at=Array.FindIndex(next,i=>i.entry_id==First?.entry_id);
            if(at>0) next=next[at..];
        }
        if(First?.entry_id!=next.FirstOrDefault()?.entry_id || First?.path!=next.FirstOrDefault()?.path)
            End((string?)cmd["reason"]=="skip"?"skip":"change");
        Data.Queue=next;
        Data.Revision=rev;
        _=cache.Fill(next);
    }

    public JsonObject Execute(JsonObject cmd)
    {
        var id=(string)cmd["id"]!;
        if(Data.Replies.TryGetValue(id,out var prior)) return prior;
        JsonObject Fail() => new(){["ok"]=false,["error"]="Player command failed"};
        if(Data.Replies.Count>=128) Data.Replies.Remove(Data.Replies.Keys.First());
        Data.Replies[id]=Fail();
        Data.Save(file);
        try
        {
            switch((string?)cmd["action"])
            {
                case "snapshot": break;
                case "sync": Sync(cmd); break;
                case "play": Play(); break;
                case "hold": case "pause": if(audio.State=="play") audio.Pause(); break;
                case "stop": End("stop"); break;
                case "seek":
                    var t=(double)cmd["position"]!;
                    if(t<0 || !double.IsFinite(t)) throw new InvalidDataException();
                    if(held) Data.Position=t;
                    else if(audio.State!="stop") audio.Time=t;
                    else throw new InvalidOperationException();
                    break;
                case "resume_at":
                    if(audio.State!="stop" || held || First==null ||
                       (cmd.ContainsKey("expected_entry_id") &&
                       ((string?)cmd["expected_entry_id"]!=First.entry_id || (int?)cmd["revision"]!=Data.Revision)))
                        throw new InvalidOperationException();
                    Data.Position=(double?)cmd["position"]??0;
                    if((bool?)cmd["playing"]==true) Play(); else held=true;
                    break;
                default: throw new InvalidDataException();
            }
            if((string?)cmd["action"]!="snapshot") error=null;
            Data.Replies[id]=new(){["ok"]=true,["result"]=Status()};
        }
        catch(Exception)
        {
            error=First!=null && Path.GetExtension(First.path).ToLowerInvariant() is ".dsf" or ".dff"
                ? "DSD: zkontroluj FFmpeg a výstup" : "Příkaz selhal";
        }
        Save();
        return Data.Replies[id];
    }

    public void Tick(bool connected)
    {
        if(!audio.Finished || session==null) return;
        End("completed");
        if(Data.Queue.Length>1)
        {
            Data.Queue=Data.Queue[1..];
            try { Play(!connected); } catch(Exception) { error="Audio unavailable"; }
            if(connected) _=cache.Fill(Data.Queue);
        }
        Save();
    }

    public void Save()
    {
        if(audio.State!="stop") Data.Position=audio.Time;
        Data.Save(file);
    }

    public void Shutdown()
    {
        Save();
        var position=Data.Position;
        End("stop");
        Data.Position=position;
        Save();
    }
}
