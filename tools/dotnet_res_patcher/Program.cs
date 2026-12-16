using System.Collections;
using System.Resources;
using System.Text.Json;
using Mono.Cecil;

if (args.Length < 3)
{
    Console.Error.WriteLine("Usage:");
    Console.Error.WriteLine("  DotNetResPatcher extract <input.resources.dll> <output.json>");
    Console.Error.WriteLine("  DotNetResPatcher apply   <input.resources.dll> <translated.json> <output.resources.dll>");
    return 1;
}

var mode = args[0].ToLowerInvariant();
var dllPath = args[1];

if (mode == "extract")
{
    var outJson = args[2];
    using var assembly = AssemblyDefinition.ReadAssembly(dllPath);
    var allResources = new Dictionary<string, Dictionary<string, string>>();

    foreach (var res in assembly.MainModule.Resources.OfType<EmbeddedResource>())
    {
        if (!res.Name.EndsWith(".resources", StringComparison.OrdinalIgnoreCase))
            continue;

        var entries = new Dictionary<string, string>();
        using var stream = res.GetResourceStream();
        using var reader = new ResourceReader(stream);
        foreach (DictionaryEntry entry in reader)
        {
            if (entry.Key is string k && entry.Value is string v)
            {
                entries[k] = v;
            }
        }
        if (entries.Count > 0)
        {
            allResources[res.Name] = entries;
        }
    }

    var json = JsonSerializer.Serialize(allResources, new JsonSerializerOptions { WriteIndented = true });
    File.WriteAllText(outJson, json);
    return 0;
}
else if (mode == "apply")
{
    if (args.Length < 4)
    {
        Console.Error.WriteLine("Missing <output.resources.dll> argument.");
        return 1;
    }

    var inJson = args[2];
    var outDll = args[3];
    var targetCulture = args.Length >= 5 ? args[4] : null;
    var translated = JsonSerializer.Deserialize<Dictionary<string, Dictionary<string, string>>>(
        File.ReadAllText(inJson)
    ) ?? new();

    using var assembly = AssemblyDefinition.ReadAssembly(dllPath);
    var oldCulture = assembly.Name.Culture;
    var changeCulture = !string.IsNullOrWhiteSpace(targetCulture)
        && !string.IsNullOrWhiteSpace(oldCulture)
        && !string.Equals(oldCulture, targetCulture, StringComparison.OrdinalIgnoreCase);

    string RenameResource(string name)
    {
        if (!changeCulture) return name;
        return System.Text.RegularExpressions.Regex.Replace(
            name,
            System.Text.RegularExpressions.Regex.Escape($".{oldCulture}."),
            $".{targetCulture}.",
            System.Text.RegularExpressions.RegexOptions.IgnoreCase
        );
    }

    var toReplace = new List<(int Index, EmbeddedResource Replacement)>();

    for (int i = 0; i < assembly.MainModule.Resources.Count; i++)
    {
        if (assembly.MainModule.Resources[i] is not EmbeddedResource res)
            continue;

        var newResName = RenameResource(res.Name);

        if (!translated.TryGetValue(res.Name, out var newStrings))
        {
            if (newResName != res.Name)
            {
                using var copyStream = new MemoryStream();
                using var srcStream = res.GetResourceStream();
                srcStream.CopyTo(copyStream);
                toReplace.Add((i, new EmbeddedResource(newResName, res.Attributes, copyStream.ToArray())));
            }
            continue;
        }

        using var inStream = res.GetResourceStream();
        using var reader = new ResourceReader(inStream);
        using var outStream = new MemoryStream();
        using (var writer = new ResourceWriter(outStream))
        {
            foreach (DictionaryEntry entry in reader)
            {
                if (entry.Key is string k && entry.Value is string oldVal)
                {
                    writer.AddResource(k, newStrings.TryGetValue(k, out var newVal) ? newVal : oldVal);
                }
                else if (entry.Key is string k2)
                {
                    writer.AddResource(k2, entry.Value);
                }
            }
            writer.Generate();
        }

        var replacement = new EmbeddedResource(newResName, res.Attributes, outStream.ToArray());
        toReplace.Add((i, replacement));
    }

    foreach (var (index, replacement) in toReplace)
    {
        assembly.MainModule.Resources[index] = replacement;
    }

    if (changeCulture)
    {
        assembly.Name.Culture = targetCulture!;
    }

    // Clear strong-name signature flag if present so modified satellite assembly can load
    if (assembly.Name.HasPublicKey)
    {
        assembly.Name.HasPublicKey = false;
        assembly.Name.PublicKey = Array.Empty<byte>();
        assembly.MainModule.Attributes &= ~ModuleAttributes.StrongNameSigned;
    }

    assembly.Write(outDll);
    return 0;
}

Console.Error.WriteLine($"Unknown mode: {mode}");
return 1;
