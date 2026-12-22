using System;
using System.Net.Http;
using System.Text.Json.Nodes;
using System.Threading;
using System.Threading.Tasks;
using System.Reflection;
namespace Resoneth;
internal static class Updates
{
    internal static string Current=>typeof(Updates).Assembly.GetCustomAttribute<AssemblyInformationalVersionAttribute>()!.InformationalVersion.Split('+')[0];
    internal static bool Newer(string candidate,string current)
    {
        if(!Version.TryParse(candidate.TrimStart('v').Split('-')[0],out var a)||!Version.TryParse(current.Split('-')[0],out var b))return false;
        return a>b || (a==b && current.Contains('-') && !candidate.Contains('-'));
    }
    internal static async Task<string?> Check(CancellationToken cancel)
    {
        using var http=new HttpClient(new HttpClientHandler{AllowAutoRedirect=false}){Timeout=TimeSpan.FromSeconds(15),MaxResponseContentBufferSize=1048576};
        http.DefaultRequestHeaders.UserAgent.ParseAdd("Resoneth-Windows/"+Current);
        using var response=await http.GetAsync("https://api.github.com/repos/zafodtom/resoneth/releases/latest",cancel);
        if(response.StatusCode==System.Net.HttpStatusCode.NotFound)return null;
        response.EnsureSuccessStatusCode();
        var release=JsonNode.Parse(await response.Content.ReadAsStringAsync(cancel));
        var tag=(string?)release?["tag_name"];
        if(tag==null || !Newer(tag,Current) || (bool?)release?["draft"]==true || (bool?)release?["prerelease"]==true)return null;
        if(release?["assets"] is not JsonArray assets)return null;
        foreach(var asset in assets)
            if((string?)asset?["name"]=="Resoneth-Setup-x64.exe" && (string?)asset?["browser_download_url"]=="https://github.com/zafodtom/resoneth/releases/download/"+tag+"/Resoneth-Setup-x64.exe")
                return "https://github.com/zafodtom/resoneth/releases/tag/"+tag;
        return null;
    }
}
