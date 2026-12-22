using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace Resoneth;

record Item(string entry_id, string track_id, string path, int position);

sealed class LibraryCache(string root, string folder, int ahead, long limit)
{
    readonly SemaphoreSlim writer = new(1);
    readonly Dictionary<string,string> files = new();
    CancellationTokenSource pending = new();
    public string? Find(string key)
    {
        lock(files) return files.GetValueOrDefault(key);
    }

    public static void Validate(string key)
    {
        static bool Reserved(string part)
        {
            var name=part.Split('.')[0].TrimEnd().ToUpperInvariant();
            return name is "CON" or "NUL" or "AUX" or "PRN" or "CONIN$" or "CONOUT$"
                || (name.Length==4 && (name.StartsWith("COM") || name.StartsWith("LPT")) && char.IsDigit(name[3]));
        }
        if (string.IsNullOrEmpty(key) || key.Any(c => c < 32 || "\\:*?\"<>|".Contains(c))
            || key.Split('/').Any(s => s.Length == 0 || Reserved(s) || s.EndsWith('.') || s.EndsWith(' '))
            || !new[]{".mp3",".wav",".flac",".dsf",".dff",".aiff",".aif",".m4a",".ogg",".opus",".wv",".ape",".aac"}.Contains(Path.GetExtension(key), StringComparer.OrdinalIgnoreCase))
            throw new InvalidDataException("Invalid relative audio path");
    }

    public string Source(string key)
    {
        Validate(key);
        string current = root;
        foreach (var segment in key.Split('/'))
        {
            current = Path.Combine(current,segment);
            if ((File.GetAttributes(current) & FileAttributes.ReparsePoint) != 0)
                throw new IOException("Link outside library");
        }
        return current;
    }

    public Task Fill(Item[] queue)
    {
        pending.Cancel();
        pending = new();
        var token = pending.Token;
        return Task.Run(async () =>
        {
            await writer.WaitAsync();
            try
            {
                token.ThrowIfCancellationRequested();
                Directory.CreateDirectory(folder);
                var keys = queue.Take(ahead+1).Select(i=>i.path).Distinct().ToArray();
                var used = 0L;
                foreach (var pair in files.ToArray())
                {
                    if (!keys.Contains(pair.Key))
                    {
                        File.Delete(pair.Value);
                        lock(files) files.Remove(pair.Key);
                    }
                    else used += new FileInfo(pair.Value).Length;
                }
                foreach (var key in keys)
                {
                    token.ThrowIfCancellationRequested();
                    if (Find(key) != null) continue;
                    var source = Source(key);
                    var length = new FileInfo(source).Length;
                    if (length > limit-used)
                    {
                        if (key == keys[0]) continue; // large current files stream directly
                        break;
                    }
                    string dest = Path.Combine(folder,Guid.NewGuid()+Path.GetExtension(key));
                    try
                    {
                        await using(var input = File.OpenRead(source))
                        await using(var output = File.Create(dest))
                        {
                            await input.CopyToAsync(output,token);
                            if (output.Length != length) throw new IOException();
                        }
                        token.ThrowIfCancellationRequested();
                        lock(files) files.Add(key,dest);
                        used += length;
                    }
                    catch { File.Delete(dest); throw; }
                }
            }
            catch(Exception e) when (e is IOException or UnauthorizedAccessException or OperationCanceledException) { }
            finally { writer.Release(); }
        });
    }

    public async Task Clear()
    {
        pending.Cancel();
        await writer.WaitAsync();
        try
        {
            if (Directory.Exists(folder)) Directory.Delete(folder,true);
            lock(files) files.Clear();
        }
        finally { writer.Release(); }
    }
}
