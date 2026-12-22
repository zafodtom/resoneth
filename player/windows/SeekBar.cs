using System;
using System.Windows;
using System.Windows.Input;
using System.Windows.Media;
namespace Resoneth;
public sealed class SeekBar : FrameworkElement
{
    double maximum=1,value;
    public double Maximum {get=>maximum;set{maximum=Math.Max(1,value);InvalidateVisual();}}
    public double Value {get=>value;set{this.value=Math.Clamp(value,0,maximum);InvalidateVisual();}}
    public event Action? Started,Committed,Cancelled;
    bool dragging;
    public SeekBar(){Focusable=true;IsEnabledChanged+=(_,_)=>{if(!IsEnabled && dragging){dragging=false;ReleaseMouseCapture();Cancelled?.Invoke();}InvalidateVisual();};}
    internal static double Position(double x,double width,double max)=>Math.Clamp((x-7)/Math.Max(1,width-14),0,1)*max;
    protected override void OnRender(DrawingContext dc)
    {
        base.OnRender(dc);
        dc.DrawRectangle(Brushes.Transparent,null,new Rect(0,0,ActualWidth,ActualHeight));
        var gold=new SolidColorBrush(Color.FromRgb(201,173,125));
        var gray=new SolidColorBrush(Color.FromRgb(69,80,92));
        var y=ActualHeight/2;var end=7+Math.Max(0,ActualWidth-14)*Value/Maximum;
        dc.PushOpacity(IsEnabled?1:.45);
        dc.DrawLine(new Pen(gray,4),new Point(7,y),new Point(Math.Max(7,ActualWidth-7),y));
        dc.DrawLine(new Pen(gold,4),new Point(7,y),new Point(end,y));
        dc.DrawEllipse(gold,null,new Point(end,y),7,7);
        dc.Pop();
    }
    void MoveTo(MouseEventArgs e)=>Value=Position(e.GetPosition(this).X,ActualWidth,Maximum);
    protected override void OnMouseLeftButtonDown(MouseButtonEventArgs e)
    {if(!IsEnabled || !CaptureMouse())return;Focus();dragging=true;Started?.Invoke();MoveTo(e);e.Handled=true;}
    protected override void OnMouseMove(MouseEventArgs e){if(dragging)MoveTo(e);}
    protected override void OnMouseLeftButtonUp(MouseButtonEventArgs e)
    {if(!dragging)return;MoveTo(e);dragging=false;ReleaseMouseCapture();Committed?.Invoke();e.Handled=true;}
    protected override void OnLostMouseCapture(MouseEventArgs e){if(dragging){dragging=false;Cancelled?.Invoke();}base.OnLostMouseCapture(e);}
    protected override void OnKeyDown(KeyEventArgs e)
    {if(!IsEnabled || dragging)return;double? next=e.Key switch{Key.Left=>Value-5,Key.Right=>Value+5,Key.Home=>0,Key.End=>Maximum,_=>null};if(next.HasValue){Started?.Invoke();Value=next.Value;Committed?.Invoke();e.Handled=true;}}
}
