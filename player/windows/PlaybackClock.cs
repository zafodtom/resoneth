using System;
namespace Resoneth;
internal sealed class PlaybackClock
{
    double anchor,at,duration,correction;
    bool playing;
    string? entry;
    public double Read(double now)
    {
        var dt=Math.Max(0,now-at);
        return Math.Clamp(anchor+(playing?Math.Min(dt,4):0)+correction*Math.Max(0,1-dt/2),0,duration);
    }
    public void Sync(string? id,double position,double length,bool running,double now,bool snap=false)
    {
        var prior=Read(now);
        correction=!snap && running && playing && id==entry && Math.Abs(prior-position)<1.5?prior-position:0;
        entry=id;duration=Math.Max(0,length);anchor=Math.Clamp(position,0,duration);at=now;playing=running;
    }
    public void Freeze(double now){anchor=Read(now);at=now;correction=0;playing=false;}
}
