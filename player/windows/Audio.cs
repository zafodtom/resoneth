using System;
using NAudio.CoreAudioApi;
using NAudio.Wave;

namespace Resoneth;

sealed class Audio(string device,bool exclusive) : IAudio
{
    MMDevice? endpoint;
    WaveStream? reader;
    WasapiOut? output;
    volatile bool failed;
    public bool Finished => output?.PlaybackState==PlaybackState.Stopped && !failed;
    public double Duration => reader?.TotalTime.TotalSeconds??0;
    public double Time
    {
        get => reader?.CurrentTime.TotalSeconds??0;
        set
        {
            if(reader==null || value<0 || value>=Duration) throw new ArgumentOutOfRangeException();
            reader.CurrentTime=TimeSpan.FromSeconds(value);
        }
    }
    public string State => output?.PlaybackState switch {
        PlaybackState.Playing=>"play", PlaybackState.Paused=>"pause", _=>"stop"
    };
    public string Output => failed?"Audio error":output==null?"WASAPI":reader is DsdReader?"DSD → PCM 24/88,2":exclusive?"WASAPI Exclusive":"WASAPI Shared";

    public void Open(string source,double position)
    {
        Close();
        failed=false;
        try
        {
            using var devices=new MMDeviceEnumerator();
            endpoint=device==""?devices.GetDefaultAudioEndpoint(DataFlow.Render,Role.Multimedia):devices.GetDevice(device);
            reader=System.IO.Path.GetExtension(source).ToLowerInvariant() is ".dsf" or ".dff" ?
                new DsdReader(source,System.IO.Path.Combine(AppContext.BaseDirectory,"tools")):
                source.EndsWith(".wav",StringComparison.OrdinalIgnoreCase)?
                new WaveFileReader(source):new MediaFoundationReader(source);
            var mode=exclusive?AudioClientShareMode.Exclusive:AudioClientShareMode.Shared;
            if(exclusive && !endpoint.AudioClient.IsFormatSupported(mode,reader.WaveFormat))
                throw new NotSupportedException();
            output=new WasapiOut(endpoint,mode,true,100);
            if(position>0) Time=position;
            output.Init(reader);
            output.PlaybackStopped+=(_,e)=>{ if(e.Exception!=null) failed=true; };
            output.Play();
        }
        catch { Close(); throw; }
    }
    public void Resume()=>output!.Play();
    public void Pause()=>output!.Pause();
    public void Close()
    {
        output?.Dispose(); output=null;
        reader?.Dispose(); reader=null;
        endpoint?.Dispose(); endpoint=null;
    }
    public void Dispose()=>Close();
}
