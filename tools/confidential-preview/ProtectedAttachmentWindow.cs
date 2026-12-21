using System.Windows;
using System.Windows.Input;
using System.Windows.Interop;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.Wpf;

internal static class ProtectedAttachmentWindow
{
    public static async Task Open(Window owner, CoreWebView2Environment environment, string profile, Uri address)
    {
        var webView = new WebView2();
        var window = new Window
        {
            Owner = owner,
            Title = "What's Up Teams · Protected attachment",
            Width = 900,
            Height = 720,
            Content = webView,
        };
        var closed = false;
        window.Closed += (_, _) =>
        {
            closed = true;
            webView.Dispose();
        };
        try
        {
            Program.ProtectWindow(new WindowInteropHelper(window).EnsureHandle());
            // Show an empty protected window while WebView2 initialises its controller.
            window.Show();
            var options = environment.CreateCoreWebView2ControllerOptions();
            options.ProfileName = profile;
            options.IsInPrivateModeEnabled = true;
            await webView.EnsureCoreWebView2Async(environment, options);
            if (closed) return;

            var browser = webView.CoreWebView2;
            Program.ConfigureBrowser(browser, allowMessages: false);
            browser.Settings.AreBrowserAcceleratorKeysEnabled = false;
            browser.Settings.AreDefaultContextMenusEnabled = false;
            browser.Settings.HiddenPdfToolbarItems = CoreWebView2PdfToolbarItems.Save
                | CoreWebView2PdfToolbarItems.SaveAs | CoreWebView2PdfToolbarItems.Print
                | CoreWebView2PdfToolbarItems.MoreSettings;
            browser.ContextMenuRequested += (_, menu) => menu.Handled = true;
            browser.DownloadStarting += (_, download) => download.Cancel = true;
            browser.NavigationStarting += (_, navigation) => navigation.Cancel = navigation.Uri != address.AbsoluteUri;
            webView.PreviewKeyDown += (_, key) =>
            {
                if (Keyboard.Modifiers.HasFlag(ModifierKeys.Control)
                    && key.Key is Key.A or Key.C or Key.X or Key.Insert or Key.P or Key.S)
                {
                    key.Handled = true;
                }
            };
            await browser.AddScriptToExecuteOnDocumentCreatedAsync("""
                for (const action of ['copy', 'cut', 'selectstart', 'dragstart', 'contextmenu']) {
                    window.addEventListener(action, event => event.preventDefault(), true);
                }
                """);
            if (!closed) browser.Navigate(address.AbsoluteUri);
        }
        catch (Exception error)
        {
            if (closed) return;
            window.Close();
            MessageBox.Show(owner, $"Could not open the protected preview. {error.Message}", "Protected preview");
        }
    }
}
