using System;
using System.IO;
using System.Net.Http;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Windows;
using Microsoft.Win32;
using NAudio.CoreAudioApi;

namespace Resoneth;

record Config(string Host,string Root,Guid Id,string Secret,string Device,bool Exclusive,int Capacity,int Ahead,bool Auto)
{
    public static readonly string Home=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"Resoneth");
    public static readonly string FileName=Path.Combine(Home,"settings.json");
    public static Config? Load(string path)=>File.Exists(path)?JsonSerializer.Deserialize<Config>(File.ReadAllBytes(path)):null;
    public void SaveVerified(string path)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(path)!);
        var temp=path+".tmp";
        try
        {
            File.WriteAllBytes(temp,JsonSerializer.SerializeToUtf8Bytes(this));
            if(Load(temp)!=this)throw new IOException("Settings verification failed");
            File.Move(temp,path,true);
            if(Load(path)!=this)throw new IOException("Settings readback failed");
        }
        finally {if(File.Exists(temp))File.Delete(temp);}
    }
    public static HttpClient Client(string host)
    {
        var http=new HttpClient(new HttpClientHandler{AllowAutoRedirect=false,UseProxy=false})
            {BaseAddress=new Uri(host),Timeout=TimeSpan.FromSeconds(30),MaxResponseContentBufferSize=1048576};
        http.DefaultRequestHeaders.Add("X-Resoneth","1");
        return http;
    }
    public string Token()=>Encoding.UTF8.GetString(ProtectedData.Unprotect(Convert.FromBase64String(Secret),null,DataProtectionScope.CurrentUser));
}

public partial class App : Application
{
    readonly System.Threading.Mutex mutex=new(false,@"Local\Resoneth.Windows.Player");
    protected override void OnStartup(StartupEventArgs e)
    {
        base.OnStartup(e);
        if(Array.IndexOf(e.Args,"--check-ui")>=0)
        {
            _=new Setup(null);
            var windowCheck=new PlayerWindow();
            windowCheck.Measure(new Size(480,315));
            windowCheck.Arrange(new Rect(0,0,480,315));
            var seek=(SeekBar)windowCheck.FindName("Seek");
            seek.ApplyTemplate();
            if(seek.Value!=0 || seek.Maximum!=1 || SeekBar.Position(50,100,120)!=60 || SeekBar.Position(-1,100,120)!=0 || SeekBar.Position(101,100,120)!=120)
                throw new InvalidOperationException("Seek template regression");
            if(System.Drawing.Icon.ExtractAssociatedIcon(Environment.ProcessPath!)==null)
                throw new InvalidOperationException("Missing executable icon");
            if(!Updates.Newer("v0.6.0","0.6.0-rc.1") || Updates.Newer("v0.5.0","0.6.0-rc.1") || Updates.Newer("v0.6.0","0.6.0"))
                throw new InvalidOperationException("Update version comparison");
            var clock=new PlaybackClock();
            clock.Sync("a",10,100,true,0);
            if(clock.Read(.5)!=10.5)throw new InvalidOperationException("Clock interpolation");
            clock.Sync("a",12,100,false,2);
            if(clock.Read(3)!=12)throw new InvalidOperationException("Clock pause");
            clock.Sync("b",0,100,true,3);
            if(clock.Read(3)!=0)throw new InvalidOperationException("Clock track change");
            var temp=Path.Combine(Path.GetTempPath(),Guid.NewGuid()+".json");
            try
            {
                var sample=new Config("http://localhost/","C:\\Music",Guid.NewGuid(),"test","",false,500,10,true);
                sample.SaveVerified(temp);
                var changed=sample with {Host="http://other/",Capacity=700};
                changed.SaveVerified(temp);
                if(Config.Load(temp)!=changed)throw new InvalidOperationException("Settings roundtrip");
            }
            finally {File.Delete(temp);}
            Shutdown();
            return;
        }
        if(!mutex.WaitOne(0)){ Shutdown(); return; }
        try
        {
            Directory.CreateDirectory(Config.Home);
            Config? cfg=Config.Load(Config.FileName);
            if(cfg==null)
            {
                var setup=new Setup(null);
                if(setup.ShowDialog()!=true){Shutdown();return;}
                cfg=setup.Result!;
            }
            var window=new PlayerWindow(cfg);
            MainWindow=window;
            window.Show();
            if(Array.IndexOf(e.Args,"--tray")>=0) window.Hide();
        }
        catch(Exception)
        {
            MessageBox.Show("Nelze načíst nastavení nebo spustit přehrávač.","Resoneth");
            Shutdown(1);
        }
    }
}

public partial class Setup : Window
{
    readonly Config? old;
    internal Config? Result;
    internal Setup(Config? cfg)
    {
        InitializeComponent();
        old=cfg;
        Host.Text=cfg?.Host??"";
        Host.IsReadOnly=false;
        Host.TextChanged+=(_,_)=>Pair.Visibility=old==null || Host.Text.Trim()!=old.Host?Visibility.Visible:Visibility.Collapsed;
        Root.Text=cfg?.Root??"";
        Pair.Visibility=cfg==null?Visibility.Visible:Visibility.Collapsed;
        Capacity.Text=(cfg?.Capacity??500).ToString();
        Ahead.Text=(cfg?.Ahead??10).ToString();
        Auto.IsChecked=cfg?.Auto??true;
        Exclusive.IsChecked=cfg?.Exclusive??false;
        Device.Items.Add(new {Label="Výchozí zařízení Windows",Id=""});
        using var devices=new MMDeviceEnumerator();
        foreach(var endpoint in devices.EnumerateAudioEndPoints(DataFlow.Render,DeviceState.Active))
            using(endpoint) Device.Items.Add(new {Label=endpoint.FriendlyName,Id=endpoint.ID});
        Device.SelectedValue=cfg?.Device??"";
        if(cfg!=null) Save.Content="Uložit pro příští spuštění";
    }

    async void Apply(object sender,RoutedEventArgs e)
    {
        var address=Host.Text.Trim();
        if(!address.Contains("://")) address="http://"+address;
        if(!Uri.TryCreate(address,UriKind.Absolute,out var url) || url.Scheme is not ("http" or "https")
           || url.UserInfo!="" || url.PathAndQuery!="/" || url.Fragment!="")
        { Error.Text="Neplatná adresa Core.";return; }
        if(!Path.IsPathFullyQualified(Root.Text) || Root.Text.StartsWith(@"\\?\") || Root.Text.StartsWith(@"\\.\"))
        { Error.Text="Zadej úplnou cestu k hudební knihovně.";return; }
        if(!int.TryParse(Capacity.Text,out int mb) || mb<1)
        { Error.Text="Cache musí být kladné celé číslo v MB.";return; }
        if(!int.TryParse(Ahead.Text,out int ahead) || ahead is <0 or >10)
        { Error.Text="Počet přednačtených skladeb musí být 0–10.";return; }
        if(Device.SelectedValue==null)
        { Error.Text="Vyber zvukové zařízení.";return; }
        Save.IsEnabled=false;
        try
        {
            var id=old?.Id??Guid.Empty;
            var secret=old?.Secret??"";
            if(old==null || (url.AbsoluteUri!=old.Host && Code.Password.Length>0))
            {
                using var http=Config.Client(url.AbsoluteUri);
                using var res=await http.PostAsJsonAsync("/api/v1/players/pair",new {name=Player.Text.Trim(),code=Code.Password});
                var data=await res.EnsureSuccessStatusCode().Content.ReadFromJsonAsync<JsonObject>();
                id=Guid.Parse((string)data!["id"]!);
                secret=Convert.ToBase64String(ProtectedData.Protect(Encoding.UTF8.GetBytes((string)data["token"]!),null,DataProtectionScope.CurrentUser));
            }
            else if(url.AbsoluteUri!=old.Host)
            {
                if(MessageBox.Show("Důvěřuješ nové adrese Core? Bude jí předán stávající přístupový token.","Resoneth",MessageBoxButton.YesNo,MessageBoxImage.Warning,MessageBoxResult.No)!=MessageBoxResult.Yes) return;
                using var socket=new System.Net.WebSockets.ClientWebSocket();
                socket.Options.SetRequestHeader("Authorization","Bearer "+old.Token());
                using var timeout=new System.Threading.CancellationTokenSource(TimeSpan.FromSeconds(10));
                var ws=new UriBuilder(url){Scheme=url.Scheme=="https"?"wss":"ws",Path="/ws/v1/players/"+id};
                await socket.ConnectAsync(ws.Uri,timeout.Token);
                socket.Abort();
            }
            Result=new(url.AbsoluteUri,Root.Text,id,secret,(string)Device.SelectedValue,Exclusive.IsChecked==true,mb,ahead,Auto.IsChecked==true);
            Result.SaveVerified(Config.FileName);
            try {
            using var run=Registry.CurrentUser.CreateSubKey(@"Software\Microsoft\Windows\CurrentVersion\Run");
            if(Result.Auto) run.SetValue("Resoneth",$"\"{Environment.ProcessPath}\" --tray");
            else run.DeleteValue("Resoneth",false);
            } catch(Exception ex) {MessageBox.Show("Nastavení uloženo, ale automatické spuštění se nepodařilo změnit: "+ex.Message);}
            DialogResult=true;
        }
        catch(Exception ex){ Error.Text="Uložení se nezdařilo: "+ex.GetType().Name+". Zkontroluj adresu Core, párování a práva k souboru."; }
        finally { Save.IsEnabled=true; }
    }
}
