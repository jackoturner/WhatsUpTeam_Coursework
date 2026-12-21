using System.ComponentModel;
using System.IO;
using System.Text.RegularExpressions;
using Microsoft.Win32;

internal static class PreviewLaunch
{
    private const string Protocol = "whatsupteam-preview";
    private const string RegistrationKey = @"Software\Classes\whatsupteam-preview";
    private const string OwnerValue = "WhatsUpTeamViewer";

    public static bool IsPreviewPath(string? path) =>
        path is not null && Regex.IsMatch(path, @"\A/api/conversations/[1-9][0-9]{0,9}/attachments/[1-9][0-9]{0,9}/preview\z");

    public static Uri AppAddress(string address)
    {
        if (!Uri.TryCreate(address, UriKind.Absolute, out var url)
            || url.UserInfo.Length != 0
            || (url.Scheme != "https" && !(url.Scheme == "http" && url.IsLoopback)))
        {
            throw new ArgumentException("Use an HTTPS app address or a local HTTP address.");
        }
        return url;
    }

    public static string ReadHandoff(Uri appAddress, string value)
    {
        if (!Uri.TryCreate(value, UriKind.Absolute, out var link)
            || link.Scheme != Protocol || link.Host != "open"
            || link.UserInfo.Length != 0 || !link.IsDefaultPort || link.Fragment.Length != 0
            || !IsPreviewPath(link.AbsolutePath) || !link.Query.StartsWith("?origin=", StringComparison.Ordinal)
            || !Uri.TryCreate(Uri.UnescapeDataString(link.Query[8..]), UriKind.Absolute, out var origin)
            || origin.AbsoluteUri != origin.GetLeftPart(UriPartial.Authority) + "/"
            || !SameApp(appAddress, origin))
        {
            throw new ArgumentException("The preview link does not match the configured app.");
        }
        return link.AbsolutePath;
    }

    public static bool SameApp(Uri configured, Uri origin) =>
        configured.GetLeftPart(UriPartial.Authority) == origin.GetLeftPart(UriPartial.Authority)
        || (configured.IsLoopback && origin.IsLoopback && configured.Scheme == origin.Scheme
            && configured.Port == origin.Port && origin.UserInfo.Length == 0);

    public static void Register(Uri appAddress)
    {
        var executable = Environment.ProcessPath;
        if (executable is null || Path.GetFileName(executable) != "ConfidentialPreview.exe")
        {
            throw new InvalidOperationException("Run the built ConfidentialPreview executable to register the viewer.");
        }
        using (var existing = Registry.ClassesRoot.OpenSubKey(Protocol))
        {
            CheckOwner(existing);
        }
        using var protocolKey = Registry.CurrentUser.CreateSubKey(RegistrationKey);
        protocolKey.SetValue(OwnerValue, Protocol);
        protocolKey.SetValue("", "URL: What's Up Teams protected preview");
        protocolKey.SetValue("URL Protocol", "");
        using var commandKey = protocolKey.CreateSubKey(@"shell\open\command");
        var origin = appAddress.GetLeftPart(UriPartial.Authority);
        commandKey.SetValue("", $"\"{executable}\" --open \"{origin}\" \"%1\"");
        Console.WriteLine($"Registered the protected preview viewer for {origin}.");
    }

    public static void Unregister()
    {
        using (var existing = Registry.CurrentUser.OpenSubKey(RegistrationKey))
        {
            CheckOwner(existing);
        }
        Registry.CurrentUser.DeleteSubKeyTree(RegistrationKey, throwOnMissingSubKey: false);
    }

    private static void CheckOwner(RegistryKey? existing)
    {
        if (existing is not null && !Equals(existing.GetValue(OwnerValue), Protocol))
        {
            throw new Win32Exception("The protocol is registered by another application.");
        }
    }
}
