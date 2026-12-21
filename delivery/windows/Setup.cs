// Built with .NET Framework 4.5+ and the reviewed app ZIP as a manifest resource.
using Microsoft.Win32;
using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Net;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Security.Cryptography.X509Certificates;
using System.Threading.Tasks;
using System.Windows.Forms;

internal static class Setup
{
#if MARKET
    internal const string Product = "Limdex Market", Folder = "Rolimons Ecosystem", App = "RolimonsApp.exe";
#else
    internal const string Product = "Limdex Trades", Folder = "Trade Bot Ecosystem", App = "UnifiedApp.exe";
#endif
#if WIN64
    internal static readonly string Arch = "x64";
#else
    internal static readonly string Arch = "x86";
#endif
    const string Edge = @"SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}";
    const string VC = @"SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\";
    internal static readonly string[] Names = { "WebView2 Evergreen", "Visual C++ v14 " + Arch };
    internal static readonly string[] Sources = {
        "https://go.microsoft.com/fwlink/p/?LinkId=2124703",
        "https://aka.ms/vc14/vc_redist." + Arch + ".exe"
    };

    internal static bool Installed(int component)
    {
        foreach (RegistryHive hive in new[] { RegistryHive.LocalMachine, RegistryHive.CurrentUser }) {
            if (component == 1 && hive == RegistryHive.CurrentUser) break;
            using (var root = RegistryKey.OpenBaseKey(hive, RegistryView.Registry32))
            using (var key = root.OpenSubKey(component == 0 ? Edge : VC + Arch)) {
                if (key == null) continue;
                Version version;
                string value = key.GetValue(component == 0 ? "pv" : "Version") as string;
                if (!Version.TryParse((value ?? "").TrimStart('v','V'), out version)) continue;
                if (component == 0 ? version.Major > 0 :
                    (object.Equals(key.GetValue("Installed"), 1) && version.Major >= 14)) return true;
            }
        }
        return false;
    }

    [StructLayout(LayoutKind.Sequential, CharSet=CharSet.Unicode)]
    struct TrustFile {
        public uint size;
        public string path;
        public IntPtr handle, subject;
    }

    [StructLayout(LayoutKind.Sequential)]
    struct TrustData {
        public uint size;
        public IntPtr policy, client;
        public uint ui, revocation, choice;
        public IntPtr file;
        public uint action;
        public IntPtr state, url;
        public uint flags, context;
        public IntPtr signature;
    }

    [DllImport("wintrust.dll", ExactSpelling=true)]
    static extern int WinVerifyTrust(IntPtr window, ref Guid action, ref TrustData data);

    internal static void VerifyMicrosoft(string path)
    {
        var action = new Guid("00AAC56B-CD44-11d0-8CC2-00C04FC295EE");
        var file = new TrustFile { size = (uint)Marshal.SizeOf(typeof(TrustFile)), path = path };
        var data = new TrustData { size = (uint)Marshal.SizeOf(typeof(TrustData)), ui = 2,
            choice = 1, flags = 0x80, file = Marshal.AllocHGlobal((int)file.size) };
        Marshal.StructureToPtr(file, data.file, false);
        try {
            if (WinVerifyTrust(new IntPtr(-1), ref action, ref data) != 0)
                throw new InvalidDataException("Windows could not verify the Microsoft installer signature.");
            using (var cert = new X509Certificate2(X509Certificate.CreateFromSignedFile(path)))
                if (cert.GetNameInfo(X509NameType.SimpleName, false) != "Microsoft Corporation")
                    throw new InvalidDataException("Unexpected installer publisher.");
        } finally {
            Marshal.DestroyStructure(data.file, typeof(TrustFile));
            Marshal.FreeHGlobal(data.file);
        }
    }

    internal static void Fetch(int index, string path)
    {
        ServicePointManager.SecurityProtocol = SecurityProtocolType.Tls12;
        Uri url = new Uri(Sources[index]);
        for (int hop = 0; hop < 6 && url.Scheme == Uri.UriSchemeHttps; hop++) {
            var req = (HttpWebRequest)WebRequest.Create(url);
            req.AllowAutoRedirect = false;
            req.Timeout = req.ReadWriteTimeout = 60000;
            using (var response = (HttpWebResponse)req.GetResponse()) {
                if ((int)response.StatusCode / 100 == 3) {
                    url = new Uri(url, response.Headers["Location"]);
                    continue;
                }
                if (response.StatusCode != HttpStatusCode.OK) break;
                using (var input = response.GetResponseStream())
                using (var output = new FileStream(path, FileMode.CreateNew, FileAccess.Write)) {
                    var buffer = new byte[65536];
                    int n;
                    while ((n = input.Read(buffer, 0, buffer.Length)) > 0) {
                        if (output.Length + n > 100 * 1024 * 1024)
                            throw new InvalidDataException("Unexpected Microsoft installer size.");
                        output.Write(buffer, 0, n);
                    }
                }
                return;
            }
        }
        throw new IOException("Could not download " + Names[index] + " securely.");
    }

    static int InstallRuntime(int index, string temp)
    {
        string path = Path.Combine(temp, index == 0 ? "MicrosoftEdgeWebview2Setup.exe" : "vc_redist." + Arch + ".exe");
        Fetch(index, path);
        using (File.Open(path, FileMode.Open, FileAccess.Read, FileShare.Read)) {
            VerifyMicrosoft(path);
            var info = new ProcessStartInfo(path, index == 0 ? "/install" : "/install /norestart");
            info.WorkingDirectory = temp;
            info.UseShellExecute = true;
            using (var process = Process.Start(info)) {
                process.WaitForExit();
                return process.ExitCode;
            }
        }
    }

    internal static void Prerequisites(Func<int,bool> present, Func<int,int> run, Action<string> report)
    {
        for (int i = 0; i < Names.Length; i++) {
            if (present(i)) continue;
            report("Installing " + Names[i] + " from Microsoft. Follow any prompts.");
            int result = run(i);
            if (result == 3010 || result == 1641)
                throw new IOException("Restart Windows, then run setup again.");
            if (result == 1602 || result == 1223)
                throw new OperationCanceledException("Microsoft setup was canceled.");
            if (!present(i))
                throw new IOException(Names[i] + " is still missing. Check your connection and run setup again. Microsoft returned " + result + ".");
        }
    }

    internal static void Extract(string destination, string expected)
    {
        using (var data = Assembly.GetExecutingAssembly().GetManifestResourceStream("app.zip")) {
            using (var sha = SHA256.Create())
                if (BitConverter.ToString(sha.ComputeHash(data)).Replace("-", "").ToLowerInvariant() != expected)
                    throw new InvalidDataException("The app package is damaged. Download setup again.");
            data.Position = 0;
            using (var zip = new ZipArchive(data, ZipArchiveMode.Read))
                zip.ExtractToDirectory(destination);
        }
        if (!File.Exists(Path.Combine(destination, App))) throw new InvalidDataException("Missing application.");
    }

    internal static string Install(string root, Func<int,bool> present, Func<int,string,int> run, Action<string> report)
    {
        string target = Path.Combine(root, Folder);
        if (Directory.Exists(target) || File.Exists(target))
            throw new IOException("Setup preserves existing files. Back up and move this folder before reinstalling:\n" + target);
        Directory.CreateDirectory(root);
        string temp = Path.Combine(root, Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(temp);
        try {
            string product = Path.Combine(temp, "app");
            report("Verifying and unpacking " + Product + "...");
            Extract(Path.Combine(product, "dist"), Package.Digest);
            Prerequisites(present, i => run(i, temp), report);
            // A virus scanner can temporarily hold an extracted file open.
            for (int attempt = 0; ; attempt++) {
                try { Directory.Move(product, target); break; }
                catch (UnauthorizedAccessException) {
                    if (attempt == 20 || Directory.Exists(target)) throw;
                    System.Threading.Thread.Sleep(500);
                }
            }
            return Path.Combine(target, "dist", App);
        } finally {
            try { Directory.Delete(temp, true); }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
        }
    }

#if MARKET
    static bool EnableCatalog(string app, bool firefox)
    {
        var info = new ProcessStartInfo(app, firefox ? "--register-catalog-firefox" : "--register-catalog") {
            WorkingDirectory = Path.GetDirectoryName(app), UseShellExecute = false, CreateNoWindow = true
        };
        using (var child = Process.Start(info))
            return child != null && child.WaitForExit(30000) && child.ExitCode == 0;
    }
#endif

    internal static void Shortcut(string programs, string path)
    {
        string name = Path.Combine(programs, Product + ".lnk");
        if (File.Exists(name)) return;
        dynamic shell = Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
        dynamic link = shell.CreateShortcut(name);
        link.TargetPath = path;
        link.WorkingDirectory = Path.GetDirectoryName(path);
        link.Save();
    }

    [STAThread]
    static void Main()
    {
        Application.EnableVisualStyles();
        if (Arch == "x64" && !Environment.Is64BitOperatingSystem) {
            MessageBox.Show("Choose the x86 download for 32-bit Windows.", Product);
            return;
        }
        string root = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Limdex");
        var form = new Form { Text = Product + " setup", StartPosition = FormStartPosition.CenterScreen,
            FormBorderStyle = FormBorderStyle.FixedDialog, MaximizeBox = false, Font = new Font("Segoe UI", 10),
            ClientSize = new Size(500, 268), BackColor = Color.White };
        var heading = new Label { Text = Product + " for Windows " + Arch, AutoSize = true,
            Font = new Font("Segoe UI", 16, FontStyle.Bold), Location = new Point(20, 16) };
        var status = new Label { Bounds = new Rectangle(22, 65, 454, 136), UseMnemonic = false,
            Text = "Setup installs missing Microsoft components (" + Names[0] + " and " + Names[1] +
            ") and adds a Start menu shortcut.\n\n" + Path.Combine(root, Folder, "dist") };
        var button = new Button { Text = "Install", Bounds = new Rectangle(340, 212, 132, 36), UseVisualStyleBackColor = true };
        form.Controls.AddRange(new Control[] { heading, status, button });
#if MARKET
        form.ClientSize = new Size(500, 330);
        button.Top += 62;
        var catalog = new CheckBox { Text = "Connect Limdex Catalog for Chrome",
            Checked = false, Bounds = new Rectangle(22, 200, 466, 28) };
        var firefox = new CheckBox { Text = "Connect Limdex Catalog for Firefox",
            Checked = false, Bounds = new Rectangle(22, 231, 466, 28) };
        form.Controls.AddRange(new Control[] { catalog, firefox });
#endif
        bool busy = false;
        string app = null;
        form.FormClosing += (sender, e) => { if (e.CloseReason == CloseReason.UserClosing) e.Cancel = busy; };
        button.Click += async delegate {
            try {
                if (app != null) {
                    Process.Start(new ProcessStartInfo(app) { WorkingDirectory = Path.GetDirectoryName(app) });
                    form.Close();
                    return;
                }
                busy = true;
#if MARKET
                bool connect = catalog.Checked, connectFirefox = firefox.Checked;
                catalog.Enabled = firefox.Enabled = false;
#endif
                button.Enabled = false;
                app = await Task.Run(() => Install(root, Installed, InstallRuntime,
                    text => form.Invoke(new Action(() => status.Text = text))));
                status.Text = "Installed successfully.\n\n" + app;
#if MARKET
                if (connect || connectFirefox) {
                    bool ready;
                    try {
                        ready = await Task.Run(() => {
                            bool chromeOk = !connect || EnableCatalog(app, false);
                            bool firefoxOk = !connectFirefox || EnableCatalog(app, true);
                            return chromeOk && firefoxOk;
                        });
                    }
                    catch (Exception) { ready = false; }
                    status.Text += ready ? "\n\nOpen Catalog settings and choose Connect to Market."
                        : "\n\nEnable Catalog later in Market under Settings > Extensions.";
                }
#endif
                button.Text = "Open app";
                try { Shortcut(Environment.GetFolderPath(Environment.SpecialFolder.Programs), app); }
                catch (Exception) { status.Text = "Installed without a Start menu shortcut. Open the app here:\n\n" + app; }
            } catch (Exception e) {
                status.Text = e.Message;
                button.Text = app == null ? "Try again" : "Open app";
            } finally {
#if MARKET
                catalog.Enabled = firefox.Enabled = app == null;
#endif
                busy = false;
                button.Enabled = true;
            }
        };
        Application.Run(form);
    }
}
