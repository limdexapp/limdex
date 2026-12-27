// Run against each compiled installer. No process launch or machine changes.
using System;
using System.IO;
using System.Reflection;

class TestSetup
{
    static Type setup;

    static object Call(string name, params object[] args)
    {
        try {
            return setup.GetMethod(name, BindingFlags.NonPublic | BindingFlags.Static).Invoke(null, args);
        } catch (TargetInvocationException ex) { throw ex.InnerException; }
    }

    static void Check(bool condition)
    {
        if (!condition) throw new Exception("Unexpected result");
    }

    static void Reject<T>(Action action) where T : Exception
    {
        try { action(); }
        catch (T) { return; }
        throw new Exception("Expected " + typeof(T).Name);
    }

    static void Main(string[] args)
    {
        setup = Assembly.LoadFile(Path.GetFullPath(args[0])).GetType("Setup", true);
        string temp = Path.Combine(Path.GetTempPath(), Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(temp);
        Action<string> report = s => { };
        Func<int,bool> missing = i => false;
        try {
            for (int mask = 0; mask < 4; mask++) {
                int found = mask, calls = 0;
                Func<int,bool> present = i => (found & (1 << i)) != 0;
                Func<int,int> install = i => {
                    Check(!present(i));
                    found |= 1 << i;
                    calls |= 1 << i;
                    return 0;
                };
                Call("Prerequisites", present, install, report);
                Check(found == 3 && calls == (3 ^ mask));
            }
            Reject<IOException>(() => Call("Prerequisites", missing, new Func<int,int>(i => 3010), report));
            Reject<IOException>(() => Call("Prerequisites", missing, new Func<int,int>(i => 0), report));
            Reject<OperationCanceledException>(() => Call("Prerequisites", missing, new Func<int,int>(i => 1602), report));
            Reject<InvalidDataException>(() => Call("Extract", temp, "bad"));
            Reject<InvalidDataException>(() => Call("VerifyMicrosoft", Path.GetFullPath(args[0])));
            Func<int,string,int> never = (i,t) => { throw new Exception("Unexpected launch"); };
            Func<int,bool> ready = i => true;
            string app = (string)Call("Install", temp, ready, never, report);
            Check(Path.GetFileName(app) == args[1]);
            Reject<IOException>(() => Call("Install", temp, ready, never, report));
            Check(File.Exists(app));
            Call("Shortcut", temp, app);
            Check(Directory.GetFiles(temp, "*.lnk").Length == 1);
            // Deeply nested root pushing extracted paths past legacy MAX_PATH (260 chars).
            string deepRoot = Path.Combine(temp,
                "nested-segment-abcdefghijklmnopqrstuvwxyz-0123456789",
                "nested-segment-abcdefghijklmnopqrstuvwxyz-0123456789",
                "nested-segment-abcdefghijklmnopqrstuvwxyz-0123456789",
                "nested-segment-abcdefghijklmnopqrstuvwxyz-0123456789");
            string deepApp = (string)Call("Install", deepRoot, ready, never, report);
            Check(deepApp.Length > 260);
            Check((bool)Call("FileExists", deepApp));
            Reject<IOException>(() => Call("Install", deepRoot, ready, never, report));
            Call("SafeDeleteDirectory", deepRoot);
            Check(!(bool)Call("DirExists", deepRoot));
            Console.WriteLine("Passed " + args[0] + " (short + deep " + deepApp.Length + "-char path), detected WebView2=" + Call("Installed", 0) + ", VC=" + Call("Installed", 1));
            if (args.Length > 2 && args[2] == "--check-microsoft") {
                for (int i = 0; i < 2; i++) {
                    string path = Path.Combine(temp, i + ".exe");
                    Call("Fetch", i, path);
                    Call("VerifyMicrosoft", path);
                    Console.WriteLine("Verified Microsoft signature " + i);
                }
            }
        } finally {
            try { Call("SafeDeleteDirectory", temp); }
            catch (Exception) { Directory.Delete(temp, true); }
        }
    }
}
