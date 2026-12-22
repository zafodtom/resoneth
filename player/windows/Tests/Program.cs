using Resoneth;
using System.Text.Json;
using System.Text.Json.Nodes;

if(args.Length>0)
{
    var agent=new Agent(Path.Combine(args[0],"session.json"),new(args[0],Path.Combine(args[0],"audio"),10,500000000),new Fake());
    var link=new Link(agent,new Uri(args[1]),Guid.Parse(args[2]),Console.ReadLine()!);
    using var timeout=new CancellationTokenSource(TimeSpan.FromSeconds(60));
    await link.Run(timeout.Token);
    return;
}

void Check(bool ok,string test)
{
    if(!ok) throw new Exception(test);
    Console.WriteLine("PASS "+test);
}

var dir=Directory.CreateTempSubdirectory();
try
{
    if(Environment.GetEnvironmentVariable("RESONETH_TEST_FFMPEG") is string tools)
    {
        // Stereo DSF, 16 blocks/channel, DSD silence pattern.
        var dsf=Path.Combine(dir.FullName,"silent.dsf");
        using(var writer=new BinaryWriter(File.Create(dsf)))
        {
            const int bytes=4096*16*2;
            writer.Write("DSD "u8); writer.Write(28L); writer.Write(92L+bytes); writer.Write(0L);
            writer.Write("fmt "u8); writer.Write(52L);
            foreach(var value in new[]{1,0,2,2,2822400,1}) writer.Write(value);
            writer.Write(bytes*4L); writer.Write(4096); writer.Write(0);
            writer.Write("data"u8); writer.Write(bytes+12L);
            writer.Write(Enumerable.Repeat((byte)0x69,bytes).ToArray());
        }
        using var pcm=new DsdReader(dsf,tools);
        var buffer=new byte[6000];
        Check(pcm.WaveFormat.SampleRate==88200 && pcm.Read(buffer,0,buffer.Length)==6000,"DSD to PCM");
        pcm.CurrentTime=TimeSpan.FromSeconds(0.08);
        Check(pcm.Read(buffer,0,buffer.Length)==6000 && pcm.CurrentTime.TotalSeconds>0.08,"DSD seek");
    }
    var cache=new LibraryCache(dir.FullName,Path.Combine(dir.FullName,"audio"),10,20);
    var items=Enumerable.Range(0,3).Select(i=>new Item("e"+i,"t"+i,i+".flac",i)).ToArray();
    foreach(var item in items) File.WriteAllBytes(Path.Combine(dir.FullName,item.path),new byte[10]);
    foreach(var key in new[]{"../x.flac","/x.wav",@"a\x.flac","C:x.wav","a/../b.mp3","x.exe","a//b.wav","a./x.wav","NUL.wav","foo/com1.flac"})
    {
        try { LibraryCache.Validate(key); throw new Exception(key); }
        catch(InvalidDataException){}
    }
    Check(true,"relative paths");
    await cache.Fill(items);
    Check(cache.Find("0.flac")!=null && cache.Find("1.flac")!=null && cache.Find("2.flac")==null,"cache budget");
    var fake=new Fake();
    var journal=Path.Combine(dir.FullName,"state.json");
    var a=new Agent(journal,cache,fake);
    bool Run(string action,int revision=1,string? id=null,string entry="e0")=>
        (bool)a.Execute(JsonSerializer.SerializeToNode(new {id=id??Guid.NewGuid().ToString(),action,revision,
            items,position=31,expected_entry_id=entry,playing=false})!.AsObject())["ok"]!;
    Check(Run("sync") && !Run("sync",0),"reject stale revision");
    await cache.Fill(items);
    Check(!Run("resume_at",entry:"wrong") && Run("resume_at") && fake.State=="stop","silent paused transfer");
    Check(Run("play",id:"a") && fake.Time==31 && Run("pause") && Run("play",id:"a") && fake.State=="pause","idempotent commands");
    Check(Run("play"),"resume");
    fake.Finished=true;
    a.Tick(false);
    Check(a.Data.Queue[0].entry_id=="e1" && fake.State=="play" && a.Data.Events.Single().reason=="completed","offline advance");
    Check(Run("sync") && a.Data.Queue[0].entry_id=="e1","late refill");
    fake.Time=42;
    a.Shutdown();
    var b=new Agent(journal,cache,new Fake());
    Check((string?)b.Status()["state"]=="stop" && b.Data.Position==42 && b.Data.Events.Count==2,"restart and pending history");
    await cache.Clear();
    Check(!Directory.Exists(Path.Combine(dir.FullName,"audio")) && File.Exists(journal),"cache clean, history retained");
}
finally {dir.Delete(true);}

sealed class Fake:IAudio
{
    public string State {get;private set;}="stop";
    public bool Finished {get;set;}
    public double Time {get;set;}
    public double Duration=>120;
    public string Output=>"test";
    public void Open(string source,double position){Time=position;Resume();}
    public void Pause()=>State="pause";
    public void Resume()=>State="play";
    public void Close(){Finished=false;State="stop";}
    public void Dispose(){}
}
