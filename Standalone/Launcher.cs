using System;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Security.Cryptography;
using System.Threading;
using System.Diagnostics;
using System.Windows.Forms;
[assembly:AssemblyTitle("BossInterview Local")]
[assembly:AssemblyDescription("本地求职助手")]
[assembly:AssemblyVersion("1.0.0.0")]
internal static class JobDesk {
    static string digest="__HASH__";
    static string Extract(string home) {
        string target=Path.Combine(home,"runtime-"+digest.Substring(0,16));
        string ready=Path.Combine(target,".ready");
        if(File.Exists(ready) && File.ReadAllText(ready)==digest && File.Exists(Path.Combine(target,"main.py"))) return target;
        Directory.CreateDirectory(home);
        string folder=Directory.Exists(target)?Path.Combine(home,"install-"+Guid.NewGuid().ToString("N")):target;
        Directory.CreateDirectory(folder);
        using(Stream data=Assembly.GetExecutingAssembly().GetManifestResourceStream("desktop.zip")){
            using(SHA256 sha=SHA256.Create()){
                if(BitConverter.ToString(sha.ComputeHash(data)).Replace("-","").ToLowerInvariant()!=digest)
                    throw new InvalidDataException("程序包校验失败，请重新获取文件。");
            }
            data.Position=0;
            using(ZipArchive z=new ZipArchive(data,ZipArchiveMode.Read)){
                foreach(var entry in z.Entries){
                    string dest=Path.GetFullPath(Path.Combine(folder,entry.FullName));
                    if(!dest.StartsWith(folder+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase))
                        throw new InvalidDataException("Invalid archive.");
                    Directory.CreateDirectory(Path.GetDirectoryName(dest));
                    entry.ExtractToFile(dest);
                }
            }
        }
        File.WriteAllText(Path.Combine(folder,".ready"),digest);
        return folder;
    }
    [STAThread]
    static int Main(string[] args) {
        bool test=args.Length==1 && args[0]=="--test-server";
        bool check=args.Length==1 && args[0]=="--window-test";
        string home=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"JobDeskLocal");
        if(test||check) home=Environment.GetEnvironmentVariable("BI_LOCAL_ROOT") ?? Path.Combine(Path.GetTempPath(),"JobDeskTest-"+Guid.NewGuid().ToString("N"));
        try {
            bool first;
            using(var single=new Mutex(true,@"Local\JobDeskLocal-"+((test||check)?Guid.NewGuid().ToString("N"):"Desktop"),out first)){
                if(!first){ MessageBox.Show("求职助手已经在运行，请切换到已打开的窗口。","求职助手");return 0; }
                string runtime=Extract(home);
                var start=new ProcessStartInfo(Path.Combine(runtime,"python","python.exe"),"-X utf8 -B main.py"+(test?" --test-server":check?" --window-test":""));
                start.UseShellExecute=false;start.WorkingDirectory=runtime;start.CreateNoWindow=true;
                start.EnvironmentVariables["BI_LOCAL_ROOT"]=home;
                start.RedirectStandardOutput=true;start.RedirectStandardError=true;start.RedirectStandardInput=true;
                using(Process child=Process.Start(start)){
                    child.ErrorDataReceived+=(sender,line)=>{if(!String.IsNullOrEmpty(line.Data))try{File.AppendAllText(Path.Combine(home,"runtime.log"),line.Data+Environment.NewLine);}catch{}};
                    child.BeginErrorReadLine();
                    if(test){
                        var writer=new StreamWriter(Console.OpenStandardOutput()){AutoFlush=true};
                        writer.WriteLine(child.StandardOutput.ReadLine());
                        new Thread(()=>{try{new StreamReader(Console.OpenStandardInput()).ReadLine();child.StandardInput.WriteLine("stop");child.StandardInput.Flush();}catch{}}){IsBackground=true}.Start();
                    }
                    if(!test)child.BeginOutputReadLine(); else child.StandardOutput.ReadToEnd();
                    child.WaitForExit();
                    if(child.ExitCode!=0 && !test && !check)MessageBox.Show("程序已退出。请检查 WebView2 运行时和日志目录\r\n"+home,"求职助手");
                    return child.ExitCode;
                }
            }
        }catch(Exception e){
            if(!test&&!check) MessageBox.Show(e.Message,"求职助手");
            else File.WriteAllText(Path.Combine(home,"launcher-error.txt"),e.ToString());
            return 1;
        }
    }
}
