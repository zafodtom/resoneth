using System;
using System.IO;
using System.Linq;
using System.Net.WebSockets;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Threading;
using System.Threading.Tasks;

namespace Resoneth;

sealed class Link(Agent agent, Uri core, Guid player, string token)
{
    public volatile bool Connected;
    public volatile string Output="";

    static async Task<JsonObject> Read(ClientWebSocket socket,CancellationToken cancel)
    {
        using var buffer=new MemoryStream();
        var chunk=new byte[8192];
        while(true)
        {
            var part=await socket.ReceiveAsync(chunk.AsMemory(),cancel);
            if(part.MessageType!=WebSocketMessageType.Text || buffer.Length+part.Count>1048576)
                throw new InvalidDataException();
            buffer.Write(chunk,0,part.Count);
            if(part.EndOfMessage) break;
        }
        var obj=JsonNode.Parse(buffer.ToArray())!.AsObject();
        if((int?)obj["version"]!=1) throw new InvalidDataException();
        return obj;
    }

    public async Task Run(CancellationToken cancel)
    {
        try
        {
            while(!cancel.IsCancellationRequested)
            {
                try { await Session(cancel); }
                catch(Exception e) when(e is IOException or WebSocketException or JsonException or OperationCanceledException or InvalidOperationException)
                {
                    Connected=false;
                    for(int i=0;i<15;i++)
                    {
                        agent.Tick(false);
                        await Task.Delay(200,cancel);
                    }
                }
            }
        }
        catch(OperationCanceledException) when(cancel.IsCancellationRequested) { }
        finally { Connected=false; agent.Shutdown(); }
    }

    async Task Session(CancellationToken cancel)
    {
        using var socket=new ClientWebSocket();
        socket.Options.SetRequestHeader("Authorization","Bearer "+token);
        socket.Options.KeepAliveInterval=TimeSpan.FromSeconds(10);
        socket.Options.KeepAliveTimeout=TimeSpan.FromSeconds(6);
        var uri=new UriBuilder(core){Scheme=core.Scheme=="https"?"wss":"ws",Path="/ws/v1/players/"+player};
        using(var opening=CancellationTokenSource.CreateLinkedTokenSource(cancel))
        {
            opening.CancelAfter(10000);
            await socket.ConnectAsync(uri.Uri,opening.Token);
            if((string?)(await Read(socket,opening.Token))["type"]!="hello") throw new InvalidDataException();
        }
        Connected=true;
        Task Send(object msg) => socket.SendAsync(new ArraySegment<byte>(JsonSerializer.SerializeToUtf8Bytes(msg)),
            WebSocketMessageType.Text,true,cancel);
        var read=Read(socket,cancel);
        long due=0,checkpoint=0;
        while(!cancel.IsCancellationRequested)
        {
            agent.Tick(true);
            if(read.IsCompleted)
            {
                var msg=await read;
                var id=(string)msg["id"]!;
                if((string?)msg["type"]=="command")
                {
                    var reply=agent.Execute(msg).DeepClone().AsObject();
                    reply["version"]=1;
                    reply["type"]="ack";
                    reply["id"]=id;
                    await Send(reply);
                    due=0;
                }
                else if((string?)msg["type"]=="event_ack" && agent.Data.Events.RemoveAll(e=>e.id==id)>0)
                    agent.Save();
                read=Read(socket,cancel);
            }
            if(Environment.TickCount64>=due)
            {
                var state=agent.Status();
                Output=(string?)state["error"]??(string)state["audio"]!;
                await Send(new {version=1,type="state",paused_transfer=true,build="windows/"+Updates.Current,state});
                foreach(var e in agent.Data.Events.Take(50)) await Send(new {version=1,type="event",@event=e});
                due=Environment.TickCount64+2000;
                if(Environment.TickCount64>=checkpoint && (string?)state["state"]=="play")
                {
                    agent.Save();
                    checkpoint=Environment.TickCount64+10000;
                }
            }
            await Task.WhenAny(read,Task.Delay(100,cancel));
        }
    }
}
