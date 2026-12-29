using System.ComponentModel;
using System.Runtime.InteropServices;
using System.Text.Json;
using System.Windows;
using System.Windows.Interop;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.Wpf;

internal static class Program
{
    private const uint ExcludeFromCapture = 0x11;
    private const string DefaultAddress = "http://localhost:3000/chats";
    private const string Profile = "ConfidentialPreview";

    [STAThread]
    private static int Main(string[] args)
    {
        var checkProtection = args is ["--check-protection"];
        if (!OperatingSystem.IsWindowsVersionAtLeast(10, 0, 19041))
        {
            Console.Error.WriteLine("The protected viewer requires Windows 10 version 2004 or later.");
            return 1;
        }

        Uri address;
        string? pendingPreview = null;
        try
        {
            if (args is ["--register"] or ["--register", _])
            {
                PreviewLaunch.Register(PreviewLaunch.AppAddress(args.Length == 2 ? args[1] : DefaultAddress));
                return 0;
            }
            if (args is ["--unregister"])
            {
                PreviewLaunch.Unregister();
                return 0;
            }
            if (args is ["--open", var registeredOrigin, var handoff])
            {
                address = PreviewLaunch.AppAddress(registeredOrigin);
                pendingPreview = PreviewLaunch.ReadHandoff(address, handoff);
            }
            else
            {
                if (args.Length > 1) throw new ArgumentException("Invalid viewer arguments.");
                address = PreviewLaunch.AppAddress(checkProtection || args.Length == 0 ? DefaultAddress : args[0]);
            }
        }
        catch (Exception error) when (error is ArgumentException or Win32Exception or InvalidOperationException or UnauthorizedAccessException)
        {
            Console.Error.WriteLine(error.Message);
            if (args is ["--open", ..]) MessageBox.Show(error.Message, "Protected preview");
            return 1;
        }

        var application = new Application();
        var window = new Window
        {
            Title = "What's Up Teams · Protected preview",
            Width = 1200,
            Height = 820,
        };
        try
        {
            ProtectWindow(new WindowInteropHelper(window).EnsureHandle());
        }
        catch (Win32Exception error)
        {
            window.Close();
            Console.Error.WriteLine($"Could not enable capture protection. {error.Message}");
            return 1;
        }
        if (checkProtection)
        {
            window.Close();
            Console.WriteLine("Windows capture exclusion is active (WDA_EXCLUDEFROMCAPTURE).");
            return 0;
        }

        using var webView = new WebView2
        {
            CreationProperties = new CoreWebView2CreationProperties
            {
                IsInPrivateModeEnabled = true,
                ProfileName = Profile,
            },
        };
        window.Content = webView;
        window.Loaded += async (_, _) =>
        {
            try
            {
                await webView.EnsureCoreWebView2Async();
                var browser = webView.CoreWebView2;
                ConfigureBrowser(browser, allowMessages: true);
                browser.NavigationStarting += (_, request) => request.Cancel =
                    !Uri.TryCreate(request.Uri, UriKind.Absolute, out var target)
                    || target.GetLeftPart(UriPartial.Authority) != address.GetLeftPart(UriPartial.Authority);
                browser.WebMessageReceived += async (_, message) =>
                {
                    if (!Uri.TryCreate(message.Source, UriKind.Absolute, out var origin)
                        || origin.GetLeftPart(UriPartial.Authority) != address.GetLeftPart(UriPartial.Authority))
                    {
                        return;
                    }
                    var path = ReadPreviewMessage(message.WebMessageAsJson, ref pendingPreview);
                    if (path is not null)
                    {
                        await ProtectedAttachmentWindow.Open(window, browser.Environment, Profile, new Uri(address, path));
                    }
                };
                browser.Navigate(address.AbsoluteUri);
            }
            catch (Exception error)
            {
                Console.Error.WriteLine($"Could not start the preview. Check that Microsoft Edge WebView2 is installed. {error.Message}");
                application.Shutdown(1);
            }
        };
        return application.Run(window);
    }

    private static string? ReadPreviewMessage(string json, ref string? pending)
    {
        try
        {
            using var message = JsonDocument.Parse(json);
            var value = message.RootElement;
            if (value.ValueKind != JsonValueKind.Object || !value.TryGetProperty("type", out var type)
                || type.ValueKind != JsonValueKind.String) return null;
            if (type.GetString() == "workspace-ready")
            {
                var path = pending;
                pending = null;
                return path;
            }
            if (type.GetString() != "open-confidential-preview" || !value.TryGetProperty("path", out var pathValue)
                || pathValue.ValueKind != JsonValueKind.String) return null;
            var previewPath = pathValue.GetString();
            return PreviewLaunch.IsPreviewPath(previewPath) ? previewPath : null;
        }
        catch (JsonException)
        {
            return null;
        }
    }

    internal static void ConfigureBrowser(CoreWebView2 browser, bool allowMessages)
    {
        browser.Settings.AreDevToolsEnabled = false;
        browser.Settings.AreHostObjectsAllowed = false;
        browser.Settings.IsWebMessageEnabled = allowMessages;
        browser.Settings.IsPasswordAutosaveEnabled = false;
        browser.Settings.IsGeneralAutofillEnabled = false;
        browser.NewWindowRequested += (_, request) => request.Handled = true;
        browser.PermissionRequested += (_, request) => request.State = CoreWebView2PermissionState.Deny;
    }

    internal static void ProtectWindow(nint handle)
    {
        if (!SetWindowDisplayAffinity(handle, ExcludeFromCapture)
            || !GetWindowDisplayAffinity(handle, out var affinity))
        {
            throw new Win32Exception(Marshal.GetLastWin32Error());
        }
        if (affinity != ExcludeFromCapture)
        {
            throw new Win32Exception("Windows did not report the required capture-exclusion mode.");
        }
    }

    [DllImport("user32.dll", SetLastError = true, ExactSpelling = true)]
    private static extern bool SetWindowDisplayAffinity(nint window, uint affinity);

    [DllImport("user32.dll", SetLastError = true, ExactSpelling = true)]
    private static extern bool GetWindowDisplayAffinity(nint window, out uint affinity);
}
