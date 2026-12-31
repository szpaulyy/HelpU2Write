using System;
using System.ComponentModel;
using System.Diagnostics;
using System.IO;
using System.Net;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using Microsoft.Win32.SafeHandles;

[assembly: AssemblyTitle("帮你写 HelpU2Write")]
[assembly: AssemblyDescription("帮你写本机手写工作台")]
[assembly: AssemblyProduct("HelpU2Write")]
[assembly: AssemblyVersion("1.5.1.0")]

internal static class HelpU2Write
{
    private const int DefaultPort = 8770;
    private const int StartupMilliseconds = 18000;
    private const string Caption = "帮你写 HelpU2Write";

    [STAThread]
    internal static int Main(string[] args)
    {
        bool check = args.Length > 0 && args[0] == "--check";
        try
        {
            int port = DefaultPort;
            string root = AppDomain.CurrentDomain.BaseDirectory;
            bool lite = args.Length == 1 && (args[0] == "--lite" || args[0] == "--check-lite");
            if (lite || args.Length == 0)
            {
                check = args.Length == 1 && args[0] == "--check-lite";
                return Offline(check);
            }
            if (check && args.Length == 2 && (!Int32.TryParse(args[1], out port) || port < 1024 || port > 65535))
                throw new ArgumentException("测试端口必须在 1024 至 65535 之间。");
            if ((!check && (args.Length != 1 || args[0] != "--studio")) || args.Length > 2)
                throw new ArgumentException("启动桌面版时不需要参数。");
            if (check)
            {
                Run(port, true);
                return 0;
            }

            using (var mutex = new Mutex(false, @"Local\HelpU2WriteDesktop.v1"))
            {
                // Edge uses a dedicated profile. Two launchers must never compete
                // for that profile or independently manage the same local service.
                bool acquired;
                try { acquired = mutex.WaitOne(0); }
                catch (AbandonedMutexException) { acquired = true; }
                if (!acquired)
                {
                    MessageBox.Show("帮你写已打开，请切换到现有窗口。", Caption, MessageBoxButtons.OK, MessageBoxIcon.Information);
                    return 0;
                }
                try { Run(port, false); }
                finally { mutex.ReleaseMutex(); }
            }
            return 0;
        }
        catch (Exception error)
        {
            if (check) Console.Error.WriteLine(error.Message);
            else MessageBox.Show(error.Message, Caption, MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
    }

    private static int Offline(bool check)
    {
        string folder = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                                     "HelpU2Write", "Offline");
        using (Stream input = Assembly.GetExecutingAssembly().GetManifestResourceStream("offline.html.gz"))
        {
            if (input == null || input.Length < 1024)
                throw new InvalidOperationException("缺少离线编辑器，请重新构建 Windows 版本。");
            string edge = FindEdge();
            string dest = Path.Combine(folder, "index.html");
            using (var html = new System.IO.Compression.GZipStream(input, System.IO.Compression.CompressionMode.Decompress))
            {
            if (check) { html.CopyTo(Stream.Null); return 0; }
            Directory.CreateDirectory(folder);

            using (var file = new FileStream(dest, FileMode.Create, FileAccess.Write, FileShare.Read))
                html.CopyTo(file);
            }
            Process.Start(new ProcessStartInfo(edge, "--app=\"" + new Uri(dest).AbsoluteUri +
                                             "\" --window-size=1240,850") { UseShellExecute=false });
        }
        return 0;
    }

    private static void Run(int port, bool check)
    {
        string root = AppDomain.CurrentDomain.BaseDirectory;
        string address = "http://127.0.0.1:" + port;
        string browser = check ? null : FindEdge();
        bool reuse = IsHelpU2Write(address);
        if (!reuse && Responds(address))
        {
            // A web launcher may have started the same service during the probe.
            reuse = IsHelpU2Write(address);
            if (!reuse)
                throw new InvalidOperationException("端口 " + port + " 已被其他服务占用。请在关闭该服务后重试。");
        }
        if (reuse && check) return;

        // Pre-existing services remain external to the job and are untouched.
        using (var owned = new OwnedProcesses())
        {
            Process service = null;
            if (!reuse)
            {
                service = owned.Start(ServerStart(root, port));
                var clock = Stopwatch.StartNew();
                while (!IsHelpU2Write(address))
                {
                    if (service.HasExited || clock.ElapsedMilliseconds >= StartupMilliseconds)
                        throw new InvalidOperationException("无法启动帮你写本机服务。请用「帮你写-网页版.cmd」查看启动详情。");
                    Thread.Sleep(160);
                }
                if (service.HasExited)
                {
                    service.Dispose();
                    service = null;
                }
            }
            if (check) return;

            Process edge = owned.Start(BrowserStart(browser, address));
            WaitForWindow(edge, service);
        }
    }

    private static ProcessStartInfo ServerStart(string root, int port)
    {
        string script = Path.Combine(root, @"data\p0-v13\dragonpaper\server.js");
        string python = Path.Combine(root, @".venv\Scripts\python.exe");
        if (!File.Exists(script) || !File.Exists(python))
            throw new FileNotFoundException("找不到帮你写工程或现有 .venv。请将启动器放在原工作区根目录。");
        string node = FindOnPath("node.exe");
        if (node == null)
            throw new FileNotFoundException("找不到 Node.js。请先安装 Node.js 并将其加入 PATH。");
        var start = HiddenStart(node, Quote(script) + " " + port + " --public-api", root);
        start.EnvironmentVariables["HANDWRITING_PY"] = python;
        start.EnvironmentVariables["DRAGON_HEADLESS"] = "1";
        start.EnvironmentVariables.Remove("HANDWRITING_TOOL_DIR");
        start.EnvironmentVariables.Remove("HANDWRITING_AGENT");
        start.EnvironmentVariables.Remove("HANDWRITING_SCRIPT");
        return start;
    }

    private static ProcessStartInfo BrowserStart(string edge, string address)
    {
        string profile = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), @"HelpU2Write\EdgeProfile");
        Directory.CreateDirectory(profile);
        string args = "--user-data-dir=" + Quote(profile)
            + " --no-first-run --disable-default-apps --disable-background-mode --disable-extensions"
            + " --app=" + Quote(address + "/book.html?mode=ink");
        return HiddenStart(edge, args, Path.GetDirectoryName(edge));
    }

    private static ProcessStartInfo HiddenStart(string executable, string args, string directory)
    {
        return new ProcessStartInfo(executable, args)
        {
            WorkingDirectory = directory,
            UseShellExecute = false,
            CreateNoWindow = true
        };
    }

    private static string Quote(string value) { return "\"" + value + "\""; }

    private static string FindOnPath(string executable)
    {
        foreach (string entry in (Environment.GetEnvironmentVariable("PATH") ?? "").Split(Path.PathSeparator))
        {
            string directory = entry.Trim().Trim('"');
            if (directory.Length == 0) continue;
            try
            {
                if (!Path.IsPathRooted(directory)) continue;
                string candidate = Path.Combine(directory, executable);
                if (File.Exists(candidate)) return candidate;
            }
            catch (ArgumentException) { }
        }
        return null;
    }

    private static string FindEdge()
    {
        const string suffix = @"Microsoft\Edge\Application\msedge.exe";
        foreach (var location in new[] { Environment.SpecialFolder.ProgramFilesX86,
                                        Environment.SpecialFolder.ProgramFiles,
                                        Environment.SpecialFolder.LocalApplicationData })
        {
            string folder = Environment.GetFolderPath(location);
            if (folder.Length == 0) continue;
            string path = Path.Combine(folder, suffix);
            if (File.Exists(path)) return path;
        }
        string onPath = FindOnPath("msedge.exe");
        if (onPath != null) return onPath;
        throw new FileNotFoundException("找不到 Microsoft Edge。可以改用「帮你写-网页版.cmd」和已有浏览器。");
    }

    private static HttpWebRequest Request(string url)
    {
        var request = WebRequest.CreateHttp(url);
        request.Timeout = 450;
        request.ReadWriteTimeout = 450;
        request.Proxy = null;
        request.AllowAutoRedirect = false;
        return request;
    }

    private static bool IsHelpU2Write(string address)
    {
        try
        {
            using (var response = (HttpWebResponse)Request(address + "/api/inkisle-info").GetResponse())
            {
                if (response.StatusCode != HttpStatusCode.OK || response.ContentLength > 1024)
                    return false;
                using (var reader = new StreamReader(response.GetResponseStream(), Encoding.UTF8))
                {
                    var body = new char[1024];
                    int length = reader.ReadBlock(body, 0, body.Length);
                    if (length == body.Length) return false;
                    var result = new JavaScriptSerializer().Deserialize<Identity>(new string(body, 0, length));
                    return result != null && result.app == "HelpU2Write" && result.version == "1.2.0";
                }
            }
        }
        catch (WebException) { return false; }
        catch (IOException) { return false; }
        catch (ArgumentException) { return false; }
        catch (InvalidOperationException) { return false; }
    }

    private sealed class Identity
    {
        public string app { get; set; }
        public string version { get; set; }
    }

    private static bool Responds(string address)
    {
        try { using (Request(address).GetResponse()) return true; }
        catch (WebException e)
        {
            if (e.Response != null) { e.Response.Dispose(); return true; }
            return false;
        }
    }

    private static void WaitForWindow(Process edge, Process service)
    {
        bool seen = false;
        var clock = Stopwatch.StartNew();
        long lastWindow = 0;
        for (;;)
        {
            if (HasBrowserWindow(edge.Id))
            {
                seen = true;
                lastWindow = clock.ElapsedMilliseconds;
            }
            else if (seen && (edge.HasExited || clock.ElapsedMilliseconds - lastWindow > 3500))
            {
                // Chromium may keep its background process for a short period
                // after its final window closes. The owned job then reaps it.
                return;
            }
            else if (!seen && (edge.HasExited || clock.ElapsedMilliseconds > StartupMilliseconds))
                throw new InvalidOperationException("Edge 独立窗口没有打开。请关闭其他帮你写桌面窗口后重试，或打开网页版。");

            if (service != null && service.HasExited)
                throw new InvalidOperationException("帮你写的本机服务已停止。请重启应用。");
            Thread.Sleep(200);
        }
    }

    private static bool HasBrowserWindow(int processId)
    {
        bool found = false;
        Native.EnumWindows(delegate(IntPtr window, IntPtr state)
        {
            int owner;
            Native.GetWindowThreadProcessId(window, out owner);
            if (owner == processId && Native.IsWindowVisible(window))
            {
                var name = new StringBuilder(64);
                Native.GetClassName(window, name, name.Capacity);
                if (name.ToString() == "Chrome_WidgetWin_1")
                {
                    found = true;
                    return false;
                }
            }
            return true;
        }, IntPtr.Zero);
        return found;
    }

    private sealed class OwnedProcesses : IDisposable
    {
        private readonly SafeFileHandle job;
        internal OwnedProcesses()
        {
            job = Native.CreateJobObject(IntPtr.Zero, null);
            if (job.IsInvalid) throw new Win32Exception();
            var info = new Native.JobLimits();
            info.Basic.Flags = Native.KillOnJobClose;
            int size = Marshal.SizeOf(info);
            IntPtr buffer = Marshal.AllocHGlobal(size);
            try
            {
                Marshal.StructureToPtr(info, buffer, false);
                if (!Native.SetInformationJobObject(job, Native.ExtendedLimitInformation, buffer, (uint)size))
                    throw new Win32Exception();
            }
            catch { job.Dispose(); throw; }
            finally { Marshal.FreeHGlobal(buffer); }
        }

        internal Process Start(ProcessStartInfo start)
        {
            Process process = Process.Start(start);
            if (process == null) throw new InvalidOperationException("系统没有启动子进程。");
            try
            {
                if (!Native.AssignProcessToJobObject(job, process.Handle))
                    throw new Win32Exception();
                return process;
            }
            catch
            {
                try { if (!process.HasExited) process.Kill(); }
                catch (InvalidOperationException) { }
                catch (Win32Exception) { }
                process.Dispose();
                throw;
            }
        }

        public void Dispose() { job.Dispose(); }
    }

    private static class Native
    {
        internal const uint KillOnJobClose = 0x2000;
        internal const int ExtendedLimitInformation = 9;

        [StructLayout(LayoutKind.Sequential)]
        internal struct BasicLimits
        {
            internal long PerProcessUserTimeLimit, PerJobUserTimeLimit;
            internal uint Flags;
            internal UIntPtr MinimumWorkingSetSize, MaximumWorkingSetSize;
            internal uint ActiveProcessLimit;
            internal UIntPtr Affinity;
            internal uint PriorityClass, SchedulingClass;
        }

        [StructLayout(LayoutKind.Sequential)]
        internal struct IOCounters
        {
            internal ulong ReadOperationCount, WriteOperationCount, OtherOperationCount;
            internal ulong ReadTransferCount, WriteTransferCount, OtherTransferCount;
        }

        [StructLayout(LayoutKind.Sequential)]
        internal struct JobLimits
        {
            internal BasicLimits Basic;
            internal IOCounters IO;
            internal UIntPtr ProcessMemoryLimit, JobMemoryLimit, PeakProcessMemoryUsed, PeakJobMemoryUsed;
        }

        [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
        internal static extern SafeFileHandle CreateJobObject(IntPtr attributes, string name);

        [DllImport("kernel32.dll", SetLastError = true)]
        [return: MarshalAs(UnmanagedType.Bool)]
        internal static extern bool SetInformationJobObject(SafeFileHandle job, int infoClass, IntPtr info, uint length);

        [DllImport("kernel32.dll", SetLastError = true)]
        [return: MarshalAs(UnmanagedType.Bool)]
        internal static extern bool AssignProcessToJobObject(SafeFileHandle job, IntPtr process);

        internal delegate bool WindowProc(IntPtr window, IntPtr state);
        [DllImport("user32.dll")] internal static extern bool EnumWindows(WindowProc callback, IntPtr state);
        [DllImport("user32.dll")] internal static extern bool IsWindowVisible(IntPtr window);
        [DllImport("user32.dll", CharSet = CharSet.Unicode)]
        internal static extern int GetClassName(IntPtr window, StringBuilder name, int capacity);
        [DllImport("user32.dll")] internal static extern uint GetWindowThreadProcessId(IntPtr window, out int process);
    }
}

