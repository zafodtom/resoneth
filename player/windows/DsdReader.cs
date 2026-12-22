using System;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using NAudio.Wave;

namespace Resoneth;

// Optional local decoder. Only raw PCM crosses the pipe. Never invoke a shell.
sealed class DsdReader : WaveStream
{
    readonly string file;
    readonly object gate=new();
    readonly string tools;
    Process? decoder;
    long offset;
    public override WaveFormat WaveFormat {get;}=new(88200,24,2);
    public override long Length {get;}
    public override long Position
    {
        get=>offset;
        set
        {
            lock(gate)
            {
                if(value<0 || value>Length) throw new ArgumentOutOfRangeException();
                StopDecoder();
                offset=value-value%WaveFormat.BlockAlign;
            }
        }
    }

    Process Launch(string exe,params string[] args)
    {
        var info=new ProcessStartInfo(Path.Combine(tools,exe+(OperatingSystem.IsWindows()?".exe":"")))
            {UseShellExecute=false,CreateNoWindow=true,RedirectStandardOutput=true,RedirectStandardError=true};
        foreach(var arg in args) info.ArgumentList.Add(arg);
        var process=Process.Start(info)??throw new IOException();
        process.BeginErrorReadLine();
        return process;
    }

    public DsdReader(string source,string tools)
    {
        this.tools=tools;
        file=source;
        using var probe=Launch("ffprobe","-v","error","-protocol_whitelist","file","-select_streams","a:0",
            "-show_entries","stream=codec_name,channels:format=duration","-of","default=nw=1",file);
        if(!probe.WaitForExit(8000)){probe.Kill();throw new TimeoutException();}
        double seconds=0;
        bool dsd=false, stereo=false;
        foreach(var line in probe.StandardOutput.ReadToEnd().Split('\n',StringSplitOptions.TrimEntries))
        {
            if(line.StartsWith("codec_name=dsd_",StringComparison.Ordinal)) dsd=true;
            if(line=="channels=2") stereo=true;
            if(line.StartsWith("duration=",StringComparison.Ordinal))
                double.TryParse(line[9..],CultureInfo.InvariantCulture,out seconds);
        }
        if(probe.ExitCode!=0 || !dsd || !stereo || !double.IsFinite(seconds) || seconds<=0)
            throw new InvalidDataException();
        Length=checked((long)Math.Round(seconds*WaveFormat.SampleRate)*WaveFormat.BlockAlign);
    }

    public override int Read(byte[] buffer,int start,int count)
    {
        lock(gate)
        {
            if(offset>=Length) return 0;
            decoder??=Launch("ffmpeg","-v","error","-nostdin","-protocol_whitelist","file",
                "-i",file,"-ss",CurrentTime.TotalSeconds.ToString("F6",CultureInfo.InvariantCulture),
                "-map","0:a:0","-ar","88200","-ac","2","-f","s24le","pipe:1");
            int n=decoder.StandardOutput.BaseStream.ReadAtLeast(buffer.AsSpan(start,count),count,false);
            if(n<count && decoder.WaitForExit(1000) && decoder.ExitCode!=0) throw new IOException();
            offset+=n;
            return n;
        }
    }

    void StopDecoder()
    {
        if(decoder==null) return;
        if(!decoder.HasExited) decoder.Kill();
        decoder.Dispose();
        decoder=null;
    }

    protected override void Dispose(bool disposing)
    {
        if(disposing) lock(gate) StopDecoder();
        base.Dispose(disposing);
    }
}
