// Built with .NET Framework 4.5+ and the reviewed app ZIP as a manifest resource.
using Microsoft.Win32;
using Microsoft.Win32.SafeHandles;
using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Net;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Security.Cryptography.X509Certificates;
using System.Text;
using System.Threading.Tasks;
using System.Windows.Forms;

internal static class Setup
{
    const uint INVALID_FILE_ATTRIBUTES = 0xFFFFFFFFu;
    const uint FILE_ATTRIBUTE_READONLY = 0x1u;
    const uint FILE_ATTRIBUTE_DIRECTORY = 0x10u;
    const uint FILE_ATTRIBUTE_NORMAL = 0x80u;
    const uint FILE_ATTRIBUTE_REPARSE_POINT = 0x400u;
    const uint GENERIC_WRITE = 0x40000000u;
    const uint CREATE_ALWAYS = 2u;
    const int ERROR_FILE_NOT_FOUND = 2;
    const int ERROR_PATH_NOT_FOUND = 3;
    const int ERROR_ACCESS_DENIED = 5;
    const int ERROR_NO_MORE_FILES = 18;
    const int ERROR_SHARING_VIOLATION = 32;
    const int ERROR_ALREADY_EXISTS = 183;
    static readonly IntPtr INVALID_HANDLE_VALUE = new IntPtr(-1);

    [StructLayout(LayoutKind.Sequential)]
    struct FILETIME {
        public uint dwLowDateTime;
        public uint dwHighDateTime;
    }

    [StructLayout(LayoutKind.Sequential, CharSet=CharSet.Unicode)]
    struct WIN32_FIND_DATAW {
        public uint dwFileAttributes;
        public FILETIME ftCreationTime;
        public FILETIME ftLastAccessTime;
        public FILETIME ftLastWriteTime;
        public uint nFileSizeHigh;
        public uint nFileSizeLow;
        public uint dwReserved0;
        public uint dwReserved1;
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst=260)]
        public string cFileName;
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst=14)]
        public string cAlternateFileName;
    }

    [DllImport("kernel32.dll", CharSet=CharSet.Unicode, SetLastError=true)]
    static extern uint GetFullPathNameW(string lpFileName, uint nBufferLength, StringBuilder lpBuffer, IntPtr lpFilePart);

    [DllImport("kernel32.dll", CharSet=CharSet.Unicode, SetLastError=true)]
    static extern uint GetFileAttributesW(string lpFileName);

    [DllImport("kernel32.dll", CharSet=CharSet.Unicode, SetLastError=true)]
    static extern bool CreateDirectoryW(string lpPathName, IntPtr lpSecurityAttributes);

    [DllImport("kernel32.dll", CharSet=CharSet.Unicode, SetLastError=true)]
    static extern SafeFileHandle CreateFileW(string lpFileName, uint dwDesiredAccess, uint dwShareMode,
        IntPtr lpSecurityAttributes, uint dwCreationDisposition, uint dwFlagsAndAttributes, IntPtr hTemplateFile);

    [DllImport("kernel32.dll", CharSet=CharSet.Unicode, SetLastError=true)]
    static extern bool MoveFileExW(string lpExistingFileName, string lpNewFileName, uint dwFlags);

    [DllImport("kernel32.dll", CharSet=CharSet.Unicode, SetLastError=true)]
    static extern IntPtr FindFirstFileW(string lpFileName, out WIN32_FIND_DATAW lpFindFileData);

    [DllImport("kernel32.dll", CharSet=CharSet.Unicode, SetLastError=true)]
    static extern bool FindNextFileW(IntPtr hFindFile, out WIN32_FIND_DATAW lpFindFileData);

    [DllImport("kernel32.dll", SetLastError=true)]
    static extern bool FindClose(IntPtr hFindFile);

    [DllImport("kernel32.dll", CharSet=CharSet.Unicode, SetLastError=true)]
    static extern bool SetFileAttributesW(string lpFileName, uint dwFileAttributes);

    [DllImport("kernel32.dll", CharSet=CharSet.Unicode, SetLastError=true)]
    static extern bool DeleteFileW(string lpFileName);

    [DllImport("kernel32.dll", CharSet=CharSet.Unicode, SetLastError=true)]
    static extern bool RemoveDirectoryW(string lpPathName);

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

    static string NormalizePath(string path)
    {
        if (string.IsNullOrEmpty(path)) return path;
        string p = path;
        if (p.StartsWith(@"\\?\UNC\", StringComparison.OrdinalIgnoreCase))
            p = @"\\" + p.Substring(8);
        else if (p.StartsWith(@"\\?\"))
            p = p.Substring(4);
        p = p.Replace('/', Path.DirectorySeparatorChar);
        bool isDrive = p.Length >= 3 && p[1] == ':' && p[2] == Path.DirectorySeparatorChar;
        bool isUnc = p.StartsWith(@"\\");
        if (!isDrive && !isUnc) {
            var buf = new StringBuilder(32768);
            uint len = GetFullPathNameW(p, (uint)buf.Capacity, buf, IntPtr.Zero);
            if (len == 0)
                throw new IOException("Could not resolve path: " + path, new Win32Exception(Marshal.GetLastWin32Error()));
            if (len >= (uint)buf.Capacity) {
                buf = new StringBuilder((int)len + 1);
                len = GetFullPathNameW(p, (uint)buf.Capacity, buf, IntPtr.Zero);
                if (len == 0 || len >= (uint)buf.Capacity)
                    throw new IOException("Could not resolve path: " + path, new Win32Exception(Marshal.GetLastWin32Error()));
            }
            p = buf.ToString(0, (int)len);
            isDrive = p.Length >= 3 && p[1] == ':' && p[2] == Path.DirectorySeparatorChar;
            isUnc = p.StartsWith(@"\\");
        }
        string root, rest;
        if (isUnc) {
            string[] segs = p.Substring(2).Split(new[] { Path.DirectorySeparatorChar }, StringSplitOptions.RemoveEmptyEntries);
            if (segs.Length < 2) throw new InvalidDataException("Invalid UNC path.");
            root = @"\\" + segs[0] + Path.DirectorySeparatorChar + segs[1] + Path.DirectorySeparatorChar;
            rest = segs.Length > 2 ? string.Join(Path.DirectorySeparatorChar.ToString(), segs, 2, segs.Length - 2) : "";
        } else if (isDrive) {
            root = p.Substring(0, 3);
            rest = p.Substring(3);
        } else {
            throw new InvalidDataException("Unsupported path format.");
        }
        var stack = new List<string>();
        foreach (string part in rest.Split(new[] { Path.DirectorySeparatorChar }, StringSplitOptions.None)) {
            if (part.Length == 0 || part == ".") continue;
            if (part == "..") {
                if (stack.Count == 0) throw new InvalidDataException("Unsafe archive path.");
                stack.RemoveAt(stack.Count - 1);
            } else {
                stack.Add(part);
            }
        }
        if (stack.Count == 0) return root;
        return root + string.Join(Path.DirectorySeparatorChar.ToString(), stack);
    }

    internal static string LongPath(string path)
    {
        if (string.IsNullOrEmpty(path) || path.StartsWith(@"\\?\")) return path;
        string full = NormalizePath(path);
        if (full.StartsWith(@"\\")) return @"\\?\UNC\" + full.Substring(2);
        return @"\\?\" + full;
    }

    static string JoinPath(string baseDir, string child)
    {
        return baseDir.TrimEnd(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar) +
            Path.DirectorySeparatorChar + child.TrimStart(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar);
    }

    static string ParentDir(string path)
    {
        if (string.IsNullOrEmpty(path)) return path;
        string trimmed = path.TrimEnd(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar);
        if (trimmed.Length == 2 && trimmed[1] == ':') return trimmed + Path.DirectorySeparatorChar;
        int idx = trimmed.LastIndexOf(Path.DirectorySeparatorChar);
        if (idx < 0) return "";
        if (idx == 2 && trimmed[1] == ':') return trimmed.Substring(0, 3);
        if (trimmed.StartsWith(@"\\") && idx <= trimmed.IndexOf(Path.DirectorySeparatorChar, 2)) return trimmed;
        return trimmed.Substring(0, idx);
    }

    static uint GetAttrs(string path)
    {
        return GetFileAttributesW(LongPath(path));
    }

    internal static bool PathExists(string path)
    {
        return GetAttrs(path) != INVALID_FILE_ATTRIBUTES;
    }

    internal static bool FileExists(string path)
    {
        uint attrs = GetAttrs(path);
        return attrs != INVALID_FILE_ATTRIBUTES && (attrs & FILE_ATTRIBUTE_DIRECTORY) == 0;
    }

    internal static bool DirExists(string path)
    {
        uint attrs = GetAttrs(path);
        return attrs != INVALID_FILE_ATTRIBUTES && (attrs & FILE_ATTRIBUTE_DIRECTORY) != 0;
    }

    static void EnsureDirectory(string path)
    {
        string norm = NormalizePath(path);
        if (norm.Length > 3) norm = norm.TrimEnd(Path.DirectorySeparatorChar);
        if (DirExists(norm)) return;
        if (FileExists(norm))
            throw new IOException("A file exists where a folder is required: " + norm);
        string parent = ParentDir(norm);
        if (!string.IsNullOrEmpty(parent) && !string.Equals(parent.TrimEnd(Path.DirectorySeparatorChar),
            norm.TrimEnd(Path.DirectorySeparatorChar), StringComparison.OrdinalIgnoreCase)) {
            EnsureDirectory(parent);
        }
        if (!CreateDirectoryW(LongPath(norm), IntPtr.Zero)) {
            int err = Marshal.GetLastWin32Error();
            if (err == ERROR_ALREADY_EXISTS && DirExists(norm)) return;
            throw new IOException("Could not create folder: " + norm + " (Win32 error " + err + ").", new Win32Exception(err));
        }
    }

    static FileStream OpenWrite(string path)
    {
        SafeFileHandle handle = CreateFileW(LongPath(path), GENERIC_WRITE, 0, IntPtr.Zero,
            CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, IntPtr.Zero);
        if (handle.IsInvalid) {
            int err = Marshal.GetLastWin32Error();
            handle.Dispose();
            throw new IOException("Could not create file: " + path + " (Win32 error " + err + ").", new Win32Exception(err));
        }
        return new FileStream(handle, FileAccess.Write);
    }

    static string FullPathNoLimit(string baseDir, string relative)
    {
        if (relative.IndexOf(':') >= 0)
            throw new InvalidDataException("Unexpected file path in app package.");
        return NormalizePath(JoinPath(baseDir, relative.Replace('/', Path.DirectorySeparatorChar)));
    }

    internal static void SafeDeleteDirectory(string path)
    {
        string lp = LongPath(path);
        uint attrs = GetFileAttributesW(lp);
        if (attrs == INVALID_FILE_ATTRIBUTES || (attrs & FILE_ATTRIBUTE_DIRECTORY) == 0) return;
        string rootNoSlash = lp.TrimEnd(Path.DirectorySeparatorChar);
        WIN32_FIND_DATAW data;
        IntPtr handle = FindFirstFileW(rootNoSlash + @"\*", out data);
        if (handle == INVALID_HANDLE_VALUE) {
            int err = Marshal.GetLastWin32Error();
            if (err == ERROR_FILE_NOT_FOUND || err == ERROR_PATH_NOT_FOUND) return;
            throw new IOException("Could not list folder: " + path + " (Win32 error " + err + ").", new Win32Exception(err));
        }
        try {
            do {
                if (data.cFileName == "." || data.cFileName == "..") continue;
                string child = rootNoSlash + Path.DirectorySeparatorChar + data.cFileName;
                if ((data.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) != 0) {
                    if ((data.dwFileAttributes & FILE_ATTRIBUTE_REPARSE_POINT) != 0) {
                        SetFileAttributesW(child, FILE_ATTRIBUTE_NORMAL);
                        if (!RemoveDirectoryW(child)) {
                            int rerr = Marshal.GetLastWin32Error();
                            if (rerr == ERROR_ACCESS_DENIED || rerr == ERROR_SHARING_VIOLATION)
                                throw new UnauthorizedAccessException("Could not remove directory link: " + child);
                            throw new IOException("Could not remove directory link: " + child + " (Win32 error " + rerr + ").", new Win32Exception(rerr));
                        }
                    } else {
                        SafeDeleteDirectory(child);
                    }
                } else {
                    if ((data.dwFileAttributes & FILE_ATTRIBUTE_READONLY) != 0)
                        SetFileAttributesW(child, FILE_ATTRIBUTE_NORMAL);
                    if (!DeleteFileW(child)) {
                        int derr = Marshal.GetLastWin32Error();
                        if (derr == ERROR_ACCESS_DENIED || derr == ERROR_SHARING_VIOLATION)
                            throw new UnauthorizedAccessException("Could not delete file: " + child);
                        throw new IOException("Could not delete file: " + child + " (Win32 error " + derr + ").", new Win32Exception(derr));
                    }
                }
            } while (FindNextFileW(handle, out data));
            int lastErr = Marshal.GetLastWin32Error();
            if (lastErr != ERROR_NO_MORE_FILES)
                throw new IOException("Could not enumerate folder: " + path + " (Win32 error " + lastErr + ").", new Win32Exception(lastErr));
        } finally {
            FindClose(handle);
        }
        if ((attrs & FILE_ATTRIBUTE_READONLY) != 0)
            SetFileAttributesW(lp, FILE_ATTRIBUTE_NORMAL);
        if (!RemoveDirectoryW(lp)) {
            int remErr = Marshal.GetLastWin32Error();
            if (remErr == ERROR_ACCESS_DENIED || remErr == ERROR_SHARING_VIOLATION)
                throw new UnauthorizedAccessException("Could not remove folder: " + path);
            throw new IOException("Could not remove folder: " + path + " (Win32 error " + remErr + ").", new Win32Exception(remErr));
        }
    }

    internal static void Extract(string destination, string expected)
    {
        string destRootNoSlash = NormalizePath(destination).TrimEnd(Path.DirectorySeparatorChar);
        string destRoot = destRootNoSlash + Path.DirectorySeparatorChar;
        EnsureDirectory(destRootNoSlash);
        using (var data = Assembly.GetExecutingAssembly().GetManifestResourceStream("app.zip")) {
            using (var sha = SHA256.Create())
                if (BitConverter.ToString(sha.ComputeHash(data)).Replace("-", "").ToLowerInvariant() != expected)
                    throw new InvalidDataException("The app package is damaged. Download setup again.");
            data.Position = 0;
            using (var zip = new ZipArchive(data, ZipArchiveMode.Read)) {
                foreach (var entry in zip.Entries) {
                    if (string.IsNullOrEmpty(entry.FullName)) continue;
                    string outPath = FullPathNoLimit(destRootNoSlash, entry.FullName);
                    if (!outPath.StartsWith(destRoot, StringComparison.OrdinalIgnoreCase))
                        throw new InvalidDataException("Unexpected file path in app package.");
                    if (entry.FullName.EndsWith("/") || entry.FullName.EndsWith("\\") || string.IsNullOrEmpty(entry.Name)) {
                        EnsureDirectory(outPath);
                        continue;
                    }
                    string parent = ParentDir(outPath);
                    EnsureDirectory(parent);
                    using (var input = entry.Open())
                    using (var output = OpenWrite(outPath))
                        input.CopyTo(output);
                }
            }
        }
        if (!FileExists(JoinPath(destRootNoSlash, App))) throw new InvalidDataException("Missing application.");
    }

    internal static string Install(string root, Func<int,bool> present, Func<int,string,int> run, Action<string> report)
    {
        string normRoot = NormalizePath(root);
        string target = JoinPath(normRoot, Folder);
        if (PathExists(target))
            throw new IOException("Setup preserves existing files. Back up and move this folder before reinstalling:\n" + target);
        EnsureDirectory(normRoot);
        // Short temp folder keeps paths well inside legacy Windows limits.
        string temp = JoinPath(normRoot, ".t" + Guid.NewGuid().ToString("N").Substring(0, 6));
        EnsureDirectory(temp);
        try {
            string product = JoinPath(temp, "a");
            report("Verifying and unpacking " + Product + "...");
            Extract(JoinPath(product, "dist"), Package.Digest);
            Prerequisites(present, i => run(i, temp), report);
            // A virus scanner can temporarily hold an extracted file open.
            string srcLong = LongPath(product), dstLong = LongPath(target);
            for (int attempt = 0; ; attempt++) {
                if (MoveFileExW(srcLong, dstLong, 0)) break;
                int err = Marshal.GetLastWin32Error();
                if ((err == ERROR_ACCESS_DENIED || err == ERROR_SHARING_VIOLATION) && attempt < 20 && !DirExists(target)) {
                    System.Threading.Thread.Sleep(500);
                    continue;
                }
                if (err == ERROR_ACCESS_DENIED || err == ERROR_SHARING_VIOLATION)
                    throw new UnauthorizedAccessException("Could not move installed folder into place (Win32 error " + err + ").");
                throw new IOException("Could not move installed folder into place (Win32 error " + err + ").", new Win32Exception(err));
            }
            return JoinPath(JoinPath(target, "dist"), App);
        } finally {
            try { SafeDeleteDirectory(temp); }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
        }
    }

#if MARKET
    static bool EnableCatalog(string app, bool firefox)
    {
        var info = new ProcessStartInfo(app, firefox ? "--register-catalog-firefox" : "--register-catalog") {
            WorkingDirectory = ParentDir(app), UseShellExecute = false, CreateNoWindow = true
        };
        using (var child = Process.Start(info))
            return child != null && child.WaitForExit(30000) && child.ExitCode == 0;
    }
#endif

    internal static void Shortcut(string programs, string path)
    {
        string name = JoinPath(programs, Product + ".lnk");
        if (FileExists(name)) return;
        dynamic shell = Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
        dynamic link = shell.CreateShortcut(name);
        link.TargetPath = path;
        link.WorkingDirectory = ParentDir(path);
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
                    Process.Start(new ProcessStartInfo(app) { WorkingDirectory = ParentDir(app) });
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
