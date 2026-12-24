using System;
using System.IO;
using System.Net.Http;
using System.Net.Http.Json;
using System.Text.Json.Nodes;
using System.Threading;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Threading;
using Forms=System.Windows.Forms;
using Windows.Media;
using MediaPlayer=Windows.Media.Playback.MediaPlayer;

namespace Resoneth;

public partial class PlayerWindow : Window
{
    readonly Config cfg;
    readonly HttpClient http;
    readonly CancellationTokenSource stop=new();
    readonly Forms.NotifyIcon tray=new();
    readonly DispatcherTimer timer=new(){Interval=TimeSpan.FromSeconds(2)};
    readonly DispatcherTimer animation=new(){Interval=TimeSpan.FromMilliseconds(50)};
    readonly PlaybackClock clock=new();
    bool snapClock;
    static double Now=>System.Diagnostics.Stopwatch.GetTimestamp()/(double)System.Diagnostics.Stopwatch.Frequency;
    readonly Link link;
    readonly Task loop;
    readonly LibraryCache cache;
    readonly Audio audio;
    readonly string path;
    JsonObject? view,drag;
    string? coverId;
    bool fetching,busy,exiting;
    MediaPlayer? media;
    SystemMediaTransportControls? controls;

    // Load both XAML trees in CI without pairing, accessing SMB or changing startup.
    internal PlayerWindow()
    {
        cfg=null!;
        http=null!;
        link=null!;
        loop=Task.CompletedTask;
        cache=null!;
        audio=null!;
        path="";
        InitializeComponent();
        tray.Dispose();
    }

    internal PlayerWindow(Config cfg)
    {
        InitializeComponent();
        this.cfg=cfg;
        LoadWindowBounds();
        http=Config.Client(cfg.Host);
        path=$"/api/v1/players/{cfg.Id}/touch";
        var folder=Path.Combine(Config.Home,"audio");
        if(Directory.Exists(folder)) Directory.Delete(folder,true);
        cache=new(cfg.Root,folder,cfg.Ahead,cfg.Capacity*1000000L);
        audio=new(cfg.Device,cfg.Exclusive);
        var agent=new Agent(Path.Combine(Config.Home,cfg.Id+".json"),cache,audio);
        link=new(agent,new Uri(cfg.Host),cfg.Id,cfg.Token());
        loop=Task.Run(()=>link.Run(stop.Token));
        tray.Icon=System.Drawing.Icon.ExtractAssociatedIcon(Environment.ProcessPath!) ?? System.Drawing.SystemIcons.Application;
        tray.Text="Resoneth";
        tray.ContextMenuStrip=new Forms.ContextMenuStrip();
        var menu=tray.ContextMenuStrip.Items;
        menu.Add("Otevřít",null,(_,_)=>Restore());
        menu.Add("Předchozí",null,(_,_)=>Command("previous"));
        menu.Add("Přehrát / pauza",null,(_,_)=>Command("toggle"));
        menu.Add("Další",null,(_,_)=>Command("next"));
        menu.Add("Diagnostika",null,(_,_)=>Diagnostics());
        menu.Add("Zkontrolovat aktualizace",null,(_,_)=>CheckUpdates(true));
        menu.Add("Ukončit",null,(_,_)=>Quit());
        tray.MouseClick+=(_,e)=>{if(e.Button==Forms.MouseButtons.Left) Restore();};
        tray.Visible=true;
        
        Seek.Started+=()=>drag=view;
        Seek.Cancelled+=()=>drag=null;
        Seek.Committed+=EndSeek;
        timer.Tick+=(_,_)=>Refresh();
        timer.Start();
        animation.Tick+=(_,_)=>PaintPosition();
        animation.Start();
        try
        {
            media=new MediaPlayer();
            media.CommandManager.IsEnabled=false;
            controls=media.SystemMediaTransportControls;
            controls.ButtonPressed+=MediaButton;
            controls.IsPlayEnabled=controls.IsPauseEnabled=controls.IsNextEnabled=controls.IsPreviousEnabled=true;
            controls.IsEnabled=true;
        }
        catch(Exception){ controls=null; }
        Refresh();
        CheckUpdates(false);
    }

    bool checkingUpdates;
    async void CheckUpdates(bool manual)
    {
        if(checkingUpdates || exiting)return;
        checkingUpdates=true;
        try
        {
            var url=await Updates.Check(stop.Token);
            if(exiting)return;
            if(url!=null)
            {
                if(MessageBox.Show("Je dostupná nová stabilní verze Windows Playeru. Otevřít oficiální vydání? Před instalací ukonči přehrávač.","Resoneth",MessageBoxButton.YesNo,MessageBoxImage.Information)==MessageBoxResult.Yes)
                    System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo(url){UseShellExecute=true});
            }
            else if(manual)MessageBox.Show("Novější stabilní instalátor nebyl nalezen.","Resoneth");
        }
        catch(Exception){if(manual && !exiting)MessageBox.Show("Kontrola aktualizací se nezdařila.","Resoneth");}
        finally{checkingUpdates=false;}
    }
    void Diagnostics()
    {
        string usage;
        try
        {
            var dir=new DirectoryInfo(Path.Combine(Config.Home,"audio"));
            long bytes=0;int count=0;
            if(dir.Exists)foreach(var file in dir.EnumerateFiles("*",SearchOption.AllDirectories)){bytes+=file.Length;count++;}
            usage=$"{count} souborů / {bytes/1000000.0:F1} MB";
        }
        catch(Exception){usage="Nelze zjistit";}
        var report=$"Resoneth {Updates.Current}\nCore: {(link.Connected?"Připojeno":"Odpojeno")}\nZvuk: {link.Output}\nRežim: {(cfg.Exclusive?"Exclusive":"Shared")}\nCache: {usage} / {cfg.Capacity} MB\nPřednačtení: {cfg.Ahead}\nKnihovna dostupná: {(Directory.Exists(cfg.Root)?"Ano":"Ne")}\nStav: {view?["state"]}";
        if(MessageBox.Show(report+"\n\nZkopírovat diagnostiku?","Resoneth · Diagnostika",MessageBoxButton.YesNo)==MessageBoxResult.Yes)
            try{Clipboard.SetText(report);}catch(Exception){MessageBox.Show("Schránka není dostupná.");}
    }

    void MediaButton(SystemMediaTransportControls sender,SystemMediaTransportControlsButtonPressedEventArgs args)
    {
        var action=args.Button switch {
            SystemMediaTransportControlsButton.Play=>"play", SystemMediaTransportControlsButton.Pause=>"pause",
            SystemMediaTransportControlsButton.Next=>"next", SystemMediaTransportControlsButton.Previous=>"previous",_=>null};
        if(action!=null) Dispatcher.InvokeAsync(()=>Command(action));
    }

    string BoundsFile=>Path.Combine(Config.Home,"window.json");
    void LoadWindowBounds()
    {
        try
        {
            var b=System.Text.Json.JsonSerializer.Deserialize<double[]>(File.ReadAllText(BoundsFile));
            if(b==null || b.Length!=4 || Array.Exists(b,x=>!double.IsFinite(x))) return;
            var area=SystemParameters.WorkArea;
            Width=Math.Clamp(b[2],MinWidth,Math.Max(MinWidth,area.Width));
            Height=Math.Clamp(b[3],MinHeight,Math.Max(MinHeight,area.Height));
            Left=Math.Clamp(b[0],area.Left,Math.Max(area.Left,area.Right-Width));
            Top=Math.Clamp(b[1],area.Top,Math.Max(area.Top,area.Bottom-Height));
            WindowStartupLocation=WindowStartupLocation.Manual;
        }
        catch(Exception) { }
    }
    void SaveBounds()
    {
        try
        {
            var b=RestoreBoundsRect();
            File.WriteAllText(BoundsFile,System.Text.Json.JsonSerializer.Serialize(new[]{b.X,b.Y,b.Width,b.Height}));
        }
        catch(Exception) { }
    }
    Rect RestoreBoundsRect()=>WindowState==WindowState.Normal?new Rect(Left,Top,ActualWidth,ActualHeight):RestoreBounds;
    void Restore(){Show(); WindowState=WindowState.Normal; Activate();}
    void Settings(object sender,RoutedEventArgs e)
    {
        var saved=Config.Load(Config.FileName)??cfg;
        var setup=new Setup(saved){Owner=this};
        if(setup.ShowDialog()==true)
            MessageBox.Show(this,"Nastavení bylo uloženo. Pro použití změn ukonči přehrávač z oznamovací oblasti a znovu jej spusť.","Resoneth");
    }
    void PaintPosition()
    {
        if(!IsVisible || busy || view==null)return;
        if(drag==null) Seek.Value=clock.Read(Now);
        Elapsed.Text=Clock(Seek.Value);
    }
    void ClosingWindow(object? sender,System.ComponentModel.CancelEventArgs e)
    {
        if(!exiting){SaveBounds();e.Cancel=true;Hide();}
    }

    async void Quit()
    {
        if(exiting) return;
        SaveBounds();
        exiting=true;
        timer.Stop();
        animation.Stop();
        stop.Cancel();
        tray.Dispose();
        http.Dispose();
        media?.Dispose();
        try { await loop; }
        catch(Exception) { MessageBox.Show("Nepodařilo se uložit stav přehrávače."); }
        audio.Dispose();
        try { await cache.Clear().WaitAsync(TimeSpan.FromSeconds(4)); }
        catch(Exception) { /* Stale audio is removed at next startup. */ }
        Application.Current.Shutdown();
    }

    static string Clock(double seconds)=>TimeSpan.FromSeconds(seconds).ToString(seconds>=3600?@"h\:mm\:ss":@"m\:ss");
    static void Highlight(Button button,bool selected){ button.Background=selected?new SolidColorBrush((button.Tag as string) switch { "like" => Color.FromRgb(99,212,159), "dislike" => Color.FromRgb(255,132,126), _ => Color.FromRgb(201,173,125) }):new SolidColorBrush(Color.FromRgb(41,46,53)); button.Foreground=selected?Brushes.Black:Brushes.WhiteSmoke; }

    async void Refresh()
    {
        if(fetching || exiting) return;
        fetching=true;
        try
        {
            var v=await http.GetFromJsonAsync<JsonObject>(path,stop.Token);
            if(exiting || v==null) return;
            view=v;
            bool ready=link.Connected && (bool?)v["ready"]==true;
            var t=v["track"];
            var state=(string?)v["state"];
            Status.Text=ready?link.Output:"Čekám na spojení";
            Bar.IsEnabled=ready && t!=null;
            Random.IsEnabled=ready;
            Seek.IsEnabled=Bar.IsEnabled && state is "play" or "pause";
            Song.Text=(string?)t?["title"]??"Prázdná fronta";
            Song.ToolTip=Song.Text;
            Artist.Text=(string?)t?["artist"];
            Album.Text=(string?)t?["album"];
            Genre.Text=(string?)t?["genre"];
            Format.Text=t==null?"":$"{t["codec"]}   {t["bits"]} bit   {t["sample_rate"]} Hz";
            Play.Content=state=="play"?"\uE769":"\uE768";
            Highlight(Shuffle,(string?)v["mode"]=="random");
            Highlight(Like,(int?)t?["preference"]==1);
            Highlight(Dislike,(int?)t?["preference"]==-1);
            if(drag==null && !busy)
            {
                Seek.Maximum=Math.Max(1,(double?)v["duration"]??0);
                clock.Sync((string?)v["entry_id"],(double?)v["elapsed"]??0,(double?)v["duration"]??0,ready && state=="play",Now,snapClock);
                snapClock=false;
                PaintPosition();
                Duration.Text=Clock((double?)v["duration"]??0);
            }
            if(controls!=null)
            try
            {
                controls.PlaybackStatus=state switch {"play"=>MediaPlaybackStatus.Playing,"pause"=>MediaPlaybackStatus.Paused,_=>MediaPlaybackStatus.Stopped};
                var display=controls.DisplayUpdater;
                display.Type=MediaPlaybackType.Music;
                display.MusicProperties.Title=Song.Text;
                display.MusicProperties.Artist=Artist.Text??"";
                display.Update();
            }
            catch(Exception) { controls=null; }
            string? id=(string?)t?["id"];
            if(coverId!=id)
            {
                coverId=id;
                Cover.Source=null;
                if(Guid.TryParse(id,out var track)) await Artwork(track);
            }
        }
        catch(Exception){clock.Freeze(Now);view=null; Status.Text="Core offline"; Bar.IsEnabled=Random.IsEnabled=Seek.IsEnabled=false;}
        finally {fetching=false;}
    }

    async Task Artwork(Guid id)
    {
        try
        {
            using var stream=new MemoryStream(await http.GetByteArrayAsync($"/api/v1/tracks/{id}/touch-cover",stop.Token));
            var image=new BitmapImage();
            image.BeginInit();
            image.DecodePixelWidth=340;
            image.CacheOption=BitmapCacheOption.OnLoad;
            image.StreamSource=stream;
            image.EndInit();
            Cover.Source=image;
        }
        catch(Exception) { Cover.Source=null; }
    }

    void EndSeek()
    {
        var initial=drag;
        drag=null;
        if(initial!=null) Command("seek",Math.Max(0,Math.Min(Seek.Value,Seek.Maximum-.05)),initial);
    }
    void Transport(object sender,RoutedEventArgs e)
    {
        if(e.Source is Button b) Command((string)b.Tag);
    }
    async void Command(string action,double? position=null,JsonObject? snapshot=null)
    {
        var v=snapshot??view;
        if(exiting || busy || (bool?)v?["ready"]!=true || !link.Connected) return;
        var state=(string?)v["state"];
        if(action=="random" && MessageBox.Show("Nahradit frontu až 100 skladbami a zastavit přehrávání?","Resoneth",
            MessageBoxButton.YesNo,MessageBoxImage.Question,MessageBoxResult.No)!=MessageBoxResult.Yes) return;
        var rating=(int?)v["track"]?["preference"];
        action=action switch {
            "toggle"=>state=="play"?"pause":"play",
            "shuffle" when (string?)v["mode"]=="random"=>"sequential",
            "like" when rating==1=>"neutral","dislike" when rating== -1=>"neutral",_=>action
        };
        busy=true;
        snapClock=true;
        try
        {
            using var result=await http.PostAsJsonAsync(path,new {action,revision=(int)v["revision"]!,
                entry_id=(string?)v["entry_id"],state,position,confirm=action=="random"},stop.Token);
            result.EnsureSuccessStatusCode();
        }
        catch(Exception){Status.Text="Příkaz neproveden";}
        finally {busy=false;Refresh();}
    }
}
